//! Task #337 judge-arms probe — the UNCHANGED P313 fault-probe cells driven
//! over five run-time allocator arms in ONE binary:
//!
//! - `sefer` — default-config `SeferAlloc::new()` static.
//! - `sefer-usable-prefix` — Always, min 1 MiB, `ThpExtent::UsablePrefix`,
//!   `ThpOrigins::Both`.
//! - `sefer-realloc-move` — Always, min 1 MiB, default `PayloadPrefix`,
//!   `ThpOrigins::ReallocMoveOnly`.
//! - `sefer-alloc-only` — Always, min 1 MiB, `ThpExtent::UsablePrefix`,
//!   `ThpOrigins::AllocOnly` (measurable 1 MiB activation, origin
//!   isolation).
//! - `mi` — mimalloc.
//!
//! One process drives ONE arm (first CLI argument) over ONE cell (second
//! CLI argument) — the P313 subprocess shape, preserving its cell mechanics,
//! checksum discipline, rusage/smaps phase deltas, stats and realloc
//! counters bit-for-bit. NO `#[global_allocator]` is installed; every
//! allocation is a DIRECT `GlobalAlloc` call on the chosen static object.
//!
//! Cells (identical to `examples/p313_fault_probe.rs`, whose files are
//! read-only references reused via `#[path]` where behavior is identical):
//! `z1m-warm`, `z1m-fresh`, `realloc-x2-4mib-copied`,
//! `realloc-x1p25-1mib-copied`, `realloc-x2-4mib-copied-warm`,
//! `realloc-x1p25-1mib-copied-warm` — same op counts, r34_23 chain caps
//! (x2 = 16 steps, x1.25 = 32), 8-byte geometric rounding, canary head/tail
//! discipline and FNV-1a checksum over observed words.
//!
//! ## P337 config oracle (every Sefer arm)
//!
//! Per-arm THP config counters are baselined BEFORE the shared out-of-timer
//! validation allocation (which materializes the heap and publishes the
//! requested config), and after the measured cell — strictly outside any
//! timed region — the oracle asserts requested == resolved == process for
//! the FULL tuple (mode, min_bytes, budget_bytes, gradient, extent,
//! origins) with zero registry/runtime conflict deltas, and reports
//! advised/charged deltas. The fresh-advice telemetry is bracketed
//! SEPARATELY around ONLY the timed phase (pre after setup, post before
//! teardown), so validation/warmup/setup never contaminate the deltas
//! (`AllocCore::dbg_thp_fresh_advice_telemetry`, `bench-internals`-only;
//! JSON null without it, so BOTH check matrices compile). Gradient fields
//! render via the producer's `{:?}` over `LargeThpGradient` (derived Debug,
//! no label). For the default `sefer` arm, `ThpTuple::DEFAULT` is verified
//! by genuine read-back of the resolved + live tuples.
//!
//! Output: exactly ONE JSON line on stdout (`workload`:
//! `p337_fault_probe`). Existing P313 arm-token JSON is untouched. Run:
//!
//! ```text
//! cargo run --example p337_fault_probe --features production,alloc-stats,internals -- sefer z1m-warm
//! cargo run --example p337_fault_probe --features production,alloc-stats,bench-internals,internals -- sefer-usable-prefix z1m-fresh
//! cargo run --example p337_fault_probe --features production,alloc-stats,bench-internals,internals -- mi realloc-x2-4mib-copied
//! ```

#![cfg(feature = "alloc-global")]
#![allow(clippy::cast_possible_truncation)]

use std::alloc::{GlobalAlloc, Layout};
use std::hint::black_box;
use std::time::Instant;

use sefer_alloc::SeferAlloc;

// ── Constants (p311/p313 lineage, preserved exactly) ───────────────────────

const ZERO_CELL_OPS: usize = 5120;
const X2_MAX_STEPS: usize = 16;
const X1P25_MAX_STEPS: usize = 32;
const WARM_SLOTS: usize = 64;
const FRESH_BATCH: usize = 128;
const ALIGN: usize = 8;
const CANARY: u64 = 0xC0DE_FEED_F00D_BA5E;
const FNV_OFFSET: u64 = 0xcbf2_9ce4_8422_2325;
const FNV_PRIME: u64 = 0x0000_0100_0000_01b3;

fn fnv_word(acc: u64, word: u64) -> u64 {
    (acc ^ word).wrapping_mul(FNV_PRIME)
}

const ARM_CATALOG: [&str; 5] = [
    "mi",
    "sefer",
    "sefer-alloc-only",
    "sefer-realloc-move",
    "sefer-usable-prefix",
];

// ── Arms / cells ────────────────────────────────────────────────────────────

#[derive(Clone, Copy, PartialEq, Eq)]
enum Arm {
    Sefer,
    SeferUsablePrefix,
    SeferReallocMove,
    SeferAllocOnly,
    Mi,
}

impl Arm {
    fn name(self) -> &'static str {
        match self {
            Arm::Sefer => "sefer",
            Arm::SeferUsablePrefix => "sefer-usable-prefix",
            Arm::SeferReallocMove => "sefer-realloc-move",
            Arm::SeferAllocOnly => "sefer-alloc-only",
            Arm::Mi => "mi",
        }
    }

    fn from_name(s: &str) -> Option<Self> {
        match s {
            "sefer" => Some(Arm::Sefer),
            "sefer-usable-prefix" => Some(Arm::SeferUsablePrefix),
            "sefer-realloc-move" => Some(Arm::SeferReallocMove),
            "sefer-alloc-only" => Some(Arm::SeferAllocOnly),
            "mi" => Some(Arm::Mi),
            _ => None,
        }
    }

    fn is_sefer(self) -> bool {
        self != Arm::Mi
    }
}

static SEFER: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);

#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
#[path = "p337_fault_probe/config_oracle.rs"]
mod oracle;

#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
mod configured {
    use super::{oracle, SeferAlloc, SEFER};
    use sefer_alloc::LargeCacheConfig;

    pub static SEFER_USABLE_PREFIX: SeferAlloc =
        SeferAlloc::with_config(oracle::CONFIG_USABLE_PREFIX);
    pub static SEFER_REALLOC_MOVE: SeferAlloc =
        SeferAlloc::with_config(oracle::CONFIG_REALLOC_MOVE);
    pub static SEFER_ALLOC_ONLY: SeferAlloc = SeferAlloc::with_config(oracle::CONFIG_ALLOC_ONLY);

    /// Per-Sefer-arm (alloc static, requested tuple, resolved-from config).
    /// The default arm's config is the empty `LargeCacheConfig::new()`; its
    /// requested tuple is `ThpTuple::DEFAULT` and equality is verified by
    /// genuine read-back, never fabricated.
    pub fn spec(
        arm: super::Arm,
    ) -> Option<(
        &'static SeferAlloc,
        &'static LargeCacheConfig,
        sefer_alloc::alloc_core::policy::large_thp_runtime::ThpTuple,
    )> {
        use oracle::{
            REQUESTED_ALLOC_ONLY, REQUESTED_DEFAULT, REQUESTED_REALLOC_MOVE,
            REQUESTED_USABLE_PREFIX,
        };
        match arm {
            super::Arm::Sefer => {
                static DEFAULT_CFG: LargeCacheConfig =
                    LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep);
                Some((&SEFER, &DEFAULT_CFG, REQUESTED_DEFAULT))
            }
            super::Arm::SeferUsablePrefix => Some((
                &SEFER_USABLE_PREFIX,
                &oracle::CONFIG_USABLE_PREFIX,
                REQUESTED_USABLE_PREFIX,
            )),
            super::Arm::SeferReallocMove => Some((
                &SEFER_REALLOC_MOVE,
                &oracle::CONFIG_REALLOC_MOVE,
                REQUESTED_REALLOC_MOVE,
            )),
            super::Arm::SeferAllocOnly => Some((
                &SEFER_ALLOC_ONLY,
                &oracle::CONFIG_ALLOC_ONLY,
                REQUESTED_ALLOC_ONLY,
            )),
            super::Arm::Mi => None,
        }
    }
}

#[cfg(any(
    not(feature = "internals"),
    not(feature = "alloc-decommit"),
    feature = "numa-aware"
))]
mod configured {
    // Unreachable for this target (required-features guarantee the
    // conjunction); exists only so the module tree is feature-symmetric.
}

static MI: mimalloc::MiMalloc = mimalloc::MiMalloc;

#[derive(Clone, Copy, PartialEq, Eq)]
enum Cell {
    Z1MWarm,
    Z1MFresh,
    ReallocX2_4MiB,
    ReallocX1p25_1MiB,
    ReallocX2_4MiBWarm,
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
    eprintln!("p337_fault_probe: error: {msg}");
    std::process::exit(2);
}

fn parse_args() -> (Arm, Cell) {
    let mut args = std::env::args().skip(1);
    let arm_name = args.next().unwrap_or_default();
    let arm = Arm::from_name(&arm_name).unwrap_or_else(|| {
        die(&format!(
            "arm must be one of {}, got `{arm_name}`",
            ARM_CATALOG.join(", ")
        ))
    });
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

fn sefer_static(arm: Arm) -> &'static SeferAlloc {
    match arm {
        Arm::Sefer => &SEFER,
        #[cfg(all(
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        Arm::SeferUsablePrefix => &configured::SEFER_USABLE_PREFIX,
        #[cfg(all(
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        Arm::SeferReallocMove => &configured::SEFER_REALLOC_MOVE,
        #[cfg(all(
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        Arm::SeferAllocOnly => &configured::SEFER_ALLOC_ONLY,
        #[cfg(any(
            not(feature = "internals"),
            not(feature = "alloc-decommit"),
            feature = "numa-aware"
        ))]
        Arm::SeferUsablePrefix | Arm::SeferReallocMove | Arm::SeferAllocOnly => {
            die("configured Sefer arms require alloc-decommit, non-NUMA")
        }
        Arm::Mi => die("mi is not a Sefer arm"),
    }
}

/// # SAFETY (alloc): layout sizes are nonzero for every cell here (>= 64 B)
/// and size/align are valid per `Layout`'s contract; a null return aborts
/// nonzero (never unwrapped to a bad pointer).
#[inline]
fn galloc(arm: Arm, layout: Layout) -> *mut u8 {
    // SAFETY (alloc): see fn doc; layout is valid and nonzero-sized.
    let ptr = match arm {
        Arm::Mi => unsafe { black_box(&MI).alloc(layout) },
        other => unsafe { black_box(sefer_static(other)).alloc(layout) },
    };
    if ptr.is_null() {
        die("allocation failed (null from GlobalAlloc::alloc)");
    }
    ptr
}

/// # SAFETY (alloc_zeroed): identical layout contract as `galloc`; the
/// allocator guarantees zero-initialized memory, checksum-verified.
#[inline]
fn galloc_zeroed(arm: Arm, layout: Layout) -> *mut u8 {
    let ptr = match arm {
        Arm::Mi => unsafe { black_box(&MI).alloc_zeroed(layout) },
        other => unsafe { black_box(sefer_static(other)).alloc_zeroed(layout) },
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
        Arm::Mi => black_box(&MI).dealloc(ptr, layout),
        other => black_box(sefer_static(other)).dealloc(ptr, layout),
    }
}

/// # SAFETY
/// `ptr` is a live block allocated under `old_layout`; `new_layout` is a
/// valid `Layout`. A null return aborts nonzero.
#[inline]
fn grealloc(arm: Arm, old_layout: Layout, new_layout: Layout, ptr: *mut u8) -> *mut u8 {
    match arm {
        // SAFETY: live block under old_layout, valid new_layout (see fn doc).
        Arm::Mi => unsafe { black_box(&MI).realloc(ptr, old_layout, new_layout.size()) },
        other => unsafe {
            black_box(sefer_static(other)).realloc(ptr, old_layout, new_layout.size())
        },
    }
}

// ── Canary (the R34-23 "copied" payload discipline) ─────────────────────────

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

// ── Phase-boundary snapshots (shared P313 helpers, unmodified) ─────────────

#[path = "p313_fault_probe/rusage.rs"]
mod rusage_snapshot;
#[path = "p313_fault_probe/smaps.rs"]
mod smaps_snapshot;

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

#[cfg(feature = "alloc-stats")]
#[path = "p313_fault_probe/counters.rs"]
mod sefer_counters;
#[cfg(feature = "internals")]
#[path = "p313_fault_probe/reloc.rs"]
mod sefer_dbg;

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
            next = cur + ALIGN;
        }
        sizes.push(next);
        cur = next;
    }
    sizes
}

/// Untimed partial warmup for the `*-warm` realloc cells: one FULL geometric
/// x2 chain 64 B → 1 MiB, no canaries, final block freed (p313 semantics).
fn warmup_realloc_chain(arm: Arm) {
    let lay = |s: usize| Layout::from_size_align(s, ALIGN).expect("valid layout");
    let sizes = geometric_sizes(64, 2, 1, 1024 * 1024, X2_MAX_STEPS);
    let mut ptr = galloc(arm, lay(64));
    let mut cur = 64;
    for &sz in &sizes {
        // SAFETY: live block under the current layout.
        let np = grealloc(arm, lay(cur), lay(sz), ptr);
        if np.is_null() {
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

struct PhaseReport {
    ns: u128,
    ops: u64,
    checksum: u64,
    setup: [Option<u64>; 4],
    timed: [Option<u64>; 4],
    teardown: [Option<u64>; 4],
    setup_maps: smaps_snapshot::SmapsPhase,
    timed_maps: smaps_snapshot::SmapsPhase,
    teardown_maps: smaps_snapshot::SmapsPhase,
    moved: u64,
    reloc_total: u64,
    inplace_large: Option<u64>,
    inplace_small: Option<u64>,
    fastpath_decline: Option<u64>,
    stats_delta_json: Option<String>,
    /// Fresh-advice telemetry JSON bracketed around ONLY the timed phase
    /// (null for `mi` and without `bench-internals`).
    fresh_advice_telemetry_json: String,
}

fn run_cell_measured(arm: Arm, cell: Cell) -> PhaseReport {
    #[cfg(feature = "alloc-stats")]
    let stats_pre = if arm.is_sefer() {
        sefer_counters::StatsSnap::take(sefer_static(arm))
    } else {
        sefer_counters::StatsSnap::default()
    };
    #[cfg(feature = "internals")]
    let reloc_pre = if arm.is_sefer() {
        Some(sefer_dbg::reloc_snapshot())
    } else {
        None
    };

    let r0 = rusage_snapshot::snapshot();
    let s0 = smaps_snapshot::snapshot();

    let mut phase = Phase::new(cell);
    let r1 = phase.setup(arm);
    let s1 = smaps_snapshot::snapshot();
    // Telemetry PRE after setup/smaps, immediately before the timed phase;
    // POST immediately after it, before teardown snapshots.
    let telemetry_pre = telemetry_snap(arm);
    let (r2, elapsed_ns, checksum, ops, moved, reloc_total) = phase.timed(arm);
    let telemetry_post = telemetry_snap(arm);
    let fresh_advice_telemetry_json = fresh_advice_report_json(telemetry_pre, telemetry_post);
    let s2 = smaps_snapshot::snapshot();
    let r3 = phase.teardown(arm);
    let s3 = smaps_snapshot::snapshot();
    #[cfg(feature = "alloc-stats")]
    let stats_post = if arm.is_sefer() {
        sefer_counters::StatsSnap::take(sefer_static(arm))
    } else {
        sefer_counters::StatsSnap::default()
    };
    #[cfg(feature = "internals")]
    let reloc_post = if arm.is_sefer() {
        Some(sefer_dbg::reloc_snapshot())
    } else {
        None
    };
    #[cfg(not(feature = "internals"))]
    let (reloc_pre, reloc_post) = (None::<(u64, u64, u64, u64)>, None::<(u64, u64, u64, u64)>);

    #[cfg(feature = "alloc-stats")]
    let stats_delta_json = if arm.is_sefer() {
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
        fresh_advice_telemetry_json,
    }
}

/// Per-arm fresh-advice telemetry snapshot (`None` without oracle+bench).
fn telemetry_snap(arm: Arm) -> Option<[[u64; 2]; 2]> {
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    {
        if arm.is_sefer() {
            oracle::telemetry_snapshot()
        } else {
            None
        }
    }
    #[cfg(any(
        not(feature = "internals"),
        not(feature = "alloc-decommit"),
        feature = "numa-aware"
    ))]
    {
        let _ = arm;
        None
    }
}

/// Timed-phase telemetry bracket JSON; a counter decrease dies. Null
/// without the oracle/bench conjunction.
fn fresh_advice_report_json(pre: Option<[[u64; 2]; 2]>, post: Option<[[u64; 2]; 2]>) -> String {
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    {
        match oracle::telemetry_json(pre, post) {
            Ok(s) => s,
            Err(e) => die(&e),
        }
    }
    #[cfg(any(
        not(feature = "internals"),
        not(feature = "alloc-decommit"),
        feature = "numa-aware"
    ))]
    {
        let _ = (pre, post);
        "null".to_string()
    }
}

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

/// `None` when genuinely unavailable (mi arm); a missing internals snapshot
/// reports 0 for the int fields rather than a fake null.
#[cfg(feature = "alloc-stats")]
fn stats_delta_json(d: sefer_counters::StatsSnap, large_zero_pass_calls: Option<u64>) -> String {
    format!(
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
    )
}

// ── Per-cell phase machine (p313 mechanics) ────────────────────────────────

struct Phase {
    cell: Cell,
    layout: Layout,
    slots: Vec<*mut u8>,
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
                let ptr = galloc(arm, self.layout);
                // SAFETY: live exclusive block of 64 bytes.
                unsafe { write_canary(ptr, 64) };
                self.slots.push(ptr);
            }
            Cell::ReallocX2_4MiBWarm | Cell::ReallocX1p25_1MiBWarm => {
                warmup_realloc_chain(arm);
                let ptr = galloc(arm, self.layout);
                // SAFETY: live exclusive block of 64 bytes.
                unsafe { write_canary(ptr, 64) };
                self.slots.push(ptr);
            }
        }
        rusage_snapshot::snapshot()
    }

    /// TIMED: exactly one allocation path per timed unit, no snapshot cost.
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
                    // SAFETY: the slot just replaced is live and exclusive.
                    let words = unsafe {
                        read_head_tail_words(black_box(self.slots[idx]), self.layout.size())
                    };
                    checksum = fnv_word(fnv_word(checksum, words.0), words.1);
                }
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
                        // SAFETY: live batch pointer, exclusive.
                        let words =
                            unsafe { read_head_tail_words(black_box(p), self.layout.size()) };
                        checksum = fnv_word(fnv_word(checksum, words.0), words.1);
                    }
                    for &p in &self.slots {
                        // SAFETY: live batch pointer, freed exactly once.
                        unsafe { gdealloc(arm, self.layout, p) };
                    }
                    self.slots.clear();
                }
                (checksum, ZERO_CELL_OPS as u64, 0, 0)
            }
            Cell::ReallocX2_4MiB
            | Cell::ReallocX1p25_1MiB
            | Cell::ReallocX2_4MiBWarm
            | Cell::ReallocX1p25_1MiBWarm => {
                let sizes = &self.sizes;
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
                    // SAFETY: `new_ptr` live for `min(cur,new)` bytes read.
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

/// # SAFETY: `ptr` is live/exclusive for exactly `size` bytes (>= 16);
/// `read_unaligned` because block alignment may be 1.
unsafe fn read_head_tail_words(ptr: *mut u8, size: usize) -> (u64, u64) {
    let head = unsafe { black_box(ptr.cast::<u64>()).read_unaligned() };
    let tail = unsafe { black_box(ptr.add(size - 8).cast::<u64>()).read_unaligned() };
    (head, tail)
}

// ── JSON emission ───────────────────────────────────────────────────────────

fn phases_json(r: &PhaseReport) -> String {
    let phase = |p: &[Option<u64>; 4], m: &smaps_snapshot::SmapsPhase| {
        format!(
            r#"{{"minflt":{},"majflt":{},"utime_us":{},"stime_us":{},"rss_kb_delta":{},"anon_huge_kb_delta":{},"anon_huge_kb_end":{}}}"#,
            opt_u64_json(p[0]),
            opt_u64_json(p[1]),
            opt_u64_json(p[2]),
            opt_u64_json(p[3]),
            opt_u64_json(m.rss_kb_delta),
            opt_u64_json(m.anon_huge_kb_delta),
            opt_u64_json(m.anon_huge_kb_end),
        )
    };
    format!(
        r#""phases":{{"setup":{},"timed":{},"teardown":{}}}"#,
        phase(&r.setup, &r.setup_maps),
        phase(&r.timed, &r.timed_maps),
        phase(&r.teardown, &r.teardown_maps),
    )
}

fn emit(r: &PhaseReport, arm: Arm, cell: Cell, thp_config: &str) {
    let sefer_json = r
        .stats_delta_json
        .clone()
        .unwrap_or_else(|| "null".to_string());
    let ns_per_op = r.ns as f64 / r.ops as f64;
    let catalog = ARM_CATALOG
        .iter()
        .map(|a| format!("\"{a}\""))
        .collect::<Vec<_>>()
        .join(",");
    println!(
        concat!(
            r#"{{"arm":"{}","workload":"p337_fault_probe","cell":"{}","ops":{},"#,
            r#""ns_per_op":{:.3},"checksum":"{}","#,
            r#""arm_catalog":[{}],"#,
            r#"{},"#,
            r#""sefer_stats":{},"#,
            r#""realloc":{{"moved":{},"total":{},"inplace_large":{},"#,
            r#""inplace_small":{},"fastpath_decline":{},"copied_bytes":null}},"#,
            r#""thp_config":{},"fresh_advice_telemetry":{}}}"#
        ),
        arm.name(),
        cell.name(),
        r.ops,
        ns_per_op,
        r.checksum,
        catalog,
        phases_json(r),
        sefer_json,
        r.moved,
        r.reloc_total,
        opt_u64_json(r.inplace_large),
        opt_u64_json(r.inplace_small),
        opt_u64_json(r.fastpath_decline),
        thp_config,
        r.fresh_advice_telemetry_json,
    );
}

fn main() {
    let (arm, cell) = parse_args();
    // P337 oracle config-counter baseline BEFORE the shared validation
    // allocation (which publishes the requested config); fresh-advice
    // telemetry is bracketed inside `run_cell_measured` instead.
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let oracle_pre = if arm.is_sefer() {
        Some(oracle::baseline())
    } else {
        None
    };
    #[cfg(any(
        not(feature = "internals"),
        not(feature = "alloc-decommit"),
        feature = "numa-aware"
    ))]
    if arm.is_sefer() {
        die("sefer arms require internals and alloc-decommit (non-NUMA)");
    }

    // Warm-up validation, out of timing: one alloc/verify/dealloc cycle so a
    // broken allocator aborts before any phase is reported (p313 shape).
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
            // SAFETY: live block under l0, valid new layout.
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

    // P337 oracle verification + JSON — strictly OUTSIDE any timed region.
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let thp_config = match arm {
        Arm::Mi => "null".to_string(),
        sefer_arm => {
            let (_, config, requested) =
                configured::spec(sefer_arm).expect("sefer arm has an oracle spec");
            match oracle::verify_and_json(
                requested,
                config,
                oracle_pre.expect("sefer arm oracle baseline"),
            ) {
                Ok(s) => s,
                Err(e) => die(&e),
            }
        }
    };
    #[cfg(any(
        not(feature = "internals"),
        not(feature = "alloc-decommit"),
        feature = "numa-aware"
    ))]
    let thp_config = "null".to_string();
    emit(&report, arm, cell, &thp_config);
}
