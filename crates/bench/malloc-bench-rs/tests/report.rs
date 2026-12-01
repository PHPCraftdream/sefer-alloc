//! Tests for the two-axis reporting added by task #249 finding 2:
//! the legacy worker-window axis (unchanged) plus the end-to-end
//! completed-pairs axis exposed by `run_report`/`run_report_with`.
//!
//! Oracles (counterfactual — each would fail on the pre-#249 harness or a
//! broken counter wiring):
//! - balance: every successful (nonnull) allocation is freed exactly once,
//!   so `allocations == frees` and `completed_pairs == allocations` (counts
//!   prefill/teardown; failed null allocs are not counted).
//! - handoff conservation: for successful sends,
//!   `handoff_sent == received_in_worker + received_after_join`.
//! - T=1 negative control: the `n_threads > 1` gate means no send is ever
//!   attempted, so all three handoff counters stay zero while
//!   `completed_pairs` is still meaningful.
//! - boundary sanity (structural, no wall-clock thresholds):
//!   `worker_window <= end_to_end` and both throughputs are positive.
//! - deterministic late receipt (doc-hidden test-only probe, 2 threads): a
//!   real, successful handoff SENT only after EVERY worker has stamped its
//!   end (the receiver stamps its end, signals, and returns its `rx`; the
//!   sender waits for that signal before sending) shows up as
//!   `received_after_join >= 1` with `received_in_worker == 0`, still
//!   satisfies `handoff_sent == received_in_worker + received_after_join`,
//!   and is excluded from BOTH the legacy numerator (`worker_window_ops`)
//!   and the legacy worker window `worker_window` (which ends at the latest
//!   worker end stamp, now provably before the send). The receipt itself
//!   proves the post-join cleanup ran (the block was freed by the post-join
//!   sweep); no wall-clock threshold (not even `late_drain_ns > 0`) is
//!   asserted, because timer resolution can legitimately produce a
//!   zero-length sweep.

use malloc_bench_rs::{
    run, run_report, run_report_late_handoff_probe, run_report_with, sweep, Config, RunReport,
    Workload,
};
use std::alloc::System;

fn small_cfg(threads: usize) -> Config {
    Config {
        threads,
        steps_per_thread: 5_000,
        working_set: 32,
        mstress_blocks: 16,
    }
}

fn assert_axes_consistent(rep: &malloc_bench_rs::RunReport) {
    assert!(
        rep.worker_window_ops_per_sec > 0.0,
        "legacy worker-window throughput must stay positive, got {}",
        rep.worker_window_ops_per_sec
    );
    assert!(
        rep.completed_pairs > 0,
        "completed pairs must be non-zero, got {}",
        rep.completed_pairs
    );
    assert_eq!(
        rep.worker_window_ops_per_sec,
        rep.worker_window_ops as f64 / rep.worker_window.as_secs_f64(),
        "the reported worker-window rate must use the reported worker_window_ops numerator"
    );
    assert_eq!(
        rep.allocations, rep.frees,
        "free-exactly-once discipline: allocations must equal frees"
    );
    assert_eq!(
        rep.completed_pairs, rep.allocations,
        "each pair is counted once, at its allocation"
    );
    assert_eq!(
        rep.handoff_sent,
        rep.received_in_worker + rep.received_after_join,
        "successful handoffs must balance: sent = in_worker + after_join"
    );
    assert!(
        rep.worker_window <= rep.end_to_end,
        "end_to_end spans at least the worker window (setup + join + late drain)"
    );
    assert!(
        rep.end_to_end_pairs_per_sec > 0.0,
        "end-to-end completed-pairs throughput must be positive, got {}",
        rep.end_to_end_pairs_per_sec
    );
    let expected = rep.completed_pairs as f64 / rep.end_to_end.as_secs_f64();
    let rel_err = (rep.end_to_end_pairs_per_sec - expected).abs() / expected;
    assert!(
        rel_err < 1e-9,
        "end_to_end_pairs_per_sec must equal completed_pairs / end_to_end \
         (expected {expected}, got {}, rel err {rel_err})",
        rep.end_to_end_pairs_per_sec
    );
    assert!(
        rep.setup_duration <= rep.end_to_end,
        "setup is contained in the end-to-end span"
    );
}

#[test]
fn larson_report_axes_are_consistent_with_handoffs() {
    let rep = run_report(Workload::Larson, &small_cfg(2), || System);
    assert_axes_consistent(&rep);
    assert!(
        rep.handoff_sent > 0,
        "T=2 larson must exercise the handoff path, sent={}",
        rep.handoff_sent
    );
}

#[test]
fn mstress_report_axes_are_consistent_with_handoffs() {
    let rep = run_report(Workload::Mstress, &small_cfg(2), || System);
    assert_axes_consistent(&rep);
    assert!(
        rep.handoff_sent > 0,
        "T=2 mstress must exercise the handoff path, sent={}",
        rep.handoff_sent
    );
}

#[test]
fn t1_is_handoff_negative_control_with_meaningful_pairs() {
    for workload in [Workload::Larson, Workload::Mstress] {
        let rep = run_report(workload, &small_cfg(1), || System);
        assert_axes_consistent(&rep);
        assert_eq!(
            rep.handoff_sent, 0,
            "T=1 must never attempt a cross-thread send"
        );
        assert_eq!(
            rep.received_in_worker + rep.received_after_join,
            0,
            "T=1 must never receive a handed-off block"
        );
        assert!(
            rep.completed_pairs > 0,
            "T=1 must still count completed pairs (incl. prefill/teardown)"
        );
    }
}

#[test]
fn legacy_axis_values_flow_through_run_and_run_with() {
    let ops = run(Workload::Larson, &small_cfg(2), || System);
    assert!(ops > 0.0, "legacy `run` must stay positive, got {ops}");
    let ops = run_report_with(Workload::Mstress, &small_cfg(2), || System, |_| {})
        .worker_window_ops_per_sec;
    assert!(
        ops > 0.0,
        "legacy axis via run_report_with must stay positive, got {ops}"
    );
}

#[test]
fn sweep_still_returns_legacy_axis() {
    let results = sweep(Workload::Larson, &small_cfg(1), &[1, 2], || System);
    assert_eq!(results.len(), 2);
    for (t, ops) in &results {
        assert!(
            *ops > 0.0,
            "sweep entry T={t} must have positive legacy ops/sec, got {ops}"
        );
    }
}

#[test]
fn late_handoff_is_deterministically_after_join_and_outside_legacy_axis() {
    // Zero steps: the probe workers only prefill `working_set` blocks (one
    // per worker), so the legacy numerator would be 0 even without the
    // injected handoff — making the exclusion of the late receipt exact.
    let cfg = Config {
        threads: 2,
        steps_per_thread: 0,
        working_set: 1,
        mstress_blocks: 16,
    };
    let rep: RunReport =
        run_report_late_handoff_probe(&cfg, || System, 1 /* sender */, 0 /* receiver */);

    // The controlled handoff really happened and really arrived late.
    assert_eq!(
        rep.handoff_sent, 1,
        "the probe must produce exactly one successful send, got {}",
        rep.handoff_sent
    );
    assert_eq!(
        rep.received_in_worker, 0,
        "the injected handoff is sent only AFTER the receiver's final \
         in-worker drain, so it must not be an in-worker receipt"
    );
    assert!(
        rep.received_after_join >= 1,
        "the injected handoff must surface as a post-join receipt, got {}",
        rep.received_after_join
    );
    assert_eq!(
        rep.handoff_sent,
        rep.received_in_worker + rep.received_after_join,
        "handoff conservation must hold across the join boundary"
    );

    // The late receipt is outside BOTH the legacy numerator and the legacy
    // worker window: with zero steps the summed legacy `ops` is exactly 0 —
    // the received block added nothing to it and its receipt is not timed as
    // in-window work. A `received_after_join` receipt is itself the proof
    // that the post-join cleanup sweep ran (it freed the block), so no
    // wall-clock threshold (not even `late_drain_ns > 0`) is asserted.
    assert_eq!(
        rep.worker_window_ops, 0,
        "legacy numerator must exclude the post-join receipt entirely, got {}",
        rep.worker_window_ops
    );

    // Free-exactly-once still holds across the late receipt: 2 prefills
    // (one per worker), the held block freed by the post-join sweep.
    assert_eq!(
        rep.allocations, rep.frees,
        "allocations must equal frees even when a handoff lands after join"
    );
    assert_eq!(rep.allocations, 2, "one prefill block per probe worker");
    assert_eq!(
        rep.completed_pairs, rep.allocations,
        "each pair counted once, at its allocation"
    );
    let expected = rep.completed_pairs as f64 / rep.end_to_end.as_secs_f64();
    let rel_err = (rep.end_to_end_pairs_per_sec - expected).abs() / expected;
    assert!(
        rel_err < 1e-9,
        "end_to_end_pairs_per_sec must equal completed_pairs / end_to_end"
    );
}
