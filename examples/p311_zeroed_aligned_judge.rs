//! Task #311 judge — zeroed/calloc and aligned-allocation cells, SeferAlloc vs
//! mimalloc, one (arm, workload/cell, mode) triple per process.
//!
//! The timed op count is TIERED BY CELL SIZE via `ops_for` (all tiers are
//! multiples of `FRESH_BATCH`, so `fresh` always ends on a whole-batch
//! boundary): 1 MiB cells run `FRESH_BATCH * 40`, > 256 B cells run
//! `FRESH_BATCH * 1280`, and everything else (<= 256 B) runs
//! `FRESH_BATCH * 5120` timed alloc/free pairs.
//!
//! One binary, one static `GlobalAlloc` object chosen by the first CLI
//! argument (`sefer` or `mi`) — NO `#[global_allocator]` is installed and no
//! allocator wrapper type is used; every allocation in this file is a DIRECT
//! `GlobalAlloc::alloc` / `GlobalAlloc::alloc_zeroed` / `GlobalAlloc::dealloc`
//! call on the chosen static object (same shape as `benches/global_alloc.rs`'s
//! direct-call comparison, not the installed-allocator shape of the
//! `paired_ab_*` binaries).
//!
//! Cells (second CLI argument):
//! - `z16` / `z256` / `z4096` / `z1048576` — zeroed cells: the timed unit is
//!   exactly one `alloc_zeroed(Layout::from_size_align(size, 1))` +
//!   `dealloc` pair (never `alloc` + memset, never `Vec`/`Box`).
//! - `a64x64` / `a4096x64` / `a4096x4096` — aligned cells: the timed unit is
//!   exactly one `alloc(Layout::from_size_align(size, align))` +
//!   `dealloc` pair.
//!
//! Modes (third CLI argument):
//! - `warm` — a reusable live working set of `WARM_SLOTS` (= 64) blocks; each
//!   timed op frees one slot and immediately allocates its replacement, so
//!   the live-set size is invariant across the run.
//! - `fresh` — batches of `FRESH_BATCH` (= 128) NEW blocks are all allocated
//!   BEFORE any of them is freed, so up to 128 blocks are simultaneously live
//!   and the workload does NOT degenerate into the warm shape.
//!
//! Both arms execute an identical number of alloc/free pairs for the same
//! (cell, mode) — identical work by construction. The checksum folds in the
//! OBSERVED result of each allocation (for zeroed cells: two `u64` words
//! actually read back from the fresh block; for aligned cells: deterministic
//! first/last bytes written and then read back), so a mis-zeroing or mis-aligning
//! allocator changes the checksum. Statistical/timing values are excluded
//! from the checksum.
//!
//! Built-in preflight/validation (NOT a separate CLI mode): before the timed
//! region, a short out-of-timing validation pass checks EVERY byte of a
//! freshly `alloc_zeroed`-ed block of the cell's size for zero, checks the
//! alignment of EVERY pointer handed out by the validation allocations, and
//! checks every live pointer's alignment in the timed loop too. A validation
//! failure aborts the process nonzero before any timing is reported.
//!
//! Output: exactly ONE JSON line on stdout with the mandatory fields
//! `arm`, `workload`, `cell`, `size`, `align`, `mode`, `ns_per_op`, `ops`,
//! `allocs`, `frees`, `checksum`. `ns_per_op`'s denominator is the number of
//! alloc/free pairs executed in the timed region.
//!
//! Run (do NOT run as part of this task's verification):
//!
//! ```text
//! cargo run --example p311_zeroed_aligned_judge --features production -- sefer warm z4096
//! cargo run --example p311_zeroed_aligned_judge --features production -- mi fresh a4096x4096
//! ```
//!
//! Requires the `production` feature (registered with
//! `required-features = ["production"]` in `Cargo.toml`).

use std::alloc::{GlobalAlloc, Layout};
use std::hint::black_box;
use std::time::Instant;

use sefer_alloc::SeferAlloc;

/// Warm mode: size of the reusable live working set (invariant).
const WARM_SLOTS: usize = 64;

/// Fresh mode: new blocks allocated per batch before any free; the live-set
/// high-water mark per batch. Deliberately different from `WARM_SLOTS` so the
/// two modes exercise distinct allocator shapes.
const FRESH_BATCH: usize = 128;

/// Timed alloc/free pair count for this cell, tiered by cell size so large
/// cells do not dominate total runtime while small cells still get enough
/// samples. All tiers are multiples of `FRESH_BATCH`, so `fresh` always ends
/// on a whole-batch boundary: 5120 / 163840 / 655360.
const fn ops_for(cell: Cell) -> usize {
    if cell.size >= 1 << 20 {
        FRESH_BATCH * 40 // 5120
    } else if cell.size > 256 {
        FRESH_BATCH * 1280 // 163840
    } else {
        FRESH_BATCH * 5120 // 655360
    }
}

/// FNV-1a 64-bit, folded over observed bytes only.
const FNV_OFFSET: u64 = 0xcbf2_9ce4_8422_2325;
const FNV_PRIME: u64 = 0x0000_0100_0000_01b3;

fn fnv_byte(acc: u64, b: u8) -> u64 {
    (acc ^ u64::from(b)).wrapping_mul(FNV_PRIME)
}

fn fnv_word(acc: u64, word: u64) -> u64 {
    (acc ^ word).wrapping_mul(FNV_PRIME)
}

/// Which static `GlobalAlloc` object this process drives.
#[derive(Clone, Copy)]
enum Arm {
    Sefer,
    Mi,
}

impl Arm {
    fn name(self) -> &'static str {
        match self {
            Arm::Sefer => "sefer",
            Arm::Mi => "mi",
        }
    }
}

static SEFER: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
static MI: mimalloc::MiMalloc = mimalloc::MiMalloc;

/// One cell descriptor.
#[derive(Clone, Copy)]
struct Cell {
    name: &'static str,
    size: usize,
    align: usize,
    zeroed: bool,
}

const CELLS: [Cell; 7] = [
    Cell {
        name: "z16",
        size: 16,
        align: 1,
        zeroed: true,
    },
    Cell {
        name: "z256",
        size: 256,
        align: 1,
        zeroed: true,
    },
    Cell {
        name: "z4096",
        size: 4096,
        align: 1,
        zeroed: true,
    },
    Cell {
        name: "z1048576",
        size: 1048576,
        align: 1,
        zeroed: true,
    },
    Cell {
        name: "a64x64",
        size: 64,
        align: 64,
        zeroed: false,
    },
    Cell {
        name: "a4096x64",
        size: 4096,
        align: 64,
        zeroed: false,
    },
    Cell {
        name: "a4096x4096",
        size: 4096,
        align: 4096,
        zeroed: false,
    },
];

#[derive(Clone, Copy, PartialEq)]
enum Mode {
    Warm,
    Fresh,
}

impl Mode {
    fn name(self) -> &'static str {
        match self {
            Mode::Warm => "warm",
            Mode::Fresh => "fresh",
        }
    }
}

fn die(msg: &str) -> ! {
    eprintln!("p311_zeroed_aligned_judge: error: {msg}");
    std::process::exit(2);
}

fn parse_args() -> (Arm, Mode, Cell) {
    let mut args = std::env::args().skip(1);
    let arm = match &args.next().unwrap_or_default()[..] {
        "sefer" => Arm::Sefer,
        "mi" => Arm::Mi,
        other => die(&format!("arm must be `sefer` or `mi`, got `{other}`")),
    };
    let mode = match &args.next().unwrap_or_default()[..] {
        "warm" => Mode::Warm,
        "fresh" => Mode::Fresh,
        other => die(&format!("mode must be `warm` or `fresh`, got `{other}`")),
    };
    let cell_name = args.next().unwrap_or_default();
    let cell = CELLS
        .iter()
        .copied()
        .find(|c| c.name == cell_name)
        .unwrap_or_else(|| {
            die(&format!(
                "cell must be one of {}, got `{cell_name}`",
                CELLS.iter().map(|c| c.name).collect::<Vec<_>>().join(", ")
            ))
        });
    if args.next().is_some() {
        die("too many arguments; expected `<arm> <mode> <cell>`");
    }
    (arm, mode, cell)
}

/// Direct-call dispatch to the chosen allocator object. SAFETY (alloc):
/// `layout.size` is nonzero for every cell in `CELLS`; `layout` has the
/// cell's compile-time-constant size/align, both bounded and valid per
/// `Layout`'s contract. A null return is an allocation failure: the run
/// aborts nonzero (never un-wrapped into a bogus pointer).
#[inline]
fn galloc(arm: Arm, layout: Layout) -> *mut u8 {
    // SAFETY (alloc): `layout.size` is nonzero for every cell in `CELLS`;
    // `layout` has the cell's compile-time-constant size/align, both bounded
    // and valid per `Layout`'s contract. A null return aborts nonzero.
    let ptr = match arm {
        Arm::Sefer => unsafe { black_box(&SEFER).alloc(layout) },
        Arm::Mi => unsafe { black_box(&MI).alloc(layout) },
    };
    if ptr.is_null() {
        die("allocation failed (null from GlobalAlloc::alloc)");
    }
    check_ptr_align(layout, ptr);
    ptr
}

/// Same dispatch for `alloc_zeroed`. SAFETY: identical layout contract as
/// `galloc`; the allocator guarantees zero-initialized memory, which the
/// preflight validation (every byte) and the in-timing observed-byte
/// checksum verify.
#[inline]
fn galloc_zeroed(arm: Arm, layout: Layout) -> *mut u8 {
    // SAFETY (alloc_zeroed): identical layout contract as `galloc`; the
    // allocator guarantees zero-initialized memory, which the preflight
    // validation (every byte) and the in-timing observed-byte checksum
    // verify.
    let ptr = match arm {
        Arm::Sefer => unsafe { black_box(&SEFER).alloc_zeroed(layout) },
        Arm::Mi => unsafe { black_box(&MI).alloc_zeroed(layout) },
    };
    if ptr.is_null() {
        die("allocation failed (null from GlobalAlloc::alloc_zeroed)");
    }
    check_ptr_align(layout, ptr);
    ptr
}

/// SAFETY: `ptr` must have been returned by `galloc`/`galloc_zeroed` for this
/// exact `layout` and not yet deallocated — guaranteed by construction in
/// this file (each pointer is dealloc'd exactly once, with the same layout it
/// was allocated under).
#[inline]
unsafe fn gdealloc(arm: Arm, layout: Layout, ptr: *mut u8) {
    match arm {
        Arm::Sefer => black_box(&SEFER).dealloc(ptr, layout),
        Arm::Mi => black_box(&MI).dealloc(ptr, layout),
    }
}

#[inline]
fn check_ptr_align(layout: Layout, ptr: *mut u8) {
    // Alignment values are powers of two, so `& (align - 1)` is exact.
    let a = layout.align();
    if (ptr as usize) & (a - 1) != 0 {
        die(&format!(
            "alignment violation: ptr {:#x} not aligned to {a}",
            ptr as usize
        ));
    }
}

/// Build the (single) layout for a cell; verified once per process.
fn cell_layout(cell: Cell) -> Layout {
    match Layout::from_size_align(cell.size, cell.align) {
        Ok(l) => l,
        Err(e) => die(&format!("bad layout for cell {}: {e}", cell.name)),
    }
}

/// Deterministic init values for aligned cells (identical across arms — a
/// pure function of the op index, no timing/allocator state).
#[inline]
fn init_byte(op: usize, offset_kind: u8) -> u8 {
    (op as u8) ^ offset_kind | 1
}

/// Observed-result checksum contribution of ONE allocated block.
///
/// - Zeroed cells: read exactly two `u64` words — at the block start
///   (`ptr`) and at the last 8 bytes (`ptr.add(size - 8)`) — and fold each
///   in with one FNV word op (reads of genuinely returned memory — a
///   non-zeroing allocator changes the checksum). Unaligned reads are used
///   because align may be 1. The full every-byte scan for the current cell
///   happens once, out-of-timing, in `validate_cell`.
/// - Aligned cells: write deterministic bytes into the first and last byte,
///   read them back, fold the READ-BACK values in.
///
/// # SAFETY
/// `ptr` is a live, exclusively-owned block of exactly `layout.size` bytes
/// returned by `galloc`/`galloc_zeroed` for this `layout`; reads/writes stay
/// inside `[ptr, ptr + size)`.
unsafe fn checksum_block(cell: Cell, layout: Layout, ptr: *mut u8, op: usize) -> u64 {
    let size = layout.size();
    let mut acc = fnv_byte(op as u64, cell.zeroed as u8);
    if cell.zeroed {
        // SAFETY: `ptr` is live and exclusively owned by us; `size >= 16`
        // for every cell, so the head read covers exactly `0..8` bytes and
        // the tail read covers exactly `size - 8..size` bytes of the block,
        // both fully in bounds. `read_unaligned` is used because the block
        // alignment may be 1, so an aligned `u64` load would be UB.
        // `black_box` keeps the raw pointers opaque so the reads are not
        // folded away.
        let head_word = unsafe { black_box(ptr.cast::<u64>()).read_unaligned() };
        let tail_word = unsafe { black_box(ptr.add(size - 8).cast::<u64>()).read_unaligned() };
        acc = fnv_word(acc, head_word);
        acc = fnv_word(acc, tail_word);
    } else {
        let hb = init_byte(op, 0xa5);
        let tb = init_byte(op, 0x5a);
        // SAFETY (writes): within the block's `[ptr, ptr + size)` bounds;
        // volatile so the checksum depends on observed memory bytes.
        unsafe {
            ptr.write_volatile(hb);
            ptr.add(size - 1).write_volatile(tb);
        }
        // SAFETY (reads): same bounds as above; volatile read-back.
        let (head_b, tail_b) = unsafe { (ptr.read_volatile(), ptr.add(size - 1).read_volatile()) };
        acc = fnv_byte(acc, black_box(head_b));
        acc = fnv_byte(acc, black_box(tail_b));
    }
    acc
}

/// Out-of-timing preflight validation for the selected cell: a handful of
/// allocations checked exhaustively (every byte zeroed for `z*` cells; every
/// returned pointer's alignment for all cells), plus one warm-mode-shaped and
/// one fresh-mode-shaped free/realloc cycle to catch shape-specific failures
/// before timing. Aborts nonzero on any violation.
fn validate_cell(arm: Arm, cell: Cell) {
    let layout = cell_layout(cell);
    for v in 0..4 {
        let ptr = if cell.zeroed {
            galloc_zeroed(arm, layout)
        } else {
            galloc(arm, layout)
        };
        if cell.zeroed {
            // SAFETY: `ptr` is a live exclusive block of `layout.size` bytes.
            let bytes = unsafe { std::slice::from_raw_parts(ptr, layout.size()) };
            if let Some(off) = bytes.iter().position(|&b| b != 0) {
                die(&format!(
                    "validation: alloc_zeroed returned non-zero byte at offset {off} (v{v})"
                ));
            }
        } else {
            // SAFETY: same live exclusive block contract as checksum_block.
            let _ = unsafe { checksum_block(cell, layout, ptr, v) };
        }
        // SAFETY: `ptr` from this iteration's alloc, not yet freed.
        unsafe { gdealloc(arm, layout, ptr) };
    }
    // Warm shape: keep WARM_SLOTS live, replace one at a time, a few rounds.
    let mut slots: Vec<*mut u8> = Vec::with_capacity(WARM_SLOTS);
    for _ in 0..WARM_SLOTS {
        slots.push(if cell.zeroed {
            galloc_zeroed(arm, layout)
        } else {
            galloc(arm, layout)
        });
    }
    for r in 0..8 {
        let idx = r % WARM_SLOTS;
        // SAFETY: slot pointer from the alloc above, live, exact layout.
        unsafe { gdealloc(arm, layout, slots[idx]) };
        slots[idx] = if cell.zeroed {
            galloc_zeroed(arm, layout)
        } else {
            galloc(arm, layout)
        };
    }
    for p in slots {
        // SAFETY: live slot pointers, each freed exactly once here.
        unsafe { gdealloc(arm, layout, p) };
    }
    // Fresh shape: FRESH_BATCH live at once, then free the whole batch.
    let mut batch: Vec<*mut u8> = Vec::with_capacity(FRESH_BATCH);
    for _ in 0..FRESH_BATCH {
        batch.push(if cell.zeroed {
            galloc_zeroed(arm, layout)
        } else {
            galloc(arm, layout)
        });
    }
    for p in batch {
        // SAFETY: live batch pointers, each freed exactly once here.
        unsafe { gdealloc(arm, layout, p) };
    }
}

fn run_timed(arm: Arm, mode: Mode, cell: Cell) -> (u128, u64, u64, u64) {
    let layout = cell_layout(cell);
    let mut checksum = FNV_OFFSET;
    // Counters for the TIMED region only.
    let mut allocs: u64 = 0;
    let mut frees: u64 = 0;
    #[inline]
    fn alloc_one(arm: Arm, cell: Cell, layout: Layout) -> *mut u8 {
        if cell.zeroed {
            galloc_zeroed(arm, layout)
        } else {
            galloc(arm, layout)
        }
    }
    let ops = ops_for(cell);
    match mode {
        Mode::Warm => {
            // SETUP (untimed): build the live working set BEFORE the timer.
            let mut slots: Vec<*mut u8> = Vec::with_capacity(WARM_SLOTS);
            for _ in 0..WARM_SLOTS {
                slots.push(alloc_one(arm, cell, layout));
            }
            // TIMED REGION: exactly `ops` dealloc+alloc(+checksum) pairs on
            // the invariant live set; nothing else inside the window.
            let t0 = Instant::now();
            for op in 0..ops {
                let idx = op % WARM_SLOTS;
                // SAFETY: live slot pointer, exact layout, freed once.
                unsafe { gdealloc(arm, layout, slots[idx]) };
                frees += 1;
                slots[idx] = alloc_one(arm, cell, layout);
                allocs += 1;
                // SAFETY: the slot just replaced is live and exclusive.
                unsafe {
                    checksum ^= checksum_block(cell, layout, black_box(slots[idx]), op);
                }
            }
            let elapsed = t0.elapsed().as_nanos();
            // TEARDOWN (untimed): free the live set after the timer.
            for p in slots {
                // SAFETY: live slot pointer, freed exactly once.
                unsafe { gdealloc(arm, layout, p) };
            }
            debug_assert_eq!(allocs, frees);
            (elapsed, checksum, allocs, frees)
        }
        Mode::Fresh => {
            debug_assert_eq!(
                ops % FRESH_BATCH,
                0,
                "ops must be a multiple of FRESH_BATCH"
            );
            // SETUP (untimed): one reusable, preallocated batch buffer;
            // its capacity growth and eventual drop stay out of timing.
            let mut batch: Vec<*mut u8> = Vec::with_capacity(FRESH_BATCH);
            // TIMED REGION: per batch — 128 NEW allocs (+checksum), then all
            // 128 frees; the Vec is only cleared/reused, never grown, inside
            // the window.
            let t0 = Instant::now();
            for batch_start in (0..ops).step_by(FRESH_BATCH) {
                batch.clear();
                for i in 0..FRESH_BATCH {
                    batch.push(alloc_one(arm, cell, layout));
                    allocs += 1;
                    let op = batch_start + i;
                    // SAFETY: the just-pushed pointer is live and exclusive.
                    unsafe {
                        checksum ^= checksum_block(cell, layout, black_box(batch[i]), op);
                    }
                }
                for &p in &batch {
                    // SAFETY: live batch pointer, freed exactly once.
                    unsafe { gdealloc(arm, layout, p) };
                    frees += 1;
                }
            }
            let elapsed = t0.elapsed().as_nanos();
            debug_assert_eq!(allocs, frees);
            drop(batch);
            (elapsed, checksum, allocs, frees)
        }
    }
}

fn main() {
    let (arm, mode, cell) = parse_args();
    let ops = ops_for(cell);
    // Built-in preflight: every-byte/alignment validation, out of timing.
    validate_cell(arm, cell);
    let (elapsed_ns, checksum, allocs, frees) = run_timed(arm, mode, cell);
    // allocs == frees == ops pairs, all inside the timed region (counted
    // there directly); setup/teardown alloc/free pairs are excluded from
    // timing and from the reported counts. Runtime (not debug-only) check:
    // every launch must account for exactly `ops` allocations and `ops`
    // frees.
    if allocs != frees || allocs != ops as u64 || frees != ops as u64 {
        die(&format!(
            "counter mismatch: allocs={allocs} frees={frees} expected ops={}",
            ops as u64
        ));
    }
    let ns_per_op = elapsed_ns as f64 / allocs as f64;
    println!(
        "{{\"arm\":\"{}\",\"workload\":\"p311_zeroed_aligned\",\"cell\":\"{}\",\"size\":{},\"align\":{},\"mode\":\"{}\",\"ns_per_op\":{:.3},\"ops\":{},\"allocs\":{},\"frees\":{},\"checksum\":\"{}\"}}",
        arm.name(),
        cell.name,
        cell.size,
        cell.align,
        mode.name(),
        ns_per_op,
        ops as u64,
        allocs,
        frees,
        checksum,
    );
}
