#![allow(deprecated)]
//! Phase 7a — sharded write-scaling benches (criterion).
//!
//! Compares write throughput of `ShardedRegion<T>` (thread-local shard binding,
//! zero new `unsafe`) against the two lock-serialised baselines:
//!
//! - `SyncRegion<T>` — `RwLock<Region<T>>`, the trusted concurrent default.
//! - `Arc<Mutex<Region<T>>>` — the coarse-grained lock baseline.
//!
//! across thread counts 1, 2, 4. The expectation (per `docs/PLAN.md` 7a): write
//! throughput RISES with thread count for `ShardedRegion` (writers in different
//! shards never meet on a lock), while the two baselines serialise on one lock
//! and roughly flat-line (or degrade from contention overhead).
//!
//! This is a SHORT scenario per the short-scenario policy: `sample_size(10)`
//! and short warm/measurement times so the whole suite finishes in a few
//! seconds. Numbers are rough; the relative SCALING (does ShardedRegion rise
//! with threads?) is what matters. The honest verdict will land in
//! `docs/BENCHMARKS.md`.

#![cfg(feature = "experimental")]
// Benches are not shipped code. Pedantic lints that flag intentional patterns
// here (fixed-N truncation casts, criterion closure formatting) are allowed at
// the file level, mirroring `benches/locality.rs`.
// The library itself stays fully pedantic-clean.
#![allow(
    clippy::cast_possible_truncation,
    clippy::needless_pass_by_value,
    clippy::semicolon_if_nothing_returned
)]

use std::hint::black_box;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::mpsc::sync_channel;
use std::sync::{Arc, Mutex};
use std::thread::scope;
use std::time::{Duration, Instant};

use criterion::{criterion_group, criterion_main, Criterion};
use sefer_alloc::{Region, ShardedRegion, SyncRegion};

/// Inserts per thread per bench iteration. Modest so a single iter is fast and
/// criterion can take many samples; large enough that lock contention (not
/// thread spawn) dominates the measurement.
const INSERTS_PER_THREAD: usize = 4_000;

/// The thread counts to sweep.
const THREAD_COUNTS: &[usize] = &[1, 2, 4];

/// `ShardedRegion` write throughput: each thread inserts into its own
/// thread-local shard, so writers in different shards never contend.
fn bench_sharded_writes(c: &mut Criterion) {
    let mut group = c.benchmark_group("sharded_write");
    group.sample_size(10);
    group.warm_up_time(Duration::from_millis(150));
    group.measurement_time(Duration::from_millis(600));

    for &threads in THREAD_COUNTS {
        let label = format!("ShardedRegion/threads={threads}");
        group.bench_function(&label, |b| {
            b.iter(|| {
                // One shard per thread (the 7a sweet spot for a bounded pool).
                let region = Arc::new(ShardedRegion::<u64>::with_shards(
                    threads,
                    INSERTS_PER_THREAD,
                ));
                scope(|s| {
                    for _ in 0..threads {
                        let region = Arc::clone(&region);
                        s.spawn(move || {
                            for v in 0..u64::try_from(INSERTS_PER_THREAD).unwrap() {
                                // Insert may return Err only if the shard is full;
                                // sized to fit, so it won't here.
                                let _ = black_box(region.insert(v));
                            }
                        });
                    }
                });
                black_box(region);
            });
        });
    }

    group.finish();
}

/// `SyncRegion` baseline: every writer takes the `RwLock` write guard, so
/// writers fully serialise regardless of thread count.
fn bench_sync_region_writes(c: &mut Criterion) {
    let mut group = c.benchmark_group("sharded_write");
    group.sample_size(10);
    group.warm_up_time(Duration::from_millis(150));
    group.measurement_time(Duration::from_millis(600));

    for &threads in THREAD_COUNTS {
        let label = format!("SyncRegion/threads={threads}");
        group.bench_function(&label, |b| {
            b.iter(|| {
                let region = Arc::new(SyncRegion::<u64>::with_capacity(
                    INSERTS_PER_THREAD * threads,
                ));
                scope(|s| {
                    for _ in 0..threads {
                        let region = Arc::clone(&region);
                        s.spawn(move || {
                            for v in 0..u64::try_from(INSERTS_PER_THREAD).unwrap() {
                                let _ = black_box(region.insert(v));
                            }
                        });
                    }
                });
                black_box(region);
            });
        });
    }

    group.finish();
}

/// `Arc<Mutex<Region<T>>>` baseline: the coarse-grained lock. Writers fully
/// serialise (one mutex for the whole region), like `SyncRegion` but without
/// the `RwLock`'s read/write distinction.
fn bench_mutex_region_writes(c: &mut Criterion) {
    let mut group = c.benchmark_group("sharded_write");
    group.sample_size(10);
    group.warm_up_time(Duration::from_millis(150));
    group.measurement_time(Duration::from_millis(600));

    for &threads in THREAD_COUNTS {
        let label = format!("Arc<Mutex<Region>>/threads={threads}");
        group.bench_function(&label, |b| {
            b.iter(|| {
                let region = Arc::new(Mutex::new(Region::<u64>::with_capacity(
                    INSERTS_PER_THREAD * threads,
                )));
                scope(|s| {
                    for _ in 0..threads {
                        let region = Arc::clone(&region);
                        s.spawn(move || {
                            for v in 0..u64::try_from(INSERTS_PER_THREAD).unwrap() {
                                let _ = black_box(region.lock().unwrap().insert(v));
                            }
                        });
                    }
                });
                black_box(region);
            });
        });
    }

    group.finish();
}

/// Live regions per router scenario; 8 fills the per-thread FIFO cache
/// exactly, 9 and 16 force FIFO eviction + cold-path claim recovery between
/// traversals (issue #425).
const ROUTER_REGION_COUNTS: &[usize] = &[8, 9, 16];

/// Threads per router scenario.
const ROUTER_THREAD_COUNTS: &[usize] = &[1, 2];

/// FIXED total insert/remove pairs per scenario execution, identical for
/// every `(regions=8,9,16; threads=1,2)` combination so cross-scenario ns
/// comparisons are like-for-like. 288 is divisible by every `regions *`
/// `threads` product (8, 9, 16, 18, 32), giving each thread at least one
/// pair per region (minimum: 288/(16·2) = 9).
const ROUTER_TOTAL_PAIRS: usize = 288;

/// Repeated-traversal loops per iteration (after the first, cold one).
const ROUTER_WARM_TRAVERSALS: usize = 8;

/// Shards per region in the router scenarios: one shard per scenario thread
/// keeps every writer uncontended, so the delta against `regions=8` isolates
/// the router (cache + recovery) rather than shard contention.
const ROUTER_SHARDS: usize = 2;

/// Pairs per region per thread for a scenario, splitting the fixed total:
/// `ROUTER_TOTAL_PAIRS / (regions * threads)`, exact for every combination
/// (see `ROUTER_TOTAL_PAIRS`). Each thread therefore visits ALL regions
/// with at least one pair each; bounded constants, no overflow.
fn router_pairs_per_region_per_thread(regions: usize, threads: usize) -> usize {
    let split = regions * threads;
    assert!(
        split > 0 && ROUTER_TOTAL_PAIRS.is_multiple_of(split),
        "ROUTER_TOTAL_PAIRS must divide evenly by regions*threads"
    );
    ROUTER_TOTAL_PAIRS / split
}

/// One thread traversal over `regions` regions: `pairs_per_region`
/// insert/remove pairs per region on the thread's own (recovered) shard.
/// Writes one outcome code per pair into `outcomes` (length must be at least
/// `regions.len() * pairs_per_region`, filled in region-major order):
/// `0 = insert Ok + remove Ok`, `1 = insert Err`, `2 = remove false`. No
/// counting happens here — outcomes are summarized AFTER the caller's timer
/// stops, so the measured interval contains only insert/remove work.
fn router_traversal(
    regions: &[Arc<ShardedRegion<u64>>],
    pairs_per_region: usize,
    outcomes: &mut [u8],
) {
    let mut next = 0usize;
    for region in regions {
        for v in 0..u64::try_from(pairs_per_region).unwrap() {
            match region.insert(v) {
                Ok(h) => {
                    outcomes[next] = if region.remove(h) { 0 } else { 2 };
                }
                Err(_) => outcomes[next] = 1,
            }
            next += 1;
        }
    }
}

/// Counts outcome codes produced by `router_traversal`: code `1` counts as
/// an insert Err, code `2` as a `false` removal. Called strictly outside any
/// measured window.
fn count_outcomes(outcomes: &[u8]) -> (usize, usize) {
    let mut insert_errs = 0usize;
    let mut remove_false = 0usize;
    for &code in outcomes {
        match code {
            1 => insert_errs += 1,
            2 => remove_false += 1,
            _ => {}
        }
    }
    (insert_errs, remove_false)
}

/// Normalization math for `iter_custom` (ns/pair):
///
/// - Criterion's per-iteration estimate for a `bench_function` is
///   `returned_duration / iters` (the returned `Duration` is interpreted as
///   the total time of `iters` iterations).
/// - One scenario execution performs exactly `ROUTER_TOTAL_PAIRS`
///   insert/remove pairs (× `ROUTER_WARM_TRAVERSALS` in the repeat scenario),
///   and `iter_custom` runs `iters` executions for a total elapsed `T`.
/// - Desired displayed estimate = T / iters / pairs, i.e. ns per pair.
///   Therefore return `T / pairs`, and Criterion divides by `iters`.
///   (NOT `T * iters / pairs`, which would over-report by a factor of
///   `iters` — e.g. with the default sample_size(10) the estimate would read
///   10× too high. `Throughput::Elements` is deliberately NOT set: it would
///   rescale against this already-normalized time and double-report.)
/// - The `(insert_err, remove_false)` counters are sampled OUTSIDE the
///   timed window (after `elapsed` is taken) and summarized on stderr after
///   the scenario's measurement, so they are observable without polluting
///   the timing. All counts are bounded constants; no division by zero
///   (`pairs > 0` is asserted by construction).
///
/// Runs `iters` scenario executions of the router bench and returns
/// `(summed_measured_duration, insert_errs, remove_false)`.
///
/// Timing contract: the returned `Duration` is the SUM (`+=`) over all
/// `iters` executions of the SUM of the per-worker measured durations, and
/// each worker's timer covers ONLY its own insert/remove traversal(s) —
/// not thread startup, region construction, the ready/start rendezvous,
/// channel sends/receives, or error-counter aggregation (which happens on
/// the parent after the worker's timer has stopped). The parent never
/// times the handshake; it takes no `Instant::now()` at all.
///
/// `warm_traversals == 0` selects the FIRST-traversal scenario: each worker
/// signals ready BEFORE any `ShardedRegion` call (proving fresh TLS) and
/// runs exactly one timed traversal. Otherwise the worker first runs one
/// UNTIMED priming traversal (establishing cache/guard-claim state), then
/// signals ready and runs `warm_traversals` timed traversals on the SAME
/// worker. Every channel failure path simply drops that worker's
/// contribution (`send`/`recv` results are ignored, never unwrapped), so a
/// panicking worker can never deadlock the parent.
fn router_timed_executions(
    regions_n: usize,
    threads: usize,
    pairs_per_region: usize,
    warm_traversals: usize,
    iters: u64,
) -> (Duration, usize, usize) {
    let mut elapsed_total = Duration::ZERO;
    let mut insert_errs = 0usize;
    let mut remove_false = 0usize;
    let first_traversal = warm_traversals == 0;
    for _ in 0..iters {
        // Shard capacity: live entries per shard never exceed the scenario
        // thread count, and pairs_per_region >= threads, so `+1` fits every
        // traversal. Region construction is OUTSIDE any timed window.
        let cap = pairs_per_region + 1;
        let regions: Vec<Arc<ShardedRegion<u64>>> = (0..regions_n)
            .map(|_| Arc::new(ShardedRegion::<u64>::with_shards(ROUTER_SHARDS, cap)))
            .collect();
        let pairs_per_traversal = regions_n * pairs_per_region;
        // Rendezvous handshake (capacity 0): ready worker->parent, start
        // parent->worker, done worker->parent carrying the worker's own
        // measured `Duration` and LOCAL error counts (no shared atomics).
        let mut ready_rxs = Vec::with_capacity(threads);
        let mut start_txs = Vec::with_capacity(threads);
        let mut done_rxs = Vec::with_capacity(threads);
        scope(|s| {
            for _ in 0..threads {
                let regions = regions.clone();
                let (ready_tx, ready_rx) = sync_channel::<()>(0);
                let (start_tx, start_rx) = sync_channel::<()>(0);
                let (done_tx, done_rx) = sync_channel::<(Duration, usize, usize)>(0);
                ready_rxs.push(ready_rx);
                start_txs.push(start_tx);
                done_rxs.push(done_rx);
                s.spawn(move || {
                    // Outcome buffer(s), allocated BEFORE any timing: one
                    // byte per insert/remove pair. First-traversal needs a
                    // single traversal's worth; the warm path covers the
                    // untimed prime plus every measured traversal, each
                    // filling its own disjoint sub-slice.
                    let traversals = if first_traversal {
                        1
                    } else {
                        ROUTER_WARM_TRAVERSALS + 1
                    };
                    let mut outcomes = vec![0u8; traversals * pairs_per_traversal];
                    let mut priming_out = (0usize, 0usize);
                    if first_traversal {
                        // Fresh TLS proven: no `ShardedRegion` call happens
                        // before this signal.
                        if ready_tx.send(()).is_err() {
                            return;
                        }
                    } else {
                        // Untimed priming traversal on the SAME worker.
                        router_traversal(
                            &regions,
                            pairs_per_region,
                            &mut outcomes[..pairs_per_traversal],
                        );
                        priming_out = count_outcomes(&outcomes[..pairs_per_traversal]);
                        if ready_tx.send(()).is_err() {
                            return;
                        }
                    }
                    if start_rx.recv().is_err() {
                        return;
                    }
                    // MEASURED PORTION: only the worker-local insert/remove
                    // traversal(s) below — setup, barriers, channel traffic
                    // and counter aggregation are all excluded. Traversals
                    // write outcome codes only; NO counting, NO allocation,
                    // NO atomics inside this window.
                    if first_traversal {
                        let t0 = Instant::now();
                        router_traversal(
                            &regions,
                            pairs_per_region,
                            &mut outcomes[..pairs_per_traversal],
                        );
                        let duration = t0.elapsed();
                        let (ie, rf) = count_outcomes(&outcomes);
                        let _ = done_tx.send((duration, ie, rf));
                    } else {
                        let t0 = Instant::now();
                        for t in 0..ROUTER_WARM_TRAVERSALS {
                            let start = (t + 1) * pairs_per_traversal;
                            router_traversal(
                                &regions,
                                pairs_per_region,
                                &mut outcomes[start..start + pairs_per_traversal],
                            );
                        }
                        let duration = t0.elapsed();
                        let (mut ie, mut rf) = count_outcomes(&outcomes);
                        ie += priming_out.0;
                        rf += priming_out.1;
                        let _ = done_tx.send((duration, ie, rf));
                    }
                });
            }
            // Parent waits for ALL workers to report ready BEFORE sending any
            // start signal (untimed), then collects durations as they finish.
            for rx in &ready_rxs {
                let _ = rx.recv();
            }
            for tx in &start_txs {
                let _ = tx.send(());
            }
            let mut measured = Duration::ZERO;
            for rx in &done_rxs {
                if let Ok((duration, ie, rf)) = rx.recv() {
                    measured += duration;
                    insert_errs += ie;
                    remove_false += rf;
                }
            }
            // Sum of worker measured durations for THIS execution,
            // accumulated with `+=` across all `iters`.
            elapsed_total += measured;
        });
    }
    (elapsed_total, insert_errs, remove_false)
}

/// `ShardedRegion` router cost (issue #425): the FIRST traversal over N live
/// regions on a fresh thread. With N > MAX_REMEMBERED_REGIONS (8) the FIFO
/// cache evicts earlier regions mid-traversal, so the tail of the pass pays
/// a cold cache miss each time. Each execution spawns fresh threads whose
/// ready signal precedes any `ShardedRegion` call, and the returned duration
/// contains only the workers' measured first traversals (see
/// `router_timed_executions`). Reported unit is ns per insert/remove PAIR:
/// `iter_custom` returns the summed measured time divided by the number of
/// pairs one scenario execution performs, and Criterion itself divides by
/// the iteration count (see the normalization math above).
fn bench_sharded_router_first_traversal(c: &mut Criterion) {
    let mut group = c.benchmark_group("sharded_write");
    group.sample_size(10);
    group.warm_up_time(Duration::from_millis(150));
    group.measurement_time(Duration::from_millis(600));

    for &regions_n in ROUTER_REGION_COUNTS {
        for &threads in ROUTER_THREAD_COUNTS {
            let label = format!("ShardedRegionRouter/first/regions={regions_n}/threads={threads}");
            let pairs_per_region = router_pairs_per_region_per_thread(regions_n, threads);
            let pairs = ROUTER_TOTAL_PAIRS;
            let insert_errs_total = Arc::new(AtomicUsize::new(0));
            let remove_false_total = Arc::new(AtomicUsize::new(0));
            group.bench_function(&label, |b| {
                let insert_errs_total = Arc::clone(&insert_errs_total);
                let remove_false_total = Arc::clone(&remove_false_total);
                b.iter_custom(|iters| {
                    let (elapsed_total, insert_errs, remove_false) =
                        router_timed_executions(regions_n, threads, pairs_per_region, 0, iters);
                    // Accumulated OUTSIDE the helper (thus outside every
                    // measured worker timer) purely for stderr diagnostics.
                    insert_errs_total.fetch_add(insert_errs, Ordering::Relaxed);
                    remove_false_total.fetch_add(remove_false, Ordering::Relaxed);
                    black_box((
                        insert_errs_total.load(Ordering::Relaxed),
                        remove_false_total.load(Ordering::Relaxed),
                    ));
                    // See the normalization math above.
                    elapsed_total / u32::try_from(pairs).expect("pairs fit u32")
                });
            });
            // Observable diagnostics (stderr, no added dependency): counts
            // accumulated across warm-up + measurement of THIS scenario.
            // A nonzero number flags a broken scenario; timings are left to
            // Criterion's own report.
            eprintln!(
                "[router-diag] {label}: insert Errs = {}, remove false = {} \
                 (over all warm-up + measured executions; {} pairs each)",
                insert_errs_total.load(Ordering::Relaxed),
                remove_false_total.load(Ordering::Relaxed),
                pairs,
            );
        }
    }

    group.finish();
}

/// Same topology as `bench_sharded_router_first_traversal`, but the WARM
/// path only: each scenario execution spawns the scenario threads, each
/// worker first performs ONE UNTIMED priming traversal over all regions
/// (establishing TLS cache/guard-claim state), then — after a bounded
/// (`sync_channel(0)` rendezvous handshake). There is NO parent timer: the
/// parent collects the per-worker durations after each worker has stopped
/// its own timer, so elapsed measures only repeated-traversal work (no
/// thread startup, region setup, priming or first-touch cost); timed work
/// is traversal-only and the denominator is the fixed total
/// `ROUTER_TOTAL_PAIRS * ROUTER_WARM_TRAVERSALS` pairs. Every region is
/// either cached (N = 8) or recovered from the guard claim on each cold
/// miss (N = 9, 16 — the #425 path). The delta `first − warm` approximates
/// the cold-claim cost; the delta between regions=8 and regions=9..16
/// isolates the recovery path. Reported unit is ns/pair, normalized the
/// same way; the stderr diagnostics include priming and timed iterations.
fn bench_sharded_router_repeated_traversals(c: &mut Criterion) {
    let mut group = c.benchmark_group("sharded_write");
    group.sample_size(10);
    group.warm_up_time(Duration::from_millis(150));
    group.measurement_time(Duration::from_millis(600));

    for &regions_n in ROUTER_REGION_COUNTS {
        for &threads in ROUTER_THREAD_COUNTS {
            let label = format!("ShardedRegionRouter/repeat/regions={regions_n}/threads={threads}");
            let pairs_per_region = router_pairs_per_region_per_thread(regions_n, threads);
            let pairs = ROUTER_TOTAL_PAIRS * ROUTER_WARM_TRAVERSALS;
            let insert_errs_total = Arc::new(AtomicUsize::new(0));
            let remove_false_total = Arc::new(AtomicUsize::new(0));
            group.bench_function(&label, |b| {
                let insert_errs_total = Arc::clone(&insert_errs_total);
                let remove_false_total = Arc::clone(&remove_false_total);
                b.iter_custom(|iters| {
                    let (elapsed_total, insert_errs, remove_false) = router_timed_executions(
                        regions_n,
                        threads,
                        pairs_per_region,
                        ROUTER_WARM_TRAVERSALS,
                        iters,
                    );
                    // Accumulated OUTSIDE the helper (thus outside every
                    // measured worker timer) purely for stderr diagnostics.
                    insert_errs_total.fetch_add(insert_errs, Ordering::Relaxed);
                    remove_false_total.fetch_add(remove_false, Ordering::Relaxed);
                    black_box((
                        insert_errs_total.load(Ordering::Relaxed),
                        remove_false_total.load(Ordering::Relaxed),
                    ));
                    // See the normalization math above.
                    elapsed_total / u32::try_from(pairs).expect("pairs fit u32")
                });
            });
            eprintln!(
                "[router-diag] {label}: insert Errs = {}, remove false = {} \
                 (over all warm-up + measured executions; {} pairs each)",
                insert_errs_total.load(Ordering::Relaxed),
                remove_false_total.load(Ordering::Relaxed),
                pairs,
            );
        }
    }

    group.finish();
}

criterion_group!(
    benches,
    bench_sharded_writes,
    bench_sync_region_writes,
    bench_mutex_region_writes,
    bench_sharded_router_first_traversal,
    bench_sharded_router_repeated_traversals
);
criterion_main!(benches);
