//! P669/#674 (task): slow-path diagnostic counters under small-block churn.
//!
//! `p669_churn <cell> <stream>`; one headerless CSV line
//! `arm,cell,stream,workers,blocks,wall_ns,work_ns,claims,keeps`.
//! Cells: `short` (one worker, 1024 live small blocks, one wave),
//! `churn` (four workers per wave, 1024 live blocks each, 16 waves of fresh
//! workers), `control` and `pending` (one owner; 32 distinct Large blocks of
//! 5 MiB each taken on the owner and freed by a remote thread spawned before
//! the timed small loop for `pending`, after it for `control`). Streams 0/1/2
//! are three distinct deterministic size orders. `workers` is the count of
//! successful worker joins (asserted equal to the expected number); `blocks`
//! is `workers * per-worker blocks`; `work_ns` is the summed timed small
//! alloc/free time, `wall_ns` the whole spawn-through-join time across waves.
//!
//! Opt-in Linux-only diagnostic mode `p693 <stream> [native]` (#693,
//! callgrind): one scoped OS worker runs the exact `short` workload (1024
//! blocks) through `#[inline(never)]` `p693_*` phase wrappers, no clocks; one
//! headerless CSV line `p693,<arm>,<stream>,1,1024,<claims>`.
//!
//! `p693 0` (no `native`) is the PURE Callgrind pass: no extra counters and
//! no snapshots run in a clean build. `p693 0 native` is the SEPARATE native
//! strace pass: per-phase fault snapshots via `getrusage(RUSAGE_THREAD)`
//! (existing OS counters, no new allocator counters) wrap the phases in the
//! WORKER ONLY — allocation/cleanup after the worker returns is not measured.
//! Under `native`, after the header line, four rows
//! `faults,<phase>,<minor>,<major>` in phase order
//! `vec,alloc,free,drop` (deltas between before/after samples of the
//! corresponding phase). On a diagnostic Sefer build (`internals`
//! `bench-internals`; not on mi or clean arms) one further row
//! `paths,<primordial_blocks>,<primordial_bank_hits>,<refills>,<large_keep_passes>,<large_slot_inspections>`:
//! per-block primordial kind membership plus bank-slot probe hits (bank
//! membership / probe hit — NOT fast-lane completion) sampled after the
//! alloc fault sample and BEFORE the free fault baseline (blocks still held);
//! the slow-path counters (bump REFILL EVENTS — not all tier-1 misses — and
//! the heap's `ingress_keep` passes, and Large slot inspections of the
//! bounded drain before a refill) bracket only the alloc+free window, the
//! last read taken as late as possible inside the worker. Snapshot reads are
//! pure observers: no allocation, no heap binding, no writes.
//!
//! P693B (task #693) timed mode `p693b <stream>` (Linux-only): the exact
//! `short` workload (1024 blocks through the same `p693_*` phase wrappers),
//! once, inside ONE scoped worker, with per-phase minor-fault snapshots
//! (`getrusage(RUSAGE_THREAD)`, worker only) AND clocks: `wall_ns` is the
//! whole sample spawn-through-join, `thread_ns` the worker's alloc+free
//! loop (the P669 `work_ns` window). After the worker joins, the process
//! reports its end RSS (`VmRSS`) and peak RSS (`VmHWM`) from
//! `/proc/self/status` (read through a stack buffer: no allocation before
//! the measurement). One headerless data line
//! `p693b,<arm>,<stream>,1,1024,<wall_ns>,<thread_ns>,<minflt_vec>,
//! <minflt_alloc>,<minflt_free>,<minflt_drop>,<rss_end_kib>,<rss_peak_kib>`
//! followed by one MECHANISM line `mech,<arm>,<flavor>,<detail>` that
//! proves the labelled mechanism ran, read back from the allocator:
//! `mech,production,sefer,primordial_thp=off` /
//! `mech,production-thp,sefer,primordial_thp=on` (the process-wide
//! first-wins flag read via `SeferAlloc::primordial_thp_published()`,
//! asserted equal to the compiled-in cfg — the sample PANICS, i.e. fails,
//! on any mismatch) or `mech,mi,mimalloc,mi_version=<n>` (direct
//! `extern "C"` `mi_version()` > 0, asserted). One process per sample by
//! construction: the workflow spawns the binary once per sample.
//!
//! Three P693B arms, one binary built three ways: `production` (the
//! default arm, knob off), `production-thp` (`RUSTFLAGS="--cfg
//! p693b_primordial_thp"` — the SAME `Keep` policy with
//! `LargeCacheConfig::primordial_huge_page(true)` flipped on) and `mi`
//! (as above). All three arms run the identical worker above; only the
//! global allocator static differs, and the cfgs below are mutually
//! exclusive (never more than one static per build).
//!
//! Five process arms, one binary built five ways: `production`,
//! `production-fast`, `mi` (`RUSTFLAGS="--cfg rp2_mimalloc"`),
//! `diag-production` and `diag-production-fast` (add
//! `internals bench-internals`). On diagnostic builds `claims` is the
//! process-wide registry claim delta —
//! `HeapRegistry::dbg_registry_claim_sources().into_iter().sum::<u64>()
//! + HeapRegistry::dbg_registry_free_set_claims()` — bracketing all waves,
//! outside the timed small loop; `keeps` is the summed per-worker
//! `ingress_keep` pass delta (`GLOBAL.dbg_current_ingress_keep_passes()`
//! read before and after each worker's small loop). `short` and `churn`
//! assert `claims == workers`; `control`/`pending` report the actual claim
//! count without judging it. Clean builds report zeros: diagnostic builds
//! carry counter instrumentation, so their timings are not comparable and
//! they report zero `wall_ns`/`work_ns` instead.

use std::alloc::{GlobalAlloc, Layout};
use std::time::Instant;

/// The P664 measurement policy (task #664): the default `Keep` policy with
/// peak-retention OFF. `peak_retention_bytes(0)` resolves to zero steps, so
/// `peak_retention_on()` is false, the adaptive small pool limit is the bare
/// base ceiling, and the peak-retention early guard in
/// `update_adaptive_small_pool_target` never fires — the `adaptive_scan`
/// two-window assumption (first empty edge loops, later edges early-return)
/// then holds in the `production-fast` build too.
#[cfg(all(p664_measurement, feature = "production", not(rp2_mimalloc)))]
const P664_CONFIG: sefer_alloc::LargeCacheConfig =
    sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .peak_retention_bytes(0);

// P664's dedicated measurement build installs the policy singleton; the
// ordinary #669 arms keep the default constructor.
#[cfg(all(p664_measurement, feature = "production", not(rp2_mimalloc)))]
static GLOBAL: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(P664_CONFIG);
#[cfg(not(any(
    rp2_mimalloc,
    p693b_primordial_thp,
    all(p664_measurement, feature = "production")
)))]
#[cfg_attr(not(p664_measurement), global_allocator)]
static GLOBAL: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
/// P693B (task #693) measurement arm: the SAME `Keep` policy as the
/// default arm with the single opt-in knob flipped
/// (`LargeCacheConfig::primordial_huge_page(true)`), selected by
/// `--cfg p693b_primordial_thp`. Mutually exclusive with the two statics
/// above by cfg; requires `alloc-decommit` (the knob's own gate).
#[cfg(all(
    p693b_primordial_thp,
    feature = "alloc-decommit",
    not(rp2_mimalloc),
    not(p664_measurement)
))]
#[cfg_attr(not(p664_measurement), global_allocator)]
static GLOBAL: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(
    sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .primordial_huge_page(true),
);
#[cfg(rp2_mimalloc)]
#[cfg_attr(not(p664_measurement), global_allocator)]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

#[cfg(all(
    p664_measurement,
    feature = "production",
    feature = "internals",
    feature = "bench-internals",
    not(rp2_mimalloc),
    target_os = "windows"
))]
#[path = "p669_churn/exit.rs"]
mod exit;
#[cfg(all(
    p664_measurement,
    feature = "production",
    feature = "internals",
    feature = "bench-internals",
    not(rp2_mimalloc)
))]
#[path = "p669_churn/p664.rs"]
mod p664;

#[cfg(all(
    p664_measurement,
    feature = "production",
    feature = "internals",
    feature = "bench-internals",
    not(rp2_mimalloc),
    target_os = "linux"
))]
#[path = "p669_churn/pools.rs"]
mod pools;

#[cfg(target_os = "linux")]
#[path = "p669_churn/native.rs"]
mod native;

#[cfg(target_os = "linux")]
#[path = "p669_churn/p693b.rs"]
mod p693b;

const LIVE_SHORT: usize = 1024;
const LIVE_OWNER: usize = 16384;
const CHURN_WORKERS: usize = 4;
const WAVES_CHURN: usize = 16;
const LARGE: usize = 5 << 20;
const LARGE_COUNT: usize = 32;

/// Process-wide total successful registry claims on a diagnostic build;
/// clean builds read 0.
#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-global",
    not(rp2_mimalloc)
))]
fn claim_counter() -> u64 {
    use sefer_alloc::registry::HeapRegistry;
    HeapRegistry::dbg_registry_claim_sources()
        .into_iter()
        .sum::<u64>()
        + HeapRegistry::dbg_registry_free_set_claims()
}

#[cfg(not(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-global",
    not(rp2_mimalloc)
)))]
fn claim_counter() -> u64 {
    0
}

/// The calling worker's own heap `ingress_keep` pass count on a diagnostic
/// build; clean builds read 0.
#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-global",
    not(rp2_mimalloc)
))]
fn ingress_keeps() -> u64 {
    // The caller owns a bound heap by the time this runs (blocks were taken).
    GLOBAL
        .dbg_current_ingress_keep_passes()
        .expect("bound owner heap")
}

#[cfg(not(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-global",
    not(rp2_mimalloc)
)))]
fn ingress_keeps() -> u64 {
    0
}

fn arm() -> &'static str {
    if cfg!(rp2_mimalloc) {
        "mi"
    } else if cfg!(feature = "production-fast") {
        if cfg!(feature = "bench-internals") {
            "diag-production-fast"
        } else {
            "production-fast"
        }
    } else if cfg!(feature = "bench-internals") {
        "diag-production"
    } else {
        "production"
    }
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 8).expect("valid layout")
}

/// A live block; address 0 is an empty place.
type Block = (usize, usize);

fn take(size: usize) -> Block {
    // SAFETY: nonzero size.
    let p = unsafe { GLOBAL.alloc(layout(size)) };
    assert!(!p.is_null());
    // SAFETY: first and last byte of the new block.
    unsafe {
        p.write_volatile(1);
        p.add(size - 1).write_volatile(1);
    }
    (p.expose_provenance(), size)
}

fn give(b: Block) {
    let p = core::ptr::with_exposed_provenance_mut::<u8>(b.0);
    // SAFETY: a live block of this size, freed once.
    unsafe {
        let _ = p.read_volatile();
        GLOBAL.dealloc(p, layout(b.1));
    }
}

/// Stream-deterministic small size in 1-2 KiB; the three streams order the
/// 129 distinct sizes differently.
fn size(i: usize, stream: usize) -> usize {
    let step = match stream {
        0 => i % 129,
        1 => 128 - (i % 129),
        _ => (i ^ (i >> 7).wrapping_mul(0x9E37_79B9)) % 129,
    };
    (1 << 10) + step * 8
}

/// One timed small-window run. For the owner cells a Large batch is taken
/// here and freed by a fresh remote thread — before the timed small loop for
/// `pending` (the Large batch ingress sits on this heap while the loop
/// churns), after it for `control`. Returns `(work_ns, keeps)`: the timed
/// small alloc/free time and the worker's own `ingress_keep` pass delta
/// across the loop.
fn worker(cell: &str, stream: usize) -> (u64, u64) {
    let count = if cell == "control" || cell == "pending" {
        LIVE_OWNER
    } else {
        LIVE_SHORT
    };
    let mut v: Vec<Block> = Vec::with_capacity(count);
    let large = if cell == "control" || cell == "pending" {
        Some(std::array::from_fn::<_, LARGE_COUNT, _>(|_| take(LARGE)))
    } else {
        None
    };
    if cell == "pending" {
        let large = large.expect("Large block");
        std::thread::spawn(move || large.into_iter().for_each(give))
            .join()
            .expect("remote thread");
    }
    let before = ingress_keeps();
    let start = Instant::now();
    for i in 0..count {
        v.push(take(size(i, stream)));
    }
    for b in v.drain(..) {
        give(b);
    }
    let work = start.elapsed().as_nanos() as u64;
    let keeps = ingress_keeps() - before;
    if cell == "control" {
        let large = large.expect("Large block");
        std::thread::spawn(move || large.into_iter().for_each(give))
            .join()
            .expect("remote thread");
    }
    (work, keeps)
}

#[cfg(target_os = "linux")]
#[inline(never)]
fn p693_worker_vec() -> Vec<Block> {
    Vec::with_capacity(LIVE_SHORT)
}

#[cfg(target_os = "linux")]
#[inline(never)]
fn p693_take_block(stream: usize, i: usize) -> Block {
    take(size(i, stream))
}

#[cfg(target_os = "linux")]
#[inline(never)]
fn p693_give_block(b: Block) {
    give(b)
}

#[cfg(target_os = "linux")]
#[inline(never)]
fn p693_drop_vec(v: Vec<Block>) {
    drop(v)
}

#[cfg(target_os = "linux")]
#[inline(never)]
fn p693_alloc_all(stream: usize, v: &mut Vec<Block>) {
    for i in 0..LIVE_SHORT {
        v.push(p693_take_block(stream, i));
    }
}

#[cfg(target_os = "linux")]
#[inline(never)]
fn p693_free_all(v: &mut Vec<Block>) {
    for b in v.drain(..) {
        p693_give_block(b);
    }
}

/// One native phase delta: take the post snapshot and diff it against the
/// caller's pre snapshot; `(0, 0)` when native is off (never printed then).
#[cfg(target_os = "linux")]
fn p693_phase_faults(pre: Option<native::FaultSnap>) -> (u64, u64) {
    match pre {
        Some(pre) => {
            let post = native::snapshot();
            pre.delta(post)
        }
        None => (0, 0),
    }
}

/// The native-pass worker: runs the exact `short` phases with per-phase
/// fault snapshots INSIDE the worker thread (`getrusage(RUSAGE_THREAD)`, an
/// existing OS counter — no new allocator counter), so allocation/cleanup
/// after the worker returns is NOT measured. Returns the four
/// `(minor, major)` deltas in phase order `vec,alloc,free,drop`, plus — on a
/// diagnostic Sefer build only — the primordial-path tuple
/// `(primordial_blocks, primordial_bank_hits, refill_events,
/// ingress_keep_passes)`: block membership/probe hits sampled while the
/// blocks are still held (after the alloc fault sample, before the free
/// fault baseline); the slow-path counters bracket only the alloc+free
/// window, the last read taken as late as possible inside the worker. The
/// refill figure is a documented bump REFILL EVENT count, not all tier-1
/// misses; the bank figure is bank membership / probe hit, NOT fast-lane
/// completion. All snapshot reads are pure observers: no allocation, no heap
/// binding, no writes.
/// `(primordial blocks, bank hits, refill events, Keep passes, slot inspections)`.
#[cfg(target_os = "linux")]
type PathCounts = (u64, u64, u64, u64, u64);

#[cfg(target_os = "linux")]
fn p693_worker(stream: usize, native_on: bool) -> ([(u64, u64); 4], Option<PathCounts>) {
    let snap = || native_on.then(native::snapshot);
    let paths_on = native::PATHS_AVAILABLE && native_on;
    let pre_vec = snap();
    let mut v = p693_worker_vec();
    let vec = p693_phase_faults(pre_vec);
    let cpre = paths_on.then(native::counters);
    let pre_alloc = snap();
    p693_alloc_all(stream, &mut v);
    let alloc = p693_phase_faults(pre_alloc);
    // Primordial membership BEFORE any frees (blocks still held), read-only
    // and allocation-free; the free fault baseline is taken after it so the
    // snapshot cannot pollute the free phase's own faults.
    let primordial = paths_on.then(|| native::primordial_of(&v));
    let pre_free = snap();
    p693_free_all(&mut v);
    let free = p693_phase_faults(pre_free);
    let cpost = paths_on.then(native::counters);
    let paths = primordial
        .zip(cpre.zip(cpost))
        .map(|((blocks, bank), (pre, post))| {
            let ((refill_pre, keep_pre, seen_pre), (refill_post, keep_post, seen_post)) =
                (pre, post);
            (
                blocks,
                bank,
                refill_post
                    .checked_sub(refill_pre)
                    .expect("refill events decreased"),
                keep_post
                    .checked_sub(keep_pre)
                    .expect("keep passes decreased"),
                seen_post
                    .checked_sub(seen_pre)
                    .expect("slot inspections decreased"),
            )
        });
    let pre_drop = native_on.then(native::snapshot);
    p693_drop_vec(v);
    let drop = p693_phase_faults(pre_drop);
    ([vec, alloc, free, drop], paths)
}

fn main() {
    let mut args = std::env::args().skip(1);
    let cell = args
        .next()
        .expect("cell: short|churn|control|pending|p664|p693|p693b");
    #[cfg(p664_measurement)]
    {
        assert_eq!(cell, "p664", "p664_measurement accepts only the p664 mode");
        assert!(
            cfg!(any(target_os = "windows", target_os = "linux")),
            "P664 supports only Windows and Linux"
        );
    }
    if cell == "p664" {
        #[cfg(all(
            p664_measurement,
            feature = "production",
            feature = "internals",
            feature = "bench-internals",
            not(rp2_mimalloc)
        ))]
        {
            let rep: usize = args.next().expect("rep: 1..5").parse().expect("number");
            assert!((1..=5).contains(&rep));
            assert!(args.next().is_none(), "unexpected argument");
            p664::run(rep);
            #[cfg(target_os = "windows")]
            exit::run(rep);
            #[cfg(target_os = "linux")]
            pools::run(rep);
            return;
        }
        #[cfg(not(all(
            p664_measurement,
            feature = "production",
            feature = "internals",
            feature = "bench-internals",
            not(rp2_mimalloc)
        )))]
        panic!("p664 requires --cfg p664_measurement, features production internals bench-internals, and no mimalloc");
    }
    let stream: usize = args
        .next()
        .expect("stream: 0|1|2")
        .parse()
        .expect("a number");
    if cell == "p693" {
        assert!((0..3).contains(&stream), "stream: 0|1|2");
        if !cfg!(target_os = "linux") {
            panic!("p693 is Linux-only");
        }
        let native_on = match args.next().as_deref() {
            None => false,
            Some("native") => true,
            Some(other) => panic!("unexpected argument: {other} (optional `native`)"),
        };
        #[cfg(target_os = "linux")]
        {
            assert!(args.next().is_none(), "unexpected argument");
            let claims_before = claim_counter();
            let mut workers = 0u64;
            let mut phases = [(0u64, 0u64); 4];
            let mut paths = None;
            std::thread::scope(|s| {
                let h = s.spawn(move || p693_worker(stream, native_on));
                let (p, pa) = h.join().expect("worker thread");
                phases = p;
                paths = pa;
                workers += 1;
            });
            assert_eq!(workers, 1, "successful worker joins");
            let claims = claim_counter() - claims_before;
            if cfg!(all(
                feature = "bench-internals",
                feature = "internals",
                not(rp2_mimalloc)
            )) {
                assert_eq!(claims, 1, "registry claims must match the single worker");
            }
            println!("p693,{},{stream},1,{LIVE_SHORT},{claims}", arm());
            if native_on {
                for (name, (minor, major)) in
                    ["vec", "alloc", "free", "drop"].into_iter().zip(phases)
                {
                    println!("faults,{name},{minor},{major}");
                }
                if let Some((primordial_blocks, bank_hits, refills, keeps, seen)) = paths {
                    println!("paths,{primordial_blocks},{bank_hits},{refills},{keeps},{seen}");
                }
            }
            return;
        }
        #[cfg(not(target_os = "linux"))]
        {
            let _ = native_on;
            unreachable!("p693 asserts Linux above");
        }
    }
    if cell == "p693b" {
        assert!((0..3).contains(&stream), "stream: 0|1|2");
        if !cfg!(target_os = "linux") {
            panic!("p693b is Linux-only");
        }
        assert!(args.next().is_none(), "unexpected argument");
        #[cfg(target_os = "linux")]
        p693b::run(stream);
        return;
    }
    assert!(["short", "churn", "control", "pending"].contains(&cell.as_str()));
    assert!((0..3).contains(&stream));
    let (waves, per_wave, count) = if cell == "churn" {
        (WAVES_CHURN, CHURN_WORKERS, LIVE_SHORT)
    } else {
        (
            1,
            1,
            if cell == "short" {
                LIVE_SHORT
            } else {
                LIVE_OWNER
            },
        )
    };
    let expected_workers = (waves * per_wave) as u64;
    let claims_before = claim_counter();
    let (mut work, mut keeps, mut workers) = (0u64, 0u64, 0u64);
    let wall = Instant::now();
    for _ in 0..waves {
        std::thread::scope(|s| {
            let handles: Vec<_> = (0..per_wave)
                .map(|_| {
                    let cell = cell.as_str();
                    s.spawn(move || worker(cell, stream))
                })
                .collect();
            for h in handles {
                let (w, k) = h.join().expect("worker thread");
                workers += 1;
                work += w;
                keeps += k;
            }
        });
    }
    let mut wall_ns = wall.elapsed().as_nanos() as u64;
    let claims = claim_counter() - claims_before;
    assert_eq!(workers, expected_workers, "successful worker joins");
    // Diagnostic builds carry counter instrumentation; their timings are not
    // comparable, so they report zeros instead.
    if arm().starts_with("diag-") {
        wall_ns = 0;
        work = 0;
    }
    if arm().starts_with("diag-") && matches!(cell.as_str(), "short" | "churn") {
        // Every worker takes a fresh heap lease; no extra claims expected.
        // Timed (clean) rows report claims 0, so no assertion there.
        assert_eq!(claims, workers, "registry claims must match workers");
    }
    let blocks = workers * count as u64;
    println!(
        "{},{},{},{},{},{},{},{},{}",
        arm(),
        cell,
        stream,
        workers,
        blocks,
        wall_ns,
        work,
        claims,
        keeps,
    );
}
