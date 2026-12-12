//! Task #371 P371 slow-path diagnostic helpers for the G1 wild judge: the
//! process-wide P395 §5.1 callsite-matrix counter window, the fail-closed
//! activation oracle and the appended `slow_path_counters` JSON object.
//!
//! Window semantics (mirrors `realloc_diag.rs`): the passive
//! `SeferAlloc::dbg_slow_path_counters()` accessor is read once immediately
//! BEFORE the timed region and once strictly AFTER the timer stops; the
//! reported values are the per-counter deltas over
//! `[timer start, timer stop)`. A decreased counter is an anomaly and dies
//! (fail-closed, exit code 2) BEFORE any JSON output.
//!
//! Report shape (appended keys only, `slow_` prefix; every previous JSON key
//! and shape is preserved): all THIRTEEN counter deltas for every
//! Sefer-family arm; `mi`/`sys` — and any build without `bench-internals` —
//! report `null` for each. Counters are process-global Relaxed atomics; they
//! are NEVER reset; the deltas are the only quantity reported.

use super::Arm;

/// Read the process-wide slow-path counters (passive; no heap-bind accessor
/// exists or is needed). A zero placeholder (never read) without
/// `bench-internals`.
#[cfg(feature = "bench-internals")]
pub(super) fn counters_now() -> [u64; 13] {
    sefer_alloc::SeferAlloc::dbg_slow_path_counters()
}

#[cfg(not(feature = "bench-internals"))]
pub(super) fn counters_now() -> [u64; 13] {
    [0; 13]
}

/// Per-counter `post - pre` delta; a decreased counter is an anomaly and
/// dies (fail-closed) BEFORE any JSON output. Compiled only with
/// `bench-internals` (the only builds with real counter traffic).
#[cfg(feature = "bench-internals")]
pub(super) fn delta(post: [u64; 13], pre: [u64; 13]) -> [u64; 13] {
    let mut d = [0u64; 13];
    for i in 0..13 {
        match post[i].checked_sub(pre[i]) {
            Some(v) => d[i] = v,
            None => super::thp_die("slow-path counters decreased during the timed region"),
        }
    }
    d
}

/// The run's slow-path counter window (`Some` for the Sefer arms only —
/// `mi`/`sys` NEVER read or publish Sefer counters and report JSON nulls —
/// under `bench-internals`, `None` otherwise, matching the report gate).
#[cfg(feature = "bench-internals")]
pub(super) fn delta_window(arm: Arm, pre: [u64; 13]) -> Option<[u64; 13]> {
    if matches!(arm, Arm::Mi | Arm::Sys) {
        return None;
    }
    Some(delta(counters_now(), pre))
}

#[cfg(not(feature = "bench-internals"))]
pub(super) fn delta_window(_arm: Arm, _pre: [u64; 13]) -> Option<[u64; 13]> {
    None
}

/// Snapshot before the timer: the Sefer arms read the counters, `mi`/`sys`
/// NEVER do (zero placeholder, `delta_window` returns `None` for them).
pub(super) fn begin(arm: Arm) -> [u64; 13] {
    if matches!(arm, Arm::Mi | Arm::Sys) {
        [0; 13]
    } else {
        counters_now()
    }
}

/// Delta over the window plus the fail-closed activation oracle (exit code 2
/// before any JSON); `None` for `mi`/`sys` and builds without `bench-internals`.
pub(super) fn finish(arm: Arm, scenario: &str, pre: [u64; 13]) -> Option<[u64; 13]> {
    let d = delta_window(arm, pre);
    if let Some(v) = d {
        activation_oracle(arm, scenario, v);
    }
    d
}

/// P371 fail-closed activation oracle for the Sefer arms: every magazine
/// refill whose current-segment freelist is empty probes the per-class
/// discovery cursor exactly once and is tallied in exactly ONE of the five
/// magazine outcome events, so a timed region that performs magazine
/// refills MUST show a nonzero magazine cursor-event total. P380 T7
/// established nonzero timed-region refill entries for all five scenarios.
/// A zero total means the measurement window saw no magazine slow path at
/// all — an anomaly, exit code 2 BEFORE any JSON.
///
/// For the three GROWTH scenarios (`grow64`, `growmix`, `regrow`) the live
/// set grows monotonically, so every cursor bin drains out and discovery
/// must re-run: `slow_find_segment_calls` must also be nonzero. The
/// `wild`/`phase` cells are deliberately NOT gated on discovery: their
/// refill-entry rate is ~1/1000 ops (P380 T7), so a window whose refills are
/// all cursor hits is possible in principle — the magazine-total gate above
/// is the only condition the mechanism guarantees there. No counter outside
/// these conditions is gated: the scalar/no-cursor/hit populations are
/// workload-geometry dependent and must stay observable as (possibly zero)
/// measurements, never forced.
#[cfg(all(feature = "bench-internals", not(any(feature = "numa-aware"))))]
pub(super) fn activation_oracle(arm: Arm, scenario: &str, d: [u64; 13]) {
    if matches!(arm, Arm::Mi | Arm::Sys) {
        return;
    }
    // P371 slot scenarios only: a realloc chain after a warm-up has no refill to count.
    if !matches!(scenario, "grow64" | "growmix" | "regrow" | "wild" | "phase") {
        return;
    }
    let magazine_total = d[4] + d[5] + d[7] + d[8] + d[11];
    if magazine_total == 0 {
        super::thp_die(
            "P371 activation oracle failed: 0 magazine cursor events over the timed region",
        );
    }
    if matches!(scenario, "grow64" | "growmix" | "regrow") && d[0] == 0 {
        super::thp_die("P371 activation oracle failed: 0 discovery calls in a growth scenario");
    }
}

#[cfg(any(not(feature = "bench-internals"), feature = "numa-aware"))]
pub(super) fn activation_oracle(_arm: Arm, _scenario: &str, _d: [u64; 13]) {
    let _ = (_arm, _scenario, _d);
}

/// The appended `slow_path_counters` JSON object (string-embedded; the
/// caller interpolates it verbatim). `delta == None` (non-Sefer arms, or any
/// build without `bench-internals`) reports `null` for all thirteen
/// counters. ONE shared formatter for every mode; the scope note marks the
/// window, not process-lifetime values.
#[cfg(feature = "bench-internals")]
pub(super) fn counters_json(delta: Option<[u64; 13]>) -> String {
    let names = [
        "slow_find_segment_calls",
        "slow_cursor_hits",
        "slow_cursor_misses",
        "slow_cursor_hit_alloc_completed",
        "slow_cursor_hit_refill_completed",
        "slow_cursor_hit_followed_by_discovery",
        "slow_cursor_miss_then_discovery_scalar",
        "slow_cursor_miss_then_discovery_magazine",
        "slow_cursor_miss_short_refill",
        "slow_cursor_miss_scalar_error_propagated",
        "slow_no_cursor_then_discovery_scalar",
        "slow_no_cursor_then_discovery_magazine",
        "slow_find_impl_forced_rescue_calls",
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
    format!("{{{counts},\"slow_counter_scope\":\"process_wide_delta_window_timer_start_to_stop\"}}")
}

#[cfg(not(feature = "bench-internals"))]
pub(super) fn counters_json(_delta: Option<[u64; 13]>) -> String {
    let counts = "\"slow_find_segment_calls\":null,\"slow_cursor_hits\":null,\"slow_cursor_misses\":null,\"slow_cursor_hit_alloc_completed\":null,\"slow_cursor_hit_refill_completed\":null,\"slow_cursor_hit_followed_by_discovery\":null,\"slow_cursor_miss_then_discovery_scalar\":null,\"slow_cursor_miss_then_discovery_magazine\":null,\"slow_cursor_miss_short_refill\":null,\"slow_cursor_miss_scalar_error_propagated\":null,\"slow_no_cursor_then_discovery_scalar\":null,\"slow_no_cursor_then_discovery_magazine\":null,\"slow_find_impl_forced_rescue_calls\":null";
    format!("{{{counts},\"slow_counter_scope\":\"process_wide_delta_window_timer_start_to_stop\"}}")
}

// ── Task #401: free-window Callgrind diagnostic (diagnostic builds only) ────
//
// The task-#401 free-window Callgrind draft wraps the grow64 / growmix free
// interval in an `#[inline(never)]` marker (see
// `scenarios::callgrind_free_grow64_interval` /
// `scenarios::callgrind_free_growmix_interval`). The marker bodies contain
// ONLY the existing interval workload — never a phase mark and never a
// counter read — so the Sefer and `mi` profiled bodies are symmetric and the counters add
// no Callgrind Ir. The existing `bench-internals` counters (all 13 P371
// slow-path counters via `SeferAlloc::dbg_slow_path_counters()` and all
// seven `with_flush_lookup` counts via
// `AllocCore::dbg_flush_lookup_snapshot()`) are snapshotted immediately
// OUTSIDE the marker call: after the P421 start-boundary mark
// (`mark_post_last_allocation` / `mark_fill_complete`), before marker entry
// ([`free_interval_begin`]), and after marker return — the P421 END mark
// (`mark_post_last_free` / `mark_free_complete`) runs FIRST after the marker
// returns, and the post snapshot ([`free_interval_end`]) follows it, still
// outside the marker and before the later window_end hook / timer stop
// (`phase_diag::mark_window_end` in `enabled.rs`). Deltas are plain `checked_sub`; a decreased
// counter dies fail-closed exactly like the timed-region window above. No
// new atomic/counter sites are introduced.
//
// Storage is a per-thread slot holding at most ONE result (the judge runs
// exactly one scenario per process). Only the targeted diagnostic builds
// (PHASE_DIAG, i.e. `WJ_PHASE_DIAG` at build time, AND `bench-internals`) for
// the two targeted scenarios append the `free_interval_counters` JSON field;
// `mi` still calls the marker exactly once but reports `null` for the
// Sefer-only counter deltas.

/// Raw within-marker counter deltas of the free-window Callgrind diagnostic.
/// `None` = Sefer-only counters not read (the `mi`/`sys` arms never read or
/// publish Sefer counters, exactly like the timed-region window above).
#[cfg_attr(not(feature = "bench-internals"), allow(dead_code))]
pub(super) struct FreeIntervalDeltas {
    /// All 13 P371 slow-path counter deltas
    /// (`SeferAlloc::dbg_slow_path_counters()`).
    slow: Option<[u64; 13]>,
    /// All seven `with_flush_lookup` counter deltas
    /// (`AllocCore::dbg_flush_lookup_snapshot()`).
    flush: Option<[u64; 7]>,
}

/// Pre-marker counter snapshot taken OUTSIDE the marker call.
#[cfg_attr(not(feature = "bench-internals"), allow(dead_code))]
pub(super) struct FreeIntervalPre {
    slow: [u64; 13],
    flush: [u64; 7],
}

thread_local! {
    /// At most one free-window result per process (one scenario per judge
    /// run); `None` until a targeted diagnostic marker window completes.
    static FREE_INTERVAL: core::cell::RefCell<Option<FreeIntervalDeltas>> =
        const { core::cell::RefCell::new(None) };
}

/// Build-time gate of the task-#401 free-window Callgrind diagnostic: the
/// existing PHASE_DIAG gate (`WJ_PHASE_DIAG` present at build) AND
/// `bench-internals`. `false` in every ordinary build, so the marker routing
/// (and the whole diagnostic) compiles/folds out and ordinary behavior is
/// unchanged.
pub(super) fn callgrind_free_gate() -> bool {
    super::phase_diag::PHASE_DIAG && cfg!(feature = "bench-internals")
}

/// Flush-scoped per-thread lookup counters as a flat array (the seven
/// `with_flush_lookup` counts, same key order as the existing
/// `flush_*` JSON fields in `enabled.rs`).
#[cfg(feature = "bench-internals")]
fn flush_now() -> [u64; 7] {
    let s = sefer_alloc::alloc_core::AllocCore::dbg_flush_lookup_snapshot();
    [
        s.canonical_calls,
        s.memo_misses,
        s.own_cache_misses,
        s.bank_probe_calls,
        s.bank_probe_hits,
        s.hash_find_bank_probe,
        s.hash_find_fallback,
    ]
}

/// Snapshot immediately BEFORE the marker entry (after the P421
/// start-boundary mark). `mi`/`sys` NEVER read the Sefer counters (zero
/// placeholders, matching `begin` above); their post-marker delta is `null`.
#[cfg(feature = "bench-internals")]
pub(super) fn free_interval_begin(arm: Arm) -> FreeIntervalPre {
    if matches!(arm, Arm::Mi | Arm::Sys) {
        FreeIntervalPre {
            slow: [0; 13],
            flush: [0; 7],
        }
    } else {
        FreeIntervalPre {
            slow: counters_now(),
            flush: flush_now(),
        }
    }
}

#[cfg(not(feature = "bench-internals"))]
pub(super) fn free_interval_begin(_arm: Arm) -> FreeIntervalPre {
    FreeIntervalPre {
        slow: [0; 13],
        flush: [0; 7],
    }
}

/// Snapshot immediately AFTER the marker return, compute the raw
/// within-marker deltas (checked subtraction; a decreased counter is an
/// anomaly and dies fail-closed BEFORE any JSON, exit code 2) and store the
/// single result for `free_interval_json`. `mi`/`sys` store `null` deltas.
#[cfg(feature = "bench-internals")]
pub(super) fn free_interval_end(arm: Arm, pre: &FreeIntervalPre) {
    let d = if matches!(arm, Arm::Mi | Arm::Sys) {
        FreeIntervalDeltas {
            slow: None,
            flush: None,
        }
    } else {
        let post_slow = counters_now();
        let post_flush = flush_now();
        let mut slow = [0u64; 13];
        for i in 0..13 {
            slow[i] = match post_slow[i].checked_sub(pre.slow[i]) {
                Some(v) => v,
                None => super::thp_die(
                    "free-interval slow-path counters decreased within the Callgrind marker",
                ),
            }
        }
        let mut flush = [0u64; 7];
        for i in 0..7 {
            flush[i] = match post_flush[i].checked_sub(pre.flush[i]) {
                Some(v) => v,
                None => super::thp_die(
                    "free-interval flush-lookup counters decreased within the Callgrind marker",
                ),
            }
        }
        FreeIntervalDeltas {
            slow: Some(slow),
            flush: Some(flush),
        }
    };
    FREE_INTERVAL.with(|c| *c.borrow_mut() = Some(d));
}

#[cfg(not(feature = "bench-internals"))]
pub(super) fn free_interval_end(_arm: Arm, _pre: &FreeIntervalPre) {}

/// The appended `free_interval_counters` JSON object (string-embedded; the
/// caller in `enabled.rs` interpolates it verbatim). Carries the raw
/// within-marker deltas plus an explicit scope string. `null` deltas are
/// reported for the `mi`/`sys` arms (Sefer-only counters); the caller only
/// appends the field for the two targeted scenarios under the diagnostic
/// gate — untargeted scenarios and every clean build keep the field absent.
#[cfg(feature = "bench-internals")]
pub(super) fn free_interval_json() -> String {
    const SLOW_NAMES: [&str; 13] = [
        "slow_find_segment_calls",
        "slow_cursor_hits",
        "slow_cursor_misses",
        "slow_cursor_hit_alloc_completed",
        "slow_cursor_hit_refill_completed",
        "slow_cursor_hit_followed_by_discovery",
        "slow_cursor_miss_then_discovery_scalar",
        "slow_cursor_miss_then_discovery_magazine",
        "slow_cursor_miss_short_refill",
        "slow_cursor_miss_scalar_error_propagated",
        "slow_no_cursor_then_discovery_scalar",
        "slow_no_cursor_then_discovery_magazine",
        "slow_find_impl_forced_rescue_calls",
    ];
    const FLUSH_NAMES: [&str; 7] = [
        "flush_canonical_calls",
        "flush_memo_misses",
        "flush_own_cache_misses",
        "flush_bank_probe_calls",
        "flush_bank_probe_hits",
        "flush_hash_find_bank_probe",
        "flush_hash_find_fallback",
    ];
    FREE_INTERVAL.with(|c| {
        match c.borrow().as_ref() {
            Some(d) => {
                let slow = match d.slow {
                    Some(a) => SLOW_NAMES
                        .iter()
                        .zip(a.iter())
                        .map(|(n, v)| format!("\"{n}\":{v}"))
                        .collect::<Vec<_>>()
                        .join(","),
                    // `None` deltas (mi/sys): every counter is JSON null.
                    None => SLOW_NAMES
                        .iter()
                        .map(|n| format!("\"{n}\":null"))
                        .collect::<Vec<_>>()
                        .join(","),
                };
                let flush = if let Some(f) = d.flush {
                    FLUSH_NAMES
                        .iter()
                        .zip(f.iter())
                        .map(|(n, v)| format!("\"{n}\":{v}"))
                        .collect::<Vec<_>>()
                        .join(",")
                } else {
                    FLUSH_NAMES
                        .iter()
                        .map(|n| format!("\"{n}\":null"))
                        .collect::<Vec<_>>()
                        .join(",")
                };
                format!(
                    "{{\"slow_path\":{{{slow}}},\"flush_lookup\":{{{flush}}},\"scope\":\"within_callgrind_free_marker_after_p421_start_boundary_mark\"}}"
                )
            }
            // A targeted run whose window never completed (unreachable with
            // the current routing) reports an explicit null object.
            None => "null".to_string(),
        }
    })
}

#[cfg(not(feature = "bench-internals"))]
pub(super) fn free_interval_json() -> String {
    "null".to_string()
}
