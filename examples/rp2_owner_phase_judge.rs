//! RP2 — paired owner-phase judge: SeferAlloc vs mimalloc, ONE cell per
//! process, REAL `#[global_allocator]` entry point under test.
//!
//! # Layer under test
//!
//! This judge measures the layer the allocator decision actually applies to:
//! ordinary `std::alloc::alloc`-shaped calls routed through the installed
//! `#[global_allocator]` static. Nothing here calls a `GlobalAlloc` impl
//! directly on a named handle — both arms execute the identical workload
//! through whatever static this process compiled in.
//!
//! # Compile-time arm split (NOT a runtime arm)
//!
//! A command-line argument cannot change a `#[global_allocator]` static, so
//! the arm split is COMPILE-TIME. One source file, two structurally separate
//! process binaries:
//!
//! - default build (no extra cfg): `#[global_allocator] static GLOBAL:
//!   SeferAlloc = SeferAlloc::new();`
//! - mimalloc build (`RUSTFLAGS="--cfg rp2_mimalloc"`): `static GLOBAL:
//!   mimalloc::MiMalloc`.
//!
//! The driver (later phase) builds both binaries with the SAME required
//! feature set (`production`, `internals`, `bench-internals`), adding the
//! `rp2_mimalloc` cfg only for the mimalloc binary, then launches each as a
//! fresh process per (S, block_size, seed) cell. `rp2_mimalloc` is declared
//! in the workspace `unexpected_cfgs` check-cfg list (root `Cargo.toml`).
//!
//! # Shape (RP2)
//!
//! - ONE cell per process: allocator arm × (S, block size) × seed.
//! - Allocator arm: `sefer` (default build) | `mimalloc` (`rp2_mimalloc`).
//! - Segment count S ∈ {4, 16, 64} with 64-byte blocks, or S = 16 with
//!   1024-byte blocks. **S is a segment count, NEVER a thread count.**
//! - EXACTLY `PRODUCERS = 3` producer threads in every cell, running inside
//!   a single `std::thread::scope` whose borrowed closures are joined
//!   explicitly; a 4-participant `Barrier` (3 producers + the owner) makes
//!   the wave start only AFTER the timer has started.
//! - Blocks per segment = floor(4 MiB × 9/10 / block_size), via checked
//!   arithmetic. The explicit 90% occupancy fraction keeps the workload
//!   strictly inside per-segment payload capacity, leaving headroom for
//!   segment metadata/sidecar words so a full owner wave never overflows the
//!   segment substrate (same convention as the prior paired probes; 90%
//!   rather than 100% so capacity is never the measurement's binding
//!   constraint).
//! - Total blocks N = S × blocks_per_segment.
//!
//! # Workload
//!
//! 1. Owner (main thread) allocates N blocks of `block_size` through the
//!    installed global allocator, touching one byte per block (input
//!    workload-content checksummed: block ordinal + the OBSERVED byte read
//!    back — never a pointer address, so the checksum is reproducible across
//!    processes/arms) so
//!    the optimizer cannot elide anything. Pointers and (in tail mode) the
//!    per-call ns samples live in `SystemArray` — host memory allocated from
//!    `std::alloc::System`, NOT from the allocator under test, so harness
//!    bookkeeping never feeds the arm.
//! 2. Wave: EXACTLY 3 producer threads foreign-free every pointer through
//!    the global allocator. Stripe partition by thread id; traversal order
//!    within a stripe rotated by a seed-derived offset — the seed drives
//!    deterministic interleaving/partition order, NOT a random workload.
//! 3. Owner re-allocates the SAME count N, again with the selected timing
//!    mode, then —
//!    only AFTER the timing loop and all counter snapshots complete — frees
//!    the regenerated blocks (output checksum, same deterministic fold as
//!    the input checksum: both fold the OBSERVED bytes read back from the
//!    allocated blocks after each phase's write, and input and output MUST
//!    match exactly). This is a WORKLOAD-CONTENT checksum proving the same
//!    deterministic write workload ran in both phases; it is NOT an oracle
//!    for allocator corruption across allocation lifetimes (freed block
//!    content is undefined, so no cross-lifetime content claim is possible).
//!
//! # Timing modes: `total` vs `tail` (4th argv argument)
//!
//! argv is `<S> <block_size> <seed> <total|tail>`; the mode is validated and
//! echoed in the JSON as `"mode":"total"` or `"mode":"tail"`.
//!
//! - `total` mode splits HEADLINE timing from tail timing: ONE `Instant::now`
//!   before the owner re-allocation loop and one after; there is NO per-call
//!   timer anywhere in the loop (the branch is compiled out via a const
//!   generic, so the loop body — checksum/touch/read-back code — is the
//!   identical machine code in both modes apart from the timer pair).
//!   `owner_phase_total_ns` is the loop elapsed; mean = total/N;
//!   `owner_phase_max_ns` / `owner_phase_p99_ns` are JSON `null` (not
//!   measured, never zero stubs).
//! - `tail` mode instruments the per-call TAIL: every `alloc` call is timed
//!   individually, `owner_phase_total_ns` is the SUM of per-call ns (this
//!   axis includes per-call timer overhead of tens of ns per call — stated
//!   here and in the JSON consumer contract), mean = sum/N, and max/p99 are
//!   actual per-call observations.
//!
//! Wave timing and `full_cycle_ns` are unchanged by mode.
//!
//! `full_cycle_ns` covers the WHOLE cycle: initial owner fill (including
//! host-storage construction) + wave + owner re-allocation, measured from a
//! cycle-start instant taken before the first allocation to an instant taken
//! after re-allocation finishes but BEFORE any cleanup/free.
//!
//! # Measurement outputs (one raw JSON line per process)
//!
//! `schema`, `schema_version`, `arm`, `rp2_mimalloc_cfg`, `mode` (`total`|
//! `tail`), `S`,
//! `block_size`, `producers`, `seed`, `blocks_total`, `blocks_per_segment`,
//! `wave_ns`, `owner_phase_total_ns`, `owner_phase_mean_ns_per_alloc`,
//! `owner_phase_max_ns`, `owner_phase_p99_ns`, `full_cycle_ns`,
//! `input_checksum`, `output_checksum` (see below), plus activation fields:
//! Sefer-only activation observations (for the mimalloc arm these are
//! JSON `null`, never zero stubs): `foreign_publish_ok_delta`,
//! `foreign_publish_ratio_vs_frees`, `foreign_or_unroutable_frees`,
//! `b4_u31_*`, `sidecar_reclaim_delta`
//! `sidecar_oracle_present`, `sefer_stats_present`.
//!
//! # u64 identity through JSON: quoted decimal STRINGS
//!
//! `seed`, `input_checksum`, and `output_checksum` are emitted as QUOTED
//! decimal JSON strings (e.g. `"seed":"12345"`), never bare numeric
//! literals: a JS `Number` rounds any integer above 2^53 (i.e. most u64
//! values), which would silently destroy the exact seed/checksum identity
//! the reducer must pair across arms. The internal seed stays `u64` for the
//! SplitMix64 mix; only the JSON serialization is a string.
//!
//! # Sefer-arm activation oracle
//!
//! - `SeferAlloc::dbg_b4_collapse_counters()[3]` (`B4_FOREIGN_PUBLISH_OK`)
//!   delta across the producer wave must be ≥ 95% of the N workload frees —
//!   asserted in the SEFER arm ONLY (process fails non-zero otherwise; the
//!   mimalloc arm has no such observer and no such assertion).
//!   The counter is PROCESS-WIDE: `std::thread::scope` itself allocates and
//!   frees through the installed global allocator (thread handles, packets),
//!   so the delta can exceed the N workload frees by a few; the reducer
//!   accepts a ratio up to 1.001 and rejects more.
//! - `SeferAlloc::stats().foreign_or_unroutable_frees` is echoed but is NOT
//!   treated as successful-foreign-publish evidence (it counts failures).
//! - `dbg_b4_u31_scan_counters()` is echoed before/after the wave
//!   (`b4_u31_scan_segments_*`), while
//!   `b4_u31_discovery_scans_owner_end` / `b4_u31_holders_base_owner_end` /
//!   `b4_u31_no_pending_owner_end` are snapshotted at OWNER-PHASE end:
//!   discovery scans run during owner re-allocation, NOT during the wave,
//!   and these fields are echoed observations, never wave claims.
//! - Under `RUSTFLAGS="--cfg r19_sidecar_summary_oracle"` (plus the
//!   `internals` + `bench-internals` features this example already requires),
//!   `sefer_alloc::registry::HeapCore::dbg_prf01_sidecar_oracle()` delta [3]
//!   across the OWNER RE-ALLOCATION PHASE is the direct Small-record reclaim
//!   proof: index [3] counts discovery reclaims, which happen while the
//!   owner re-allocates into recycled blocks, NOT during the producer wave
//!   NOT during the producer wave (the wave only publishes foreign frees).
//!   The reclaim snapshot is taken AFTER the wave completes and after the
//!   wave publication oracle succeeds, but IMMEDIATELY BEFORE the owner
//!   re-allocation loop, and paired with a second snapshot taken AFTER the
//!   owner re-allocation and BEFORE cleanup; the delta therefore excludes
//!   EVERY producer-wave discovery (pre-wave snapshots would wrongly count
//!   wave-phase discovery into the delta). The delta and the >0 assertion
//!   are evaluated AFTER the owner re-allocation finishes.
//!
//! No production source under `src/` or `crates/` changes; every counter
//! consumed already exists. All `format!`/JSON work happens AFTER every
//! timed region and counter snapshot (post-measurement scratch is p99 only,
//! also post-timing), so nothing the harness does contaminates the numbers.

use std::alloc::{GlobalAlloc, Layout, System};
use std::process::ExitCode;
use std::sync::Barrier;
use std::time::Instant;

const PRODUCERS: usize = 3;
/// Segment payload budget per segment (RP2 shape).
const SEGMENT_BYTES: usize = 4 * 1024 * 1024;
/// Explicit occupancy fraction (9/10 = 90%); see module doc for rationale.
const OCCUPANCY_NUM: usize = 9;
const OCCUPANCY_DEN: usize = 10;
/// Nearest-rank percentile requested over per-call samples (p99, per 100).
const P99_PER_100: u64 = 99;

// ── Compile-time allocator arms ─────────────────────────────────────────────
//
// Exactly ONE of these statics is the process's `#[global_allocator]`; the
// other is compiled out by cfg. Each arm is its own binary, launched as a
// fresh process by the driver.

#[cfg(all(not(rp2_mimalloc), not(rp2_pool), not(rp2_hp1), not(rp2_hp1pool), not(rp2_adapt), not(rp2_hp1adapt)))]
#[global_allocator]
static GLOBAL: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::new();

#[cfg(rp2_pool)]
#[global_allocator]
static GLOBAL: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(
    sefer_alloc::LargeCacheConfig::new().pool(
        sefer_alloc::SmallSegmentPoolConfig::new()
            .pool_segments(64)
            .pool_byte_cap(512 * 1024 * 1024),
    ),
);

#[cfg(rp2_hp1)]
#[global_allocator]
static GLOBAL: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(
    sefer_alloc::LargeCacheConfig::new().huge_page_after_segments(1),
);

#[cfg(rp2_hp1pool)]
#[global_allocator]
static GLOBAL: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(
    sefer_alloc::LargeCacheConfig::new()
        .huge_page_after_segments(1)
        .pool(
            sefer_alloc::SmallSegmentPoolConfig::new()
                .pool_segments(64)
                .pool_byte_cap(512 * 1024 * 1024),
        ),
);

#[cfg(rp2_adapt)]
#[global_allocator]
static GLOBAL: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(
    sefer_alloc::LargeCacheConfig::new().pool(
        sefer_alloc::SmallSegmentPoolConfig::new()
            .adaptive_pool_segments(64)
            .adaptive_pool_byte_cap(256 * 1024 * 1024),
    ),
);

#[cfg(rp2_hp1adapt)]
#[global_allocator]
static GLOBAL: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(
    sefer_alloc::LargeCacheConfig::new()
        .huge_page_after_segments(1)
        .pool(
            sefer_alloc::SmallSegmentPoolConfig::new()
                .adaptive_pool_segments(64)
                .adaptive_pool_byte_cap(256 * 1024 * 1024),
        ),
);

#[cfg(rp2_mimalloc)]
#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

const ARM: &str = if cfg!(rp2_mimalloc) {
    "mimalloc"
} else if cfg!(rp2_hp1adapt) {
    "sefer_hp1adapt"
} else if cfg!(rp2_adapt) {
    "sefer_adapt"
} else if cfg!(rp2_hp1pool) {
    "sefer_hp1pool"
} else if cfg!(rp2_hp1) {
    "sefer_hp1"
} else if cfg!(rp2_pool) {
    "sefer_pool"
} else if cfg!(feature = "bench-internals") {
    "sefer"
} else {
    "sefer_clean"
};

// ── System-backed host storage ──────────────────────────────────────────────

/// Fixed-capacity array whose backing bytes come from `std::alloc::System`
/// (never the global allocator under test). Single-owner allocation; the
/// producer wave reads slots concurrently, all writes are owner-thread only.
///
/// # Initialization invariant
///
/// `System.alloc` returns UNINITIALIZED memory, so until every element has
/// been written once there is no valid `T` in any slot: forming `&[T]` or
/// `&mut [T]` over not-yet-initialized elements is undefined behavior even
/// for `T: Copy` (`Copy` permits uninitialized *bytes*, never uninitialized
/// *references*). This invariant is ENFORCED, not contractual:
/// - [`write`](SystemArray::write) takes `&mut self` and asserts strictly
///   sequential initialization (`index == initialized`), so no slot can be
///   skipped and nothing is ever left half-written;
/// - [`as_slice`](SystemArray::as_slice) asserts `initialized == len` before
///   constructing the slice, so no `&[T]` over uninitialized elements can be
///   formed through safe code.
///
/// Sync is needed ONLY for sharing the fully-initialized pointer list with
/// the producer wave threads; `write` takes `&mut self`, so it cannot race
/// under safe Rust.
struct SystemArray<T: Copy> {
    ptr: *mut T,
    len: usize,
    /// Number of slots written so far (strictly sequential via `write`).
    initialized: usize,
    /// Exact validated layout used for the single System allocation. Drop
    /// deallocates with THIS stored layout — byte length is never recomputed
    /// (unchecked `len * size_of` arithmetic at drop time is a bug class).
    layout: Layout,
}

// SAFETY: backing allocation is live System memory for `len` `T`s, owned by
// this value until Drop. `T: Copy` keeps element access plain moves; the
// wave only reads distinct slots; no interior mutation across threads.
unsafe impl<T: Copy + Send> Send for SystemArray<T> {}
unsafe impl<T: Copy + Sync> Sync for SystemArray<T> {}

impl<T: Copy> SystemArray<T> {
    /// Checked count math; one System allocation of `len * size_of::<T>()`.
    fn new(len: usize) -> SystemArray<T> {
        assert!(len > 0, "SystemArray: zero-length host storage");
        let byte_len = len
            .checked_mul(core::mem::size_of::<T>())
            .expect("SystemArray: host byte length overflow");
        let layout = Layout::from_size_align(byte_len, core::mem::align_of::<T>())
            .expect("SystemArray: invalid host layout");
        // SAFETY: layout is nonzero/valid; System returns null on failure.
        let raw = unsafe { System.alloc(layout) };
        assert!(!raw.is_null(), "SystemArray: System allocation failed");
        Self {
            ptr: raw.cast::<T>(),
            len,
            initialized: 0,
            layout,
        }
    }

    /// Bounded indexed write of a single slot, WITHOUT materializing any
    /// slice or reference to `T`. This is the ONLY legal way to store into a
    /// not-yet-fully-initialized `SystemArray`.
    ///
    /// Takes `&mut self`: the owner exclusively owns the value during the
    /// fill loop (`&mut self` cannot race under safe Rust); requiring
    /// `index == initialized` means slots are filled exactly once, in order,
    /// and none are skipped.
    ///
    /// # Panics
    /// If `index >= self.len` (checked, never wraps into an OOB pointer), or
    /// if `index != self.initialized` (initialization must be sequential).
    fn write(&mut self, index: usize, value: T) {
        assert!(index < self.len, "SystemArray::write: index out of bounds");
        assert_eq!(
            index, self.initialized,
            "SystemArray::write: slots must be initialized sequentially"
        );
        // SAFETY: `self.ptr` points to a live System allocation of exactly
        // `self.len` elements of `T` (in-bounds for `index`, which was bounds-
        // checked against `self.len` immediately above), properly aligned for
        // `T` and valid for writes for `self.len * size_of::<T>()` bytes until
        // Drop deallocates. `ptr::write` overwrites the slot WITHOUT reading
        // or dropping its current (possibly uninitialized) contents, so no
        // reference to `T` is ever formed and reading uninitialized bytes
        // never happens; `T: Copy` means no old value needs dropping.
        unsafe { self.ptr.add(index).write(value) };
        self.initialized += 1;
    }

    /// Whole-array shared view. ENFORCED precondition (not a caller
    /// contract — checked here): `initialized == len` proves every slot
    /// has been written exactly once, so the returned `&[T]` borrows only
    /// initialized `T`s and no UB is possible through safe code.
    fn as_slice(&self) -> &[T] {
        assert_eq!(
            self.initialized, self.len,
            "SystemArray::as_slice: not fully initialized"
        );
        // SAFETY: live System allocation of `self.len` `T`s; the assertion
        // above proves all `len` elements are initialized, so every `&T`
        // borrowed through the returned slice is valid.
        unsafe { core::slice::from_raw_parts(self.ptr, self.len) }
    }
}

impl<T: Copy> Drop for SystemArray<T> {
    fn drop(&mut self) {
        // SAFETY: pointer came from System.alloc with exactly the layout
        // stored at construction; drop reuses that same validated layout.
        unsafe { System.dealloc(self.ptr.cast(), self.layout) };
    }
}

// ── Deterministic per-producer traversal rotation ───────────────────────────

/// SplitMix64 finalizer: deterministic, allocation-free. Drives ONLY the
/// producer traversal rotation (partition order), never workload data.
fn mix(seed: u64, producer: usize) -> usize {
    let mut z = seed
        .wrapping_add(0x9E37_79B9_7F4A_7C15)
        .wrapping_add(producer as u64 * 0x517C_C1B7_2722_0A95);
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    (z ^ (z >> 31)) as usize
}

// ── Cell configuration ──────────────────────────────────────────────────────

// ── Timing mode ─────────────────────────────────────────────────────────────

/// REQUIRED 4th argv argument: `total` | `tail`. Part of the cell identity:
/// every archive (raw JSONL file) is produced by runs of exactly ONE mode.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Mode {
    Total,
    Tail,
}

impl Mode {
    fn as_str(self) -> &'static str {
        match self {
            Mode::Total => "total",
            Mode::Tail => "tail",
        }
    }

    fn parse(s: &str) -> Result<Mode, String> {
        match s {
            "total" => Ok(Mode::Total),
            "tail" => Ok(Mode::Tail),
            other => Err(format!(
                "mode must be \"total\" or \"tail\" (got {other:?})"
            )),
        }
    }
}

struct Cell {
    s: usize,
    block_size: usize,
    blocks_per_segment: usize,
    blocks_total: usize,
    seed: u64,
    mode: Mode,
}

fn parse_cell(args: &[String]) -> Result<Cell, String> {
    if args.len() != 4 {
        return Err(format!(
            "usage: rp2_owner_phase_judge <S: 4|16|64> <block_size: 64|1024> <seed: u64> <mode: total|tail> (got {args:?})"
        ));
    }
    let s: usize = args[0]
        .parse()
        .map_err(|_| format!("S not an integer: {}", args[0]))?;
    let block_size: usize = args[1]
        .parse()
        .map_err(|_| format!("block_size not an integer: {}", args[1]))?;
    let seed: u64 = args[2]
        .parse()
        .map_err(|_| format!("seed not a u64: {}", args[2]))?;
    let mode = Mode::parse(&args[3])?;
    if !matches!(s, 4 | 16 | 64) {
        return Err(format!("S must be 4, 16 or 64 (got {s})"));
    }
    if !matches!(block_size, 64 | 1024) {
        return Err(format!("block_size must be 64 or 1024 (got {block_size})"));
    }
    if block_size == 1024 && s != 16 {
        return Err(format!(
            "1024-byte blocks are defined only for S=16 (got S={s})"
        ));
    }
    // blocks_per_segment = floor(SEGMENT_BYTES * 9 / 10 / block_size).
    let occupancy_bytes = SEGMENT_BYTES
        .checked_mul(OCCUPANCY_NUM)
        .and_then(|v| v.checked_div(OCCUPANCY_DEN))
        .ok_or("segment occupancy byte math overflowed")?;
    let blocks_per_segment = occupancy_bytes
        .checked_div(block_size)
        .filter(|b| *b > 0)
        .ok_or("block size exceeds segment occupancy budget")?;
    let blocks_total = s
        .checked_mul(blocks_per_segment)
        .ok_or("blocks_total overflow")?;
    Ok(Cell {
        s,
        block_size,
        blocks_per_segment,
        blocks_total,
        seed,
        mode,
    })
}

fn block_layout(block_size: usize) -> Layout {
    Layout::from_size_align(block_size, 16).expect("block layout must be valid")
}

// ── Owner phase (mode-selected timing) ──────────────────────────────────────

struct OwnerPhase {
    /// u128 so the loop elapsed / sample sum never truncates. In `total`
    /// mode this is the elapsed of ONE Instant pair around the whole loop;
    /// in `tail` mode it is the SUM of per-call ns samples (per-call timer
    /// overhead of tens of ns per call is INCLUDED on this axis).
    total_ns: u128,
    pointers: SystemArray<*mut u8>,
    /// Per-call ns samples exist ONLY in `tail` mode: `Some` there, `None`
    /// in `total` mode (no System storage allocated, no per-call `Instant`).
    samples: Option<SystemArray<u64>>,
    checksum: u64,
}

/// One `alloc` through the installed global allocator, with a per-call
/// timer ONLY in the `TAIL` monomorphization. The `TAIL` const generic is
/// fixed by the caller from the parsed [`Mode`], so each mode is a separate
/// compiled loop body: `total` mode contains no per-call `Instant` call at
/// all (not behind any runtime branch), and the checksum/touch/read-back
/// code after this helper is byte-identical in both arms — no in-loop
/// branch-overhead asymmetry between modes.
#[inline]
fn alloc_timed<const TAIL: bool>(layout: Layout) -> (*mut u8, Option<u64>) {
    if TAIL {
        let t0 = Instant::now();
        // SAFETY: layout is nonzero with valid size/align; the installed
        // global allocator returns null on failure, rejected by the caller.
        let p = unsafe { std::alloc::alloc(layout) };
        let dt = t0.elapsed().as_nanos() as u64;
        (p, Some(dt))
    } else {
        // SAFETY: layout is nonzero with valid size/align; the installed
        // global allocator returns null on failure, rejected by the caller.
        let p = unsafe { std::alloc::alloc(layout) };
        (p, None)
    }
}

/// Owner allocates `n` blocks through the INSTALLED global allocator with
/// mode-selected timing. Touches one deterministic byte per block, then
/// reads it back and ASSERTS the observed byte equals the byte just written
/// before folding it — the checksum is a WORKLOAD-CONTENT checksum (proof
/// the same deterministic write workload ran), not an oracle for allocator
/// corruption across allocation lifetimes. Host storage (pointers + tail
/// samples) is System-backed.
///
/// Soundness note: both arrays start UNINITIALIZED (System.alloc), so the
/// fill loop uses indexed `write` per slot — never `as_mut_slice`/`iter_mut`
/// (forming `&mut [T]` over uninitialized `T` would be UB). `as_slice` is
/// legal only after this loop, when every slot has been written.
fn owner_alloc_timed<const TAIL: bool>(n: usize, layout: Layout) -> OwnerPhase {
    let mut pointers = SystemArray::<*mut u8>::new(n);
    // System storage for samples is allocated ONLY in tail mode.
    let mut samples = if TAIL {
        Some(SystemArray::<u64>::new(n))
    } else {
        None
    };
    let mut checksum: u64 = 0;
    let mut total_ns: u128 = 0;
    // `total` mode: headline total = ONE Instant pair around the whole loop
    // (the `if TAIL` is a const-generic branch, compiled out per mode).
    let loop_start = if TAIL { None } else { Some(Instant::now()) };
    for i in 0..n {
        let (p, per_call) = alloc_timed::<TAIL>(layout);
        assert!(!p.is_null(), "owner alloc failed at block {i}");
        // Touch: prevents optimizer removal.
        let touch = (i as u8).wrapping_add(layout.size() as u8);
        // SAFETY: `p` is a live layout.size() allocation; index 0 in bounds.
        unsafe { p.write(touch) };
        // Read the byte BACK from the block. Because a `write` immediately
        // followed by a `read` can only observe what THIS phase wrote, the
        // equality asserted here is an intra-lifetime workload check, NOT an
        // allocator-corruption oracle: after `dealloc` the freed block's
        // content is undefined, so no cross-lifetime content guarantee is
        // claimed anywhere in this judge.
        // SAFETY: `p` is a live layout.size() allocation, written above;
        // index 0 is in bounds and no free of `p` has happened yet.
        let observed = unsafe { p.read() };
        assert_eq!(
            observed, touch,
            "workload-content check: block {i} observed byte != touch byte"
        );
        // Deterministic workload-content checksum: block ordinal + OBSERVED
        // byte ONLY. Pointer addresses are deliberately excluded — ASLR/
        // allocator placement would make identical workloads checksum
        // differently across fresh processes and arms, breaking driver-side
        // pairing. Same layout+ordinal+observed-byte fold in both phases ⇒
        // input == output iff the same deterministic write workload ran; a
        // mismatch flags a workload divergence, not memory corruption.
        checksum = checksum
            .wrapping_add(observed as u64)
            .wrapping_add((i as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15));
        // Indexed write into the still-partially-initialized arrays: no
        // slice, no reference over uninitialized elements. The sample write
        // is a const-generic branch (compiled out in total mode).
        pointers.write(i, p);
        if let (Some(arr), Some(dt)) = (samples.as_mut(), per_call) {
            arr.write(i, dt);
            total_ns += dt as u128;
        }
    }
    // `total` mode: the headline total is the loop elapsed (u128, one pair).
    // `tail` mode: total_ns is already the per-call sum.
    if let Some(start) = loop_start {
        total_ns = start.elapsed().as_nanos();
    }
    OwnerPhase {
        total_ns,
        pointers,
        samples,
        checksum,
    }
}

/// Owner frees a previously allocated pointer list (same layout).
fn owner_free_all(pointers: &SystemArray<*mut u8>, layout: Layout) {
    for &p in pointers.as_slice() {
        assert!(!p.is_null());
        // SAFETY: `p` came from the installed global allocator with exactly
        // this layout and is freed exactly once, here.
        unsafe { std::alloc::dealloc(p, layout) };
    }
}

/// Nearest-rank percentile over the per-call sample array: rank
/// `ceil(q/100 * n)` of the ascending sort. `to_vec` scratch happens only
/// AFTER every timed region.
fn nearest_rank(samples: &SystemArray<u64>, per_100: u64) -> u64 {
    let mut v = samples.as_slice().to_vec();
    if v.is_empty() {
        return 0;
    }
    v.sort_unstable();
    let n = v.len();
    let rank = (per_100 as u128 * n as u128).div_ceil(100) as usize;
    v[rank.clamp(1, n) - 1]
}

fn max_of(samples: &SystemArray<u64>) -> u64 {
    samples.as_slice().iter().copied().max().unwrap_or(0)
}

// ── Arm activation observers (mirrored stubs for the mimalloc arm) ──────────

#[cfg(all(not(rp2_mimalloc), feature = "bench-internals"))]
fn collapse_counters() -> [u64; 7] {
    sefer_alloc::SeferAlloc::dbg_b4_collapse_counters()
}
#[cfg(all(not(rp2_mimalloc), feature = "bench-internals"))]
fn u31_counters() -> [u64; 4] {
    sefer_alloc::SeferAlloc::dbg_b4_u31_scan_counters()
}
#[cfg(all(not(rp2_mimalloc), feature = "bench-internals"))]
fn foreign_or_unroutable_frees() -> u64 {
    GLOBAL.stats().foreign_or_unroutable_frees
}
/// PRF01 sidecar oracle index [3] (successful discovery reclaims). Present
/// ONLY in `r19_sidecar_summary_oracle` builds; `None` otherwise — reclaim
/// is NOT asserted from coarse proxies in that configuration.
#[cfg(all(not(rp2_mimalloc), feature = "bench-internals"))]
fn sidecar_reclaim_snapshot() -> Option<u64> {
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        r19_sidecar_summary_oracle
    ))]
    {
        Some(sefer_alloc::registry::HeapCore::dbg_prf01_sidecar_oracle()[3])
    }
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        r19_sidecar_summary_oracle
    )))]
    {
        None
    }
}

#[cfg(any(rp2_mimalloc, not(feature = "bench-internals")))]
fn collapse_counters() -> [u64; 7] {
    [0; 7]
}
#[cfg(any(rp2_mimalloc, not(feature = "bench-internals")))]
fn u31_counters() -> [u64; 4] {
    [0; 4]
}
#[cfg(any(rp2_mimalloc, not(feature = "bench-internals")))]
fn foreign_or_unroutable_frees() -> u64 {
    0
}
#[cfg(any(rp2_mimalloc, not(feature = "bench-internals")))]
fn sidecar_reclaim_snapshot() -> Option<u64> {
    None
}

/// Read-only wave view of the owner's pointer array. `*mut u8` is `!Sync`, so
/// a plain `&[*mut u8]` cannot cross `thread::scope` thread boundaries; this
/// wrapper asserts the safety case explicitly.
struct SharedPtrs<'a>(&'a [*mut u8]);
// SAFETY: wave-phase access is read-only; every slot is consumed (freed)
// exactly once by the single producer whose stripe owns its index.
unsafe impl Sync for SharedPtrs<'_> {}

impl SharedPtrs<'_> {
    fn slots(&self) -> &[*mut u8] {
        self.0
    }
}

// ── Minor page faults of the whole process (all threads), Linux only ────────

#[cfg(target_os = "linux")]
fn minflt() -> u64 {
    #[repr(C)]
    struct Timeval {
        tv_sec: i64,
        tv_usec: i64,
    }
    #[repr(C)]
    struct Rusage {
        ru_utime: Timeval,
        ru_stime: Timeval,
        ru_maxrss: i64,
        ru_ixrss: i64,
        ru_idrss: i64,
        ru_isrss: i64,
        ru_minflt: i64,
        ru_majflt: i64,
        ru_nswap: i64,
        ru_inblock: i64,
        ru_oublock: i64,
        ru_msgsnd: i64,
        ru_msgrcv: i64,
        ru_nsignals: i64,
        ru_nvcsw: i64,
        ru_nivcsw: i64,
    }
    extern "C" {
        fn getrusage(who: i32, usage: *mut Rusage) -> i32;
    }
    // SAFETY: plain C struct of integers; getrusage(RUSAGE_SELF = 0) fills it.
    let mut r: Rusage = unsafe { core::mem::zeroed() };
    let rc = unsafe { getrusage(0, &mut r) };
    assert_eq!(rc, 0, "getrusage failed");
    r.ru_minflt as u64
}
#[cfg(not(target_os = "linux"))]
fn minflt() -> u64 {
    0
}

#[cfg(target_os = "linux")]
fn maxrss_kb() -> u64 {
    #[repr(C)]
    struct Timeval {
        tv_sec: i64,
        tv_usec: i64,
    }
    #[repr(C)]
    struct Rusage {
        ru_utime: Timeval,
        ru_stime: Timeval,
        ru_maxrss: i64,
        ru_rest: [i64; 13],
    }
    extern "C" {
        fn getrusage(who: i32, usage: *mut Rusage) -> i32;
    }
    // SAFETY: plain C struct of integers; getrusage(RUSAGE_SELF = 0) fills it.
    let mut r: Rusage = unsafe { core::mem::zeroed() };
    let rc = unsafe { getrusage(0, &mut r) };
    assert_eq!(rc, 0, "getrusage failed");
    r.ru_maxrss as u64
}
#[cfg(not(target_os = "linux"))]
fn maxrss_kb() -> u64 {
    0
}

fn vmrss_kb() -> u64 {
    std::fs::read_to_string("/proc/self/status")
        .ok()
        .and_then(|t| {
            t.lines()
                .find(|l| l.starts_with("VmRSS:"))
                .and_then(|l| l.split_whitespace().nth(1))
                .and_then(|v| v.parse().ok())
        })
        .unwrap_or(0)
}

/// Idle period plus a burst of small allocate/free pairs, so that any lazy decay driven by allocator calls can run.
fn idle_probe(layout: Layout) {
    std::thread::sleep(std::time::Duration::from_millis(300));
    for _ in 0..5000 {
        // SAFETY: valid layout; the block is freed at once with the same layout.
        unsafe {
            let p = std::alloc::alloc(layout);
            if !p.is_null() {
                std::alloc::dealloc(p, layout);
            }
        }
    }
}

// ── perf record control (measurement only): RP2_PERF_CTL_FD names an open control fd ──────────

static PERF_CTL_FD: core::sync::atomic::AtomicI32 = core::sync::atomic::AtomicI32::new(-1);

fn perf_ctl_init() {
    // Read once, before the first workload allocation, so the later enable/disable calls allocate nothing.
    if let Ok(v) = std::env::var("RP2_PERF_CTL_FD") {
        if let Ok(fd) = v.parse::<i32>() {
            PERF_CTL_FD.store(fd, core::sync::atomic::Ordering::Relaxed);
        }
    }
}

#[cfg(target_os = "linux")]
fn perf_ctl(cmd: &[u8]) {
    let fd = PERF_CTL_FD.load(core::sync::atomic::Ordering::Relaxed);
    if fd >= 0 {
        extern "C" {
            fn write(fd: i32, buf: *const u8, n: usize) -> isize;
        }
        // SAFETY: plain write(2) of a static byte string to an inherited descriptor.
        unsafe { write(fd, cmd.as_ptr(), cmd.len()) };
    }
}
#[cfg(not(target_os = "linux"))]
fn perf_ctl(_cmd: &[u8]) {}

// ── One cell ────────────────────────────────────────────────────────────────

fn run_cell(cell: &Cell) -> Result<(), String> {
    let n = cell.blocks_total;
    let layout = block_layout(cell.block_size);

    // Whole-cycle timing starts BEFORE the initial owner fill (including
    // host-storage construction inside `owner_alloc_timed`).
    perf_ctl_init();
    let mf0 = minflt();
    let cycle_start = Instant::now();

    // Phase 1 — owner allocates every block (timing mode per argv).
    // The const generic selects the compiled loop body: `total` = one Instant
    // pair around the loop, no per-call timer; `tail` = per-call timers.
    let phase1 = match cell.mode {
        Mode::Tail => owner_alloc_timed::<true>(n, layout),
        Mode::Total => owner_alloc_timed::<false>(n, layout),
    };

    let mf1 = minflt();
    // Activation snapshot BEFORE the wave (sefer arm; mimalloc arm zeros).
    let collapse_before = collapse_counters();
    let u31_before = u31_counters();

    // Phase 2 — wave: EXACTLY 3 producer threads foreign-free all pointers.
    // Stripe partition: producer p handles indices i ≡ p (mod 3); traversal
    // order within its stripe is rotated by a seed-derived offset
    // (deterministic interleave/partition order — no random workload data).
    //
    // `thread::scope` because the closures borrow non-'static stack data
    // (`SharedPtrs`, the barrier, the layout). A 4-participant barrier
    // (3 producers + owner) guarantees producers begin freeing only after
    // the owner has started the timer and reached the barrier. Handles live
    // in a fixed stack array — no heap Vec during the wave; no host
    // allocation inside any producer loop.
    let pointers_ref = SharedPtrs(phase1.pointers.as_slice());
    let wave_start = Instant::now();
    let barrier = Barrier::new(PRODUCERS + 1);
    let wave_result: Result<(), String> = std::thread::scope(|scope| {
        // Fixed stack array of handles — no heap Vec during the wave.
        let mut handles: [Option<std::thread::ScopedJoinHandle<'_, ()>>; PRODUCERS] =
            std::array::from_fn(|_| None);
        for (producer, slot) in handles.iter_mut().enumerate() {
            let rot = mix(cell.seed, producer);
            let barrier_ref = &barrier;
            let pointers_ref = &pointers_ref;
            *slot = Some(scope.spawn(move || {
                barrier_ref.wait();
                let len = pointers_ref.slots().len();
                let stripe_len = if len > producer {
                    (len - producer).div_ceil(PRODUCERS)
                } else {
                    0
                };
                let rot = if stripe_len == 0 { 0 } else { rot % stripe_len };
                for j in 0..stripe_len {
                    let i = producer + PRODUCERS * ((j + rot) % stripe_len);
                    let p = pointers_ref.slots()[i];
                    assert!(!p.is_null(), "producer {producer}: null pointer at {i}");
                    // SAFETY: `p` is a live owner allocation from the installed
                    // global allocator with exactly this layout; freed exactly
                    // once (each index belongs to one producer's stripe).
                    unsafe { std::alloc::dealloc(p, layout) };
                }
            }));
        }
        // Owner participates in the barrier so the wave starts under the
        // running timer; then every producer handle is joined and inspected
        // inside the scope (handles never outlive it).
        barrier.wait();
        for (producer, slot) in handles.into_iter().enumerate() {
            // Unwrap is safe: every slot was filled by exactly one spawn.
            slot.expect("producer handle missing")
                .join()
                .map_err(|e| format!("producer {producer} panicked: {e:?}"))?;
        }
        Ok(())
    });
    wave_result?;
    let wave_ns = wave_start.elapsed().as_nanos();
    let mf2 = minflt();

    // Wave-crossing activation snapshot AFTER the wave, BEFORE owner
    // re-allocation: B4_FOREIGN_PUBLISH_OK [3] is incremented by the wave's
    // foreign frees, so the ≥95% oracle pairs `collapse_before`/`collapse_after`
    // across the wave ONLY. The PRF01 reclaim snapshot is deliberately NOT
    // taken here either (pre-wave or post-wave): discovery reclaims happen
    // during owner re-allocation, so the reclaim snapshot is taken below,
    // immediately before the owner re-allocation loop.
    let collapse_after = collapse_counters();
    let u31_after = u31_counters();
    let publish_ok_delta = collapse_after[3].saturating_sub(collapse_before[3]);

    // Sefer-arm activation oracle ONLY: successful foreign publications >=
    // 95% of workload frees. The mimalloc arm has no such oracle — its
    // counters are structurally absent, so no assertion may apply there.
    if cfg!(all(not(rp2_mimalloc), feature = "bench-internals")) && publish_ok_delta * 100 < n as u64 * 95 {
        return Err(format!(
            "activation: foreign publish OK delta {publish_ok_delta} < 95% of {n} frees"
        ));
    }

    // PRF01 reclaim snapshot: AFTER the wave completes and AFTER the wave
    // publication oracle above succeeded, but IMMEDIATELY BEFORE owner
    // re-allocation — so the delta below excludes every producer-wave
    // discovery and isolates owner-phase reclaim specifically.
    let reclaim_before_owner = sidecar_reclaim_snapshot();

    // Phase 3 — owner re-allocates the SAME count, same timing mode.
    perf_ctl(b"enable\n");
    let phase3 = match cell.mode {
        Mode::Tail => owner_alloc_timed::<true>(n, layout),
        Mode::Total => owner_alloc_timed::<false>(n, layout),
    };
    perf_ctl(b"disable\n");

    // Full cycle = initial fill + wave + owner re-allocation: measured after
    // re-allocation finishes, BEFORE any cleanup/free (and before any
    // post-measurement snapshot work).
    let full_cycle_ns = cycle_start.elapsed().as_nanos();
    let mf3 = minflt();
    let maxrss = maxrss_kb();

    // Owner-phase activation snapshot, AFTER re-allocation, BEFORE cleanup.
    // Discovery reclaims happen in THIS phase, so the reclaim oracle delta
    // pairs `reclaim_before_owner` (post-wave/pre-owner) with
    // `reclaim_after_owner` (post-owner) — never a pre-wave snapshot, which
    // would sweep wave-phase discovery into the delta.
    let reclaim_after_owner = sidecar_reclaim_snapshot();
    let u31_after_owner = u31_counters();
    let reclaim_delta = match (reclaim_before_owner, reclaim_after_owner) {
        (Some(a), Some(b)) => Some(b.saturating_sub(a)),
        _ => None,
    };
    // In oracle builds the direct observer is present: a zero/absent reclaim
    // delta means owner-phase reclaim did NOT happen — fail rather than emit
    // a sample that looks trustworthy but is not. Plain builds stay honest:
    // no reclaim assertion, field stays null.
    #[cfg(all(r19_sidecar_summary_oracle, not(rp2_mimalloc)))]
    if !reclaim_delta.map_or(false, |v| v > 0) {
        return Err(format!(
            "activation: sidecar reclaim oracle present but delta {reclaim_delta:?} <= 0"
        ));
    }

    // Workload-content checksum pairing: identical deterministic fold over
    // ordinals and OBSERVED first bytes (each asserted equal to the byte
    // written in that phase) ⇒ the phases must match exactly. Counterfactual:
    // if either phase ran a DIFFERENT deterministic write workload (e.g. a
    // different touch formula or ordinal), the fold would diverge and the
    // input/output checksums would DIFFER, failing the process. LIMITS: this
    // is a workload-content checksum only — because a written byte is read
    // back immediately, and freed block content is undefined, it can NEVER
    // prove or disprove allocator corruption across allocation lifetimes,
    // and no such claim is made. (Addresses are excluded to keep the fold
    // portable.)
    if phase1.checksum != phase3.checksum {
        return Err(format!(
            "checksum mismatch: input {} != output {}",
            phase1.checksum, phase3.checksum
        ));
    }

    // Free the regenerated blocks only AFTER timing and counter snapshots.
    owner_free_all(&phase3.pointers, layout);
    // Post-cleanup echo (counts failures; NOT publish evidence). Taken after
    // `owner_free_all` so nothing in the freed region is misattributed.
    let four = foreign_or_unroutable_frees();
    let rss_after_free = vmrss_kb();
    idle_probe(layout);
    let rss_idle = vmrss_kb();

    // Measurement scalars (no allocation inside any timed region). max/p99
    // exist ONLY in tail mode; total mode emits JSON `null` (never zero
    // stubs) because no per-call samples were collected.
    let (max_ns_json, p99_json) = match &phase3.samples {
        Some(s) => (
            max_of(s).to_string(),
            nearest_rank(s, P99_PER_100).to_string(),
        ),
        None => ("null".to_string(), "null".to_string()),
    };
    let owner_total = phase3.total_ns;
    let mean = owner_total / n as u128;

    // Nullable JSON scalars: the mimalloc arm structurally has NO Sefer-only
    // activation observers, so those fields serialize as JSON `null` — never
    // as zero stubs that could be misread as measured observations.
    let num_json = |v: Option<u64>| -> String {
        match v {
            Some(x) => x.to_string(),
            None => "null".to_string(),
        }
    };
    let sefer_only = |v: u64| -> String {
        if cfg!(rp2_mimalloc) || !cfg!(feature = "bench-internals") {
            "null".to_string()
        } else {
            num_json(Some(v))
        }
    };
    let publish_ok_json = sefer_only(publish_ok_delta);
    let publish_ratio_json = if cfg!(rp2_mimalloc) || !cfg!(feature = "bench-internals") {
        "null".to_string()
    } else {
        format!("{}", publish_ok_delta as f64 / n as f64)
    };
    let four_json = sefer_only(four);
    let u31_before_json = sefer_only(u31_before[0]);
    let u31_after_json = sefer_only(u31_after[0]);
    let u31_holders_json = sefer_only(u31_after_owner[1]);
    let u31_no_pending_json = sefer_only(u31_after_owner[2]);
    let u31_discovery_json = sefer_only(u31_after_owner[3]);
    let reclaim_json = num_json(reclaim_delta);

    // Raw JSON: ONE line, emitted after every timed region and snapshot.
    println!(
        "{{\"schema\":\"rp2_owner_phase_judge\",\"schema_version\":1,\
         \"arm\":\"{ARM}\",\"rp2_mimalloc_cfg\":{},\"mode\":\"{}\",\"minflt_fill\":{},\"minflt_wave\":{},\"minflt_owner\":{},\"maxrss_kb\":{},\"rss_after_free_kb\":{},\"rss_idle_kb\":{},\
         \"S\":{},\"block_size\":{},\"producers\":{},\"seed\":\"{}\",\
         \"blocks_total\":{},\"blocks_per_segment\":{},\
         \"segment_bytes\":{},\"occupancy_num\":{},\"occupancy_den\":{},\
         \"wave_ns\":{},\"owner_phase_total_ns\":{},\
         \"owner_phase_mean_ns_per_alloc\":{},\"owner_phase_max_ns\":{},\
         \"owner_phase_p99_ns\":{},\"full_cycle_ns\":{},\
         \"input_checksum\":\"{}\",\"output_checksum\":\"{}\",\
         \"foreign_publish_ok_delta\":{},\
         \"foreign_publish_ratio_vs_frees\":{},\
         \"foreign_or_unroutable_frees\":{},\
         \"b4_u31_scan_segments_before_wave\":{},\"b4_u31_scan_segments_after_wave\":{},\
         \"b4_u31_holders_base_owner_end\":{},\"b4_u31_no_pending_owner_end\":{},\
         \"b4_u31_discovery_scans_owner_end\":{},\
         \"sidecar_reclaim_delta\":{},\
         \"sidecar_oracle_present\":{},\"sefer_stats_present\":{}}}",
        cfg!(rp2_mimalloc),
        cell.mode.as_str(),
        mf1 - mf0,
        mf2 - mf1,
        mf3 - mf2,
        maxrss,
        rss_after_free,
        rss_idle,
        cell.s,
        cell.block_size,
        PRODUCERS,
        cell.seed,
        n,
        cell.blocks_per_segment,
        SEGMENT_BYTES,
        OCCUPANCY_NUM,
        OCCUPANCY_DEN,
        wave_ns,
        owner_total,
        mean,
        max_ns_json,
        p99_json,
        full_cycle_ns,
        phase1.checksum,
        phase3.checksum,
        publish_ok_json,
        publish_ratio_json,
        four_json,
        u31_before_json,
        u31_after_json,
        u31_holders_json,
        u31_no_pending_json,
        u31_discovery_json,
        reclaim_json,
        reclaim_delta.is_some(),
        !cfg!(rp2_mimalloc),
    );
    Ok(())
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let cell = match parse_cell(&args) {
        Ok(c) => c,
        Err(e) => {
            eprintln!("rp2_owner_phase_judge: {e}");
            return ExitCode::from(2);
        }
    };
    match run_cell(&cell) {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("rp2_owner_phase_judge FAILED: {e}");
            ExitCode::FAILURE
        }
    }
}
