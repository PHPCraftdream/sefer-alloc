use std::alloc::{GlobalAlloc, Layout, System};
use std::time::Instant;

// P316 `sefer_thp2` / `sefer_thp4` runtime arms (see thp.rs): compiled ONLY under `all(internals,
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

#[derive(Clone, Copy)]
enum Arm {
    Sefer,
    SeferPool,
    /// P316: `sefer` config + Large-THP Always @ 2 MiB.
    SeferThp2,
    /// P316: `sefer` config + Large-THP Always @ 4 MiB.
    SeferThp4,
    Mi,
    Sys,
}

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
            Arm::SeferThp2 => thp::SEFER_THP2.alloc(l),
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                feature = "numa-aware"
            ))]
            Arm::SeferThp2 => unreachable!("thp arm rejected before workload"),
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferThp4 => thp::SEFER_THP4.alloc(l),
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                feature = "numa-aware"
            ))]
            Arm::SeferThp4 => unreachable!("thp arm rejected before workload"),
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
            Arm::SeferThp2 => thp::SEFER_THP2.dealloc(p, l),
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                feature = "numa-aware"
            ))]
            Arm::SeferThp2 => unreachable!("thp arm rejected before workload"),
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferThp4 => thp::SEFER_THP4.dealloc(p, l),
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                feature = "numa-aware"
            ))]
            Arm::SeferThp4 => unreachable!("thp arm rejected before workload"),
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
            Arm::SeferThp2 => thp::SEFER_THP2.realloc(p, l, new),
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                feature = "numa-aware"
            ))]
            Arm::SeferThp2 => unreachable!("thp arm rejected before workload"),
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferThp4 => thp::SEFER_THP4.realloc(p, l, new),
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                feature = "numa-aware"
            ))]
            Arm::SeferThp4 => unreachable!("thp arm rejected before workload"),
            Arm::Mi => MI.realloc(p, l, new),
            Arm::Sys => System.realloc(p, l, new),
        }
    }
}

struct Rng(u64);

impl Rng {
    fn next(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.0 = x;
        x.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }
    fn below(&mut self, n: usize) -> usize {
        (((self.next() >> 32) * n as u64) >> 32) as usize
    }
    /// Log-uniform in `[lo, hi]`.
    fn log_size(&mut self, lo: usize, hi: usize) -> usize {
        let (a, b) = ((lo as f64).ln(), (hi as f64).ln());
        let u = (self.next() >> 11) as f64 / (1u64 << 53) as f64;
        ((a + (b - a) * u).exp() as usize).clamp(lo, hi)
    }
}

/// Heavy tail: 70 % 8..256 B, 20 % 256 B..32 KiB, 9 % 32 KiB..1 MiB, 1 % 1..4 MiB.
fn wild_size(r: &mut Rng) -> usize {
    match r.below(100) {
        0..=69 => r.log_size(8, 256),
        70..=89 => r.log_size(256, 32 << 10),
        90..=98 => r.log_size(32 << 10, 1 << 20),
        _ => r.log_size(1 << 20, 4 << 20),
    }
}

fn phase_size(r: &mut Rng, phase: usize) -> usize {
    match phase % 3 {
        0 => r.log_size(8, 64),
        1 => r.log_size(1 << 10, 16 << 10),
        _ => r.log_size(64 << 10, 1 << 20),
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
    /// Wall time spent inside the `/proc/self/smaps` sampler call sites so far (harness cost, subtracted from the timed region).
    sampling_ns: u128,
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

fn sample_smaps(run: &mut Run) {
    let t = Instant::now();
    if smaps::sample() {
        run.smaps_errors += 1;
    }
    run.sampling_ns += t.elapsed().as_nanos();
}

fn grow_fixed(run: &mut Run, size: usize, target: f64) {
    let n = (target / size as f64) as usize;
    let mut v = Vec::with_capacity(n);
    for _ in 0..n {
        v.push(run.alloc(size));
    }
    // AO-1 path-activation oracle (`WJ_ORDER=1`, off in timed runs): the share of consecutive allocations whose address step is `+size`.
    if std::env::var_os("WJ_ORDER").is_some() {
        let up = v
            .windows(2)
            .filter(|w| w[1] as usize == w[0] as usize + size)
            .count();
        eprintln!(
            "order: {up} of {} steps are +{size} B",
            v.len().saturating_sub(1)
        );
    }
    // P316: unified sample at the grow/fill peak (live maximum of the phase); `smaps::sample` also updates `ANON_HUGE_PEAK` from the same observed value.
    sample_smaps(run);
    for p in v {
        run.free(p, size);
    }
}

fn shuffle<T>(r: &mut Rng, v: &mut [T]) {
    for i in (1..v.len()).rev() {
        v.swap(i, r.below(i + 1));
    }
}

fn grow_mix(run: &mut Run, r: &mut Rng, target: f64, v: &mut Blocks) {
    while (run.live as f64) < target {
        let s = r.log_size(16, 4096);
        v.push((run.alloc(s), s));
    }
}

fn free_all(run: &mut Run, v: Blocks) {
    // P316: unified sample at the live peak (before any free of the teardown); `smaps::sample` also updates `ANON_HUGE_PEAK`.
    sample_smaps(run);
    let t = run.prof.is_some().then(Instant::now);
    run.teardown = true;
    let n = v.len() as u64;
    for (p, s) in v {
        run.free(p, s);
    }
    run.teardown = false;
    if let (Some(f), Some(t)) = (run.prof.as_mut(), t) {
        f.teardown.0 += t.elapsed().as_nanos() as u64;
        f.teardown.1 += n;
    }
}

fn wild(run: &mut Run, r: &mut Rng, scale: f64, phased: bool) {
    let slots = 50_000usize;
    let ops = (1_000_000.0 * scale) as usize;
    let cap = (WILD_CAP * scale) as usize;
    let mut v: Blocks = vec![(core::ptr::null_mut(), 0); slots];
    for i in 0..ops {
        let phase = i / 100_000;
        // P316: sample at workload phase boundaries (every 100k ops) — a sampled AnonHugePages peak, never per-op (see the smaps module docs).
        if i % 100_000 == 0 {
            sample_smaps(run);
        }
        let size = |r: &mut Rng| {
            if phased {
                phase_size(r, phase)
            } else {
                wild_size(r)
            }
        };
        let k = r.below(slots);
        let op = if run.live > cap { 70 } else { r.below(100) };
        match op {
            0..=44 => {
                if !v[k].0.is_null() {
                    run.free(v[k].0, v[k].1);
                }
                let s = size(r);
                v[k] = (run.alloc(s), s);
            }
            45..=64 => {
                if v[k].0.is_null() {
                    let s = size(r);
                    v[k] = (run.alloc(s), s);
                }
            }
            65..=84 => {
                if !v[k].0.is_null() {
                    run.free(v[k].0, v[k].1);
                    v[k] = (core::ptr::null_mut(), 0);
                }
            }
            85..=94 => {
                if !v[k].0.is_null() {
                    let s = size(r);
                    v[k] = (run.realloc(v[k].0, v[k].1, s), s);
                }
            }
            _ => burst(run, r),
        }
    }
    free_all(run, v.into_iter().filter(|b| !b.0.is_null()).collect());
}

/// One LIFO burst of `wild`: 1..1000 blocks of 8..128 B (log-uniform), allocated, then
/// freed in reverse. `WJ_PROF` times the two phases as units.
fn burst(run: &mut Run, r: &mut Rng) {
    let n = 1 + r.below(1000);
    let mut b = Vec::with_capacity(n);
    let t0 = run.prof.is_some().then(Instant::now);
    for _ in 0..n {
        let s = r.log_size(8, 128);
        b.push((run.alloc(s), s));
    }
    let t1 = run.prof.is_some().then(Instant::now);
    while let Some((p, s)) = b.pop() {
        run.free(p, s);
    }
    if let (Some(f), Some(t0), Some(t1)) = (run.prof.as_mut(), t0, t1) {
        f.burst_alloc.0 += (t1 - t0).as_nanos() as u64;
        f.burst_alloc.1 += n as u64;
        f.burst_free.0 += t1.elapsed().as_nanos() as u64;
        f.burst_free.1 += n as u64;
    }
}

pub(super) fn run_main() {
    let a: Vec<String> = std::env::args().collect();
    assert!(
        a.len() >= 4,
        "usage: g1_wild_judge <scenario> <sefer|sefer_pool|mi|sys> <seed> [scale]"
    );
    let arm = match a[2].as_str() {
        "sefer" => Arm::Sefer,
        "sefer_pool" => Arm::SeferPool,
        "mi" => Arm::Mi,
        "sys" => Arm::Sys,
        // P316: the THP runtime arms exist only under all(internals, alloc-decommit, not(numa-aware));
        // any other feature combination — including `--all-features`, which enables `numa-aware` —
        // must refuse EXPLICITLY with code 2 BEFORE any workload allocation (no fallback, no unverified run).
        "sefer_thp2" | "sefer_thp4" if !THP_ARMS_AVAILABLE => thp_die(
            "arm sefer_thp2/sefer_thp4 requires internals + alloc-decommit and not numa-aware",
        ),
        "sefer_thp2" => Arm::SeferThp2,
        "sefer_thp4" => Arm::SeferThp4,
        x => panic!("unknown arm {x}"),
    };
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
    let mut r = Rng(seed | 1);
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
        sampling_ns: 0,
    };
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    let _reuse_before = match arm {
        Arm::Sefer => SEFER.dbg_current_small_pool_reuses(),
        _ => 0,
    };
    #[cfg(not(all(feature = "internals", feature = "bench-internals")))]
    let _reuse_before = 0u64;
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    let reserves_before_run = sefer_alloc::AllocCore::dbg_segments_reserved_total();
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    let releases_before_run = sefer_alloc::AllocCore::dbg_segments_released_total();
    #[cfg(not(all(feature = "internals", feature = "bench-internals")))]
    let (_reserves_before_run, _releases_before_run) = (0u64, 0u64);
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
    let t = Instant::now();
    match a[1].as_str() {
        "grow64" => grow_fixed(&mut run, 64, GIB * scale),
        "grow1k" => grow_fixed(&mut run, 1024, GIB * scale),
        "growmix" => {
            let mut v = Vec::new();
            grow_mix(&mut run, &mut r, GIB * scale, &mut v);
            shuffle(&mut r, &mut v);
            free_all(&mut run, v);
        }
        "regrow" => {
            let half = GIB * scale / 2.0;
            let mut v = Vec::new();
            grow_mix(&mut run, &mut r, half, &mut v);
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
            grow_mix(&mut run, &mut r, half, &mut keep);
            free_all(&mut run, keep);
        }
        "large" => {
            let mut v = Vec::new();
            while (run.live as f64) < GIB * scale {
                let s = r.log_size(64 << 10, 32 << 20);
                v.push((run.alloc(s), s));
            }
            sample_smaps(&mut run);
            for k in 0..(5_000.0 * scale) as usize {
                // P316: sample every 1000 replacements of the large wave.
                if k % 1000 == 0 {
                    sample_smaps(&mut run);
                }
                let k2 = r.below(v.len());
                run.free(v[k2].0, v[k2].1);
                let s = r.log_size(64 << 10, 32 << 20);
                v[k2] = (run.alloc(s), s);
            }
            free_all(&mut run, v);
        }
        "burst" => {
            for _ in 0..(6_000.0 * scale) as usize {
                burst(&mut run, &mut r);
            }
        }
        "wild" => wild(&mut run, &mut r, scale, false),
        "phase" => wild(&mut run, &mut r, scale, true),
        x => panic!("unknown scenario {x}"),
    }
    // Stop the timer immediately after the scenario workload, BEFORE any THP
    // readback/verification or diagnostics, so `wall_ns` measures only the
    // measured region.
    let wall_ns = t.elapsed().as_nanos();
    // The sampler reads /proc/self/smaps, whose cost depends on how the allocator's memory is mapped (4 KiB PTEs against huge
    // PMDs), so it is NOT a uniform bias across arms: it is harness time and is excluded from `ns_per_op` (`ns_per_op_raw` keeps it).
    let sampling_in_timer_ns = run.sampling_ns;
    // P316: one final sample AFTER the timer stops (the end state can be the
    // peak, e.g. scenarios whose teardown is only the `free_all` above already
    // sampled; this covers scenarios ending without a sampled teardown).
    sample_smaps(&mut run);
    // P316 THP verification — strictly OUTSIDE the timed region (the timer
    // already stopped above): any requested != resolved, process !=
    // resolved or nonzero conflict delta dies with exit code 2 BEFORE any
    // JSON output.
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let thp_config_json = match arm {
        Arm::SeferThp2 => match thp::verify_and_json(&thp::THP2_CONFIG, 2 << 20, thp_baseline) {
            Ok(s) => s,
            Err(e) => thp_die(&e),
        },
        Arm::SeferThp4 => match thp::verify_and_json(&thp::THP4_CONFIG, 4 << 20, thp_baseline) {
            Ok(s) => s,
            Err(e) => thp_die(&e),
        },
        _ => String::new(),
    };
    let ns_raw = wall_ns as f64 / run.ops as f64;
    let ns = wall_ns.saturating_sub(sampling_in_timer_ns) as f64 / run.ops as f64;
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
    let os = if matches!(arm, Arm::SeferThp2 | Arm::SeferThp4) {
        format!("{os},\"thp_config\":{thp_config_json}")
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
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT elapsed_ns={wall_ns}");
    let peak_rss = m.peak_rss.unwrap_or(0);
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
        peak_rss,
        m.rss,
        run.sum,
        run.smaps_errors
    );
    // P316: flush the best sampled smaps snapshot (timer already stopped);
    // no-op unless `G1_SMAPS_SNAPSHOT=1` (driver sets it on repetition 1 only).
    smaps::write_out();
    if peak_rss > RSS_LIMIT {
        eprintln!("peak RSS {peak_rss} exceeds limit {RSS_LIMIT}");
        std::process::exit(2);
    }
}
