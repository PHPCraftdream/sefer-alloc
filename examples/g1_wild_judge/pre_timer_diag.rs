//! Pre-timer baseline and diagnostic setup transferred from enabled.rs.

#[cfg(all(feature = "internals", feature = "bench-internals"))]
use super::SEFER;
use super::{
    arm::Arm, carve_first_diag, diag, p429_diag, phase_diag, realloc_diag, scenarios,
    slow_path_diag, tail_diag, PreTimer, Run,
};

/// Take the existing baselines at their original location relative to
/// `Run::new`, `realloc_prepare`, and `Instant::now()`.
pub(super) fn begin(scenario: &str, arm: Arm, run: &mut Run, p448_on: bool) -> PreTimer {
    // Binary-origin feature identity for the P435 slot, emitted before the timer; printed only
    // by feature-on builds or when the slot sets WJ_P435_MARK, so ordinary stdout is unchanged.
    if cfg!(feature = "free-route-bank-first") || std::env::var_os("WJ_P435_MARK").is_some() {
        println!(
            "RESULT p435_bank_first={}",
            cfg!(feature = "free-route-bank-first")
        );
    }
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    let reuse_before = match arm {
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
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    let (reserves_before_run, releases_before_run) = run_diag.seg_counters();
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    )))]
    let _ = run_diag.seg_counters();
    scenarios::realloc_prepare(run, scenario);
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let fresh_advice_pre = super::thp::fresh_advice_start(arm);
    // Task #358: Auto telemetry baseline for the Auto arms, also taken
    // BEFORE the first allocator call of the run (the same point as the
    // fresh-advice baseline above; the result is read after the timer
    // stops). Other arms (including `sefer_usable8`) take nothing.
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let auto_pre = super::thp::auto_telemetry_start(arm);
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
    let p404_active = tail_diag::begin(scenario);
    // Task #389: phase-diagnostic baseline (cumulative getrusage counters)
    // here, immediately before the timer; compile-time gated by PHASE_DIAG
    // (build-time `WJ_PHASE_DIAG`, the `WJ_THP` idiom) — clean builds fold it
    // out. Active scenario gate: grow64/growmix/regrow/wild/phase (fail-closed
    // on Linux; null appended JSON off Linux). P448 suppresses P389 entirely
    // (no baseline, `window_end` boundary read, or `phase_deltas` entry).
    let p389_active = if phase_diag::PHASE_DIAG && !p448_on {
        phase_diag::begin(scenario)
    } else {
        false
    };
    // Task #555 (P622 D0): baseline snapshots immediately after the P389
    // baseline read (so the P622 work falls into the following measured
    // interval, like every other boundary hook). `begin` is a strict no-op
    // when the D0 capture is inactive (no flags); it FAILS CLOSED when
    // `WJ_P622_D0_DIAG` is set but the configuration is inactive or the arm
    // is outside the D0 arm list.
    if p389_active || super::p622_d0_diag::D0_REQUESTED {
        super::p622_d0_diag::begin(scenario, arm);
    }
    // P429: install the per-phase accumulators and take the P481 counter
    // baseline immediately before the timer; both are closed immediately
    // after `wall_ns` (see p429_diag.rs). No-op outside the diagnostic row.
    run.set_p429(scenario);
    let p429_pre = p429_diag::begin(scenario, arm);
    PreTimer {
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        reuse_before,
        run_diag,
        #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-decommit"
        ))]
        p222: (reserves_before_run, releases_before_run, 0, 0),
        #[cfg(all(
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        thp: (fresh_advice_pre, auto_pre),
        diagnostics: (
            large_cache_config_conflicts_before,
            realloc_counters_pre,
            carve_first_pre,
            slow_path_pre,
            p404_active,
            p389_active,
            p429_pre,
        ),
    }
}
