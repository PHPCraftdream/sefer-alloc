//! Task #366 realloc-observability helpers for the G1 wild judge, extracted
//! from `enabled.rs` (no behavior change): the realloc-counter delta window,
//! the fail-closed `sefer_rm1` activation oracle and the appended
//! `realloc_counters` JSON object.
//!
//! Window semantics (unchanged): the passive process-wide
//! `SeferAlloc::dbg_realloc_counters()` accessors are read once immediately
//! BEFORE the timed region (i.e. after any `realloc_x2_warm` warm-up chain,
//! which stays outside the window) and once strictly AFTER the timer stops;
//! the reported values are the per-counter deltas over
//! `[timer start, timer stop)`. A decreased counter is an anomaly and dies
//! (fail-closed, exit code 2) BEFORE any JSON output.
//!
//! Report shape (appended keys only, `realloc_` prefix; every previous JSON
//! key and shape is preserved): all EIGHT counter deltas for every
//! Sefer-family arm (all of them run a `SeferAlloc` face, so all eight deltas
//! are meaningful); `mi`/`sys` — and any build without `bench-internals` —
//! report `null` for each. `realloc_advice_attempts` is the fresh-advice
//! `realloc_move.attempts` delta over the SAME window (null when not
//! applicable or unavailable); `realloc_advice_applicable` is false —
//! documented NOT-APPLICABLE — whenever the workload cannot advise
//! (non-RM arms, and the x1.25 chain, whose whole geometry 64 B → 96,256 B
//! stays BELOW the 1 MiB advice minimum — rm1's explicit one AND rmmin1's,
//! which inherits it on the shipped defaults). `realloc_wall_ns` is the
//! numeric measured `wall_ns` of the run (P366 slot requires per-record
//! time). Instrumentation note: the slot binary is built WITH
//! `bench-internals`, so the reported times INCLUDE the instrumentation
//! overhead; nothing here promises uninstrumented performance.

use super::Arm;

/// Read the process-wide realloc counters (passive; no heap-bind accessor
/// exists or is needed). A no-op placeholder (never read) without
/// `bench-internals`.
#[cfg(feature = "bench-internals")]
pub(super) fn counters_now() -> [u64; 8] {
    sefer_alloc::SeferAlloc::dbg_realloc_counters()
}

#[cfg(not(feature = "bench-internals"))]
pub(super) fn counters_now() -> [u64; 8] {
    [0; 8]
}

/// Per-counter `post - pre` delta; a decreased counter is an anomaly and
/// dies (fail-closed) BEFORE any JSON output. Compiled only with
/// `bench-internals` (the only builds with real counter traffic).
#[cfg(feature = "bench-internals")]
pub(super) fn delta(post: [u64; 8], pre: [u64; 8]) -> [u64; 8] {
    let mut d = [0u64; 8];
    for i in 0..8 {
        match post[i].checked_sub(pre[i]) {
            Some(v) => d[i] = v,
            None => super::thp_die("realloc counters decreased during the timed region"),
        }
    }
    d
}

/// The run's realloc-counter delta window (`Some` under `bench-internals`,
/// `None` — JSON nulls — otherwise, matching the report gate).
#[cfg(feature = "bench-internals")]
pub(super) fn delta_window(pre: [u64; 8]) -> Option<[u64; 8]> {
    Some(delta(counters_now(), pre))
}

#[cfg(not(feature = "bench-internals"))]
pub(super) fn delta_window(_pre: [u64; 8]) -> Option<[u64; 8]> {
    None
}

/// Realloc-move fresh-advice attempts over the SAME window as the counters:
/// the `realloc_move.attempts` fresh-advice delta (baseline passed in as the
/// `[1][0]` slot of the pre-timer snapshot). A number only for the
/// advice-telemetry arms under the THP conjunction + `bench-internals`;
/// `None` (JSON null) otherwise. Fail-closed: a decreased counter is an
/// anomaly and dies BEFORE any JSON output (same checked-subtraction
/// discipline as `thp::fresh_advice_json`).
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware"),
    feature = "bench-internals"
))]
pub(super) fn advice_attempts(pre: Option<u64>) -> Option<u64> {
    pre.map(
        |pre| match super::thp::fresh_advice_snapshot()[1][0].checked_sub(pre) {
            Some(v) => v,
            None => super::thp_die(
                "realloc_move fresh-advice attempts counter decreased during the timed region",
            ),
        },
    )
}

#[cfg(not(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware"),
    feature = "bench-internals"
)))]
pub(super) fn advice_attempts(_pre: Option<()>) -> Option<u64> {
    None
}

/// Advice applicability. NOT-APPLICABLE (false — documented, never evidence
/// of activation or its absence) whenever the workload cannot advise:
/// non-RM arms (no ReallocMove publication), and the x1.25 chain, whose
/// whole geometry (64 B → 96,256 B) stays BELOW the 1 MiB advice minimum
/// (rm1's explicit minimum AND rmmin1's, which inherits it on the shipped
/// defaults). True only for the RM arms on chains that reach the minimum
/// (the x2 chains).
pub(super) fn advice_applicable(arm: Arm, scenario: &str) -> bool {
    matches!(arm, Arm::SeferRm1 | Arm::SeferRm4 | Arm::SeferRmmin1) && scenario != "realloc_x1p25"
}

/// Task #366 fail-closed activation oracle (P337 rm1 arm config:
/// Always @ min 1 MiB, PayloadPrefix extent, ReallocMoveOnly origins; P410
/// rmmin1: ONLY `huge_page_realloc_min_bytes(1 << 20)` at the shipped
/// defaults), enforced on the x2 cold/warm chains ONLY (the gate below
/// filters the scenario): a successful Large ReallocMove-origin move
/// (`realloc_counters[3]` delta) AND a realloc_move fresh-advice attempt
/// must BOTH be nonzero; for `sefer_rmmin1` the attempt count must be EXACTLY 1
/// (its shipped 8 MiB Alloc minimum means the sole 4 MiB ReallocMove
/// destination of the chain's two Large moves — 256 KiB and 4 MiB —
/// clears the 1 MiB rmmin setting and can advise). If any check fails the
/// caller exits with code 2 BEFORE any JSON — never a fallback, never an
/// unverified run. The x1.25 chain is explicitly NOT oracle-covered: advice
/// is not applicable below the 1 MiB minimum (see the x1.25 docs in
/// `scenarios.rs`).
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware"),
    feature = "bench-internals"
))]
fn rm1_activation_oracle(
    arm: Arm,
    move_dest_large_realloc_move: u64,
    realloc_move_advice_attempts: Option<u64>,
) -> Result<(), String> {
    let arm_name = if matches!(arm, Arm::SeferRmmin1) {
        "sefer_rmmin1"
    } else {
        "sefer_rm1"
    };
    if move_dest_large_realloc_move == 0 {
        return Err(format!(
            "{arm_name} x2 activation oracle failed: 0 Large ReallocMove-origin moves"
        ));
    }
    match realloc_move_advice_attempts {
        None => Err(format!(
            "{arm_name} x2 activation oracle failed: realloc_move advice telemetry unavailable"
        )),
        Some(0) => Err(format!(
            "{arm_name} x2 activation oracle failed: 0 realloc_move advice attempts"
        )),
        Some(1) => Ok(()),
        Some(_) if matches!(arm, Arm::SeferRm1 | Arm::SeferRm4) => Ok(()),
        Some(n) => Err(format!(
            "{arm_name} x2 activation oracle failed: expected exactly 1 realloc_move advice attempt, got {n}"
        )),
    }
}

/// Oracle gate, called AFTER the timer stops and BEFORE any JSON output.
/// Under the oracle's build conjunction an rm1 or rmmin1 x2 run runs the
/// oracle; such a run WITHOUT the conjunction is never silently unverified —
/// it dies fail-closed with exit code 2.
pub(super) fn rm1_oracle_gate(
    arm: Arm,
    scenario: &str,
    delta: Option<[u64; 8]>,
    advice_attempts: Option<u64>,
) {
    if !(matches!(arm, Arm::SeferRm1 | Arm::SeferRmmin1)
        && matches!(scenario, "realloc_x2_cold" | "realloc_x2_warm"))
    {
        return;
    }
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
        feature = "bench-internals"
    ))]
    {
        let move_delta = delta.map_or(0, |d| d[3]);
        if let Err(e) = rm1_activation_oracle(arm, move_delta, advice_attempts) {
            super::thp_die(&e);
        }
    }
    #[cfg(not(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
        feature = "bench-internals"
    )))]
    {
        let _ = (delta, advice_attempts);
        super::thp_die(
            "sefer_rm1/sefer_rmmin1 x2 activation oracle requires internals + alloc-decommit + bench-internals",
        );
    }
}

/// The appended `realloc_counters` JSON object (string-embedded; the caller
/// interpolates it verbatim). `delta == None` (non-Sefer arms, or any build
/// without `bench-internals`) reports `null` for all eight counters.
/// `realloc_wall_ns` is the numeric measured elapsed time of the run.
#[cfg(feature = "bench-internals")]
pub(super) fn counters_json(
    delta: Option<[u64; 8]>,
    advice: Option<u64>,
    applicable: bool,
    wall_ns: u128,
) -> String {
    let names = [
        "realloc_calls",
        "realloc_inplace",
        "realloc_move_dest_small",
        "realloc_move_dest_large_realloc_move",
        "realloc_move_dest_large_alloc",
        "realloc_move_bytes",
        "realloc_move_origin_realloc_move",
        "realloc_move_origin_alloc",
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
    let advice_json = advice.map_or("null".to_string(), |v| v.to_string());
    format!(
        "{{{counts},\"realloc_advice_attempts\":{advice_json},\"realloc_advice_applicable\":{applicable},\"realloc_wall_ns\":{wall_ns},\"realloc_counter_scope\":\"process_wide_delta_window_timer_start_to_stop\",\"realloc_instrumentation\":\"bench_internals_on_times_include_overhead\"}}"
    )
}

#[cfg(not(feature = "bench-internals"))]
pub(super) fn counters_json(
    _delta: Option<[u64; 8]>,
    _advice: Option<u64>,
    applicable: bool,
    wall_ns: u128,
) -> String {
    let counts = "\"realloc_calls\":null,\"realloc_inplace\":null,\"realloc_move_dest_small\":null,\"realloc_move_dest_large_realloc_move\":null,\"realloc_move_dest_large_alloc\":null,\"realloc_move_bytes\":null,\"realloc_move_origin_realloc_move\":null,\"realloc_move_origin_alloc\":null";
    format!(
        "{{{counts},\"realloc_advice_attempts\":null,\"realloc_advice_applicable\":{applicable},\"realloc_wall_ns\":{wall_ns},\"realloc_counter_scope\":\"process_wide_delta_window_timer_start_to_stop\",\"realloc_instrumentation\":\"bench_internals_off\"}}"
    )
}
