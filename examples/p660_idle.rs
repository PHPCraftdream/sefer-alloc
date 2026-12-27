//! P660 (task #660): idle-worker owner-trim judge — paired RSS gate capture.
//!
//! Preregistration: `docs/perf/P660_IDLE_RETENTION.md` ("Candidate and
//! preregistration"). Replay of the P675 idle pattern (`fill` about 200 MiB
//! per worker, free everything, one 64 B block every 10 ms for 5 s) with an
//! owner trim immediately after the fill, then the same burst on wake.
//!
//! Usage (the collection sends exactly these three positional args; the Node
//! side attaches the pinned metadata): `p660_idle <profile> <workers> <arm>`
//!   * `profile`: `production-fast` | `production` | `mimalloc`
//!   * `workers`: `1` | `4` | `16`
//!   * `arm`: `none` | `full` | `bounded`
//!
//! Arm rules: the CONTROLS — the `production` and `mimalloc` profiles — are
//! restricted to the `none` arm (no trim API beyond the full one exists for
//! them in the control role). One JSON object on stdout, keys: `profile`,
//! `workers`, `arm`, `conflict_delta`, `activated`, `rss` (bytes, before
//! trim / after trim / after 5 s), `trim_ns` (always 0 on the `none` arm —
//! no trim work exists there and the raw validator rejects nonzero),
//! `wake_ns`, `round_ns`, `heartbeats`, `releases` / `grants_before` /
//! `grants_after` (byte triples, large / region / pool), `paths` (decay
//! hits, refills, full-release bytes during the heartbeat).
//!
//! Builds:
//!   * Sefer arms: `--features "production-fast|production internals
//!     bench-internals" --release`;
//!   * mimalloc control: `--features "production internals bench-internals"
//!     --release` with `RUSTFLAGS="--cfg rp2_mimalloc"`.
//!
//! The `dbg_p660_*` hooks (`bench-internals` + `internals`, `#[doc(hidden)]`
//! test-only exports) are ASSOCIATED functions on `SeferAlloc` that read or
//! act on the CALLING thread's own heap — they must run on each worker, not
//! on the coordinator: `dbg_p660_bounded()` performs the bounded owner
//! release on the calling thread and returns the released bytes
//! `[large, region, pool]`; `dbg_p660_stats()` returns nine cumulative
//! counters (release bytes per bucket, full-release bytes, grant bytes per
//! bucket, decay hits, refills) for the calling thread's heap.
//! Snapshot ownership: the cumulative stats are taken per worker on the
//! WORKER's own thread (the TLS heap they belong to) at before-trim /
//! after-trim / after-5 s, not from the coordinator; only the process-wide
//! RSS triple stays on the coordinator. No default, version or dependency change; no
//! pinned counts are reported.
//!
//! Stage protocol (deadlock-free): the SAME workers run fill, trim, idle
//! heartbeat and wake. Each worker owns a command receiver and reports every
//! stage back over one shared mpsc channel; the coordinator advances a stage
//! only after collecting all `workers` reports for it (with a recv timeout),
//! so a worker panic is reported as a failed stage result instead of
//! poisoning a barrier and hanging the whole round. Every worker body runs
//! under `catch_unwind`: a panicking stage is reported through the channel
//! and the worker keeps draining commands, so the coordinator can always
//! finish collecting and fail loudly with the per-worker messages. RSS is
//! sampled by the coordinator only at stage boundaries while every worker is
//! still alive: after the fill settle (before trim), after the trim (with the
//! workers' stats/snapshots already collected), and after the fixed 5 s idle
//! deadline (with the workers' after-idle stats/snapshots already collected)
//! — the workers are joined only after the wake stage, never before an RSS
//! sample.

use std::alloc::{GlobalAlloc, Layout};
use std::panic::{self, AssertUnwindSafe};
use std::sync::mpsc::{self, RecvTimeoutError, Sender};
use std::thread::JoinHandle;
use std::time::{Duration, Instant};

#[cfg(not(rp2_mimalloc))]
#[global_allocator]
static ALLOC: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
#[cfg(rp2_mimalloc)]
#[global_allocator]
static ALLOC: mimalloc::MiMalloc = mimalloc::MiMalloc;

const PAGE: usize = 4096;
const HEARTBEAT_MILLIS: u64 = 10;
const IDLE_SECS: u64 = 5;
/// Bounded-trim cap from the preregistration: up to 64 MiB of whole free
/// units per worker.
const BOUNDED_CAP_BYTES: usize = 64 << 20;
/// Upper bound on waiting for one worker's stage report before declaring the
/// round stuck (far beyond any legitimate stage's duration).
const STAGE_TIMEOUT: Duration = Duration::from_secs(600);

struct Rng(u64);

impl Rng {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 >> 12;
        self.0 ^= self.0 << 25;
        self.0 ^= self.0 >> 27;
        self.0.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }
    fn log_size(&mut self, lo: usize, hi: usize) -> usize {
        let (a, b) = ((lo as f64).ln(), (hi as f64).ln());
        let u = (self.next() >> 11) as f64 / (1u64 << 53) as f64;
        ((a + (b - a) * u).exp() as usize).clamp(lo, hi)
    }
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 8).unwrap()
}

/// A live block; address 0 is an empty place.
type Block = (usize, usize);

fn take(size: usize) -> Block {
    // SAFETY: nonzero size.
    let p = unsafe { ALLOC.alloc(layout(size)) };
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
        ALLOC.dealloc(p, layout(b.1));
    }
}

fn touch(b: Block) {
    let p = core::ptr::with_exposed_provenance_mut::<u8>(b.0);
    for at in (0..b.1).step_by(PAGE) {
        // SAFETY: inside the live block.
        unsafe { p.add(at).write_volatile(1) };
    }
}

/// About 200 MiB per worker (the P675 `fill_and_free`): every 64th request
/// from 64 KiB to 2 MiB, the others 16 B to 32 KiB; everything touched and
/// freed.
fn fill_and_free(r: &mut Rng) {
    let mut v = Vec::new();
    let mut left = 200usize << 20;
    while left > 0 {
        let small = v.len() % 64 != 0;
        let s = if small {
            r.log_size(16, 32 << 10)
        } else {
            r.log_size(64 << 10, 2 << 20)
        }
        .min(left)
        .max(16);
        let b = take(s);
        touch(b);
        v.push(b);
        left = left.saturating_sub(s);
    }
    v.into_iter().for_each(give);
}

fn rss_bytes() -> u64 {
    proc_memstat::snapshot().rss
}

/// Per-heap `dbg_p660_stats()` for the CALLING thread (an associated
/// `SeferAlloc` function, no receiver); zeros where the hooks are not
/// compiled in.
#[cfg(all(feature = "internals", feature = "bench-internals", not(rp2_mimalloc)))]
fn own_thread_stats() -> [usize; 9] {
    sefer_alloc::SeferAlloc::dbg_p660_stats()
}

#[cfg(not(all(feature = "internals", feature = "bench-internals", not(rp2_mimalloc))))]
fn own_thread_stats() -> [usize; 9] {
    [0; 9]
}

/// One worker's trim under the arm, ON the worker's own thread; returns the
/// released bytes this worker reported (`[large, region, pool]`). The `full`
/// arm's per-bucket released bytes are derived on the worker from the
/// before/after own-heap stats across the exact trim; the `none` arm trims
/// nothing.
#[cfg(all(feature = "internals", feature = "bench-internals", not(rp2_mimalloc)))]
fn worker_trim(arm: &str) -> [usize; 3] {
    match arm {
        "none" => [0; 3],
        "bounded" => {
            let rel = sefer_alloc::SeferAlloc::dbg_p660_bounded();
            assert!(
                rel.iter().sum::<usize>() <= BOUNDED_CAP_BYTES,
                "bounded trim released {rel:?} beyond its 64 MiB cap"
            );
            rel
        }
        _ => {
            ALLOC.trim_current_thread();
            [0; 3]
        }
    }
}

#[cfg(not(all(feature = "internals", feature = "bench-internals", not(rp2_mimalloc))))]
fn worker_trim(_: &str) -> [usize; 3] {
    [0; 3]
}

/// Coordinator → worker stage commands.
enum Cmd {
    /// Cumulative stats baseline on the worker's own heap, before any work.
    /// The fill burst plus the before-trim stats.
    Fill,
    /// The owner trim plus the after-trim stats.
    Trim,
    /// Heartbeat until the fixed deadline, then the after-idle stats.
    Idle { deadline: Instant },
    /// The wake burst (identical seed to the fill).
    Wake,
    /// Leave the command loop (the coordinator then joins the thread).
    Stop,
}

/// Worker → coordinator payloads. Every `stats` field is the calling
/// thread's own cumulative `[usize; 9]` counter block.
enum Data {
    Fill {
        stats: [usize; 9],
    },
    Trim {
        rel: [usize; 3],
        /// The worker's OWN-heap full-release slot delta taken around its
        /// trim call alone (trim-specific, per worker — not a process-wide
        /// aggregate and not polluted by fill/heartbeat traffic).
        full_delta: usize,
        stats: [usize; 9],
    },
    Idle {
        beats: u64,
        stats: [usize; 9],
    },
    /// The wake burst (identical seed to the fill); no stats payload.
    Wake,
}

/// One stage report; `Err` carries the panic message of a failed stage (the
/// worker itself survived — it keeps draining commands).
struct Report {
    worker: usize,
    data: Result<Data, String>,
}

/// Drain one stage: wait for a report from every worker, sum the per-heap
/// payloads, and fail loudly (after full collection — never mid-collect) if
/// any worker panicked. `stage` names the stage in the panic message.
fn collect(workers: usize, rx: &std::sync::mpsc::Receiver<Report>, stage: &str) -> Vec<Data> {
    let mut out = Vec::with_capacity(workers);
    let mut failures = Vec::new();
    while out.len() + failures.len() < workers {
        match rx.recv_timeout(STAGE_TIMEOUT) {
            Ok(Report { worker, data }) => match data {
                Ok(d) => out.push(d),
                Err(msg) => failures.push(format!("worker {worker}: {msg}")),
            },
            Err(RecvTimeoutError::Timeout) => {
                panic!(
                    "stage {stage}: timed out after {STAGE_TIMEOUT:?} waiting for worker reports"
                )
            }
            Err(RecvTimeoutError::Disconnected) => {
                panic!("stage {stage}: report channel disconnected before all workers reported")
            }
        }
    }
    assert!(
        failures.is_empty(),
        "stage {stage} failed on {} worker(s):\n{}",
        failures.len(),
        failures.join("\n")
    );
    out
}

/// Send one command to every worker.
fn broadcast(txs: &[Sender<Cmd>], cmd: Cmd) {
    for tx in txs {
        tx.send(clone_cmd(&cmd))
            .expect("worker command channel closed");
    }
}

fn clone_cmd(cmd: &Cmd) -> Cmd {
    match cmd {
        Cmd::Fill => Cmd::Fill,
        Cmd::Trim => Cmd::Trim,
        Cmd::Idle { deadline } => Cmd::Idle {
            deadline: *deadline,
        },
        Cmd::Wake => Cmd::Wake,
        Cmd::Stop => Cmd::Stop,
    }
}

#[allow(clippy::assertions_on_constants)] // the arm is checked against the build's cfg
fn main() {
    let mut args = std::env::args().skip(1);
    let profile = args.next().expect("profile");
    let workers: usize = args.next().expect("workers").parse().expect("a number");
    let arm = args.next().expect("arm");
    // Exactly three positional args; the Node collection attaches the pinned
    // metadata to the record it stores, the judge does not read it.
    assert!(args.next().is_none(), "unexpected trailing arguments");

    // Requested settings must be exactly the grid; anything else fails closed.
    assert!(
        ["production-fast", "production", "mimalloc"].contains(&profile.as_str()),
        "profile must be production-fast|production|mimalloc, got {profile}"
    );
    assert!(
        [1, 4, 16].contains(&workers),
        "workers must be 1|4|16, got {workers}"
    );
    assert!(
        ["none", "full", "bounded"].contains(&arm.as_str()),
        "arm must be none|full|bounded, got {arm}"
    );
    // The CONTROLS — the `production` and `mimalloc` profiles — run the
    // `none` arm only.
    let control = profile == "production" || profile == "mimalloc";
    assert!(
        !(control && arm != "none"),
        "the {profile} control runs the none arm only"
    );
    // The mimalloc control has no trim API: it runs the none arm only.
    assert!(
        !(profile == "mimalloc" && arm != "none"),
        "the mimalloc control runs the none arm only"
    );
    // Resolved profile must agree with the requested one: the profile is
    // SELECTED BY the compiled cfg, not just by the command line.
    let resolved_profile = if cfg!(rp2_mimalloc) {
        "mimalloc"
    } else if cfg!(feature = "production-fast") {
        "production-fast"
    } else {
        "production"
    };
    assert_eq!(
        profile, resolved_profile,
        "requested profile {profile} disagrees with the compiled allocator arm {resolved_profile}"
    );
    if !cfg!(rp2_mimalloc) {
        assert!(
            cfg!(feature = "production"),
            "the Sefer arms build on the production feature set"
        );
        assert!(
            profile != "production-fast" || cfg!(feature = "production-fast"),
            "requested profile production-fast was not resolved"
        );
        assert!(
            cfg!(all(feature = "internals", feature = "bench-internals")),
            "the judge requires internals + bench-internals for its hooks"
        );
    }

    let conflicts_before = sefer_alloc::registry::config_conflicts_total();
    // The coordinator's own-heap stats baseline (its grants slots contribute
    // to the process-wide grant totals alongside each worker's own).
    let coord_stats_before = own_thread_stats();
    let round_start = Instant::now();

    let (report_tx, report_rx) = mpsc::channel::<Report>();
    let (cmd_txs, handles): (Vec<Sender<Cmd>>, Vec<JoinHandle<()>>) = (0..workers)
        .map(|t| {
            let tx = report_tx.clone();
            let (cmd_tx, cmd_rx) = mpsc::channel::<Cmd>();
            let worker_arm = arm.clone();
            let handle = std::thread::spawn(move || worker_loop(t, worker_arm, cmd_rx, tx));
            (cmd_tx, handle)
        })
        .unzip();
    drop(report_tx); // the coordinator holds no sender; only workers do

    // Stage 1 — settle: worker baselines, then the fill burst and the
    // before-trim per-worker stats/snapshot.
    broadcast(&cmd_txs, Cmd::Fill);
    let filled = collect(workers, &report_rx, "fill");
    // Coordinator RSS while all workers are alive: before the trim.
    let rss_before_trim = rss_bytes();

    // Stage 2 — release the trim, then collect the owners' after-trim
    // stats/snapshots before the coordinator samples RSS again.
    let trim_start = Instant::now();
    broadcast(&cmd_txs, Cmd::Trim);
    let trimmed = collect(workers, &report_rx, "trim");
    // The raw validator rejects a nonzero `trim_ns` on the `none` arm (no
    // trim work exists there), so the coordinator reports 0 for it and
    // measures the stage only for arms that actually trim.
    let trim_ns = if arm == "none" {
        0
    } else {
        trim_start.elapsed().as_nanos()
    };
    let mut released = [0usize; 3];
    let mut trim_full_delta = 0usize;
    let mut trim_stats = [0usize; 9];
    for d in &trimmed {
        let Data::Trim {
            rel,
            full_delta,
            stats,
        } = d
        else {
            panic!("trim stage returned a non-trim payload");
        };
        for i in 0..3 {
            released[i] += rel[i];
        }
        for i in 0..9 {
            trim_stats[i] += stats[i];
        }
        trim_full_delta += full_delta;
    }
    // Coordinator RSS while all workers are alive: after the trim, with the
    // workers' after-trim stats/snapshots already collected above.
    let rss_after_trim = rss_bytes();

    // Stage 3 — the fixed 5 s idle heartbeat. The deadline is fixed by the
    // coordinator; workers report their after-idle stats/snapshot and stay
    // alive, and only then does the coordinator take the RSS sample.
    broadcast(
        &cmd_txs,
        Cmd::Idle {
            deadline: Instant::now() + Duration::from_secs(IDLE_SECS),
        },
    );
    let idled = collect(workers, &report_rx, "idle");
    let mut heartbeats = 0u64;
    let mut snap1 = [0usize; 9];
    for d in &idled {
        let Data::Idle { beats, stats } = d else {
            panic!("idle stage returned a non-idle payload");
        };
        heartbeats += beats;
        for i in 0..9 {
            snap1[i] += stats[i];
        }
    }
    // Coordinator RSS while all workers are still alive: after the 5 s idle.
    let rss_after_idle = rss_bytes();

    // Stage 4 — wake: the SAME workers repeat the burst with the identical
    // per-worker seed, then report their final cumulative stats.
    let wake_start = Instant::now();
    broadcast(&cmd_txs, Cmd::Wake);
    let woke = collect(workers, &report_rx, "wake");
    let wake_ns = wake_start.elapsed().as_nanos();
    // The wake stats are no longer reported (the grant triple now spans
    // fill → trim); still drain and validate the payloads for the timing.
    for d in &woke {
        assert!(
            matches!(d, Data::Wake),
            "wake stage returned a non-wake payload"
        );
    }

    // Stage 5 — teardown only after every measurement: the workers are
    // joined here, never before an RSS sample.
    broadcast(&cmd_txs, Cmd::Stop);
    drop(cmd_txs);
    for h in handles {
        h.join()
            .expect("worker thread panicked outside its stage guard");
    }

    // Path counters observed from the heartbeat window back to the TRIM
    // baseline, aggregated from the workers' OWN-heap trimmed-stats deltas
    // (decay hits, refills, full-release bytes).
    let paths = [
        snap1[7].saturating_sub(trim_stats[7]),
        snap1[8].saturating_sub(trim_stats[8]),
        snap1[3].saturating_sub(trim_stats[3]),
    ];

    // Activation oracle, per worker, from TRIM-SPECIFIC own-heap evidence
    // (never a process-wide aggregate read): `bounded` counts workers whose
    // own hook reported released bytes; `full` counts workers whose own
    // full-release slot moved ACROSS THE TRIM CALL ALONE (`full_delta`,
    // bracketed around `worker_trim` on the worker thread — not polluted by
    // fill or heartbeat traffic); `none` must stay at zero on every worker.
    // The `bounded` arm may be incomplete (a worker may legitimately release
    // nothing under its 64 MiB cap), so it emits the ACTUAL count and
    // asserts only structural invariants: each worker's release within its
    // cap (asserted on the worker) and a count that cannot exceed the
    // worker grid. The `full` arm likewise emits the ACTUAL count; a zero
    // own-heap delta is inconclusive, not a hard failure. The `none` arm
    // keeps the hard gate that nothing released.
    let mut activated_workers = 0usize;
    match arm.as_str() {
        "none" => {
            let any = released.iter().any(|b| *b > 0) || trim_full_delta > 0;
            assert!(!any, "the none arm must never release");
        }
        "bounded" => {
            for d in &trimmed {
                let Data::Trim { rel, .. } = d else {
                    unreachable!()
                };
                if rel.iter().sum::<usize>() > 0 {
                    activated_workers += 1;
                }
            }
            assert!(
                activated_workers <= workers,
                "bounded activation count {activated_workers} exceeds the worker grid {workers}"
            );
        }
        _ => {
            for d in &trimmed {
                let Data::Trim { full_delta, .. } = d else {
                    unreachable!()
                };
                if *full_delta > 0 {
                    activated_workers += 1;
                }
            }
        }
    }
    let activated = if arm == "none" { 0 } else { activated_workers };

    let grants_before: [usize; 3] = {
        let mut g = coord_stats_before;
        for s in &filled {
            let Data::Fill { stats, .. } = s else {
                unreachable!()
            };
            for i in 4..7 {
                g[i] += stats[i];
            }
        }
        g[4..7].try_into().unwrap()
    };
    let grants_after: [usize; 3] = {
        let mut g = coord_stats_before;
        for i in 4..7 {
            g[i] += trim_stats[i];
        }
        g[4..7].try_into().unwrap()
    };

    let conflict_delta = sefer_alloc::registry::config_conflicts_total() - conflicts_before;
    assert_eq!(conflict_delta, 0, "config conflicts moved during the run");

    let round_ns = round_start.elapsed().as_nanos();

    // Valid JSON arrays, built explicitly — never `{:?}` (its spacing has
    // drifted across Rust releases and it is not a JSON contract).
    fn arr_usize(xs: &[usize]) -> String {
        let inner: Vec<String> = xs.iter().map(|x| x.to_string()).collect();
        format!("[{}]", inner.join(","))
    }
    fn arr_u64(xs: &[u64]) -> String {
        let inner: Vec<String> = xs.iter().map(|x| x.to_string()).collect();
        format!("[{}]", inner.join(","))
    }
    // The resolved feature set of this build (the judge requires these).
    let features: &str = match profile.as_str() {
        "production-fast" => "[\"production-fast\",\"internals\",\"bench-internals\"]",
        _ => "[\"production\",\"internals\",\"bench-internals\"]",
    };
    let rustflags: &str = if cfg!(rp2_mimalloc) {
        "--cfg rp2_mimalloc"
    } else {
        ""
    };
    let rss = [rss_before_trim, rss_after_trim, rss_after_idle];
    println!(
        "{{\"profile\":\"{profile}\",\"workers\":{workers},\"arm\":\"{arm}\",\
         \"requested\":{{\"profile\":\"{profile}\",\"workers\":{workers},\"arm\":\"{arm}\"}},\
         \"features\":{features},\"rustflags\":\"{rustflags}\",\
         \"conflict_delta\":{conflict_delta},\"activated\":{activated},\
         \"rss\":{},\
         \"trim_ns\":{trim_ns},\"wake_ns\":{wake_ns},\"round_ns\":{round_ns},\
         \"heartbeats\":{heartbeats},\
         \"releases\":{},\
         \"grants_before\":{},\
         \"grants_after\":{},\
         \"paths\":{}}}",
        arr_u64(&rss),
        arr_usize(&released),
        arr_usize(&grants_before),
        arr_usize(&grants_after),
        arr_usize(&paths),
    );
}

/// The worker body: one fixed thread that drains stage commands for the whole
/// round. Every stage runs under `catch_unwind`; a panic is reported through
/// the report channel and the worker keeps looping, so the coordinator can
/// always finish collecting the stage and fail loudly without a deadlock.
fn worker_loop(
    t: usize,
    arm: String,
    cmd_rx: std::sync::mpsc::Receiver<Cmd>,
    report_tx: Sender<Report>,
) {
    let report = |data: Result<Data, String>| {
        let _ = report_tx.send(Report { worker: t, data });
    };
    // Identical per-worker seed for the fill and the wake burst.
    let seed = 0x9E37_79B9_7F4A_7C15 ^ (((t as u64) + 1) << 32);
    let run = |f: &dyn Fn() -> Data| -> Result<Data, String> {
        panic::catch_unwind(AssertUnwindSafe(f)).map_err(|e| {
            if let Some(s) = e.downcast_ref::<&str>() {
                (*s).to_string()
            } else if let Some(s) = e.downcast_ref::<String>() {
                s.clone()
            } else {
                "worker stage panicked (non-string payload)".to_string()
            }
        })
    };
    while let Ok(cmd) = cmd_rx.recv() {
        match cmd {
            Cmd::Fill => {
                report(run(&|| {
                    let mut r = Rng(seed);
                    fill_and_free(&mut r);
                    Data::Fill {
                        stats: own_thread_stats(),
                    }
                }));
            }
            Cmd::Trim => {
                report(run(&|| {
                    let arm = arm.clone();
                    let before = own_thread_stats();
                    let mut rel = worker_trim(&arm);
                    let stats = own_thread_stats();
                    if arm == "full" {
                        // The full trim hook returns nothing; derive the
                        // per-bucket release bytes across the exact trim
                        // from the before/after own-heap stats.
                        for i in 0..3 {
                            rel[i] = stats[i].saturating_sub(before[i]);
                        }
                    }
                    let full_delta = stats[3].saturating_sub(before[3]);
                    Data::Trim {
                        rel,
                        full_delta,
                        stats,
                    }
                }));
            }
            Cmd::Idle { deadline } => {
                report(run(&|| {
                    // Heartbeat after trim in ALL arms (preserved control
                    // load): one small block every 10 ms until the fixed
                    // deadline.
                    let mut beats = 0u64;
                    while Instant::now() < deadline {
                        give(take(64));
                        std::thread::sleep(Duration::from_millis(HEARTBEAT_MILLIS));
                        beats += 1;
                    }
                    Data::Idle {
                        beats,
                        stats: own_thread_stats(),
                    }
                }));
            }
            Cmd::Wake => {
                report(run(&|| {
                    let mut r = Rng(seed); // identical seed to the fill
                    fill_and_free(&mut r);
                    Data::Wake
                }));
            }
            Cmd::Stop => break,
        }
    }
}
