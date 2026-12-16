use std::time::Instant;

#[path = "p455_touch_diag.rs"]
mod p455_touch_diag;

// P316 `sefer_thp2` / `sefer_thp4`, G1 `sefer_rm1` / `sefer_rm4` (see thp.rs)
// and the task-#410 `sefer_rmmin1` arm: compiled ONLY under `all(internals,
// alloc-decommit, not(numa-aware))` — the exact availability conjunction of `dbg_resolved_thp_tuple`
// and the `large_thp_runtime::ThpRuntime` API. Under any other feature combination (including
// `--all-features`, which enables `numa-aware`) the arms die with exit code 2 before the workload.
/// P316 `/proc/self/smaps` snapshot (`G1_SMAPS_SNAPSHOT=1`, `G1_SMAPS_OUT=<path>`): sampled peak-AnonHugePages compact summary.
#[path = "smaps.rs"]
mod smaps;

#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
#[path = "thp.rs"]
mod thp;

/// Platform memory/CPU metrics helpers (`anon_huge_bytes`, `cpu_and_faults`, `ANON_HUGE_PEAK`)
/// and the `WJ_SEGMODEL` counting diagnostics — extracted verbatim, no behavior change.
#[path = "metrics.rs"]
mod metrics;

use metrics::{anon_huge_bytes, cpu_and_faults, SegModel, ANON_HUGE_PEAK};

/// P404 `large_dense` tail diagnostic (`G1_TAIL_DIAG=1`): D3 minflt phase deltas, D1 anonymous-VMA
/// census, D5 smaps_rollup, D6 host THP — all at the existing sample_smaps cadence; module docs.
#[path = "tail_diag.rs"]
mod tail_diag;

/// Task #389 phase diagnostic (build-time `WJ_PHASE_DIAG`, the `WJ_THP` idiom): getrusage-based
/// minflt/majflt/utime/stime boundary deltas for grow64 / growmix / regrow and null-with-reason
/// intervals for the mixed wild/phase streams (see the module docs in phase_diag.rs).
#[path = "phase_diag.rs"]
mod phase_diag;

/// Per-run diagnostics and large-cache config evidence live in diag.rs.
#[path = "diag.rs"]
mod diag;

/// Task #388 `sefer_carve1` diagnostics (see module docs in carve_first_diag.rs).
#[path = "carve_first_diag.rs"]
mod carve_first_diag;

/// P504 (task #444): compact-prefix support/oracle.
#[path = "compact_prefix_diag.rs"]
mod compact_prefix_diag;

/// `WJ_PROF=1` buckets (WILD-1), extracted verbatim (code transfer only, no behavior change).
#[path = "prof.rs"]
mod prof;
use prof::Prof;

/// Task #366 realloc-observability helpers (see module docs in realloc_diag.rs).
#[path = "realloc_diag.rs"]
mod realloc_diag;

/// P428/task-#414 targeted free-window marker setup (split from `enabled.rs`); verbatim transfer, module docs there.
#[path = "p428_targeted.rs"]
mod p428_targeted;

#[path = "p496_route_diag.rs"]
mod p496_route_diag;

#[path = "p448_no_flush.rs"]
mod p448_no_flush;

#[path = "pre_timer_diag.rs"]
mod pre_timer_diag;
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]
type PreTimerP222 = (u64, u64, u64, usize);
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
type PreTimerThp = (
    Option<thp::FreshAdviceSnapshot>,
    Option<thp::AutoTelemetrySnapshot>,
);
type PreTimerDiagnostics = (
    u64,
    [u64; 8],
    carve_first_diag::Snap,
    [u64; 13],
    bool,
    bool,
    Option<p429_diag::Pre>,
);
struct PreTimer {
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    reuse_before: u64,
    run_diag: diag::Pre,
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    p222: PreTimerP222,
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    thp: PreTimerThp,
    diagnostics: PreTimerDiagnostics,
}
/// Task #371 P371 slow-path diagnostic helpers (see slow_path_diag.rs).
#[path = "slow_path_diag.rs"]
mod slow_path_diag;

/// P429 large-dense lever activation + per-phase windows (see p429_diag.rs).
#[path = "p429_diag.rs"]
mod p429_diag;

/// P428 window-split / order-ID digest state (structure-limit split from
/// `slow_path_diag.rs`); re-exported through `slow_path_diag`.
#[cfg(feature = "bench-internals")]
#[path = "window_split.rs"]
mod window_split;

/// P422/task #391 G1 idle measurement protocol (large_dense + fixed pause + ONE Large op, three
/// checkpoints, fail-closed AdviceCapture cause-tag oracle). See the module docs there.
#[path = "idle_diag.rs"]
mod idle_diag;

/// Request-config/readback helpers split verbatim out of `idle_diag.rs` (structure limit); same
/// exact availability conjunction as their call sites there.
#[path = "idle_config.rs"]
mod idle_config;

/// Task #395 `sefer_pool` THP-request JSON serialization (clean transfer, emitted bytes identical).
#[path = "thp_request.rs"]
mod thp_request;
use thp_request::thp_request_json;

/// Scenario helpers and workloads (existing extracted verbatim; new `large_dense` / `vecgrow` of
/// task #353). See the module docs there.
#[path = "scenarios.rs"]
mod scenarios;

#[path = "p600_stack.rs"]
mod p600_stack;
#[path = "p601_stack.rs"]
mod p601_stack;

#[path = "arm.rs"]
mod arm;
use arm::Arm;

/// THP/idle arm availability gates and the THP failure exit — moved verbatim into `arm_gates.rs`
/// (structure-limit split); identical cfg gates, docs, and `super::` reachability.
#[path = "arm_gates.rs"]
mod arm_gates;
// `allow(unused_imports)`: the availability consts are consumed only by sibling modules via `super::`.
#[allow(unused_imports)]
use arm_gates::{thp_die, IDLE_ARMS_AVAILABLE, THP_ARMS_AVAILABLE};

/// Build-time OFF arm for the task #222 paired judge (`WJ_SMALL_POOL_ADAPTIVE_OFF=1`): keeps the
/// explicit 4 / 16 MiB baseline pool with BOTH adaptive ceilings pinned to that same resolved
/// baseline (4 / 16 MiB), so the OFF arm reproduces fixed 4 / 16 MiB retention even though
/// `production` always turns `small-pool-adaptive` on. The ON arm keeps 32 segments / 32 x 4 MiB.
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
/// `SEFER_POOL` is only referenced under production internals benchmarking.
#[cfg(all(feature = "internals", feature = "bench-internals"))]
use dispatch::SEFER_POOL;
/// Pool-size / THP knobs: split verbatim out of this file (file-length limit); see `dispatch.rs`.
use dispatch::{POOL_N, THP_N};

static MI: mimalloc::MiMalloc = mimalloc::MiMalloc;

const ALIGN: usize = 8;
const GIB: f64 = (1u64 << 30) as f64;
const WILD_CAP: f64 = 256.0 * (1u64 << 20) as f64;
/// Hard bound of one run on a shared machine.
const RSS_LIMIT: u64 = 4 << 30;

/// Per-arm allocator dispatch (`#[inline(never)]` entry points); moved out of this file for the length limit.
#[path = "dispatch.rs"]
mod dispatch;
use dispatch::{a_alloc, a_dealloc, a_realloc};

/// Per-run workload state (`Run`) and the `Blocks` handle list — moved verbatim into `run.rs`
/// (file-length limit); sibling modules keep reaching it through `super::` exactly as before.
#[path = "run.rs"]
mod run;
// `allow(unused_imports)`: `Blocks` is consumed only by sibling scenario modules via `super::`.
#[allow(unused_imports)]
use run::{Blocks, Run};

pub(super) fn run_main() {
    let a: Vec<String> = std::env::args().collect();
    assert!(
        a.len() >= 4,
        "usage: g1_wild_judge <scenario> <sefer|sefer_pool|sefer_cache512m|sefer_cache1g|sefer_cache2g|sefer_carve0|sefer_carve1|sefer_idle1|sefer_cache1g_idle1|sefer_cache2g_idle1|mi|sys> <seed> [scale]"
    );
    let arm = arm::select_arm(&a[2]);
    // Parse scale once, before diagnostic startup (an invalid scale still fails before `Run::new`).
    let scale: f64 = a.get(4).map_or(1.0, |s| s.parse().expect("scale"));
    // P463 preflight: fail closed before the P429/P461/P422/THP/P448 startup and Run allocations.
    p455_touch_diag::begin(
        &a[1],
        a.get(4).map(String::as_str),
        scale,
        p429_diag::active(&a[1]),
    );
    // P504: path-activation oracle (exit 2 on mismatch) before workload allocation.
    let compact_activation = compact_prefix_diag::activate();
    // P429: exit 2 BEFORE `Run::new`/the timer when an active P429 row carries `WJ_PROF`/`WJ_SPLIT`
    // (per-op timers inside the measured windows); non-P429 rows are untouched (p429_diag.rs).
    p429_diag::guard_instrumentation(&a[1]);
    // P461 (task #410): resolve the process-once `WJ_FLUSH_ABLATE` decision at startup, before the
    // first workload allocation (invalid = exit 2; absent/0 = real flush route, 1 = diverted route).
    #[cfg(feature = "bench-internals")]
    if slow_path_diag::callgrind_free_gate() {
        slow_path_diag::flush_ablate_startup();
    }
    // P422: idle gate + AdviceCapture arming BEFORE the scenario (exit 2 before workload/JSON).
    let idle_pre = idle_diag::begin(&a[1], arm);
    // P496/task #436: resolve the runtime opt-in ONCE, before timer/workload.
    p496_route_diag::begin(&a[1], arm);
    // P422: idle rows publish the dense-phase timer, not the protocol-spanning one (idle_diag.rs).
    let mut idle_wall_ns: Option<u128> = None;
    // P316: counter baseline BEFORE the first allocator call (the workload materializes the heap
    // and publishes the requested THP config; read-back + strict verification happen after the run,
    // outside the timed region). Non-THP arms also snapshot (no observable effect).
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let thp_baseline = thp::baseline();
    let seed: u64 = a[3].parse().expect("seed");
    assert!(
        scale > 0.0 && scale <= 2.0,
        "scale {scale} outside (0, 2]: the machine is shared"
    );
    p448_no_flush::begin(&a[1], arm, scale);
    let p448_on = p448_no_flush::active();
    if p448_on && p496_route_diag::active() {
        thp_die("P448 and P496 diagnostic modes are mutually exclusive");
    }
    let mut r = scenarios::Rng(seed | 1);
    let mut run = Run::new(arm);
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    let mut pre_timer = pre_timer_diag::begin(&a[1], arm, &mut run, p448_on);
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    )))]
    let pre_timer = pre_timer_diag::begin(&a[1], arm, &mut run, p448_on);
    let PreTimer {
        run_diag,
        diagnostics:
            (
                large_cache_config_conflicts_before,
                realloc_counters_pre,
                carve_first_pre,
                slow_path_pre,
                p404_active,
                p389_active,
                p429_pre,
            ),
        ..
    } = pre_timer;
    // P463: phase baseline snapshot immediately before the main wall timer (outside timed region); preflight excluded active P429.
    if p455_touch_diag::is_active() {
        p455_touch_diag::boundary("timer_start");
    }
    let p600_pre = p600_stack::begin(arm);
    let t = Instant::now();
    match a[1].as_str() {
        // Task #401: `grow64` routes through the free-window Callgrind marker
        // (targeted diagnostic builds only; `grow1k` below passes `false`).
        "grow64" => {
            if p448_on {
                p448_no_flush::run_scenario(&mut run, &mut r, "grow64");
            } else {
                // P467 fix: ID vector created only under the targeted diag gate (see p428_targeted.rs).
                let mut p428_ids = p428_targeted::target_ids();
                scenarios::grow_fixed(&mut run, 64, GIB * scale, true, p428_ids.as_mut());
            }
        }
        "grow1k" => {
            // Untargeted scenario: NO ID vector (never allocated, no pushes).
            scenarios::grow_fixed(&mut run, 1024, GIB * scale, false, None);
        }
        "growmix" => {
            if p448_on {
                p448_no_flush::run_scenario(&mut run, &mut r, "growmix");
            } else {
                // Task #401/P428: ID-vector collection plus targeted free-window marker (p428_targeted.rs).
                p428_targeted::growmix_marker(&mut run, &mut r, arm, GIB * scale);
            }
        }
        "regrow" => {
            let half = GIB * scale / 2.0;
            let mut v = Vec::new();
            scenarios::grow_mix(&mut run, &mut r, half, &mut v, &mut None);
            // P504: first-fill count; lifetime seg_reserved includes the second phase.
            compact_prefix_diag::record_fill_boundary();
            let mut keep = Vec::with_capacity(v.len());
            for (i, b) in v.into_iter().enumerate() {
                if i % 2 == 1 {
                    run.free(b.0, b.1);
                } else {
                    keep.push(b);
                }
            }
            // Task #389: partial-free boundary (a real regrow milestone:
            // even-index blocks freed, keepers retained); compile-time gated
            // by PHASE_DIAG (build-time `WJ_PHASE_DIAG`).
            if phase_diag::PHASE_DIAG {
                phase_diag::mark_partial_free();
            }
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit"
            ))]
            {
                pre_timer.p222.2 = proc_memstat::snapshot().rss / 1024;
                if matches!(arm, Arm::Sefer) {
                    pre_timer.p222.3 = SEFER.dbg_current_pooled_count();
                }
            }
            scenarios::grow_mix(&mut run, &mut r, half, &mut keep, &mut None);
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
        // P422 idle protocol: the EXACT unchanged `large_dense` body, then
        // (checkpoint) pause / no-pause, ONE Large op, checkpoints, free.
        // The published wall_ns covers ONLY the dense phase; see idle_diag.rs.
        "large_dense_idle1" | "large_dense_idle1_nopause" => {
            let dense_t = Instant::now();
            scenarios::large_dense(&mut run, &mut r, scale);
            let dense_ns = dense_t.elapsed().as_nanos();
            idle_wall_ns = Some(idle_diag::idle_tail(
                &mut run, arm, &a[1], &idle_pre, dense_ns,
            ));
        }
        "vecgrow" => scenarios::vecgrow(&mut run, scale),
        // Task #366: P337 realloc-chain scenarios (warm-up chain already ran
        // before the timer, outside the counter/advice window).
        "realloc_x2_cold" | "realloc_x2_warm" => scenarios::realloc_chain_x2(&mut run),
        "realloc_x1p25" => scenarios::realloc_chain_x1p25(&mut run),
        x => panic!("unknown scenario {x}"),
    }
    // Stop the timer immediately after the scenario workload, before readback/diagnostics, so `wall_ns` measures only the measured region.
    // Idle rows substitute the dense-phase timer; the outer timer spans the pause and is deliberately discarded.
    let wall_ns = match idle_wall_ns {
        Some(ns) => ns,
        None => t.elapsed().as_nanos(),
    };
    let p455_phase_json = p455_touch_diag::finish();
    // P429: close the phase accumulators and P481 delta window immediately
    // after the timer stop (checked subtraction + readbacks, fail-closed).
    let p600_json = p600_stack::finish(&a[1], arm, p600_pre);
    let p429 = p429_diag::finish(&a[1], arm, p429_pre, run.take_p429());
    // Task #389: window-end phase boundary only when active — real getrusage immediately after timer stop, so it never enters ns_per_op.
    // Closes the terminal `window_end` interval for every active scenario (baseline→…→last free→window_end).
    if phase_diag::PHASE_DIAG && p389_active {
        phase_diag::mark_window_end();
    }
    // P316/P404: exactly ONE final sample AFTER the timer stops, at a
    // location chosen by the flag captured BEFORE the timer from
    // `tail_diag::begin` (no state access, no lock after wall_ns):
    // - diagnostic ACTIVE (p404_active): the sample is taken IMMEDIATELY
    //   here, before every other post-run diagnostic read, so the
    //   `final_frees` D3 delta spans the teardown frees plus the post-timer
    //   wall_ns/timer-stop bookkeeping and this immediately placed existing
    //   P316 sample (including that sample's probe work); the stat read's
    //   own self-effects at the D3 endpoint are not separately attributable;
    //   no uniformity claim is made. It excludes the unrelated
    //   realloc/lookup/large-cache/THP post-run diagnostics below;
    // - diagnostic OFF: the sample stays at its EXACT original late
    //   location (below, after `smaps::per_op`), so every pre-existing run
    //   without `G1_TAIL_DIAG=1` keeps byte-identical sampled
    //   `anon_huge_peak`/sampler behavior (zero-change baseline).
    // No second sample exists in either case.
    if p404_active {
        scenarios::sample_smaps(&mut run);
    }
    // Task #366: realloc-counter delta over [timer start, timer stop), fail-closed; non-Sefer arms report `null` — full semantics in realloc_diag.rs docs.
    let realloc_delta = if matches!(arm, Arm::Mi | Arm::Sys) {
        None
    } else {
        realloc_diag::delta_window(realloc_counters_pre)
    };
    // Task #388: carve-first counter delta over [timer start, timer stop),
    // then the P419 fail-closed activation oracle (small scenarios only).
    let carve_first_delta = carve_first_diag::finish_window(carve_first_pre, arm, &a[1]);
    // Task #388 slot repair: fail-closed requested/resolved carve-first
    // readback gate (n/a off-feature); dies BEFORE any JSON on a mismatch.
    carve_first_diag::readback_gate(arm);
    // Task #371: slow-path counter delta + fail-closed activation oracle
    // (slow_path_diag.rs); P448 skips it (no P371 population in bounded batch).
    let slow_delta = if p448_on {
        None
    } else {
        slow_path_diag::finish(arm, &a[1], slow_path_pre)
    };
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
    let fresh_advice_json = thp::fresh_advice_finish(arm, pre_timer.thp.0);
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let auto_telemetry_json = thp::auto_telemetry_finish(arm, pre_timer.thp.1);
    #[cfg(not(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    )))]
    let fresh_advice_json = if matches!(
        arm,
        Arm::SeferRm1 | Arm::SeferRm4 | Arm::SeferRmmin1 | Arm::SeferNoadv | Arm::SeferOff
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
    // P316: diagnostic-OFF runs keep the EXACT original late final-sample
    // location (the end state can be the peak, e.g. scenarios whose teardown
    // is only the `free_all` above already sampled; this covers scenarios
    // ending without a sampled teardown). Diagnostic-ACTIVE runs already
    // sampled immediately after the timer above; no second sample exists.
    if !p404_active {
        scenarios::sample_smaps(&mut run);
    }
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
    let p222_seg_reserved_delta = seg_reserved.saturating_sub(pre_timer.p222.0);
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    let p222_seg_released_delta = seg_released.saturating_sub(pre_timer.p222.1);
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
        .saturating_sub(pre_timer.reuse_before);
    let os = thp_request_json(os, arm, pool_req, pool_res, THP_N);
    #[cfg(all(feature = "internals", feature = "bench-internals", feature = "alloc-decommit"))]
        let os = format!(
            "{os},\"p222_pool_req\":4,\"p222_pool_res\":{p222_pool_res},\"p222_adaptive_ceiling_req\":{p222_adaptive_ceiling_req},\"p222_adaptive_ceiling_resolved\":{p222_adaptive_ceiling_resolved}"
        );
    // Path activation of TH-1 (Linux): huge-page-backed bytes at the last unified sample peak
    // (`ANON_HUGE_PEAK` is only written by `smaps::sample`, whose final call already happened
    // after the timer) and at the end of the run (separate terminal observation, not a peak).
    let os = format!(
        "{os},\"anon_huge_peak\":{},\"anon_huge_end\":{}",
        ANON_HUGE_PEAK.load(std::sync::atomic::Ordering::Relaxed),
        anon_huge_bytes()
    );
    let os = match run.seg.as_ref() {
        Some(m) => format!("{os}{}", m.json()),
        None => os,
    };
    // P316: the strict requested/resolved/process + conflicts + bytes JSON is attached
    // to EVERY run of the THP arms (other arms keep their exact previous JSON shape — no new field).
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let os = if matches!(
        arm,
        Arm::SeferStackA
            | Arm::SeferStackB
            | Arm::SeferStackC
            | Arm::SeferThp2
            | Arm::SeferThp2Cache2g
            | Arm::SeferThp2Cache2gPrefix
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
        Arm::SeferRm1 | Arm::SeferRm4 | Arm::SeferRmmin1 | Arm::SeferNoadv | Arm::SeferOff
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
    // Task #366: advice attempts, applicability, rm1 oracle gate, `realloc_counters` JSON.
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
        feature = "bench-internals"
    ))]
    let realloc_advice_attempts =
        realloc_diag::advice_attempts(pre_timer.thp.0.map(|snap| snap[1][0]));
    #[cfg(not(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
        feature = "bench-internals"
    )))]
    let realloc_advice_attempts = realloc_diag::advice_attempts(None);
    let realloc_advice_applicable = realloc_diag::advice_applicable(arm, &a[1]);
    realloc_diag::rm1_oracle_gate(arm, &a[1], realloc_delta, realloc_advice_attempts);
    let os = format!(
        "{os},\"realloc_counters\":{}",
        realloc_diag::counters_json(
            realloc_delta,
            realloc_advice_attempts,
            realloc_advice_applicable,
            wall_ns
        )
    );
    // Task #371: appended `slow_path_counters` object (one shared formatter).
    let os = format!(
        "{os},\"slow_path_counters\":{}",
        slow_path_diag::counters_json(slow_delta)
    );
    // P496 suppresses decisive P428 fragments; ordinary mode is unchanged.
    let p496_on = p496_route_diag::active();
    // Task #401: appended `free_interval_counters` object — ONLY the targeted
    // diagnostic builds (`WJ_PHASE_DIAG` AND `bench-internals`) for the two
    // targeted scenarios; raw within-marker deltas plus an explicit scope
    // string. `mi` reports null for the Sefer-only counter deltas (the marker
    // itself still ran exactly once). Every untargeted scenario and every
    // clean build keeps the field absent — no new keys in clean builds.
    let os = if !p448_on
        && !p496_on
        && slow_path_diag::callgrind_free_gate()
        && matches!(a[1].as_str(), "grow64" | "growmix")
    {
        format!(
            "{os},\"free_interval_counters\":{}",
            slow_path_diag::free_interval_json()
        )
    } else {
        os
    };
    // P461 (task #410): `free_window_ns` (the timed marker interval, never
    // the replay) plus the fail-closed flush-ablation report, for the two
    // targeted free-window scenarios under the diagnostic gate. The
    // diverted-flush REPLAY runs INSIDE `flush_ablation_json` — strictly
    // AFTER the wall timer stopped above — so every timed region ends with
    // the exact allocator state the un-ablated run would have. Appended
    // keys only; every clean build keeps the field absent.
    #[cfg(feature = "bench-internals")]
    let os = if !p448_on
        && !p496_on
        && slow_path_diag::callgrind_free_gate()
        && matches!(a[1].as_str(), "grow64" | "growmix")
    {
        format!("{os},{}", slow_path_diag::flush_ablation_json(arm))
    } else {
        os
    };
    let os = format!("{os}{}", p448_no_flush::json_suffix(&a[1], wall_ns));

    // Task #388 slot repair: build identity (`binary_mode`) and the
    // requested/resolved carve-first readback fields, printed for EVERY arm
    // (n/a nulls where not applicable).
    let os = format!(
        "{os},\"binary_mode\":\"{}\",{}",
        carve_first_diag::BINARY_MODE,
        carve_first_diag::readback_json(arm)
    );
    // Task #388: appended `carve_first_counters` object, `sefer_carve1` arm only.
    let os = carve_first_diag::telemetry_os(os, arm, carve_first_delta);
    // P504: first-call-wins fill/peak snapshot (regrow already recorded).
    compact_prefix_diag::record_fill_boundary();
    let os = format!(
        "{os},{}",
        compact_prefix_diag::telemetry_json(compact_activation)
    );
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
        Some(f) => format!("{os}{}", f.json(wall_ns)),
        None => os,
    };
    #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-decommit"
        ))]
        let os = format!(
            "{os},\"p222_seg_reserved_delta\":{p222_seg_reserved_delta},\"p222_seg_released_delta\":{p222_seg_released_delta},\"p222_reuse_delta\":{reuse_delta},\"p222_pool_after_partial_shrink\":{},\"p222_post_shrink_rss_kib\":{}",
        pre_timer.p222.3,
        pre_timer.p222.2
        );
    // Append post-run diagnostic JSON, including strict large-cache config evidence.
    let os = format!("{os}{large_cache_json}");
    // P422: idle rows append the `idle_protocol` object (empty otherwise —
    // every existing row keeps byte-identical JSON). Fail-closed: an idle
    // row (`idle_wall_ns.is_some()`) with no stored record dies exit 2.
    let os = idle_diag::json_suffix(os, idle_wall_ns.is_some());
    // P429: appended `p429_activation` / `p429_windows` (empty suffix on
    // every non-P429 row, so those records keep byte-identical JSON).
    let os = format!("{os}{p600_json}");
    let os = format!("{os}{}", p429.suffix());
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT elapsed_ns={wall_ns}");
    // Preserve the Option: a missing sample is JSON `null`, never a fabricated 0.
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
    println!("RESULT p222_pool_after_partial_shrink={}", pre_timer.p222.3);
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_post_shrink_rss_kib={}", pre_timer.p222.2);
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
    // P404: appended tail_* keys only (empty string = diagnostic off, JSON
    // bytes unchanged); the four tail_* fields are JSON null off Linux.
    let tail_json = tail_diag::finish_json();
    // Task #389: appended phase_deltas key only (empty string = diagnostic
    // off, JSON bytes unchanged); null off Linux when explicitly enabled.
    // Task #389: phase_deltas is suppressed while P448 or P496 is active.
    let phase_json = if phase_diag::PHASE_DIAG && !p448_on && !p496_on {
        phase_diag::finish_json(p389_active)
    } else {
        String::new()
    };
    // P496 route and root marker are emitted once by json_suffix.
    let p496_json = p496_route_diag::json_suffix(&a[1]);
    if p496_on
        && (!p496_json.contains("\"p496_route\":")
            || !p496_json.contains("\"p496_diagnostic_only\":true"))
    {
        thp_die("P496 diagnostic active but finished suffix lacks route key or root marker");
    }
    let os = format!("{os}{p496_json}");
    // P496: the route observer runs inside this timer, so latency is JSON null (P463 is exclusive).
    let (ns_json, ns_raw_json) = if p496_on {
        if !p455_phase_json.is_empty() {
            thp_die("P463 and P496 diagnostic modes are mutually exclusive");
        }
        ("null".to_string(), "null".to_string())
    } else {
        (format!("{ns:.3}"), format!("{ns_raw:.3}"))
    };
    println!(
        "{{\"scenario\":\"{}\",\"arm\":\"{}\",\"seed\":{seed},\"scale\":{scale},\"ops\":{},\"ns_per_op\":{ns_json},\"peak_rss\":{},\"end_rss\":{},\"checksum\":{},\"smaps_errors\":{},\"sampling_ns\":{sampling_in_timer_ns},\"ns_per_op_raw\":{ns_raw_json}{os}{tail_json}{phase_json}{p455_phase_json}}}",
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
