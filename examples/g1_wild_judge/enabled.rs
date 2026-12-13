use std::time::Instant;

// P316 `sefer_thp2` / `sefer_thp4`, G1 `sefer_rm1` / `sefer_rm4` (see thp.rs)
// and the task-#410 `sefer_rmmin1` arm: compiled ONLY under `all(internals,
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

/// P404 `large_dense` tail diagnostic (`G1_TAIL_DIAG=1`): D3 minflt phase
/// deltas, D1 anonymous-VMA census, D5 smaps_rollup, D6 host THP — all at
/// the existing sample_smaps cadence, see the module docs.
#[path = "tail_diag.rs"]
mod tail_diag;

/// Task #389 phase diagnostic (build-time `WJ_PHASE_DIAG`, the `WJ_THP`
/// idiom): getrusage-based
/// minflt/majflt/utime/stime boundary deltas for grow64 / growmix / regrow
/// and null-with-reason intervals for the mixed wild/phase streams (see the
/// module docs in phase_diag.rs).
#[path = "phase_diag.rs"]
mod phase_diag;

/// Per-run diagnostics and large-cache config evidence live in diag.rs.
#[path = "diag.rs"]
mod diag;

/// Task #388 `sefer_carve1` diagnostics (see module docs in carve_first_diag.rs).
#[path = "carve_first_diag.rs"]
mod carve_first_diag;

/// `WJ_PROF=1` buckets (WILD-1), extracted verbatim from this file (code
/// transfer only, no behavior change).
#[path = "prof.rs"]
mod prof;
use prof::Prof;

/// Task #366 realloc-observability helpers (see module docs in realloc_diag.rs).
#[path = "realloc_diag.rs"]
mod realloc_diag;
/// Task #371 P371 slow-path diagnostic helpers (see slow_path_diag.rs).
#[path = "slow_path_diag.rs"]
mod slow_path_diag;

/// P422/task #391 G1 idle measurement protocol (large_dense + fixed pause
/// + ONE Large op, three checkpoints, fail-closed AdviceCapture cause-tag
/// oracle). See the module docs there.
#[path = "idle_diag.rs"]
mod idle_diag;

/// Request-config/readback helpers split verbatim out of `idle_diag.rs`
/// (structure limit); same exact availability conjunction as their call
/// sites there.
#[path = "idle_config.rs"]
mod idle_config;

/// Task #395 `sefer_pool` THP-request JSON serialization (clean transfer from
/// this file, emitted bytes identical).
#[path = "thp_request.rs"]
mod thp_request;
use thp_request::thp_request_json;

/// Scenario helpers and workloads (existing ones extracted verbatim; new
/// `large_dense` / `vecgrow` of task #353). See the module docs there.
#[path = "scenarios.rs"]
mod scenarios;

#[path = "arm.rs"]
mod arm;
use arm::Arm;

/// THP/idle arm availability gates and the THP failure exit — moved
/// verbatim into `arm_gates.rs` (structure-limit split); identical cfg
/// gates, docs, and `super::` reachability for every sibling module.
#[path = "arm_gates.rs"]
mod arm_gates;
// `allow(unused_imports)`: the availability consts are consumed only by the
// sibling diagnostic modules via `super::`, never in this file directly.
#[allow(unused_imports)]
use arm_gates::{thp_die, IDLE_ARMS_AVAILABLE, THP_ARMS_AVAILABLE};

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
/// `SEFER_POOL` is only referenced under production internals benchmarking.
#[cfg(all(feature = "internals", feature = "bench-internals"))]
use dispatch::SEFER_POOL;
/// Pool-size / THP knobs: split verbatim out of this file (file-length
/// limit); see `dispatch.rs`.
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

/// Per-run workload state (`Run`) and the `Blocks` handle list — moved
/// verbatim into `run.rs` (file-length limit); the sibling scenario/diagnostic
/// modules keep reaching it through `super::` exactly as before.
#[path = "run.rs"]
mod run;
// `allow(unused_imports)`: `Blocks` is consumed only by the sibling scenario
// modules via `super::`, never in this file directly.
#[allow(unused_imports)]
use run::{Blocks, Run};

pub(super) fn run_main() {
    let a: Vec<String> = std::env::args().collect();
    assert!(
        a.len() >= 4,
        "usage: g1_wild_judge <scenario> <sefer|sefer_pool|sefer_cache512m|sefer_cache1g|sefer_cache2g|sefer_carve0|sefer_carve1|sefer_idle1|sefer_cache1g_idle1|sefer_cache2g_idle1|mi|sys> <seed> [scale]"
    );
    let arm = arm::select_arm(&a[2]);
    // P461 (task #410): resolve the process-once `WJ_FLUSH_ABLATE` decision
    // ONCE at judge startup, under the diagnostic gate, strictly BEFORE the
    // first workload allocation — never lazily at marker entry. Invalid
    // values fail closed here (exit 2); absent/0 = OFF (real flush route),
    // 1 = ON (diverted route, true flush replayed post-timer).
    #[cfg(feature = "bench-internals")]
    if slow_path_diag::callgrind_free_gate() {
        slow_path_diag::flush_ablate_startup();
    }
    // P422: idle-scenario gate + AdviceCapture arming BEFORE the scenario
    // (exit 2 before the workload/JSON on any unavailability or error).
    let idle_pre = idle_diag::begin(&a[1], arm);
    // P422: idle rows publish the dense-phase timer instead of the outer
    // protocol-spanning one (see idle_diag.rs); None everywhere else.
    let mut idle_wall_ns: Option<u128> = None;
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
    scenarios::realloc_prepare(&mut run, &a[1]);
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
    // Task #366: passive process-wide counter window — see realloc_diag.rs.
    let realloc_counters_pre = realloc_diag::counters_now();
    // Task #388: carve-first counter snapshot BEFORE the timer (same point
    // as the realloc window above; oracle consumes it only for `sefer_carve1`).
    let carve_first_pre = carve_first_diag::counters_now();
    // Task #371: passive slow-path counter snapshot right before the timer
    // (zero placeholder for mi/sys; see slow_path_diag.rs).
    let slow_path_pre = slow_path_diag::begin(arm);
    // P404: tail-diagnostic baseline (D3 minflt + D6 host THP begin) taken
    // here — AFTER the existing pre-run snapshots/counter baselines above,
    // so the baseline minflt is not charged with any preparatory
    // diagnostics — and immediately BEFORE the timer and the workload;
    // no-op unless large_dense and G1_TAIL_DIAG=1. Mandatory Linux reads
    // fail closed (exit 2). The returned flag is captured HERE, before the
    // timer, so the post-timer sample placement below needs no state access
    // after wall_ns (no lock that could contribute minflt to `final_frees`).
    let p404_active = tail_diag::begin(&a[1]);
    // Task #389: phase-diagnostic baseline (cumulative getrusage counters)
    // taken here, immediately before the timer; compile-time gated by
    // PHASE_DIAG (build-time `WJ_PHASE_DIAG`, the `WJ_THP` idiom) — clean
    // builds without it contain no STATE read, lock or allocation here. When
    // active the scenario gate applies (grow64/growmix/regrow/wild/phase;
    // fail-closed on Linux; off Linux the appended JSON is null). The flag is
    // captured BEFORE the timer like p404_active above.
    let p389_active = if phase_diag::PHASE_DIAG {
        phase_diag::begin(&a[1])
    } else {
        false
    };
    let t = Instant::now();
    match a[1].as_str() {
        // Task #401: `grow64` routes through the free-window Callgrind marker
        // (targeted diagnostic builds only; `grow1k` below passes `false`).
        "grow64" => scenarios::grow_fixed(&mut run, 64, GIB * scale, true),
        "grow1k" => scenarios::grow_fixed(&mut run, 1024, GIB * scale, false),
        "growmix" => {
            let mut v = Vec::new();
            scenarios::grow_mix(&mut run, &mut r, GIB * scale, &mut v);
            // Task #401: targeted free-window Callgrind diagnostic — the
            // marker wraps EXACTLY the interval just after `fill_complete`
            // (marked inside `grow_mix` above) up to (excluding) the P421
            // end hook `free_complete`, which runs as the FIRST action after
            // the marker returns, outside collection and BEFORE the
            // post-marker counter snapshot: shuffle, then the `free_all`
            // workload teardown. Counter snapshots sit strictly OUTSIDE the
            // marker call. Untargeted builds (gate
            // false) keep the exact original direct calls below.
            if slow_path_diag::callgrind_free_gate() {
                let pre = slow_path_diag::free_interval_begin(arm);
                // P461 (task #410): arm the flush-ablation window BEFORE the marker; capacity = `v.len()` + fixed slack (`slow_path_diag`).
                #[cfg(feature = "bench-internals")]
                let _ = slow_path_diag::flush_ablate_begin(
                    arm,
                    v.len() + slow_path_diag::FLUSH_ABLATE_CAP_SLACK,
                );
                // P461: `free_window_ns` times ONLY the marker body — the
                // P421 hook and the counter snapshots below stay OUTSIDE.
                #[cfg(feature = "bench-internals")]
                let p461_t0 = slow_path_diag::flush_ablate_time_start();
                scenarios::callgrind_free_growmix_interval(&mut run, &mut r, &mut v);
                #[cfg(feature = "bench-internals")]
                slow_path_diag::flush_ablate_time_stop(p461_t0);
                // P421 END boundary hook runs as the FIRST action after the
                // marker returns (outside Callgrind collection), BEFORE the
                // post-marker counter snapshot below; label unchanged.
                if phase_diag::PHASE_DIAG {
                    phase_diag::mark_free_complete();
                }
                // Post-marker counter snapshot (outside the marker; after the
                // P421 END mark, which performs no allocator activity for the
                // counters).
                slow_path_diag::free_interval_end(arm, &pre);
                // P461: `free_window_ns` was closed immediately after the
                // marker above; the diverted-flush replay runs strictly
                // post-timer in `flush_ablation_json`.
            } else {
                scenarios::shuffle(&mut r, &mut v);
                scenarios::free_all(&mut run, v);
            }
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
    // Stop the timer immediately after the scenario workload, BEFORE any THP
    // readback/verification or diagnostics, so `wall_ns` measures only the
    // measured region. Idle rows substitute the dense-phase timer (the outer
    // timer spans the pause and is deliberately discarded).
    let wall_ns = match idle_wall_ns {
        Some(ns) => ns,
        None => t.elapsed().as_nanos(),
    };
    // Task #389: window-end phase boundary, ONLY when the phase diagnostic
    // is active — a real getrusage read immediately after the timer stop,
    // so it never enters ns_per_op. Closes the terminal `window_end`
    // interval for every active scenario (baseline→…→last free→window_end).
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
    // Task #371: slow-path counter delta over the same window plus the
    // fail-closed activation oracle (slow_path_diag.rs).
    let slow_delta = slow_path_diag::finish(arm, &a[1], slow_path_pre);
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
    let os = thp_request_json(os, arm, pool_req, pool_res, THP_N);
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
        realloc_diag::advice_attempts(_fresh_advice_pre.map(|snap| snap[1][0]));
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
    // Task #401: appended `free_interval_counters` object — ONLY the targeted
    // diagnostic builds (`WJ_PHASE_DIAG` AND `bench-internals`) for the two
    // targeted scenarios; raw within-marker deltas plus an explicit scope
    // string. `mi` reports null for the Sefer-only counter deltas (the marker
    // itself still ran exactly once). Every untargeted scenario and every
    // clean build keeps the field absent — no new keys in clean builds.
    let os =
        if slow_path_diag::callgrind_free_gate() && matches!(a[1].as_str(), "grow64" | "growmix") {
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
    let os =
        if slow_path_diag::callgrind_free_gate() && matches!(a[1].as_str(), "grow64" | "growmix") {
            format!("{os},{}", slow_path_diag::flush_ablation_json(arm))
        } else {
            os
        };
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
            "{os},\"p222_seg_reserved_delta\":{p222_seg_reserved_delta},\"p222_seg_released_delta\":{p222_seg_released_delta},\"p222_reuse_delta\":{reuse_delta},\"p222_pool_after_partial_shrink\":{partial_pool},\"p222_post_shrink_rss_kib\":{post_shrink_rss}"
        );
    // Append post-run diagnostic JSON, including strict large-cache config evidence.
    let os = format!("{os}{large_cache_json}");
    // P422: idle rows append the `idle_protocol` object (empty otherwise —
    // every existing row keeps byte-identical JSON). Fail-closed: an idle
    // row (`idle_wall_ns.is_some()`) with no stored record dies exit 2.
    let os = idle_diag::json_suffix(os, idle_wall_ns.is_some());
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
    // P404: appended tail_* keys only (empty string = diagnostic off, JSON
    // bytes unchanged); the four tail_* fields are JSON null off Linux.
    let tail_json = tail_diag::finish_json();
    // Task #389: appended phase_deltas key only (empty string = diagnostic
    // off, JSON bytes unchanged); null off Linux when explicitly enabled.
    // Compile-time gated by PHASE_DIAG: off builds never call into the
    // module at all.
    let phase_json = if phase_diag::PHASE_DIAG {
        phase_diag::finish_json(p389_active)
    } else {
        String::new()
    };
    println!(
        "{{\"scenario\":\"{}\",\"arm\":\"{}\",\"seed\":{seed},\"scale\":{scale},\"ops\":{},\"ns_per_op\":{ns:.3},\"peak_rss\":{},\"end_rss\":{},\"checksum\":{},\"smaps_errors\":{},\"sampling_ns\":{sampling_in_timer_ns},\"ns_per_op_raw\":{ns_raw:.3}{os}{tail_json}{phase_json}}}",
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
