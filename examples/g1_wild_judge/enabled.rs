use std::alloc::{GlobalAlloc, Layout, System};
use std::time::Instant;

// P316 `sefer_thp2` / `sefer_thp4` and G1 `sefer_rm1` / `sefer_rm4` runtime arms (see thp.rs): compiled ONLY under `all(internals,
// alloc-decommit, not(numa-aware))` — the exact availability conjunction of `dbg_resolved_thp_tuple`
// (internals) and the `large_thp_runtime::ThpRuntime` API (alloc-decommit, not numa-aware). Under
// any other feature combination (including `--all-features`, which enables `numa-aware`) the arms
// die with exit code 2 before the workload.
/// P316 `/proc/self/smaps` snapshot (`G1_SMAPS_SNAPSHOT=1`, `G1_SMAPS_OUT=<path>`):
/// sampled peak-AnonHugePages compact summary; see the module docs.
#[path = "smaps.rs"]
mod smaps;

#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
#[path = "thp.rs"]
mod thp;

/// Platform memory/CPU metrics helpers (`anon_huge_bytes`, `cpu_and_faults`,
/// `ANON_HUGE_PEAK`) and the `WJ_SEGMODEL` counting diagnostics — extracted
/// verbatim from this file, no behavior change.
#[path = "metrics.rs"]
mod metrics;

use metrics::{anon_huge_bytes, cpu_and_faults, SegModel, ANON_HUGE_PEAK};

/// Per-run diagnostics and large-cache config evidence live in diag.rs.
#[path = "diag.rs"]
mod diag;

/// Scenario helpers and workloads (existing ones extracted verbatim; new
/// `large_dense` / `vecgrow` of task #353). See the module docs there.
#[path = "scenarios.rs"]
mod scenarios;

#[path = "arm.rs"]
mod arm;
use arm::Arm;

#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
const THP_ARMS_AVAILABLE: bool = true;
#[cfg(any(
    not(feature = "internals"),
    not(feature = "alloc-decommit"),
    feature = "numa-aware"
))]
const THP_ARMS_AVAILABLE: bool = false;
/// Large-cache budget arm selection is delegated to diag.rs (along with
/// the guarded arm-config evidence).
fn select_arm(name: &str) -> Arm {
    if let Some(cache_arm) = diag::select_cache_arm(name) {
        return cache_arm;
    }
    match name {
        "sefer" => Arm::Sefer,
        "sefer_pool" => Arm::SeferPool,
        "mi" => Arm::Mi,
        "sys" => Arm::Sys,
        "sefer_rm1" | "sefer_rm4" if !THP_ARMS_AVAILABLE => thp_die(
            "arm sefer_rm1/sefer_rm4 requires internals + alloc-decommit and not numa-aware",
        ),
        "sefer_rm1" => Arm::SeferRm1,
        "sefer_rm4" => Arm::SeferRm4,
        "sefer_thp2" | "sefer_thp4" if !THP_ARMS_AVAILABLE => thp_die(
            "arm sefer_thp2/sefer_thp4 requires internals + alloc-decommit and not numa-aware",
        ),
        "sefer_thp2" => Arm::SeferThp2,
        "sefer_thp4" => Arm::SeferThp4,
        "sefer_noadv" | "sefer_off" if !THP_ARMS_AVAILABLE => thp_die(
            "arm sefer_noadv/sefer_off requires internals + alloc-decommit and not numa-aware",
        ),
        "sefer_noadv" => Arm::SeferNoadv,
        "sefer_off" => Arm::SeferOff,
        "sefer_auto2" | "sefer_auto4" | "sefer_usable8" if !THP_ARMS_AVAILABLE => thp_die(
            "arm sefer_auto2/sefer_auto4/sefer_usable8 requires internals + alloc-decommit and not numa-aware",
        ),
        "sefer_auto2" => Arm::SeferAuto2,
        "sefer_auto4" => Arm::SeferAuto4,
        "sefer_usable8" => Arm::SeferUsable8,
        other => panic!("unknown arm {other}"),
    }
}

/// Explicit exit code 2 for THP-arm unavailability / verification failure
/// (never a fallback or an unverified run).
fn thp_die(msg: &str) -> ! {
    eprintln!("g1_wild_judge: error: {msg}");
    std::process::exit(2);
}

/// Build-time OFF arm for the task #222 paired judge
/// (`WJ_SMALL_POOL_ADAPTIVE_OFF=1`): keeps the explicit 4 / 16 MiB baseline
/// pool with BOTH adaptive ceilings pinned to that same resolved baseline
/// (4 / 16 MiB), so the OFF arm reproduces fixed 4 / 16 MiB retention even
/// though `production` now always turns `small-pool-adaptive` on. The ON arm
/// stays at 32 segments / 32 x 4 MiB.
#[cfg(feature = "small-pool-adaptive")]
const ADAPTIVE_OFF: bool = option_env!("WJ_SMALL_POOL_ADAPTIVE_OFF").is_some();

#[cfg(feature = "small-pool-adaptive")]
static SEFER: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(
    sefer_alloc::LargeCacheConfig::DEFAULT.pool(match ADAPTIVE_OFF {
        true => sefer_alloc::SmallSegmentPoolConfig::new()
            .pool_segments(4)
            .pool_byte_cap(4 << 22)
            .adaptive_pool_segments(4)
            .adaptive_pool_byte_cap(4 << 22),
        false => sefer_alloc::SmallSegmentPoolConfig::new()
            .pool_segments(4)
            .pool_byte_cap(4 << 22)
            .adaptive_pool_segments(32)
            .adaptive_pool_byte_cap(32 << 22),
    }),
);
#[cfg(not(feature = "small-pool-adaptive"))]
static SEFER: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::new();
/// Pool size of the `sefer_pool` arm in segments: `WJ_POOL=<n>` at build time
/// (CF-1 sweep), default 1024 (the WG-M0 ceiling). The byte cap is `n` x 4 MiB so
/// the cap resolves to `n` (both knobs move together).
const POOL_N: usize = match option_env!("WJ_POOL") {
    Some(v) => parse_usize(v),
    None => 1024,
};

/// Huge-page threshold of the `sefer_pool` arm in small segments: `WJ_THP=<n>` at build time
/// (CF-3 sweep), default 1 (the shipped default; the first small-segment
/// reservation is hinted); 0 = never hint.
const THP_N: usize = match option_env!("WJ_THP") {
    Some(v) => parse_usize(v),
    None => 1,
};

const fn parse_usize(v: &str) -> usize {
    let b = v.as_bytes();
    let mut i = 0;
    let mut n = 0;
    while i < b.len() {
        n = n * 10 + (b[i] - b'0') as usize;
        i += 1;
    }
    n
}

// WG-M0 diagnostic ceiling (default `WJ_POOL` = 1024): empty small segments are retained instead of released, so no release happens inside `free`; CF-1 sweeps the pool size through the same arm.
static SEFER_POOL: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(
    // Fixed-ceiling diagnostic arm: explicit adaptive values equal to the resolved baseline cap
    // (POOL_N segments / POOL_N x 4 MiB bytes) keep the adaptive default ceiling of 64 from
    // re-capping the 1024-segment baseline pool now that `production` enables `small-pool-adaptive`.
    sefer_alloc::LargeCacheConfig::DEFAULT
        .pool({
            let pool = sefer_alloc::SmallSegmentPoolConfig::new()
                .pool_segments(POOL_N)
                .pool_byte_cap(POOL_N << 22);
            #[cfg(feature = "small-pool-adaptive")]
            let pool = pool
                .adaptive_pool_segments(POOL_N)
                .adaptive_pool_byte_cap(POOL_N << 22);
            pool
        })
        .huge_page_after_segments(THP_N),
);
static MI: mimalloc::MiMalloc = mimalloc::MiMalloc;

const ALIGN: usize = 8;
const GIB: f64 = (1u64 << 30) as f64;
const WILD_CAP: f64 = 256.0 * (1u64 << 20) as f64;
/// Hard bound of one run on a shared machine.
const RSS_LIMIT: u64 = 4 << 30;

#[inline(never)]
fn a_alloc(arm: Arm, size: usize) -> *mut u8 {
    // SAFETY: nonzero size, power-of-two align.
    let l = unsafe { Layout::from_size_align_unchecked(size, ALIGN) };
    // SAFETY: valid nonzero layout.
    unsafe {
        match arm {
            Arm::Sefer => SEFER.alloc(l),
            Arm::SeferPool => SEFER_POOL.alloc(l),
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferThp2
            | Arm::SeferThp4
            | Arm::SeferRm1
            | Arm::SeferRm4
            | Arm::SeferNoadv
            | Arm::SeferOff
            | Arm::SeferAuto2
            | Arm::SeferAuto4
            | Arm::SeferUsable8 => thp::alloc(arm, l),
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                feature = "numa-aware"
            ))]
            Arm::SeferThp2
            | Arm::SeferThp4
            | Arm::SeferRm1
            | Arm::SeferRm4
            | Arm::SeferNoadv
            | Arm::SeferOff
            | Arm::SeferAuto2
            | Arm::SeferAuto4
            | Arm::SeferUsable8 => {
                unreachable!("thp arm rejected before workload")
            }
            #[cfg(all(feature = "internals", feature = "alloc-decommit"))]
            arm @ (Arm::SeferCache512m | Arm::SeferCache1g | Arm::SeferCache2g) => {
                arm::cache_alloc(arm, l)
            }
            #[cfg(any(not(feature = "internals"), not(feature = "alloc-decommit")))]
            Arm::SeferCache512m | Arm::SeferCache1g | Arm::SeferCache2g => {
                unreachable!("large-cache budget arm rejected before workload")
            }
            Arm::Mi => MI.alloc(l),
            Arm::Sys => System.alloc(l),
        }
    }
}

#[inline(never)]
fn a_dealloc(arm: Arm, p: *mut u8, size: usize) {
    // SAFETY: `p` came from this arm with `size` bytes and is freed once.
    unsafe {
        let l = Layout::from_size_align_unchecked(size, ALIGN);
        match arm {
            Arm::Sefer => SEFER.dealloc(p, l),
            Arm::SeferPool => SEFER_POOL.dealloc(p, l),
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferThp2
            | Arm::SeferThp4
            | Arm::SeferRm1
            | Arm::SeferRm4
            | Arm::SeferNoadv
            | Arm::SeferOff
            | Arm::SeferAuto2
            | Arm::SeferAuto4
            | Arm::SeferUsable8 => thp::dealloc(arm, p, l),
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                feature = "numa-aware"
            ))]
            Arm::SeferThp2
            | Arm::SeferThp4
            | Arm::SeferRm1
            | Arm::SeferRm4
            | Arm::SeferNoadv
            | Arm::SeferOff
            | Arm::SeferAuto2
            | Arm::SeferAuto4
            | Arm::SeferUsable8 => {
                unreachable!("thp arm rejected before workload")
            }
            #[cfg(all(feature = "internals", feature = "alloc-decommit"))]
            arm @ (Arm::SeferCache512m | Arm::SeferCache1g | Arm::SeferCache2g) => {
                arm::cache_dealloc(arm, p, l)
            }
            #[cfg(any(not(feature = "internals"), not(feature = "alloc-decommit")))]
            Arm::SeferCache512m | Arm::SeferCache1g | Arm::SeferCache2g => {
                unreachable!("large-cache budget arm rejected before workload")
            }
            Arm::Mi => MI.dealloc(p, l),
            Arm::Sys => System.dealloc(p, l),
        }
    }
}

#[inline(never)]
fn a_realloc(arm: Arm, p: *mut u8, old: usize, new: usize) -> *mut u8 {
    // SAFETY: `p` is a live block of `old` bytes from this arm; `new` > 0.
    unsafe {
        let l = Layout::from_size_align_unchecked(old, ALIGN);
        match arm {
            Arm::Sefer => SEFER.realloc(p, l, new),
            Arm::SeferPool => SEFER_POOL.realloc(p, l, new),
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferThp2
            | Arm::SeferThp4
            | Arm::SeferRm1
            | Arm::SeferRm4
            | Arm::SeferNoadv
            | Arm::SeferOff
            | Arm::SeferAuto2
            | Arm::SeferAuto4
            | Arm::SeferUsable8 => thp::realloc(arm, p, l, new),
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                feature = "numa-aware"
            ))]
            Arm::SeferThp2
            | Arm::SeferThp4
            | Arm::SeferRm1
            | Arm::SeferRm4
            | Arm::SeferNoadv
            | Arm::SeferOff
            | Arm::SeferAuto2
            | Arm::SeferAuto4
            | Arm::SeferUsable8 => {
                unreachable!("thp arm rejected before workload")
            }
            #[cfg(all(feature = "internals", feature = "alloc-decommit"))]
            arm @ (Arm::SeferCache512m | Arm::SeferCache1g | Arm::SeferCache2g) => {
                arm::cache_realloc(arm, p, l, new)
            }
            #[cfg(any(not(feature = "internals"), not(feature = "alloc-decommit")))]
            Arm::SeferCache512m | Arm::SeferCache1g | Arm::SeferCache2g => {
                unreachable!("large-cache budget arm rejected before workload")
            }
            Arm::Mi => MI.realloc(p, l, new),
            Arm::Sys => System.realloc(p, l, new),
        }
    }
}

/// `WJ_PROF=1` buckets (WILD-1): (ns, count[, moved]). Per-op timers only for blocks
/// above 256 KiB and for realloc; bursts are timed as units (a per-op timer costs about
/// as much as a small alloc); `rest` is the run's wall time minus all buckets.
#[derive(Default, Clone, Copy)]
struct Prof {
    burst_alloc: (u64, u64),
    burst_free: (u64, u64),
    large_alloc: (u64, u64),
    large_free: (u64, u64),
    large_realloc: (u64, u64, u64),
    small_realloc: (u64, u64, u64),
    teardown: (u64, u64),
}

struct Run {
    arm: Arm,
    ops: u64,
    sum: u64,
    live: usize,
    /// `WJ_SEGMODEL=1`: see [`SegModel`].
    seg: Option<SegModel>,
    /// `WJ_SPLIT=1`: ns and count per (alloc|free) x (block <= 256 KiB | larger).
    split: Option<[[(u64, u64); 2]; 2]>,
    /// `WJ_PROF=1`: see [`Prof`].
    prof: Option<Prof>,
    /// Inside `free_all`: frees count towards `Prof::teardown` only.
    teardown: bool,
    /// P316: number of sampler call sites whose capture-mode
    /// `/proc/self/smaps` read/parse failed (each such sampling point is
    /// skipped for BOTH the peak and the snapshot — no rollup fallback).
    smaps_errors: u64,
}

impl Run {
    fn note(&mut self, op: usize, size: usize, t: Option<Instant>) {
        if let (Some(s), Some(t)) = (self.split.as_mut(), t) {
            let e = &mut s[op][usize::from(size > 256 << 10)];
            e.0 += t.elapsed().as_nanos() as u64;
            e.1 += 1;
        }
    }
    fn alloc(&mut self, size: usize) -> *mut u8 {
        let t = self.split.map(|_| Instant::now());
        let tp = (self.prof.is_some() && size > 256 << 10).then(Instant::now);
        let p = a_alloc(self.arm, size);
        self.note(0, size, t);
        assert!(!p.is_null(), "allocation of {size} bytes failed");
        // SAFETY: `p` is a fresh block of `size` >= 1 bytes.
        unsafe {
            p.write(size as u8);
            p.add(size - 1).write(1);
        }
        if let (Some(f), Some(tp)) = (self.prof.as_mut(), tp) {
            f.large_alloc.0 += tp.elapsed().as_nanos() as u64;
            f.large_alloc.1 += 1;
        }
        self.ops += 1;
        self.live += size;
        self.sum = self.sum.wrapping_add(size as u64);
        p
    }
    fn free(&mut self, p: *mut u8, size: usize) {
        // SAFETY: `p` is a live block of `size` bytes written by `alloc`.
        self.sum = self.sum.wrapping_add(unsafe { p.read() } as u64);
        let t = self.split.map(|_| Instant::now());
        let tp = (self.prof.is_some() && !self.teardown && size > 256 << 10).then(Instant::now);
        if let Some(m) = self.seg.as_mut() {
            m.on_free(p, size);
        }
        a_dealloc(self.arm, p, size);
        self.note(1, size, t);
        if let (Some(f), Some(tp)) = (self.prof.as_mut(), tp) {
            f.large_free.0 += tp.elapsed().as_nanos() as u64;
            f.large_free.1 += 1;
        }
        self.ops += 1;
        self.live -= size;
    }
    fn realloc(&mut self, p: *mut u8, old: usize, new: usize) -> *mut u8 {
        let tp = self.prof.is_some().then(Instant::now);
        let q = a_realloc(self.arm, p, old, new);
        assert!(!q.is_null(), "reallocation to {new} bytes failed");
        // SAFETY: `q` holds `new` >= 1 bytes.
        unsafe { q.add(new - 1).write(2) };
        if let (Some(f), Some(tp)) = (self.prof.as_mut(), tp) {
            let e = if old.max(new) > 256 << 10 {
                &mut f.large_realloc
            } else {
                &mut f.small_realloc
            };
            e.0 += tp.elapsed().as_nanos() as u64;
            e.1 += 1;
            e.2 += u64::from(q != p);
        }
        self.ops += 1;
        self.live = self.live - old + new;
        q
    }
}

type Blocks = Vec<(*mut u8, usize)>;

pub(super) fn run_main() {
    let a: Vec<String> = std::env::args().collect();
    assert!(
        a.len() >= 4,
        "usage: g1_wild_judge <scenario> <sefer|sefer_pool|sefer_cache512m|sefer_cache1g|sefer_cache2g|mi|sys> <seed> [scale]"
    );
    let arm = select_arm(&a[2]);
    // P316: counter baseline BEFORE the first allocator call of the run (the
    // workload below materializes the heap and publishes the requested THP
    // config; read-back + strict verification happen after the run, outside
    // the timed region). Non-THP arms also snapshot (no observable effect).
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let thp_baseline = thp::baseline();
    let seed: u64 = a[3].parse().expect("seed");
    let scale: f64 = a.get(4).map_or(1.0, |s| s.parse().expect("scale"));
    assert!(
        scale > 0.0 && scale <= 2.0,
        "scale {scale} outside (0, 2]: the machine is shared"
    );
    let mut r = scenarios::Rng(seed | 1);
    let mut run = Run {
        arm,
        ops: 0,
        sum: 0,
        live: 0,
        seg: std::env::var_os("WJ_SEGMODEL").map(|_| SegModel::new()),
        split: std::env::var_os("WJ_SPLIT").map(|_| [[(0, 0); 2]; 2]),
        prof: std::env::var_os("WJ_PROF").map(|_| Prof::default()),
        teardown: false,
        smaps_errors: 0,
    };
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    let _reuse_before = match arm {
        Arm::Sefer => SEFER.dbg_current_small_pool_reuses(),
        _ => 0,
    };
    #[cfg(not(all(feature = "internals", feature = "bench-internals")))]
    let _reuse_before = 0u64;
    // Per-run run-window diagnostics (see diag.rs): every snapshot BEFORE the
    // first allocator call of the run — the same point as the p222 baselines
    // above; all deltas are computed after the timer stops. The segment
    // counter baselines are shared with the legacy p222 window deltas below.
    let run_diag = diag::Pre::snapshot(arm);
    let (reserves_before_run, releases_before_run) = run_diag.seg_counters();
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    )))]
    let _ = (reserves_before_run, releases_before_run);
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    let mut post_shrink_rss = 0u64;
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    let mut partial_pool = 0usize;
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let _fresh_advice_pre = thp::fresh_advice_start(arm);
    #[cfg(not(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    )))]
    let _fresh_advice_pre: Option<()> = None;
    // Task #358: Auto telemetry baseline for the Auto arms, also taken
    // BEFORE the first allocator call of the run (the same point as the
    // fresh-advice baseline above; the result is read after the timer
    // stops). Other arms (including `sefer_usable8`) take nothing.
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let _auto_pre = thp::auto_telemetry_start(arm);
    #[cfg(not(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    )))]
    let _auto_pre: Option<()> = None;
    // Snapshot the process-wide config-conflict counter immediately before
    // timing. This registry atomic accessor does not resolve/bind a heap.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    let large_cache_config_conflicts_before = sefer_alloc::registry::config_conflicts_total();
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        not(feature = "alloc-decommit")
    ))]
    let large_cache_config_conflicts_before = 0u64;
    #[cfg(not(all(feature = "internals", feature = "bench-internals")))]
    let large_cache_config_conflicts_before = 0u64;
    // Task #362: activate the per-thread canonical/bank lookup diagnostic
    // for the measured region only (`bench-internals` builds; no-op for the
    // other arms — their counters simply stay 0). Snapshot taken strictly
    // AFTER the timer below is stopped.
    #[cfg(feature = "bench-internals")]
    {
        sefer_alloc::alloc_core::AllocCore::dbg_lookup_diag_reset();
        sefer_alloc::alloc_core::AllocCore::dbg_lookup_diag_enable();
        // Task #362: the FLUSH-specific per-thread lookup window starts its
        // own per-scenario window from zero too — reset BEFORE the timer.
        sefer_alloc::alloc_core::AllocCore::dbg_flush_lookup_reset();
    }
    let t = Instant::now();
    match a[1].as_str() {
        "grow64" => scenarios::grow_fixed(&mut run, 64, GIB * scale),
        "grow1k" => scenarios::grow_fixed(&mut run, 1024, GIB * scale),
        "growmix" => {
            let mut v = Vec::new();
            scenarios::grow_mix(&mut run, &mut r, GIB * scale, &mut v);
            scenarios::shuffle(&mut r, &mut v);
            scenarios::free_all(&mut run, v);
        }
        "regrow" => {
            let half = GIB * scale / 2.0;
            let mut v = Vec::new();
            scenarios::grow_mix(&mut run, &mut r, half, &mut v);
            let mut keep = Vec::with_capacity(v.len());
            for (i, b) in v.into_iter().enumerate() {
                if i % 2 == 1 {
                    run.free(b.0, b.1);
                } else {
                    keep.push(b);
                }
            }
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit"
            ))]
            {
                post_shrink_rss = proc_memstat::snapshot().rss / 1024;
                if matches!(arm, Arm::Sefer) {
                    partial_pool = SEFER.dbg_current_pooled_count();
                }
            }
            scenarios::grow_mix(&mut run, &mut r, half, &mut keep);
            scenarios::free_all(&mut run, keep);
        }
        // The pre-existing `large` body moved to scenarios.rs (duplicated into
        // `large_dense` with page touches added); identical RNG order, alloc/
        // free/replacement counts, sampling points and output bytes.
        "large" => scenarios::large(&mut run, &mut r, scale),
        "burst" => {
            for _ in 0..(6_000.0 * scale) as usize {
                scenarios::burst(&mut run, &mut r);
            }
        }
        "wild" => scenarios::wild(&mut run, &mut r, scale, false),
        "phase" => scenarios::wild(&mut run, &mut r, scale, true),
        "large_dense" => scenarios::large_dense(&mut run, &mut r, scale),
        "vecgrow" => scenarios::vecgrow(&mut run, scale),
        x => panic!("unknown scenario {x}"),
    }
    // Stop the timer immediately after the scenario workload, BEFORE any THP
    // readback/verification or diagnostics, so `wall_ns` measures only the
    // measured region.
    let wall_ns = t.elapsed().as_nanos();
    // Task #362: stop the diagnostic together with the timer, then take the
    // per-thread snapshot (read only after the timed run is stopped).
    #[cfg(feature = "bench-internals")]
    let lookup_diag = {
        sefer_alloc::alloc_core::AllocCore::dbg_lookup_diag_disable();
        sefer_alloc::alloc_core::AllocCore::dbg_lookup_diag_take()
    };
    // Task #362: the flush-scoped window is taken strictly AFTER the timer
    // stopped too; it counts ONLY the magazine flush candidate lookup, never
    // the mechanism-wide traffic.
    #[cfg(feature = "bench-internals")]
    let flush_lookup = sefer_alloc::alloc_core::AllocCore::dbg_flush_lookup_take();
    let large_cache_json =
        match diag::post_run_json(&run_diag, arm, large_cache_config_conflicts_before) {
            Ok(s) => s,
            Err(e) => thp_die(&e),
        };
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let fresh_advice_json = thp::fresh_advice_finish(arm, _fresh_advice_pre);
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let auto_telemetry_json = thp::auto_telemetry_finish(arm, _auto_pre);
    #[cfg(not(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    )))]
    let fresh_advice_json = if matches!(
        arm,
        Arm::SeferRm1 | Arm::SeferRm4 | Arm::SeferNoadv | Arm::SeferOff
    ) {
        "null".to_string()
    } else {
        String::new()
    };
    // Task #358: without the THP-arm conjunction the Auto arms die in
    // select_arm, so they never reach this point; the value stays unused.
    #[cfg(not(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    )))]
    let auto_telemetry_json = String::new();
    let (ns, ns_raw, sampling_in_timer_ns) = smaps::per_op(wall_ns, run.ops);
    // P316: one final sample AFTER the timer stops (the end state can be the
    // peak, e.g. scenarios whose teardown is only the `free_all` above already
    // sampled; this covers scenarios ending without a sampled teardown).
    scenarios::sample_smaps(&mut run);
    // P316 THP verification is also strictly post-timer; mismatches fail closed.
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let thp_config_json = match thp::config_json(arm, thp_baseline) {
        Ok(s) => s,
        Err(e) => thp_die(&e),
    };
    if let Some(s) = run.split {
        for (op, name) in ["alloc", "free"].iter().enumerate() {
            for (b, band) in ["<=256K", ">256K"].iter().enumerate() {
                let (t, n) = s[op][b];
                eprintln!(
                    "{name} {band}: n={n} total_ms={} ns_each={}",
                    t / 1_000_000,
                    t.checked_div(n).unwrap_or(0)
                );
            }
        }
    }
    let m = proc_memstat::snapshot();
    #[cfg(feature = "internals")]
    let seg_reserved = sefer_alloc::AllocCore::dbg_segments_reserved_total();
    #[cfg(feature = "internals")]
    let seg_released = sefer_alloc::AllocCore::dbg_segments_released_total();
    // P222 window deltas remain explicitly namespaced and do not replace the
    // legacy process-wide segment totals above.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    let p222_seg_reserved_delta = seg_reserved.saturating_sub(reserves_before_run);
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    let p222_seg_released_delta = seg_released.saturating_sub(releases_before_run);
    // Under `internals`: SeferAlloc's process-wide segment reserve / release
    // counts (the OS traffic; 0 for the other arms).
    #[cfg(feature = "internals")]
    let os = format!(
        ",\"seg_reserved\":{seg_reserved},\"seg_released\":{seg_released},\"config_conflicts\":{}",
        sefer_alloc::registry::config_conflicts_total()
    );
    #[cfg(not(feature = "internals"))]
    let os = String::new();
    // CF-1 config evidence (R26-4): preserve the legacy sefer_pool fields.
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    let pool_res = if matches!(arm, Arm::SeferPool) {
        SEFER_POOL.dbg_current_pool_cap()
    } else {
        0
    };
    #[cfg(not(all(feature = "internals", feature = "bench-internals")))]
    let pool_res = 0usize;
    let pool_req = POOL_N;
    // P222 evidence is a separate diagnostic namespace; read back this thread's
    // baseline SEFER pool independently of the legacy sefer_pool result above.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    let p222_pool_res = SEFER.dbg_current_pool_cap();
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "small-pool-adaptive"
    ))]
    let p222_adaptive_ceiling_resolved = SEFER.dbg_current_adaptive_pool_ceiling();
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "small-pool-adaptive"
    ))]
    let p222_adaptive_ceiling_req = if ADAPTIVE_OFF { 4 } else { 32 };
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "small-pool-adaptive")
    ))]
    let p222_adaptive_ceiling_req = 0;
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "small-pool-adaptive")
    ))]
    let p222_adaptive_ceiling_resolved = p222_pool_res;
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    let reuse_delta = SEFER
        .dbg_current_small_pool_reuses()
        .saturating_sub(_reuse_before);
    #[cfg(all(feature = "bench-internals", not(feature = "numa-aware")))]
    let (thp_res, thp_hinted) = if matches!(arm, Arm::SeferPool) {
        (
            sefer_alloc::alloc_core::AllocCore::dbg_huge_page_after_segments(),
            sefer_alloc::alloc_core::AllocCore::dbg_thp_hinted_small_segments(),
        )
    } else {
        (0, 0)
    };
    #[cfg(not(all(feature = "bench-internals", not(feature = "numa-aware"))))]
    let (thp_res, thp_hinted) = (0u64, 0u64);
    let os = format!(
            "{os},\"pool_req\":{pool_req},\"pool_res\":{pool_res},\"thp_req\":{THP_N},\"thp_res\":{thp_res},\"thp_hinted\":{thp_hinted}"
        );
    #[cfg(all(feature = "internals", feature = "bench-internals", feature = "alloc-decommit"))]
        let os = format!(
            "{os},\"p222_pool_req\":4,\"p222_pool_res\":{p222_pool_res},\"p222_adaptive_ceiling_req\":{p222_adaptive_ceiling_req},\"p222_adaptive_ceiling_resolved\":{p222_adaptive_ceiling_resolved}"
        );
    // Path activation of TH-1 (Linux): huge-page-backed bytes at the last
    // unified sample peak (`ANON_HUGE_PEAK` is only written by
    // `smaps::sample`, whose final call already happened after the timer) and
    // at the end of the run (separate terminal observation, not a peak).
    let os = format!(
        "{os},\"anon_huge_peak\":{},\"anon_huge_end\":{}",
        ANON_HUGE_PEAK.load(std::sync::atomic::Ordering::Relaxed),
        anon_huge_bytes()
    );
    let os = match run.seg.as_ref() {
        Some(m) => format!("{os}{}", m.json()),
        None => os,
    };
    // P316: the strict requested/resolved/process + conflicts + bytes JSON
    // is attached to EVERY run of the THP arms (other arms keep their exact
    // previous JSON shape — no new field).
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let os = if matches!(
        arm,
        Arm::SeferThp2
            | Arm::SeferThp4
            | Arm::SeferRm1
            | Arm::SeferRm4
            | Arm::SeferNoadv
            | Arm::SeferOff
            | Arm::SeferAuto2
            | Arm::SeferAuto4
            | Arm::SeferUsable8
    ) {
        format!("{os},\"thp_config\":{thp_config_json}")
    } else {
        os
    };
    let os = if matches!(
        arm,
        Arm::SeferRm1 | Arm::SeferRm4 | Arm::SeferNoadv | Arm::SeferOff
    ) {
        format!("{os},\"fresh_advice_telemetry\":{fresh_advice_json}")
    } else {
        os
    };
    // Task #358: ONLY the Auto arms append `auto_telemetry` (null without
    // `bench-internals`); `sefer_usable8` and every pre-existing arm keep
    // their exact previous JSON shape — no new field anywhere else.
    let os = if matches!(arm, Arm::SeferAuto2 | Arm::SeferAuto4) {
        format!("{os},\"auto_telemetry\":{auto_telemetry_json}")
    } else {
        os
    };
    let (user_ms, kernel_ms, faults) = cpu_and_faults();
    // Process CPU split and page faults at the end of the run (RET-1 / WG-1 fair axis).
    let os = format!("{os},\"user_ms\":{user_ms},\"kernel_ms\":{kernel_ms},\"faults\":{faults}");
    // Existing WILD-2 path-activation oracle remains on its original feature gate.
    #[cfg(feature = "bench-internals")]
    let os = format!(
        "{os},\"lane_second_chance\":{},\"tier1_hits\":{},\"tier1_misses\":{}",
        sefer_alloc::alloc_core::AllocCore::dbg_lane_second_chance_hits(),
        sefer_alloc::alloc_core::AllocCore::dbg_contains_base_tier1_hits(),
        sefer_alloc::alloc_core::AllocCore::dbg_contains_base_tier1_misses()
    );
    // Task #362: canonical/bank lookup mechanism diagnostics for this run.
    // Appended keys only, and only under `bench-internals` — every previous
    // JSON key and shape is preserved unchanged otherwise. Values are the
    // per-thread lookup snapshots and process-wide refill/discovery counters;
    // the latter are existing read-only counters, with no new increment sites.
    // `discovery_scans` is the B4_U31 discovery-sidecar scan count since process start;
    // `flush_canonical_calls` is a candidate-lookup count, not a flush-class call count
    // or blocks-flushed counter.
    #[cfg(feature = "bench-internals")]
    let os = format!(
        "{os},\"canonical_calls\":{},\"canonical_memo_misses\":{},\"canonical_own_cache_misses\":{},\"hash_find_fallback\":{},\"hash_find_bank_probe\":{},\"bank_find_calls\":{},\"bank_find_hits\":{},\"bank_chance\":{},\"refill_events\":{},\"discovery_scans\":{}",
        lookup_diag.canonical_calls,
        lookup_diag.memo_misses,
        lookup_diag.own_cache_misses,
        lookup_diag.hash_find_fallback,
        lookup_diag.hash_find_bank_probe,
        lookup_diag.bank_find_calls,
        lookup_diag.bank_find_hits,
        lookup_diag.bank_chance,
        sefer_alloc::alloc_core::AllocCore::dbg_s1_refill_events(),
        sefer_alloc::alloc_core::AllocCore::dbg_b4_u31_discovery_scans()
    );
    // Task #362: FLUSH-specific lookup diagnostics — DISTINCT keys (the
    // `flush_` prefix separates them from the mechanism-wide fields above,
    // which are preserved verbatim). Same per-thread per-run window, taken
    // after the timer stopped; covers only the magazine flush candidate
    // lookup, so `bank_find` break-even can be judged against the flush
    // candidate population it actually pertains to.
    #[cfg(feature = "bench-internals")]
    let os = format!(
        "{os},\"flush_canonical_calls\":{},\"flush_memo_misses\":{},\"flush_own_cache_misses\":{},\"flush_bank_probe_calls\":{},\"flush_bank_probe_hits\":{},\"flush_hash_find_bank_probe\":{},\"flush_hash_find_fallback\":{}",
        flush_lookup.canonical_calls,
        flush_lookup.memo_misses,
        flush_lookup.own_cache_misses,
        flush_lookup.bank_probe_calls,
        flush_lookup.bank_probe_hits,
        flush_lookup.hash_find_bank_probe,
        flush_lookup.hash_find_fallback
    );
    // Scope labels (appended keys only): the eight canonical_* / hash_* /
    // bank_* fields above are a PER-THREAD, PER-RUN window (thread_local
    // Cells, reset before / taken after the timed region), while
    // `refill_events` (`S1_REFILL_EVENTS`) and `discovery_scans`
    // (`B4_U31_DISCOVERY_SCANS`) are PROCESS-WIDE atomics accumulated since
    // process start (the judge runs exactly one scenario per process, so the
    // process-wide values coincide with this run's, but the scopes differ in
    // principle — label them so consumers don't mix them).
    #[cfg(feature = "bench-internals")]
    let os = format!(
        "{os},\"canonical_bank_diag_scope\":\"per_thread_per_run_window\",\"refill_discovery_scope\":\"process_wide_since_process_start\""
    );
    // WILD-1 (`WJ_PROF=1`): preserve base profiler output independently of P222.
    let os = match run.prof {
            Some(f) => format!(
                "{os},\"wall_ns\":{},\"prof\":{{\"burst_alloc\":[{},{}],\"burst_free\":[{},{}],\"large_alloc\":[{},{}],\"large_free\":[{},{}],\"large_realloc\":[{},{},{}],\"small_realloc\":[{},{},{}],\"teardown\":[{},{}]}}",
                wall_ns,
                f.burst_alloc.0,
                f.burst_alloc.1,
                f.burst_free.0,
                f.burst_free.1,
                f.large_alloc.0,
                f.large_alloc.1,
                f.large_free.0,
                f.large_free.1,
                f.large_realloc.0,
                f.large_realloc.1,
                f.large_realloc.2,
                f.small_realloc.0,
                f.small_realloc.1,
                f.small_realloc.2,
                f.teardown.0,
                f.teardown.1
            ),
            None => os,
        };
    #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-decommit"
        ))]
        let os = format!(
            "{os},\"p222_seg_reserved_delta\":{p222_seg_reserved_delta},\"p222_seg_released_delta\":{p222_seg_released_delta},\"p222_reuse_delta\":{reuse_delta},\"p222_pool_after_partial_shrink\":{partial_pool},\"p222_post_shrink_rss_kib\":{post_shrink_rss}"
        );
    // Append post-run diagnostic JSON, including strict large-cache config evidence.
    let os = format!("{os}{large_cache_json}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT elapsed_ns={wall_ns}");
    // Preserve the Option: a run with no RSS sample encodes JSON `null`,
    // not a fabricated 0 (which would silently satisfy the RSS limit).
    let peak_rss_json = m
        .peak_rss
        .map_or_else(|| "null".to_owned(), |v| v.to_string());
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT pool_req={pool_req}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT pool_res={pool_res}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_reuse_delta={reuse_delta}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_pool_req=4");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_pool_res={p222_pool_res}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_adaptive_ceiling_req={p222_adaptive_ceiling_req}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_adaptive_ceiling_resolved={p222_adaptive_ceiling_resolved}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_pool_after_partial_shrink={partial_pool}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_post_shrink_rss_kib={post_shrink_rss}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT seg_reserved={seg_reserved}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT seg_released={seg_released}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_seg_reserved_delta={p222_seg_reserved_delta}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_seg_released_delta={p222_seg_released_delta}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT user_ms={user_ms}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT kernel_ms={kernel_ms}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT faults={faults}");
    println!(
        "{{\"scenario\":\"{}\",\"arm\":\"{}\",\"seed\":{seed},\"scale\":{scale},\"ops\":{},\"ns_per_op\":{ns:.3},\"peak_rss\":{},\"end_rss\":{},\"checksum\":{},\"smaps_errors\":{},\"sampling_ns\":{sampling_in_timer_ns},\"ns_per_op_raw\":{ns_raw:.3}{os}}}",
        a[1],
        a[2],
        run.ops,
        peak_rss_json,
        m.rss,
        run.sum,
        run.smaps_errors
    );
    // P316: flush the best sampled smaps snapshot (timer already stopped);
    // no-op unless `G1_SMAPS_SNAPSHOT=1` (driver sets it on repetition 1 only).
    smaps::write_out();
    // RSS-limit safety gate only when a sample EXISTS: `None` must not map
    // to 0 and pass.
    if let Some(peak_rss) = m.peak_rss {
        if peak_rss > RSS_LIMIT {
            eprintln!("peak RSS {peak_rss} exceeds limit {RSS_LIMIT}");
            std::process::exit(2);
        }
    }
}
