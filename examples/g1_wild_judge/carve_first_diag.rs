//! Task #388 `sefer_carve1` diagnostics for the G1 wild judge, following the
//! `realloc_diag.rs` pattern: the carve-first counter delta window, the
//! fail-closed `sefer_carve1` activation oracle and the appended
//! `carve_first_counters` JSON object.
//!
//! Window semantics (same discipline as `realloc_diag.rs`): the passive
//! process-wide `SeferAlloc::dbg_carve_first_counters()` snapshot
//! `(attempts, issues, blocks_before_first_discovery, rescue_fallbacks,
//! rollbacks, config_conflicts)` is read once immediately BEFORE the timed
//! region (after the pre-run diagnostics, before the timer) and once strictly
//! AFTER the timer stops; the reported values are the per-counter deltas over
//! `[timer start, timer stop)` via CHECKED subtraction — a decreased counter
//! is an anomaly and dies (fail-closed, exit code 2) BEFORE any JSON output.
//!
//! Activation oracle (P419-exact, `sefer_carve1` arm ONLY): for the SMALL
//! scenarios `grow64` / `growmix` / `regrow` / `wild` / `phase` the run is
//! verified activated only when BOTH (a) the post-run
//! `SeferAlloc::dbg_carve_first_readback()` is `Some(true)` — the arm's
//! `carve_first(true)` config settled the process-level first-config-wins
//! switch on the cold bind — AND (b) the timed-window delta of
//! `carve_first_blocks_before_first_discovery` is > 0. The counter's exact
//! producer semantics pin (b): on EVERY carve-first-selected magazine refill
//! invocation (both MAG miss siblings, selection strictly BEFORE the first
//! discovery `drain_large_sidecar_ingress_hot_bounded`) the producer calls
//! `note_attempt()`; on the carve-first SHORT SUCCESS (`Served(n)`) it adds
//! exactly `n` — the blocks carved before that refill's first discovery — to
//! `CARVE_FIRST_BLOCKS_BEFORE_FIRST_DISCOVERY` (one discovery-marker epoch
//! per refill invocation, no cross-refill reset needed: each invocation's
//! Stage-0 probe runs before its own first discovery, so the per-refill
//! blocks are independent); every failure-with-fallback (rescue retry,
//! rollback, honest OOM) contributes 0. The timed-window delta is therefore
//! exactly the P419 activation sum: total blocks carved before the first
//! discovery, summed over the window's refills. Zero means the carve-first
//! path never actually served — the arm is NOT activated, and the run is
//! worthless as activation evidence.
//!
//! Fail-closed discipline: a `sefer_carve1` run of an oracle scenario
//! WITHOUT the `bench-internals` telemetry (the only builds with real
//! counter traffic), with a readback other than `Some(true)`, or with a zero
//! blocks delta dies with exit code 2 BEFORE any JSON — never a fallback,
//! never an unverified run. The LARGE scenarios (`large`, `large_dense`,
//! `vecgrow` and every realloc/burst scenario) are explicitly EXEMPT: they
//! are not oracle-covered and run unverified.
//!
//! Report shape (appended keys only; ONLY the `sefer_carve1` arm gets the
//! appended `carve_first_counters` object): all SIX counter deltas (real under
//! `carve-first` + `bench-internals`), `carve_first_counter_scope`
//! (process-wide delta window, timer start to stop) and
//! `carve_first_instrumentation` marking the timing identity:
//! `bench_internals_on_times_include_overhead` — the reported `wall_ns` and
//! per-op times INCLUDE the `bench-internals` instrumentation overhead;
//! nothing here promises uninstrumented performance. Without
//! `bench-internals` the object reports `null` deltas and
//! `bench_internals_off`; `sefer_carve1` reaches that shape only in a
//! shipping-timing build (below).
//!
//! Shipping-timing builds (task #564): a build with the build-time flag
//! `WJ_CARVE1_SHIPPING` and without `bench-internals` runs `sefer_carve1`
//! without the oracle, so its time carries no instrumentation. Such a record
//! is not activation evidence; the slot that sets the flag must prove the
//! activation with a separate `bench-internals` build. Without the flag the
//! oracle stays fail-closed.
//!
//! Task #388 slot repair additions (every record, appended keys only): the
//! build identity `binary_mode` (`feature_on` / `feature_off`, exact
//! `carve-first` feature gate) and the requested/resolved carve-first
//! readback fields `carve_first_requested` / `carve_first_resolved` — values
//! for the sefer-config arms of the feature-on build, JSON `null` (n/a) for
//! `mi`, `sys` and every arm of the feature-off build; the
//! requested/resolved pair is fail-closed (exit code 2, no JSON) on any
//! mismatch.

use super::Arm;

/// Task #388: the carve arms (`sefer_carve0` / `sefer_carve1`) exist only
/// under `feature = "carve-first"` (their `SeferConfig` /
/// `with_sefer_config` config surface and the registry carve-first flag are
/// feature-only); any other feature combination rejects the arms in
/// `select_arm` with exit code 2 before the workload. The `sefer_carve1`
/// oracle additionally REQUIRES `bench-internals` at run time (see the
/// module docs above) — availability here only gates arm selection.
#[cfg(feature = "carve-first")]
pub(super) const CARVE_ARMS_AVAILABLE: bool = true;
#[cfg(not(feature = "carve-first"))]
pub(super) const CARVE_ARMS_AVAILABLE: bool = false;

/// Task #388 slot repair (P419 §6 two-binary comparison): which judge binary
/// produced the record — `feature_on` (compiled with `feature =
/// "carve-first"`) or `feature_off` (without it). Every record carries this
/// field so the feature-off `sefer` baseline is DISTINCTLY identifiable from
/// any feature-on run, even though both share the arm name `sefer`; the
/// P419 validator keys arm coverage on the `(binary_mode, arm)` pair.
#[cfg(feature = "carve-first")]
pub(super) const BINARY_MODE: &str = "feature_on";
#[cfg(not(feature = "carve-first"))]
pub(super) const BINARY_MODE: &str = "feature_off";

/// Task #388 slot repair: fail-closed requested/resolved carve-first
/// readback gate, called AFTER the timer stops and BEFORE any JSON output.
/// For every arm whose config REQUESTS a carve-first value in this build
/// (`sefer` / `sefer_carve0` / `sefer_carve1` under `carve-first`; see
/// `arm::carve_first_requested`) the post-run
/// `SeferAlloc::dbg_carve_first_readback()` must resolve to EXACTLY the
/// requested value — any mismatch (or an unset first-config-wins switch,
/// i.e. `None`) dies with exit code 2. Arms that request nothing (`mi`,
/// `sys`, THP/cache arms, and every arm of the feature-off build) are n/a
/// and pass untouched; the activation oracle (true arm only, small
/// scenarios) runs separately in [`carve1_oracle_gate`].
/// Stable arm name for diagnostics (avoids widening `Debug` across the
/// whole enum). Only the carve-first-requesting arms are matched: the
/// `readback_gate` message below is reached exclusively for those. Compiled
/// only under the full telemetry conjunction (the readback API's own
/// availability cfg) so the carve-first-only build has no unused function.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
pub(super) fn arm_name(arm: Arm) -> &'static str {
    match arm {
        Arm::Sefer => "sefer",
        Arm::SeferCarve0 => "sefer_carve0",
        Arm::SeferCarve1 => "sefer_carve1",
        Arm::SeferCarveCond => "sefer_carve_cond",
        // Unreachable in the gate path; still honest for any other arm.
        _ => "unknown",
    }
}

pub(super) fn readback_gate(arm: Arm) {
    // The readback API exists only under the full
    // `carve-first` + `bench-internals` conjunction; the carve-first-only
    // build must NOT falsely die — it silently skips the fail-closed gate
    // (no telemetry to check), same n/a discipline as the feature-off build.
    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    if let Some(requested) = super::arm::carve_first_requested(arm) {
        match sefer_alloc::SeferAlloc::dbg_carve_first_readback() {
            Some(resolved) if resolved == requested => {}
            other => super::thp_die(&format!(
                "carve_first requested/resolved mismatch on arm {}: requested {requested}, resolved {other:?}", arm_name(arm)
            )),
        }
    }
    #[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
    {
        let _ = arm; // carve-first-only build: no readback API available (n/a)
    }
    #[cfg(not(feature = "carve-first"))]
    {
        let _ = arm; // feature-off build: no arm requests a carve-first value (n/a)
    }
}

/// Task #388 slot repair: the appended requested/resolved readback fields,
/// printed by the judge for EVERY arm — the requested value and the resolved
/// `dbg_carve_first_readback()` for the sefer-config arms of the feature-on
/// build, JSON `null` (`n/a`) for `mi`, `sys` and every arm of the
/// feature-off build. Called after [`readback_gate`], so a `Some` requested
/// value here is guaranteed to equal the resolved readback.
pub(super) fn readback_json(arm: Arm) -> String {
    // Full telemetry conjunction: the resolved readback is available.
    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    if let Some(requested) = super::arm::carve_first_requested(arm) {
        // readback_gate already died on None/mismatch, so Some is guaranteed.
        let resolved = sefer_alloc::SeferAlloc::dbg_carve_first_readback()
            .expect("readback_gate guaranteed Some before JSON");
        return format!(
            "\"carve_first_requested\":{requested},\"carve_first_resolved\":{resolved}"
        );
    }
    // carve-first-only build: the readback API is unavailable (it requires
    // bench-internals); the resolved readback is honestly reported as null.
    #[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
    if let Some(requested) = super::arm::carve_first_requested(arm) {
        return format!(
            "\"carve_first_requested\":{requested},\"carve_first_resolved\":null,\"carve_first_readback_scope\":\"unavailable_without_bench_internals\""
        );
    }
    let _ = arm;
    "\"carve_first_requested\":null,\"carve_first_resolved\":null,\"carve_first_readback_scope\":\"not_applicable_binary_or_arm\""
        .to_string()
}

/// The carve-first counter snapshot: `(attempts, issues,
/// blocks_before_first_discovery, rescue_fallbacks, rollbacks,
/// config_conflicts)` in this order.
pub(super) type Snap = [u64; 6];

/// Read the process-wide carve-first counters (passive; no heap-bind
/// accessor exists or is needed). A no-op placeholder (never read) outside
/// the `carve-first` + `bench-internals` conjunction — the only builds with
/// real counter traffic.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
pub(super) fn counters_now() -> Snap {
    let (attempts, issues, blocks, rescue, rollbacks, conflicts) =
        sefer_alloc::SeferAlloc::dbg_carve_first_counters();
    [attempts, issues, blocks, rescue, rollbacks, conflicts]
}

#[cfg(not(all(feature = "carve-first", feature = "bench-internals")))]
pub(super) fn counters_now() -> Snap {
    [0; 6]
}

/// Per-counter `post - pre` delta; a decreased counter is an anomaly and
/// dies (fail-closed) BEFORE any JSON output. Compiled only under the
/// telemetry conjunction.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
fn delta(post: Snap, pre: Snap) -> Snap {
    let mut d = [0u64; 6];
    for i in 0..6 {
        match post[i].checked_sub(pre[i]) {
            Some(v) => d[i] = v,
            None => super::thp_die("carve-first counters decreased during the timed region"),
        }
    }
    d
}

/// The run's carve-first counter delta window (`Some` under the telemetry
/// conjunction, `None` — JSON nulls — otherwise, matching the report gate).
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
pub(super) fn delta_window(pre: Snap) -> Option<Snap> {
    Some(delta(counters_now(), pre))
}

#[cfg(not(all(feature = "carve-first", feature = "bench-internals")))]
pub(super) fn delta_window(_pre: Snap) -> Option<Snap> {
    None
}

/// The oracle-covered scenarios: exactly the SMALL scenarios
/// grow64/growmix/regrow/wild/phase. `large`, `large_dense`, `vecgrow` and
/// every realloc/burst scenario are exempt (never oracle-gated).
fn oracle_scenario(scenario: &str) -> bool {
    matches!(scenario, "grow64" | "growmix" | "regrow" | "wild" | "phase")
}

/// Combined window close: the timed-window delta (`delta_window`) followed
/// immediately by the fail-closed activation oracle (`carve1_oracle_gate`),
/// exactly as `run_main` sequenced them before this mechanical extraction
/// (behavior-identical; keeps `enabled.rs` under the 1000-line limit).
pub(super) fn finish_window(pre: Snap, arm: Arm, scenario: &str) -> Option<Snap> {
    let delta = delta_window(pre);
    carve1_oracle_gate(arm, scenario, delta);
    delta
}

/// Task #388 fail-closed activation oracle, called AFTER the timer stops and
/// BEFORE any JSON output. Only the `sefer_carve1` arm on an oracle scenario
/// runs the checks; such a run WITHOUT the telemetry conjunction is never
/// silently unverified — it dies fail-closed with exit code 2. Activation
/// requires the post-run readback to be `Some(true)` (the process-level
/// first-config-wins switch settled to the arm's published `true`) AND a
/// strictly positive timed-window
/// `carve_first_blocks_before_first_discovery` delta (the P419 sum above;
/// zero would mean no refill ever took the carve-first serve path).
pub(super) fn carve1_oracle_gate(arm: Arm, scenario: &str, delta: Option<Snap>) {
    if !(matches!(arm, Arm::SeferCarve1) && oracle_scenario(scenario)) {
        return;
    }
    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    {
        match sefer_alloc::SeferAlloc::dbg_carve_first_readback() {
            Some(true) => {}
            other => super::thp_die(&format!(
                "sefer_carve1 activation oracle failed: carve_first readback is {other:?}, expected Some(true)"
            )),
        }
        match delta.map(|d| d[2]) {
            Some(0) => super::thp_die(
                "sefer_carve1 activation oracle failed: 0 carve_first_blocks_before_first_discovery in the timed window",
            ),
            Some(_) => {}
            None => super::thp_die(
                "sefer_carve1 activation oracle failed: carve-first counter telemetry unavailable",
            ),
        }
    }
    #[cfg(not(all(feature = "carve-first", feature = "bench-internals")))]
    {
        let _ = delta;
        if option_env!("WJ_CARVE1_SHIPPING").is_some() {
            return;
        }
        super::thp_die(
            "sefer_carve1 activation oracle requires carve-first + bench-internals telemetry",
        );
    }
}

/// The appended `carve_first_counters` JSON object (string-embedded; the
/// caller interpolates it verbatim). Only called for the `sefer_carve1` arm;
/// `delta == None` (any build without `bench-internals`) reports `null` for
/// all six counters plus the OFF instrumentation marker.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
pub(super) fn telemetry_json(delta: Option<Snap>) -> String {
    let names = [
        "carve_first_attempts",
        "carve_first_issues",
        "carve_first_blocks_before_first_discovery",
        "carve_first_rescue_fallbacks",
        "carve_first_rollbacks",
        "carve_first_config_conflicts",
    ];
    let counts = match delta {
        Some(d) => names
            .iter()
            .zip(d.iter())
            .map(|(n, v)| format!("\"{n}\":{v}"))
            .collect::<Vec<_>>()
            .join(","),
        None => names
            .iter()
            .map(|n| format!("\"{n}\":null"))
            .collect::<Vec<_>>()
            .join(","),
    };
    format!(
        "{{{counts},\"carve_first_counter_scope\":\"process_wide_delta_window_timer_start_to_stop\",\"carve_first_instrumentation\":\"bench_internals_on_times_include_overhead\"}}"
    )
}

#[cfg(not(all(feature = "carve-first", feature = "bench-internals")))]
pub(super) fn telemetry_json(_delta: Option<Snap>) -> String {
    let counts = "\"carve_first_attempts\":null,\"carve_first_issues\":null,\"carve_first_blocks_before_first_discovery\":null,\"carve_first_rescue_fallbacks\":null,\"carve_first_rollbacks\":null,\"carve_first_config_conflicts\":null";
    format!(
        "{{{counts},\"carve_first_counter_scope\":\"process_wide_delta_window_timer_start_to_stop\",\"carve_first_instrumentation\":\"bench_internals_off\"}}"
    )
}

/// Append the `carve_first_counters` object to the report's `os` fragment —
/// ONLY for the `sefer_carve1` arm; every other arm's string is returned
/// unchanged (its shape stays byte-identical to pre-#388 apart from the
/// slot-repair `binary_mode` / readback fields appended earlier by
/// `run_main` for EVERY arm). Mechanical
/// extraction of the exact `run_main` block (behavior-identical; keeps
/// `enabled.rs` under the 1000-line limit).
pub(super) fn telemetry_os(os: String, arm: Arm, delta: Option<Snap>) -> String {
    if matches!(arm, Arm::SeferCarve1) {
        format!("{os},\"carve_first_counters\":{}", telemetry_json(delta))
    } else {
        os
    }
}
