//! Task #313 fault probe — page-fault / CPU-time deltas per phase
//! (setup / timed / teardown) for SeferAlloc vs mimalloc, one (arm, cell)
//! pair per process.
//!
//! ## Why this exists
//!
//! The p311 judge reports wall-clock ns/op only; fault counts answer WHICH
//! phase pays the kernel (setup faults on a fresh working set, teardown
//! faults on unmapping). This binary wraps the p311-shaped cells in
//! `getrusage(RUSAGE_SELF)` snapshots taken at the three phase boundaries
//! (never inside a timed loop) and reports per-phase deltas of
//! `minflt` / `majflt` / `utime_us` / `stime_us` (JSON null off-Linux,
//! per `rp2_owner_phase_judge`).
//!
//! ## Shape
//!
//! One binary, one static `GlobalAlloc` object chosen by the first CLI
//! argument (`sefer`, `sefer-thp` or `mi`) — NO `#[global_allocator]` is installed; every
//! allocation is a DIRECT `GlobalAlloc` call on the chosen static object
//! (p311's direct-call shape, not the installed-allocator shape of
//! `paired_ab_*`). Cells (second CLI argument). Timed op count is the
//! cell's ACTUAL timed units: 5120 alloc/free pairs for the zero cells (the
//! task's z1m contract), one realloc per geometric step for the realloc
//! cells, matching r34_23's `max_steps` caps:
//! - `z1m-warm`  — zeroed 1 MiB blocks, WARM mode: an invariant live set of
//!   64 slots; each timed op frees one slot and allocates its replacement.
//! - `z1m-fresh` — zeroed 1 MiB blocks, FRESH mode: batches of 128 NEW
//!   blocks all allocated before any is freed (40 batches * 128 = 5120).
//! - `realloc-x2-4mib-copied` — geometric realloc chain, 64 B → 4 MiB by x2
//!   (r34_23 `max_steps = 16`), COPIED payload.
//! - `realloc-x1p25-1mib-copied` — geometric realloc chain from 64 B by
//!   x1.25 (r34_23 `max_steps = 32`), COPIED payload.
//! - `realloc-x2-4mib-copied-warm` / `realloc-x1p25-1mib-copied-warm` —
//!   the SAME two chains, each preceded by an untimed setup warmup (below).
//!
//! ## R34 chain fidelity (both `max_steps` caps preserved exactly)
//!
//! The chains reproduce r34_23 exactly: x2 with `max_steps = 16`, x1.25 with
//! `max_steps = 32`, both starting from 64 bytes, with r34_23's geometric
//! rounding (ceil-multiply then round up to 8-byte ALIGN, forward-progress
//! guaranteed) bit-for-bit identical. The x1.25 `max_steps = 32` chain does
//! NOT reach its 1 MiB target (64 * 1.25^32 ≈ 80 KiB): it stops at the cap,
//! and the cap stays 32 despite the target naming mismatch (the cell name is
//! inherited from r34_23; no target enforcement is claimed here). The r34_23
//! source file is NOT modified.
//!
//! ## Warm realloc cells: partial untimed setup warmup
//!
//! Both `*-warm` cells run, INSIDE the setup rusage window, one FULL
//! geometric x2 realloc chain 64 B → 1 MiB (`X2_MAX_STEPS` cap, r34_23
//! rounding) with NO canary writes/verifies, then free the final block.
//! The warmup is PARTIAL by design: only this x2-to-1MiB chain — NOT the
//! z1m oscillation or neighbour-pressure patterns. Its faults and CPU time
//! are included in the setup phase. The TIMED region is still exactly one
//! copied chain, seeded at 64 B with its initial canary exactly as cold.
//!
//! ## What "copied" means (per R34-23, task #542)
//!
//! COPIED is the R34-23 canary discipline: a marker `u64` is written at the
//! head and tail of the current allocation before each realloc and verified
//! after (a mismatch means the realloc corrupted or lost the preserved
//! prefix). The realloc itself is the timed work.
//!
//! ## Sefer snapshots
//!
//! Sefer-only observability is snapshotted OUTSIDE the timed region and
//! emitted as deltas: `SeferAlloc::stats()` fields (all `AllocStats`
//! counters under `alloc-global`, plus `alloc-stats`-gated hit counters)
//! and, at the `internals` tier, the `AllocCore` realloc path counters
//! (`dbg_reloc_inplace_large_count` / `_small_count` /
//! `dbg_reloc_fastpath_decline_count`) and `dbg_large_zero_pass_count`.
//! The mimalloc arm emits JSON null for every Sefer field.
//
// Accuracy notes (no misleading counters): `copied_bytes` is JSON null
// (`AllocStats` has NO exact generic-realloc copy-byte counter;
// `dbg_promotion_bytes_sum` counts MEDIUM-promotion bytes only, and 0
// would falsely imply zero copied — per the corrected P308 contract null
// is emitted for BOTH arms). `sefer_stats` always contains
// `large_cache_misses: null` — NO such counter exists (only
// `large_cache_hits`). `segments_reserved_total` /
// `segments_released_total` are GENERIC AllocStats counters, NOT
// Large-class-specific.
//
//! ## Checksum
//!
//! The checksum folds in two `u64` words actually READ from the returned
//! memory (head at offset 0, tail at `size - 8`, unaligned/volatile reads):
//! a mis-zeroing or corrupting allocator changes it. Zeroed cells read the
//! fresh zeroed words; realloc cells read the verified canary words.
//!
//! Output: exactly ONE JSON line on stdout. Run (do NOT run as part of this
//! task's verification):
//
//! ```text
//! cargo run --example p313_fault_probe --features production,alloc-stats,internals -- sefer z1m-warm
//! cargo run --example p313_fault_probe --features production,alloc-stats,internals -- sefer-thp z1m-warm
//! cargo run --example p313_fault_probe --features production,alloc-stats,internals -- mi realloc-x2-4mib-copied
//! ```

#![cfg(feature = "alloc-global")]
#![allow(clippy::cast_possible_truncation)]

use std::alloc::{GlobalAlloc, Layout};
use std::hint::black_box;
use std::time::Instant;

use sefer_alloc::{LargeCacheConfig, LargeThpMode, SeferAlloc};

// ── Constants (p311 lineage) ────────────────────────────────────────────────

/// Timed alloc/free pair count for the ZERO cells (the task's z1m contract).
const ZERO_CELL_OPS: usize = 5120;

/// Realloc chain step caps (r34_23 semantics, preserved EXACTLY; x1.25's cap
/// never reaches the 1 MiB target, see the module doc).
const X2_MAX_STEPS: usize = 16;
const X1P25_MAX_STEPS: usize = 32;

/// Warm mode: size of the reusable live working set (invariant).
const WARM_SLOTS: usize = 64;

/// Fresh mode: new blocks allocated per batch before any free.
const FRESH_BATCH: usize = 128;

/// Realloc chain alignment (r34_23 convention).
const ALIGN: usize = 8;

/// Canary written head+tail around every realloc (r34_23 "copied" payload).
const CANARY: u64 = 0xC0DE_FEED_F00D_BA5E;

/// FNV-1a 64-bit, folded over observed words only (p311 lineage).
const FNV_OFFSET: u64 = 0xcbf2_9ce4_8422_2325;
const FNV_PRIME: u64 = 0x0000_0100_0000_01b3;

fn fnv_word(acc: u64, word: u64) -> u64 {
    (acc ^ word).wrapping_mul(FNV_PRIME)
}

// ── Arms / cells ────────────────────────────────────────────────────────────

/// Which static `GlobalAlloc` object this process drives.
#[derive(Clone, Copy)]
enum Arm {
    Sefer,
    /// P315: `SeferAlloc::with_config` static with Large-THP Always @ 1 MiB.
    SeferThp,
    Mi,
}

impl Arm {
    fn name(self) -> &'static str {
        match self {
            Arm::Sefer => "sefer",
            Arm::SeferThp => "sefer-thp",
            Arm::Mi => "mi",
        }
    }
}

static SEFER: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);

/// P315 requested THP config for the `sefer-thp` arm (`with_config` is
/// `const`, so a static is suitable; direct dispatch like `SEFER`).
const THP_CONFIG: LargeCacheConfig =
    LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(1 << 20);
static SEFER_THP: SeferAlloc = SeferAlloc::with_config(THP_CONFIG);

static MI: mimalloc::MiMalloc = mimalloc::MiMalloc;

/// One cell descriptor: block size + mode (`Zeroed` warm/fresh or `Realloc`).
#[derive(Clone, Copy)]
enum Cell {
    /// `z1m-warm` — zeroed 1 MiB, invariant 64-slot live set.
    Z1MWarm,
    /// `z1m-fresh` — zeroed 1 MiB, batches of 128.
    Z1MFresh,
    /// `realloc-x2-4mib-copied` — 64 B → 4 MiB by x2 (16 steps), canary.
    ReallocX2_4MiB,
    /// `realloc-x1p25-1mib-copied` — 64 B → x1.25 chain (r34_23
    /// `max_steps = 32`), canary.
    ReallocX1p25_1MiB,
    /// `realloc-x2-4mib-copied-warm` — the x2 chain after untimed setup
    /// warmup (full x2 64 B → 1 MiB realloc chain, no canary).
    ReallocX2_4MiBWarm,
    /// `realloc-x1p25-1mib-copied-warm` — the x1.25 chain after the same
    /// untimed setup warmup.
    ReallocX1p25_1MiBWarm,
}

impl Cell {
    fn name(self) -> &'static str {
        match self {
            Cell::Z1MWarm => "z1m-warm",
            Cell::Z1MFresh => "z1m-fresh",
            Cell::ReallocX2_4MiB => "realloc-x2-4mib-copied",
            Cell::ReallocX1p25_1MiB => "realloc-x1p25-1mib-copied",
            Cell::ReallocX2_4MiBWarm => "realloc-x2-4mib-copied-warm",
            Cell::ReallocX1p25_1MiBWarm => "realloc-x1p25-1mib-copied-warm",
        }
    }

    fn from_name(s: &str) -> Option<Self> {
        match s {
            "z1m-warm" => Some(Cell::Z1MWarm),
            "z1m-fresh" => Some(Cell::Z1MFresh),
            "realloc-x2-4mib-copied" => Some(Cell::ReallocX2_4MiB),
            "realloc-x1p25-1mib-copied" => Some(Cell::ReallocX1p25_1MiB),
            "realloc-x2-4mib-copied-warm" => Some(Cell::ReallocX2_4MiBWarm),
            "realloc-x1p25-1mib-copied-warm" => Some(Cell::ReallocX1p25_1MiBWarm),
            _ => None,
        }
    }
}

fn die(msg: &str) -> ! {
    eprintln!("p313_fault_probe: error: {msg}");
    std::process::exit(2);
}

fn parse_args() -> (Arm, Cell) {
    let mut args = std::env::args().skip(1);
    let arm = match &args.next().unwrap_or_default()[..] {
        "sefer" => Arm::Sefer,
        "sefer-thp" => Arm::SeferThp,
        "mi" => Arm::Mi,
        other => die(&format!(
            "arm must be `sefer`, `sefer-thp` or `mi`, got `{other}`"
        )),
    };
    let cell_name = args.next().unwrap_or_default();
    let cell = Cell::from_name(&cell_name).unwrap_or_else(|| {
        die(&format!(
            "cell must be one of z1m-warm, z1m-fresh, realloc-x2-4mib-copied, \
             realloc-x1p25-1mib-copied, realloc-x2-4mib-copied-warm, \
             realloc-x1p25-1mib-copied-warm, got `{cell_name}`"
        ))
    });
    if args.next().is_some() {
        die("too many arguments; expected `<arm> <cell>`");
    }
    (arm, cell)
}

// ── Direct GlobalAlloc dispatch (p311 shape) ────────────────────────────────

/// Direct-call dispatch. # SAFETY (alloc): layout sizes are nonzero for
/// every cell here (>= 64 B) and size/align are valid per `Layout`'s
/// contract; a null return aborts nonzero (never unwrapped to a bad pointer).
#[inline]
fn galloc(arm: Arm, layout: Layout) -> *mut u8 {
    // SAFETY (alloc): see fn doc; layout is valid and nonzero-sized.
    let ptr = match arm {
        Arm::Sefer => unsafe { black_box(&SEFER).alloc(layout) },
        Arm::SeferThp => unsafe { black_box(&SEFER_THP).alloc(layout) },
        Arm::Mi => unsafe { black_box(&MI).alloc(layout) },
    };
    if ptr.is_null() {
        die("allocation failed (null from GlobalAlloc::alloc)");
    }
    ptr
}

/// Same dispatch for `alloc_zeroed` (identical layout contract as `galloc`;
/// the allocator guarantees zero-initialized memory, checksum-verified).
#[inline]
fn galloc_zeroed(arm: Arm, layout: Layout) -> *mut u8 {
    // SAFETY (alloc_zeroed): identical layout contract as `galloc`.
    let ptr = match arm {
        Arm::Sefer => unsafe { black_box(&SEFER).alloc_zeroed(layout) },
        Arm::SeferThp => unsafe { black_box(&SEFER_THP).alloc_zeroed(layout) },
        Arm::Mi => unsafe { black_box(&MI).alloc_zeroed(layout) },
    };
    if ptr.is_null() {
        die("allocation failed (null from GlobalAlloc::alloc_zeroed)");
    }
    ptr
}

/// # SAFETY
/// `ptr` came from `galloc`/`galloc_zeroed`/`grealloc` under this exact
/// `layout` and is not yet deallocated (true by construction in this file).
#[inline]
unsafe fn gdealloc(arm: Arm, layout: Layout, ptr: *mut u8) {
    match arm {
        // SAFETY: see fn doc — live pointer, exact layout, freed once.
        Arm::Sefer => black_box(&SEFER).dealloc(ptr, layout),
        // SAFETY: see fn doc — live pointer, exact layout, freed once.
        Arm::SeferThp => black_box(&SEFER_THP).dealloc(ptr, layout),
        // SAFETY: see fn doc — live pointer, exact layout, freed once.
        Arm::Mi => black_box(&MI).dealloc(ptr, layout),
    }
}

/// # SAFETY
/// `ptr` is a live block allocated under `old_layout`; `new_layout` is a
/// valid `Layout`. A null return aborts nonzero.
#[inline]
fn grealloc(arm: Arm, old_layout: Layout, new_layout: Layout, ptr: *mut u8) -> *mut u8 {
    match arm {
        // SAFETY: live block under old_layout, valid new_layout (see fn doc).
        Arm::Sefer => unsafe { black_box(&SEFER).realloc(ptr, old_layout, new_layout.size()) },
        // SAFETY: live block under old_layout, valid new_layout (see fn doc).
        Arm::SeferThp => unsafe {
            black_box(&SEFER_THP).realloc(ptr, old_layout, new_layout.size())
        },
        // SAFETY: live block under old_layout, valid new_layout (see fn doc).
        Arm::Mi => unsafe { black_box(&MI).realloc(ptr, old_layout, new_layout.size()) },
    }
}

// ── Canary (the R34-23 "copied" payload discipline) ─────────────────────────

/// Write the canary at offset 0 and (if size >= 16) at `size - 8`.
/// # SAFETY: `ptr` must be valid for a write of `size` bytes.
unsafe fn write_canary(ptr: *mut u8, size: usize) -> u64 {
    unsafe { ptr.cast::<u64>().write_volatile(CANARY) };
    let tail = if size >= 16 {
        unsafe { ptr.add(size - 8).cast::<u64>().write_volatile(CANARY) };
        CANARY
    } else {
        CANARY
    };
    fnv_word(fnv_word(FNV_OFFSET, CANARY), tail)
}

/// Verify the canary; returns the read-back words for the checksum.
/// # SAFETY: `ptr` must be valid for a read of `size` bytes.
unsafe fn verify_canary(ptr: *mut u8, size: usize) -> (bool, u64, u64) {
    let head = unsafe { ptr.cast::<u64>().read_volatile() };
    let tail = if size >= 16 {
        unsafe { ptr.add(size - 8).cast::<u64>().read_volatile() }
    } else {
        head
    };
    (head == CANARY && tail == CANARY, head, tail)
}

// ── Phase-boundary snapshots: getrusage + /proc/self/smaps_rollup ──────────

#[path = "p313_fault_probe/rusage.rs"]
mod rusage_snapshot;
#[path = "p313_fault_probe/smaps.rs"]
mod smaps_snapshot;

/// One phase-boundary rusage snapshot pair → JSON-renderable deltas.
fn phase_delta(before: (u64, u64, u64, u64), after: (u64, u64, u64, u64)) -> [Option<u64>; 4] {
    #[cfg(target_os = "linux")]
    {
        [
            Some(after.0.saturating_sub(before.0)),
            Some(after.1.saturating_sub(before.1)),
            Some(after.2.saturating_sub(before.2)),
            Some(after.3.saturating_sub(before.3)),
        ]
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = (before, after);
        [None, None, None, None]
    }
}

fn opt_u64_json(v: Option<u64>) -> String {
    match v {
        Some(n) => n.to_string(),
        None => "null".to_string(),
    }
}

// ── Sefer observability (snapshots OUTSIDE the timed region) ────────────────

#[cfg(feature = "alloc-stats")]
#[path = "p313_fault_probe/counters.rs"]
mod sefer_counters;
#[cfg(feature = "internals")]
#[path = "p313_fault_probe/reloc.rs"]
mod sefer_dbg;
/// Gated on the FULL availability set of the APIs the module uses:
/// `dbg_resolved_thp_tuple` needs `internals`; the `ThpRuntime` re-export
/// (and `ThpTuple` read-back through it) needs `alloc-decommit` AND
/// `not(numa-aware)` (sefer-policy `large_thp_runtime` mechanism gate).
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
#[path = "p313_fault_probe/thp.rs"]
mod thp;

// copied_bytes has no exact generic counter (see module doc): JSON null for
// BOTH arms per the corrected P308 contract (null = honestly "unknown").

// ── Realloc chain (r34_23 geometric pattern, copied payload) ────────────────

/// Compute the geometric grow sizes: ceil(cur * num / den) rounded up to
/// `ALIGN`, forward-progress guaranteed, capped at `max_steps` (old r34_23
/// `geometric_sizes` semantics, exactly).
fn geometric_sizes(
    start: usize,
    factor_num: usize,
    factor_den: usize,
    target: usize,
    max_steps: usize,
) -> Vec<usize> {
    let mut sizes = Vec::new();
    let mut cur = start;
    for _ in 0..max_steps {
        if cur >= target {
            break;
        }
        let raw_num = cur.checked_mul(factor_num).expect("size overflow");
        let mut next = raw_num.div_ceil(factor_den);
        next = next.div_ceil(ALIGN) * ALIGN;
        if next <= cur {
            next = cur + ALIGN; // guarantee forward progress
        }
        sizes.push(next);
        cur = next;
    }
    sizes
}

/// Untimed partial warmup for the `*-warm` realloc cells: one FULL geometric
/// x2 realloc chain 64 B → 1 MiB (`X2_MAX_STEPS`, r34_23 rounding), NO
/// canary writes/verifies, final block freed. Called INSIDE the setup rusage
/// window, so its faults/CPU are charged to the setup phase. Partial by
/// design: only this x2-to-1MiB chain — NOT oscillation/neighbour pressure.
fn warmup_realloc_chain(arm: Arm) {
    let lay = |s: usize| Layout::from_size_align(s, ALIGN).expect("valid layout");
    let sizes = geometric_sizes(64, 2, 1, 1024 * 1024, X2_MAX_STEPS);
    let mut ptr = galloc(arm, lay(64));
    let mut cur = 64;
    for &sz in &sizes {
        // SAFETY: live block under the current layout.
        let np = grealloc(arm, lay(cur), lay(sz), ptr);
        if np.is_null() {
            // Realloc failure: the old pointer remains owned — free it
            // (with its exact old layout) before dying.
            // SAFETY: live block under `lay(cur)`, freed exactly once.
            unsafe { gdealloc(arm, lay(cur), ptr) };
            die("warmup: realloc returned null");
        }
        ptr = np;
        cur = sz;
    }
    // SAFETY: live final block, exact final layout.
    unsafe { gdealloc(arm, lay(cur), ptr) };
}

// ── Phase runner ────────────────────────────────────────────────────────────

struct PhaseReport {
    ns: u128,
    /// Actual timed units for this cell: 5120 for zero cells, one per
    /// geometric realloc step (16 / 32) for realloc cells.
    ops: u64,
    checksum: u64,
    setup: [Option<u64>; 4], // minflt, majflt, utime_us, stime_us
    timed: [Option<u64>; 4],
    teardown: [Option<u64>; 4],
    /// Task #314: smaps_rollup deltas per phase, taken at the SAME boundaries
    /// as the rusage snapshots (never inside the timed region). `None` =
    /// unavailable (non-Linux, unreadable file, missing/invalid field).
    setup_maps: smaps_snapshot::SmapsPhase,
    timed_maps: smaps_snapshot::SmapsPhase,
    teardown_maps: smaps_snapshot::SmapsPhase,
    /// Realloc detail counters. `moved` / `total` are PLAIN non-negative
    /// integers for both arms (zero cells report 0); `inplace_large` /
    /// `inplace_small` / `fastpath_decline` are Sefer-only dbg counters
    /// (`None` = JSON null when genuinely unavailable — never a fake 0);
    /// `copied_bytes` is emitted as JSON null by `emit()`.
    moved: u64,
    reloc_total: u64,
    inplace_large: Option<u64>,
    inplace_small: Option<u64>,
    fastpath_decline: Option<u64>,
    stats_delta_json: Option<String>,
}

/// The three-phase pass: setup / timed / teardown, rusage snapshot at
/// each boundary, Sefer pre/post snapshots strictly outside the timed window.
fn run_cell_measured(arm: Arm, cell: Cell) -> PhaseReport {
    // The SeferAlloc static this arm drives (direct-call dispatch parity).
    // Only the alloc-stats snapshot consumes it.
    #[cfg(feature = "alloc-stats")]
    let sefer_static: Option<&SeferAlloc> = match arm {
        Arm::Sefer => Some(&SEFER),
        Arm::SeferThp => Some(&SEFER_THP),
        Arm::Mi => None,
    };
    // Sefer snapshot PRE — before the r0 baseline, so setup rusage starts at
    // the setup work itself (no counter-snapshot cost inside any phase delta).
    #[cfg(feature = "alloc-stats")]
    let stats_pre = if matches!(arm, Arm::Sefer | Arm::SeferThp) {
        sefer_counters::StatsSnap::take(sefer_static.expect("sefer arm"))
    } else {
        sefer_counters::StatsSnap::default()
    };

    #[cfg(feature = "internals")]
    let reloc_pre = if matches!(arm, Arm::Sefer | Arm::SeferThp) {
        Some(sefer_dbg::reloc_snapshot())
    } else {
        None
    };

    let r0 = rusage_snapshot::snapshot();
    let s0 = smaps_snapshot::snapshot();

    // SETUP phase (untimed).
    let mut phase = Phase::new(cell);
    let r1 = phase.setup(arm);
    let s1 = smaps_snapshot::snapshot();
    // TIMED phase.
    let (r2, elapsed_ns, checksum, ops, moved, reloc_total) = phase.timed(arm);
    let s2 = smaps_snapshot::snapshot();
    // TEARDOWN phase (untimed).
    let r3 = phase.teardown(arm);
    let s3 = smaps_snapshot::snapshot();

    // Sefer snapshot POST — after the timer has stopped.
    #[cfg(feature = "alloc-stats")]
    let stats_post = if matches!(arm, Arm::Sefer | Arm::SeferThp) {
        sefer_counters::StatsSnap::take(sefer_static.expect("sefer arm"))
    } else {
        sefer_counters::StatsSnap::default()
    };
    #[cfg(feature = "internals")]
    let reloc_post = if matches!(arm, Arm::Sefer | Arm::SeferThp) {
        Some(sefer_dbg::reloc_snapshot())
    } else {
        None
    };
    #[cfg(not(feature = "internals"))]
    let (reloc_pre, reloc_post) = (None::<(u64, u64, u64, u64)>, None::<(u64, u64, u64, u64)>);

    #[cfg(feature = "alloc-stats")]
    let stats_delta_json = if matches!(arm, Arm::Sefer | Arm::SeferThp) {
        let large_zero_pass_calls = reloc_delta_opt(reloc_pre, reloc_post, 3);
        Some(stats_delta_json(
            sefer_counters::StatsSnap::delta(stats_pre, stats_post),
            large_zero_pass_calls,
        ))
    } else {
        None
    };
    #[cfg(not(feature = "alloc-stats"))]
    let stats_delta_json = None;

    PhaseReport {
        ns: elapsed_ns,
        ops,
        checksum,
        setup: phase_delta(r0, r1),
        timed: phase_delta(r1, r2),
        teardown: phase_delta(r2, r3),
        setup_maps: smaps_snapshot::SmapsPhase::delta(s0, s1),
        timed_maps: smaps_snapshot::SmapsPhase::delta(s1, s2),
        teardown_maps: smaps_snapshot::SmapsPhase::delta(s2, s3),
        moved,
        reloc_total,
        inplace_large: reloc_delta_opt(reloc_pre, reloc_post, 0),
        inplace_small: reloc_delta_opt(reloc_pre, reloc_post, 1),
        fastpath_decline: reloc_delta_opt(reloc_pre, reloc_post, 2),
        stats_delta_json,
    }
}

/// One component of the reloc-counter delta (index 0/1/2/3 = inplace_large /
/// inplace_small / fastpath_decline / large_zero_pass_calls). `None` when
/// the snapshots are unavailable (mi arm or non-`internals` build).
fn reloc_delta_opt(
    pre: Option<(u64, u64, u64, u64)>,
    post: Option<(u64, u64, u64, u64)>,
    idx: usize,
) -> Option<u64> {
    let p = pre?;
    let q = post?;
    let pick = |t: (u64, u64, u64, u64)| match idx {
        0 => t.0,
        1 => t.1,
        2 => t.2,
        _ => t.3,
    };
    Some(pick(q).saturating_sub(pick(p)))
}

// ── Per-cell phase machine ──────────────────────────────────────────────────

/// Carries the working set across the three phases of one cell.
struct Phase {
    cell: Cell,
    layout: Layout,
    /// Warm: the invariant live set. Fresh: the current batch buffer.
    /// Realloc cells: `[seed_ptr]`.
    slots: Vec<*mut u8>,
    /// Realloc cells only: the geometric step sizes (computed once so all
    /// three phases agree on the chain).
    sizes: Vec<usize>,
}

impl Phase {
    fn new(cell: Cell) -> Self {
        let (size, align) = match cell {
            Cell::Z1MWarm | Cell::Z1MFresh => (1024 * 1024, 1),
            Cell::ReallocX2_4MiB
            | Cell::ReallocX1p25_1MiB
            | Cell::ReallocX2_4MiBWarm
            | Cell::ReallocX1p25_1MiBWarm => (64, ALIGN),
        };
        let layout = Layout::from_size_align(size, align).expect("valid layout");
        let sizes = match cell {
            Cell::ReallocX2_4MiB | Cell::ReallocX2_4MiBWarm => {
                geometric_sizes(64, 2, 1, 4 * 1024 * 1024, X2_MAX_STEPS)
            }
            Cell::ReallocX1p25_1MiB | Cell::ReallocX1p25_1MiBWarm => {
                geometric_sizes(64, 5, 4, 1024 * 1024, X1P25_MAX_STEPS)
            }
            _ => Vec::new(),
        };
        Self {
            cell,
            layout,
            slots: Vec::new(),
            sizes,
        }
    }

    /// SETUP: build the working set (untimed). Returns the boundary snapshot.
    fn setup(&mut self, arm: Arm) -> (u64, u64, u64, u64) {
        match self.cell {
            Cell::Z1MWarm => {
                for _ in 0..WARM_SLOTS {
                    self.slots.push(galloc_zeroed(arm, self.layout));
                }
            }
            Cell::Z1MFresh => {
                self.slots = Vec::with_capacity(FRESH_BATCH);
            }
            Cell::ReallocX2_4MiB | Cell::ReallocX1p25_1MiB => {
                // Seed the chain with the initial 64 B block, then write the
                // initial canary — canary seed OUTSIDE t0 (before the timed
                // region); every new pointer is re-canaried in the timed loop.
                let ptr = galloc(arm, self.layout);
                // SAFETY: live exclusive block of 64 bytes.
                unsafe { write_canary(ptr, 64) };
                self.slots.push(ptr);
            }
            Cell::ReallocX2_4MiBWarm | Cell::ReallocX1p25_1MiBWarm => {
                // Partial gate-equivalent warmup, INSIDE the setup rusage
                // window (its faults/CPU land in setup), then the cold-style
                // 64 B seed + initial canary for the one timed chain.
                warmup_realloc_chain(arm);
                let ptr = galloc(arm, self.layout);
                // SAFETY: live exclusive block of 64 bytes.
                unsafe { write_canary(ptr, 64) };
                self.slots.push(ptr);
            }
        }
        rusage_snapshot::snapshot()
    }

    /// TIMED: the cell's actual timed units. Returns (boundary snapshot, ns,
    /// checksum, timed-op count, moved, reloc_total).
    fn timed(&mut self, arm: Arm) -> ((u64, u64, u64, u64), u128, u64, u64, u64, u64) {
        let t0 = Instant::now();
        let out = match self.cell {
            Cell::Z1MWarm => {
                let mut checksum = FNV_OFFSET;
                for op in 0..ZERO_CELL_OPS {
                    let idx = op % WARM_SLOTS;
                    // SAFETY: live slot pointer, exact layout, freed once.
                    unsafe { gdealloc(arm, self.layout, self.slots[idx]) };
                    self.slots[idx] = galloc_zeroed(arm, self.layout);
                    // SAFETY: the slot just replaced is live and exclusive;
                    // two u64 words (head/tail) are read back.
                    let words = unsafe {
                        read_head_tail_words(black_box(self.slots[idx]), self.layout.size())
                    };
                    checksum = fnv_word(fnv_word(checksum, words.0), words.1);
                }
                // Zero cells move nothing and perform no reallocs: report
                // plain 0s (the driver rejects null realloc fields).
                (checksum, ZERO_CELL_OPS as u64, 0, 0)
            }
            Cell::Z1MFresh => {
                debug_assert_eq!(ZERO_CELL_OPS % FRESH_BATCH, 0);
                let mut checksum = FNV_OFFSET;
                for _ in (0..ZERO_CELL_OPS).step_by(FRESH_BATCH) {
                    self.slots.clear();
                    for _ in 0..FRESH_BATCH {
                        self.slots.push(galloc_zeroed(arm, self.layout));
                    }
                    for &p in self.slots.iter() {
                        // SAFETY: live batch pointer, exclusive; two u64
                        // words (head/tail) are read back.
                        let words =
                            unsafe { read_head_tail_words(black_box(p), self.layout.size()) };
                        checksum = fnv_word(fnv_word(checksum, words.0), words.1);
                    }
                    for &p in &self.slots {
                        // SAFETY: live batch pointer, freed exactly once.
                        unsafe { gdealloc(arm, self.layout, p) };
                    }
                    // The batch is gone: teardown must not free it a second time.
                    self.slots.clear();
                }
                (checksum, ZERO_CELL_OPS as u64, 0, 0)
            }
            Cell::ReallocX2_4MiB
            | Cell::ReallocX1p25_1MiB
            | Cell::ReallocX2_4MiBWarm
            | Cell::ReallocX1p25_1MiBWarm => {
                let sizes = &self.sizes;
                // Realloc through `sizes`, canary write+verify per step.
                let mut checksum = FNV_OFFSET;
                let mut moved: u64 = 0;
                let mut cur_size = 64;
                let mut ptr = self.slots[0];
                for (step, &new_size) in sizes.iter().enumerate() {
                    let old_layout =
                        Layout::from_size_align(cur_size, ALIGN).expect("valid layout");
                    let new_layout =
                        Layout::from_size_align(new_size, ALIGN).expect("valid layout");
                    // SAFETY: live block under old_layout (see fn doc).
                    let new_ptr = grealloc(arm, old_layout, new_layout, ptr);
                    if new_ptr.is_null() {
                        die("realloc failed (null from GlobalAlloc::realloc)");
                    }
                    if new_ptr != ptr {
                        moved += 1;
                    }
                    // Canary verify (old prefix) + write (new tail), folded
                    // into the checksum. SAFETY: `new_ptr` live for new_size.
                    let (ok, head, tail) =
                        unsafe { verify_canary(black_box(new_ptr), cur_size.min(new_size)) };
                    assert!(
                        ok,
                        "CANARY CORRUPTION after realloc {cur_size} -> {new_size} (step {step})"
                    );
                    // SAFETY: `new_ptr` valid for `new_size` bytes.
                    let _ = unsafe { write_canary(new_ptr, new_size) };
                    checksum = fnv_word(checksum, head);
                    checksum = fnv_word(checksum, tail);
                    ptr = new_ptr;
                    cur_size = new_size;
                }
                self.slots[0] = ptr;
                (checksum, sizes.len() as u64, moved, sizes.len() as u64)
            }
        };
        let elapsed = t0.elapsed().as_nanos();
        (
            rusage_snapshot::snapshot(),
            elapsed,
            out.0,
            out.1,
            out.2,
            out.3,
        )
    }

    /// TEARDOWN: free the working set (untimed). Returns the boundary snapshot.
    fn teardown(&mut self, arm: Arm) -> (u64, u64, u64, u64) {
        match self.cell {
            Cell::Z1MWarm | Cell::Z1MFresh => {
                for &p in &self.slots {
                    // SAFETY: live pointer allocated under self.layout,
                    // freed exactly once here.
                    unsafe { gdealloc(arm, self.layout, p) };
                }
                self.slots.clear();
            }
            Cell::ReallocX2_4MiB
            | Cell::ReallocX1p25_1MiB
            | Cell::ReallocX2_4MiBWarm
            | Cell::ReallocX1p25_1MiBWarm => {
                // The chain's final pointer, sized by the LAST ACTUAL step
                // (x1.25 stops at the `max_steps` cap below the target).
                let final_size = *self.sizes.last().expect("realloc chain non-empty");
                let final_layout = Layout::from_size_align(final_size, ALIGN).expect("valid");
                // SAFETY: the chain's final pointer, exact final layout.
                unsafe { gdealloc(arm, final_layout, self.slots[0]) };
                self.slots.clear();
            }
        }
        rusage_snapshot::snapshot()
    }
}

/// Head+tail `u64` words read back from a live block (checksum source).
/// # SAFETY: `ptr` is live/exclusive for exactly `size` bytes (>= 16);
/// `read_unaligned` because block alignment may be 1.
unsafe fn read_head_tail_words(ptr: *mut u8, size: usize) -> (u64, u64) {
    let head = unsafe { black_box(ptr.cast::<u64>()).read_unaligned() };
    let tail = unsafe { black_box(ptr.add(size - 8).cast::<u64>()).read_unaligned() };
    (head, tail)
}

// ── Stats delta JSON ────────────────────────────────────────────────────────

#[cfg(feature = "alloc-stats")]
/// `None` when genuinely unavailable (mi arm); a missing internals
/// snapshot reports 0 for the int fields rather than a fake null.
fn stats_delta_json(d: sefer_counters::StatsSnap, large_zero_pass_calls: Option<u64>) -> String {
    // `large_cache_misses` always null: no such AllocStats counter exists.
    let s = format!(
        concat!(
            r#"{{"large_cache_hits":{},"decommit_calls":{},"#,
            r#""large_xthread_reclaimed":{},"tcache_hits":{},"#,
            r#""segments_reserved_total":{},"segments_released_total":{},"#,
            r#""heaps_claimed_high_water":{},"foreign_or_unroutable_frees":{},"#,
            r#""config_conflicts":{},"thp_tuple_conflicts":{},"#,
            r#""large_cache_misses":null,"large_zero_pass_calls":{}}}"#
        ),
        d.large_cache_hits,
        d.decommit_calls,
        d.large_xthread_reclaimed,
        d.tcache_hits,
        d.segments_reserved_total,
        d.segments_released_total,
        d.heaps_claimed_high_water,
        d.foreign_or_unroutable_frees,
        d.config_conflicts,
        d.thp_tuple_conflicts,
        large_zero_pass_calls.unwrap_or(0),
    );
    s
}

// ── JSON emission ───────────────────────────────────────────────────────────

fn emit(r: &PhaseReport, arm: Arm, cell: Cell, thp_config: &str) {
    let (smf, smj, sut, sst) = (r.setup[0], r.setup[1], r.setup[2], r.setup[3]);
    let (tmf, tmj, tut, tst) = (r.timed[0], r.timed[1], r.timed[2], r.timed[3]);
    let (dmf, dmj, dut, dst) = (r.teardown[0], r.teardown[1], r.teardown[2], r.teardown[3]);
    let opt = |v: Option<u64>| opt_u64_json(v);
    let mp = |p: &smaps_snapshot::SmapsPhase| {
        (
            opt(p.rss_kb_delta),
            opt(p.anon_huge_kb_delta),
            opt(p.anon_huge_kb_end),
        )
    };
    let (sr, shd, she) = mp(&r.setup_maps);
    let (tr, thd, the) = mp(&r.timed_maps);
    let (dr, dhd, dhe) = mp(&r.teardown_maps);
    let ns_per_op = r.ns as f64 / r.ops as f64;
    let sefer_json = match &r.stats_delta_json {
        Some(s) => s.clone(),
        None => "null".to_string(),
    };
    // Exact driver/reducer contract: top-level keys in this exact set;
    // phases:{setup,timed,teardown} each with the four rusage delta metrics
    // plus the task-#314 smaps fields (rss_kb_delta, anon_huge_kb_delta,
    // anon_huge_kb_end; JSON null when unavailable); realloc with EXACTLY six
    // fields — moved/total integers,
    // inplace_large/inplace_small/fastpath_decline integer-or-null
    // (Sefer-only), copied_bytes always null (see the module doc caveat).
    println!(
        concat!(
            r#"{{"arm":"{}","workload":"p313_fault_probe","cell":"{}","ops":{},"#,
            r#""ns_per_op":{:.3},"checksum":"{}","#,
            r#""phases":{{"setup":{{"minflt":{},"majflt":{},"utime_us":{},"stime_us":{},"rss_kb_delta":{},"anon_huge_kb_delta":{},"anon_huge_kb_end":{}}},"#,
            r#""timed":{{"minflt":{},"majflt":{},"utime_us":{},"stime_us":{},"rss_kb_delta":{},"anon_huge_kb_delta":{},"anon_huge_kb_end":{}}},"#,
            r#""teardown":{{"minflt":{},"majflt":{},"utime_us":{},"stime_us":{},"rss_kb_delta":{},"anon_huge_kb_delta":{},"anon_huge_kb_end":{}}}}},"#,
            r#""sefer_stats":{},"#,
            r#""realloc":{{"moved":{},"total":{},"inplace_large":{},"#,
            r#""inplace_small":{},"fastpath_decline":{},"copied_bytes":null}},"thp_config":{}}}"#
        ),
        arm.name(),
        cell.name(),
        r.ops,
        ns_per_op,
        r.checksum,
        opt(smf),
        opt(smj),
        opt(sut),
        opt(sst),
        sr,
        shd,
        she,
        opt(tmf),
        opt(tmj),
        opt(tut),
        opt(tst),
        tr,
        thd,
        the,
        opt(dmf),
        opt(dmj),
        opt(dut),
        opt(dst),
        dr,
        dhd,
        dhe,
        sefer_json,
        r.moved,
        r.reloc_total,
        opt(r.inplace_large),
        opt(r.inplace_small),
        opt(r.fastpath_decline),
        thp_config,
    );
}

fn main() {
    let (arm, cell) = parse_args();
    // P315 `sefer-thp`: counter baseline BEFORE the common out-of-timer
    // validation block below (no dedicated preflight allocation — it would
    // leave an extra cached Large mapping in this arm before cold realloc
    // timing, unbalanced with `sefer`/`mi`). The validation allocation
    // itself (1 MiB alloc_zeroed for zero cells, 64 -> 72 realloc for
    // realloc cells) materializes the SeferAlloc heap and publishes the
    // requested THP config before any measured timer. Read-back/assertion
    // happens after the measured run, outside the timed region.
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let thp_baseline = if matches!(arm, Arm::SeferThp) {
        Some(thp::baseline())
    } else {
        None
    };
    // Fallback covers EVERY missing condition: not internals OR not
    // alloc-decommit OR numa-aware — in any of those builds the THP runtime
    // internals do not exist, so `sefer-thp` must fail explicitly BEFORE any
    // common validation/allocation work below (no silent unverified run).
    #[cfg(any(
        not(feature = "internals"),
        not(feature = "alloc-decommit"),
        feature = "numa-aware"
    ))]
    if matches!(arm, Arm::SeferThp) {
        die("arm sefer-thp requires alloc-decommit and not numa-aware");
    }
    // Warm-up validation, out of timing: one alloc/verify/dealloc cycle so a
    // broken allocator aborts before any phase is reported (kept as-is).
    // P315: for `sefer-thp` this validation allocation also materializes the
    // heap and publishes the requested THP config before any measured timer
    // (the counter baseline above was taken just before this block).
    match cell {
        Cell::Z1MWarm | Cell::Z1MFresh => {
            let layout = Layout::from_size_align(1024 * 1024, 1).expect("valid layout");
            let ptr = galloc_zeroed(arm, layout);
            // SAFETY: live exclusive block of layout.size() bytes.
            let words = unsafe { read_head_tail_words(ptr, layout.size()) };
            if words != (0, 0) {
                die("validation: alloc_zeroed returned non-zero head/tail word");
            }
            // SAFETY: live pointer from the alloc above, freed once.
            unsafe { gdealloc(arm, layout, ptr) };
        }
        Cell::ReallocX2_4MiB
        | Cell::ReallocX1p25_1MiB
        | Cell::ReallocX2_4MiBWarm
        | Cell::ReallocX1p25_1MiBWarm => {
            let l0 = Layout::from_size_align(64, ALIGN).expect("valid layout");
            let ptr = galloc(arm, l0);
            // SAFETY: live exclusive block of 64 bytes.
            let _ = unsafe { write_canary(ptr, 64) };
            let l1 = Layout::from_size_align(72, ALIGN).expect("valid layout");
            // SAFETY: live block under l0, valid new layout (see fn doc).
            let grown = grealloc(arm, l0, l1, ptr);
            if grown.is_null() {
                die("validation: realloc returned null (allocation failure)");
            }
            // SAFETY: live block of 72 bytes after the realloc.
            let (ok, _, _) = unsafe { verify_canary(grown, 64) };
            assert!(ok, "CANARY CORRUPTION in validation realloc");
            // SAFETY: live pointer under l1, freed exactly once.
            unsafe { gdealloc(arm, l1, grown) };
        }
    }
    let report = run_cell_measured(arm, cell);
    // P315 THP verification + JSON — strictly OUTSIDE any timed region.
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let thp_config = match (arm, thp_baseline) {
        (Arm::SeferThp, Some(pre)) => match thp::verify_and_json(&THP_CONFIG, pre) {
            Ok(s) => s,
            Err(e) => die(&e),
        },
        _ => "null".to_string(),
    };
    #[cfg(any(
        not(feature = "internals"),
        not(feature = "alloc-decommit"),
        feature = "numa-aware"
    ))]
    let thp_config = "null".to_string();
    emit(&report, arm, cell, &thp_config);
}
