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

// ── P461 (task #410): `WJ_FLUSH_ABLATE` flush-ablation window ───────────────
//
// Env-gated diagnostic for the two targeted free-window Callgrind scenarios:
// the process-once `WJ_FLUSH_ABLATE` decision is resolved at JUDGE STARTUP
// ([`flush_ablate_startup`], before the first workload allocation — not
// lazily at marker entry) and the marker's owner-magazine flushes are either
// diverted into the allocator's arm-time buffer (env = `1`,
// "ON": a true flush is absent from the window and replayed post-timer) or
// run through the real production flush route (env absent/`0`, "OFF").
// INVALID env values fail closed at the allocator (arming refuses, i.e.
// behaves exactly like OFF) and are labelled `"invalid"` in the JSON.
//
// ARM SEMANTICS: there is NO third env/control mode. `sefer_off` and
// `sefer_off_control` are BOTH the base `sefer` arm with ablation OFF —
// `sefer_off_control` is a SECOND OFF repetition that estimates run-to-run
// noise, not a different control variable — and `sefer_on` is the same base
// `sefer` arm with `WJ_FLUSH_ABLATE=1`. The judge arm parser keeps only the
// existing `sefer`/`mi`-family names; the perf slot attaches the
// `sefer_off` / `sefer_off_control` / `sefer_on` record labels.
//
// `free_window_ns` times ONLY the marker body: the start instant is taken
// immediately before the marker call and the stop instant immediately after
// it returns ([`flush_ablate_time_start`] / [`flush_ablate_time_stop`]) —
// the P421 boundary hooks, counter snapshots, replay and JSON work are all
// OUTSIDE the interval, and it is emitted for the `sefer` AND `mi` arms
// alike (bench-internals diagnostic builds). Replay runs strictly AFTER the
// outer wall timer and the post-marker work ([`flush_ablation_json`]).
//
// Fail-closed path-activation/equivalence validation (per MARKER WINDOW,
// never process lifetime): OFF requires `real_flush_calls > 0` and
// `diverted_calls == 0`; ON requires `diverted_calls > 0`,
// `real_flush_calls == 0` and a zero within-window `flush_lookup`
// canonical-call delta. The JSON also carries per-class flush call counts
// and summed block lengths plus an ordered (class, batch_len) event
// fingerprint (allocator side); the per-marker free-operation count +
// deterministic digest of the ordered requested free sizes (judge side, no
// pointers — ASLR differs across runs) is published SOLELY by the root
// `free_order_fold` object appended by the same fragment (P428 below —
// symmetric across all arms, `buffer_bytes` in the Sefer report), so a
// reducer can verify the logical free order and compare OFF vs ON by class.
// Everything here is bench-internals gated; every clean build folds it out
// and keeps the JSON absent.

#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
/// Fixed slack ADDED to the marker's free-population count (`v.len()`)
/// to derive the ablation buffer capacity passed to [`flush_ablate_begin`].
/// Rationale (P426 evidence, see `docs/perf/P427_FLUSH_ABLATION_DESIGN.md`
/// §4): every block freed inside the marker window can enter a flush AT
/// MOST ONCE (a flushed block lands in the substrate and cannot be flushed
/// again without a re-alloc), so the diverted entry demand is bounded by
/// `v.len()`; the slack covers evictions of blocks that were already
/// magazine-resident when the window opened: the maximum starting magazine
/// population is at most `SMALL_CLASS_COUNT * TCACHE_CAP <= 55 * 16 = 880`
/// entries (feature-dependent class count 49/55, `TCACHE_CAP = 16`), so a
/// fixed 1024 slack covers every pre-window resident block that can be
/// evicted/diverted, while each marker-freed block can be flushed at most
/// once — `v.len() + 1024` is sufficient. Capacity
/// BELOW the real demand is fail-closed anyway (overflow counted, batch
/// really flushed in place, ON oracle fails the run), so a modest slack
/// trades nothing for correctness.
#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
pub(super) const FLUSH_ABLATE_CAP_SLACK: usize = 1024;

#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
mod flush_ablate_window {
    use core::cell::Cell;
    use std::time::Instant;

    thread_local! {
        /// Marker-interval start instant, set by
        /// [`super::flush_ablate_time_start`] for EVERY arm (sefer AND mi);
        /// `None` outside a marker window.
        pub static T0: Cell<Option<Instant>> = const { Cell::new(None) };
        /// Wall duration of the marker interval (`free_window_ns`), set by
        /// [`super::flush_ablate_time_stop`] — ONLY the marker body.
        pub static WINDOW_NS: Cell<Option<u128>> = const { Cell::new(None) };
        /// Whether the last marker entry armed an ablation window (sefer
        /// arms only, env-gated inside the allocator).
        pub static ARMED: Cell<bool> = const { Cell::new(false) };
        /// Cumulative TLS ablation counters at marker entry, for the
        /// window-delta report.
        pub static PRE_STATE: Cell<[u64; 4]> = const { Cell::new([0; 4]) };
        /// P428: byte size of the arm-time ablation buffer, captured right
        /// AFTER arming (while the buffer is certainly allocated, strictly
        /// outside the measured interval) — `None` when no window was armed.
        /// Reported as `buffer_bytes` in the Sefer `flush_ablation` report.
        pub static BUFFER_BYTES: Cell<Option<usize>> = const { Cell::new(None) };
    }
}

/// Judge STARTUP hook (called from `run_main` under the diagnostic gate,
/// strictly BEFORE the first workload allocation): settles the process-once
/// `WJ_FLUSH_ABLATE` decision once, outside every window, so no lazy env
/// read can land at marker entry.
#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
pub(super) fn flush_ablate_startup() {
    let decision = sefer_alloc::SeferAlloc::dbg_flush_ablation_env_decision();
    // Fail closed: an INVALID env value can never arm (the allocator's
    // arming route refuses), i.e. the run measures the real flush route.
    if decision == 2 {
        super::thp_die("P461: WJ_FLUSH_ABLATE is invalid (not absent/0/1) — fail closed");
    }
    // P428 (task #413): settle the symmetric free-order fold decision ONCE
    // at the same startup point (still strictly before the first workload
    // allocation and before any measurement). Invalid `WJ_FREE_ORDER_FOLD`
    // values fail closed here (exit 2, BEFORE any measurement).
    free_order_fold_startup();
}

/// Marker-ENTRY hook (called strictly OUTSIDE the marker, immediately before
/// it): opens the marker-window flush diagnostic (sefer arms — it counts
/// real flushes for OFF and diverted flushes for ON) and arms the
/// env-gated ablation window with `capacity` entries (the arm-time heap
/// buffer allocation + page touch happen inside the allocator's arming,
/// strictly before the interval). Does NOT start the timer — see
/// [`flush_ablate_time_start`].
#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
pub(super) fn flush_ablate_begin(arm: Arm, capacity: usize) -> bool {
    use flush_ablate_window::{ARMED, BUFFER_BYTES, PRE_STATE};
    // P428 (task #413): the free-order fold window rides the flush-ablation
    // marker window — the SINGLE source of truth for the marker-window
    // lifecycle — and is SYMMETRIC: opened/reset for EVERY arm (including
    // `mi`/`sys`) exactly when the fold mode is ON, so the fold work inside
    // the profiled marker body is identical on all arms. When the mode is
    // OFF the recording is the all-arm fast read-flag-and-return path
    // (`flush_diag_record_free_size` reads the flag and returns) and the
    // fold values report as JSON null.
    free_order_fold_begin();
    // P428: reset the captured buffer-byte size BEFORE the arm branch so a
    // `mi`/`sys` marker window can never report a stale Sefer buffer size.
    BUFFER_BYTES.set(None);
    if matches!(arm, Arm::Mi | Arm::Sys) {
        return false;
    }
    PRE_STATE.set(sefer_alloc::SeferAlloc::dbg_flush_ablation_take_state());
    sefer_alloc::SeferAlloc::dbg_flush_ablation_diag_window_begin();
    let armed = sefer_alloc::SeferAlloc::dbg_flush_ablation_arm(capacity);
    ARMED.set(armed);
    BUFFER_BYTES.set(if armed {
        sefer_alloc::SeferAlloc::dbg_flush_ablation_buffer_bytes()
    } else {
        None
    });
    armed
}

/// Start the marker-interval timer (immediately before the marker call, for
/// EVERY arm — `free_window_ns` is reported for sefer AND mi).
#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
pub(super) fn flush_ablate_time_start() -> Option<std::time::Instant> {
    let now = std::time::Instant::now();
    flush_ablate_window::T0.set(Some(now));
    Some(now)
}

/// Stop the marker-interval timer (immediately after the marker call
/// returns; the P421 boundary hook and the counter snapshots follow AFTER
/// this, outside the interval).
#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
pub(super) fn flush_ablate_time_stop(t0: Option<std::time::Instant>) {
    if let Some(t0) = t0 {
        flush_ablate_window::WINDOW_NS.set(Some(t0.elapsed().as_nanos()));
        flush_ablate_window::T0.set(None);
        sefer_alloc::SeferAlloc::dbg_flush_ablation_diag_window_end();
    }
}

// ── Free-order digest (judge side): per-marker free-operation count plus a
// deterministic FNV-1a digest of the ORDERED REQUESTED FREE SIZES. No
// pointers (ASLR differs across runs); the digest makes the logical free
// order verifiable across OFF and ON windows. Plain `Cell` TLS — no
// atomics. Recording is active only between [`free_order_fold_begin`] and
// the post-marker finish and is a no-op in every build without
// `bench-internals` (the call sites compile to nothing).
//
// P428 (task #413) — the fold is SYMMETRIC across all arms: the recording
// decision comes from the process-once `WJ_FREE_ORDER_FOLD` startup
// resolution below, not from the arm. On the `mi`/`sys` arms the
// flush-ablation report stays null (Sefer-only counters), but the root
// `free_order_fold` object is published for every arm.
#[cfg(feature = "bench-internals")]
thread_local! {
    static FREE_ORDER_ACTIVE: core::cell::Cell<bool> = const { core::cell::Cell::new(false) };
    static FREE_ORDER_FP: core::cell::Cell<u64> =
        const { core::cell::Cell::new(0xcbf2_9ce4_8422_2325) };
    static FREE_ORDER_COUNT: core::cell::Cell<u64> = const { core::cell::Cell::new(0) };
}

/// Record one requested free size for the marker-window free-order digest.
/// Called from the fold-ON loop variants ONLY (see the P467 call structure in
/// `scenarios.rs`: the fold-enabled decision is read ONCE outside the marker
/// and the measured free loop is branched on it — the fold helper is invoked
/// per free exclusively in the ON/F1 path, never on F0). Compiled out without
/// `bench-internals`.
#[cfg(feature = "bench-internals")]
#[inline]
pub(super) fn flush_diag_record_free_size(size: usize) {
    if !FREE_ORDER_ACTIVE.with(|a| a.get()) {
        return;
    }
    FREE_ORDER_FP.with(|f| {
        let mut h = f.get();
        for b in (size as u64).to_le_bytes() {
            h ^= b as u64;
            h = h.wrapping_mul(0x1000_0000_01b3);
        }
        f.set(h);
    });
    FREE_ORDER_COUNT.with(|c| c.set(c.get() + 1));
}

/// P428 (task #413): the symmetric free-order fold knob (`WJ_FREE_ORDER_FOLD`).
///
/// The process-once env decision stored here enables/disables the fold work
/// defined by the TLS cells above (per-marker free-operation count +
/// FNV-1a digest of the ordered requested free sizes).
///
/// # Purpose — work enabled and disabled
///
/// Fold ON: every arm (including `mi`/`sys`) pays the identical per-free
/// fold work inside the profiled marker body and the root
/// `free_order_fold` object carries real per-window values. Fold OFF: the
/// recording (`flush_diag_record_free_size`) is the all-arm fast
/// read-flag-and-return path (a single TLS bool read) and the fold values
/// report as JSON null — the F0 series' near-zero symmetric baseline.
///
/// # Accepted values and default
///
/// Read ONCE by [`free_order_fold_startup`] via the pure classifier
/// `classify_free_order_fold_env`, defined ONCE in
/// `examples/_shared/p428_fold_env.rs` and `include!`d below AND by
/// `tests/p461_flush_ablation.rs`, so the judge and its parsing oracle
/// exercise the same mapping (the allocator never reads this env). EXACT
/// semantics: ABSENT or exactly `1` → ON (absent defaults ON, same as `1`);
/// exactly `0` → OFF; ANY other value — including non-Unicode raw bytes,
/// which is why the raw input is `&OsStr` (`var_os`, never `var`, so a
/// non-Unicode value cannot silently map to the absent default) → INVALID.
///
/// # One-time timing and gates
///
/// The env is read exactly once, at JUDGE STARTUP, only when
/// `WJ_PHASE_DIAG` is compiled active AND `bench-internals` is enabled (the
/// startup call sits inside `flush_ablate_startup`, which `run_main` gates
/// on `callgrind_free_gate()`, and the whole P428 block is
/// `bench-internals`-cfg'd) — strictly before the first workload
/// allocation, so no lazy env read can land at marker entry. Every clean
/// build never touches the env and folds the whole surface out.
///
/// # JSON impact
///
/// The root `free_order_fold` object (`{mode, free_op_count,
/// free_order_fingerprint}`) is the SOLE source of the logical-free fields;
/// it is emitted for every arm of the two targeted marker scenarios
/// (`grow64`/`growmix`, emission gate in `enabled.rs`) inside the same JSON
/// fragment as `free_window_ns`/`flush_ablation`. ON → `mode=="on"` with
/// real values; OFF → `mode=="off"` with both value fields null. The Sefer
/// `flush_ablation` object never duplicates fold fields.
///
/// # Risks and interpretation
///
/// A stray/typo'd value fails closed (exit 2, BEFORE any measurement) —
/// never silently OFF, so an accidental "OFF when ON intended" mismatch is
/// impossible. The fold describes ONLY the marker window (it is opened/
/// reset per window by [`free_order_fold_begin`] and closed exactly once by
/// [`free_order_fold_json`]); there is no second, independent fold window.
/// The digest folds sizes only, never pointers (ASLR differs across runs).
/// Location of the knob logic: [`free_order_fold_startup`] (settle),
/// [`free_order_fold_mode`] (read), [`free_order_fold_begin`] (open),
/// [`free_order_fold_json`] (readback/close) — all in this module.
#[cfg(feature = "bench-internals")]
static FOLD_DECISION: std::sync::OnceLock<u8> = std::sync::OnceLock::new();

#[cfg(feature = "bench-internals")]
include!("../_shared/p428_fold_env.rs");

/// Settle the process-once `WJ_FREE_ORDER_FOLD` decision (called from
/// [`flush_ablate_startup`], i.e. at judge startup under the diagnostic
/// gate, strictly before the first workload allocation and before any
/// measurement). One env read, one classifier call; invalid values die
/// fail-closed BEFORE any measurement.
#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
pub(super) fn free_order_fold_startup() {
    // One env read, here and nowhere else (judge-only env; the allocator
    // never reads `WJ_FREE_ORDER_FOLD`). `var_os` — NOT `var`: a non-Unicode
    // value must classify INVALID (fail closed), not silently map to absent
    // (which would default the fold ON).
    let decision = classify_free_order_fold_env(std::env::var_os("WJ_FREE_ORDER_FOLD").as_deref());
    if decision == 2 {
        super::thp_die("P428: WJ_FREE_ORDER_FOLD is invalid (not absent/0/1) — fail closed");
    }
    let _ = FOLD_DECISION.set(decision);
}

/// The settled fold mode (`1` = on, `0` = off). If startup never ran, the
/// task default (ABSENT = ON) applies — no window can open before the
/// startup hook settled the decision anyway (`flush_ablate_begin` and
/// `free_order_fold_startup` share the same feature gate and the startup
/// runs strictly before the first workload allocation).
#[cfg(feature = "bench-internals")]
fn free_order_fold_mode() -> u8 {
    FOLD_DECISION.get().copied().unwrap_or(1)
}

/// P467: the settled fold-enabled decision, read ONCE outside the measured
/// marker windows (`scenarios.rs` / `enabled.rs`) and passed INTO the marker
/// bodies, so the per-free fold helper is never reached on the F0 path —
/// no per-free flag/counter read at all there (F0 runs the no-fold loop; F1
/// keeps `run.free` + [`flush_diag_record_free_size`]).
#[cfg(feature = "bench-internals")]
pub(super) fn free_order_fold_enabled() -> bool {
    free_order_fold_mode() == 1
}

/// Open/reset the fold window (called from [`flush_ablate_begin`], for
/// EVERY arm — the flush-ablation marker window is the single source of
/// truth for the fold window lifecycle): recording active exactly when the
/// fold mode is ON, fingerprint and count reset so the readback covers
/// exactly one marker window.
#[cfg(feature = "bench-internals")]
fn free_order_fold_begin() {
    let on = free_order_fold_mode() == 1;
    FREE_ORDER_ACTIVE.with(|a| a.set(on));
    FREE_ORDER_FP.with(|f| f.set(0xcbf2_9ce4_8422_2325));
    FREE_ORDER_COUNT.with(|c| c.set(0));
}

/// Read and CLOSE the fold window exactly once (called from
/// [`flush_ablation_json`], the same finish that closes the ablation
/// window, for EVERY arm): recording stops, and the appended root
/// `free_order_fold` object is returned. Fold ON → the real per-window
/// values; fold OFF → explicit nulls.
#[cfg(feature = "bench-internals")]
pub(super) fn free_order_fold_json() -> String {
    FREE_ORDER_ACTIVE.with(|a| a.set(false));
    if free_order_fold_mode() != 1 {
        return "{\"mode\":\"off\",\"free_op_count\":null,\"free_order_fingerprint\":null}"
            .to_string();
    }
    let count = FREE_ORDER_COUNT.with(|c| c.get());
    let fp = FREE_ORDER_FP.with(|f| f.get());
    format!(
        "{{\"mode\":\"on\",\"free_op_count\":{count},\"free_order_fingerprint\":\"{fp:#018x}\"}}"
    )
}

#[cfg(feature = "bench-internals")]
use super::window_split;

// P428 window-split / order-digest implementation moved VERBATIM to
// `window_split.rs` (file-length limit); re-exported here so every
// `slow_path_diag::` caller path is unchanged.
#[cfg(feature = "bench-internals")]
pub(super) use super::window_split::{
    order_id_digest_of, order_id_digest_set, window_split_begin, window_split_free_begin,
    window_split_free_done, window_split_sample_begin, window_split_sample_done,
    window_split_shuffle_done,
};

/// Post-timer finish (called AFTER the wall timer stopped, from
/// `enabled.rs`): replays the diverted flushes
/// (`SeferAlloc::dbg_flush_ablation_end_and_replay`), reads back the
/// marker-window flush diagnostics and returns the appended JSON fragment
/// starting with a comma:
/// `"free_window_ns":<marker interval|null>,"flush_ablation":<report|null>`.
///
/// Fail-closed (exit 2 BEFORE any JSON), all per MARKER WINDOW:
/// - an armed window with `overflow > 0`, `replay_failed > 0`, or
///   `replayed != diverted` (the ablation run did not return every diverted
///   block exactly once),
/// - OFF mode: `real_flush_calls == 0` (the real flush route never
///   activated) or `diverted_calls != 0`,
/// - ON mode: `diverted_calls == 0` (diversion never activated),
///   `real_flush_calls != 0` (a true flush ran despite the window), or a
///   nonzero within-window `flush_lookup` canonical-call delta.
///
/// P428: the root `free_order_fold` object is the SINGLE source of truth
/// for the fold values (`free_op_count` / `free_order_fingerprint`): they
/// are published ONLY there — real on every arm when the fold mode is ON,
/// JSON null when OFF — and the Sefer `flush_ablation` report no longer
/// carries duplicate fold fields. The fragment now ends with the root
/// `free_order_fold` object; the emission gate is the existing P461 gate
/// in `enabled.rs` (the diagnostic gate AND the two P428 targeted marker
/// scenarios `grow64`/`growmix`), so every targeted diagnostic record —
/// Sefer AND `mi`/`sys` arms alike — carries `free_order_fold`.
///
/// `mi`/`sys` arms (and never-armed windows) report `"flush_ablation":null`
/// while still reporting `free_window_ns` and `free_order_fold`.
#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
pub(super) fn flush_ablation_json(arm: Arm) -> String {
    use flush_ablate_window::{ARMED, BUFFER_BYTES, PRE_STATE, WINDOW_NS};
    use window_split::{FREE_ONLY_NS, ORDER_DIGEST, REPLAY_NS, SAMPLE_NS, SHUFFLE_NS};
    // P428: read and CLOSE the free-order fold exactly once (the fold window
    // rides this flush-ablation window) BEFORE any arm branch, so the mi/sys
    // path publishes the symmetric root `free_order_fold` object too, with
    // no Sefer call.
    let fold_json = free_order_fold_json();
    // P428 (task #414): the split of the marker window into its existing
    // body components (identical markers on every arm) plus the full window
    // duration, derived from the ALREADY-STORED `WINDOW_NS` (the exact value
    // reported as `free_window_ns`) — never re-measured here.
    let ns_json = |v: Option<u128>| match v {
        Some(ns) => ns.to_string(),
        None => "null".to_string(),
    };
    let window_split_json = format!(
        "{{\"shuffle_ns\":{},\"sample_ns\":{},\"free_only_ns\":{},\"full_window_ns\":{}}}",
        ns_json(SHUFFLE_NS.get()),
        ns_json(SAMPLE_NS.get()),
        ns_json(FREE_ONLY_NS.get()),
        ns_json(WINDOW_NS.get()),
    );
    // P428 (task #414): precomputed logical-order ID digest (null for
    // non-target diagnostic records and whenever no permutation was prepared).
    let digest_json = match ORDER_DIGEST.get() {
        Some(d) => format!("\"0x{d:016x}\""),
        None => "null".to_string(),
    };
    // mi/sys arms never touch Sefer: no replay, no Sefer diagnostic read —
    // only the marker interval, its split, the null Sefer-only ablation
    // report, the symmetric free-order fold and the null replay timing are
    // reported. This early return must run BEFORE any Sefer call so the
    // null/no-Sefer-counter path holds for the non-Sefer allocators.
    if matches!(arm, Arm::Mi | Arm::Sys) {
        let window_json = ns_json(WINDOW_NS.get());
        return format!(
            "\"free_window_ns\":{window_json},\"window_split\":{window_split_json},\"replay_ns\":null,\"flush_ablation\":null,\"free_order_fold\":{fold_json},\"order_id_digest\":{digest_json}"
        );
    }
    // P428 (task #414): `replay_ns` times ONLY the diverted-flush replay —
    // strictly OUTSIDE the full marker window (that closed right after the
    // marker returned). The replay itself ALWAYS runs (unchanged semantics);
    // the duration is published ONLY for an ARMED (Sefer ON) window — OFF
    // (and any never-armed window) reports null.
    let p428_replay_t0 = std::time::Instant::now();
    let post = sefer_alloc::SeferAlloc::dbg_flush_ablation_end_and_replay();
    if ARMED.get() {
        REPLAY_NS.set(Some(p428_replay_t0.elapsed().as_nanos()));
    }
    let replay_json = ns_json(REPLAY_NS.get());
    let diag = sefer_alloc::SeferAlloc::dbg_flush_ablation_diag_window_state();
    let pre = PRE_STATE.get();
    let delta = |i: usize| post[i].saturating_sub(pre[i]);
    let armed = ARMED.get();
    let window = WINDOW_NS.get();
    let window_json = match window {
        Some(ns) => ns.to_string(),
        None => "null".to_string(),
    };
    if armed {
        // Fail-closed activation/equivalence oracles.
        if window.is_none() {
            super::thp_die(
                "P461 flush-ablation window armed but the marker interval was never timed",
            );
        }
        if post[2] != pre[2] {
            super::thp_die(
                "P461 flush-ablation buffer overflowed during the free window (fail closed)",
            );
        }
        if post[3] != pre[3] {
            super::thp_die("P461 flush-ablation replay failed (no live owner heap) — fail closed");
        }
        if delta(1) != delta(0) {
            super::thp_die(
                "P461 flush-ablation replay did not return every diverted block exactly once",
            );
        }
    }
    let decision = sefer_alloc::SeferAlloc::dbg_flush_ablation_env_decision();
    let mode = match decision {
        0 => "off",
        1 => "on",
        _ => "invalid",
    };
    // The within-window `flush_lookup` canonical-call delta (existing P461
    // free-interval snapshot; `flush[0]` = canonical_calls). `None` for
    // builds/arms where the snapshot never ran — treated as 0 there only
    // because the diagnostic gate guarantees it ran for sefer arms.
    let canonical_delta = FREE_INTERVAL.with(|c| {
        c.borrow()
            .as_ref()
            .and_then(|d| d.flush)
            .map(|f| f[0])
            .unwrap_or(0)
    });
    // Path-activation/equivalence validation (fail closed, per window).
    if decision == 1 {
        if diag.diverted_calls == 0 {
            super::thp_die(
                "P461 ON activation oracle failed: 0 diverted flush calls in the marker window",
            );
        }
        if diag.real_calls != 0 {
            super::thp_die(
                "P461 ON equivalence oracle failed: a real production flush ran inside the window",
            );
        }
        if canonical_delta != 0 {
            super::thp_die(
                "P461 ON equivalence oracle failed: nonzero flush_lookup canonical calls inside the window",
            );
        }
    } else {
        // OFF (and INVALID, which fails closed to the real flush route).
        if diag.real_calls == 0 {
            super::thp_die(
                "P461 OFF activation oracle failed: 0 real flush calls in the marker window",
            );
        }
        if diag.diverted_calls != 0 {
            super::thp_die("P461 OFF oracle failed: diverted flush calls in an un-armed window");
        }
    }
    let class_calls = diag
        .class_calls
        .iter()
        .map(|v| v.to_string())
        .collect::<Vec<_>>()
        .join(",");
    let class_blocks = diag
        .class_blocks
        .iter()
        .map(|v| v.to_string())
        .collect::<Vec<_>>()
        .join(",");
    // P428: byte size of the arm-time ablation buffer, captured at arming
    // (outside every measured window) — `null` when no window was armed.
    // (The fold values are NOT duplicated here: the root `free_order_fold`
    // object below is their single source of truth.)
    let buffer_bytes_json = match BUFFER_BYTES.get() {
        Some(b) => b.to_string(),
        None => "null".to_string(),
    };
    let report = format!(
        "{{\"env_decision\":{decision},\"ablate_mode\":\"{mode}\",\"window_armed\":{armed},\"diverted_calls\":{},\"diverted_blocks\":{},\"real_flush_calls\":{},\"real_flush_blocks\":{},\"flush_calls_by_class\":[{class_calls}],\"flush_blocks_by_class\":[{class_blocks}],\"flush_event_fingerprint\":\"{:#018x}\",\"flush_events\":{},\"replayed\":{},\"overflow\":{},\"replay_failed\":{},\"buffer_bytes\":{buffer_bytes_json},\"counter_scope\":\"per_marker_window\"}}",
        diag.diverted_calls,
        diag.diverted_blocks,
        diag.real_calls,
        diag.real_blocks,
        diag.fingerprint,
        diag.events,
        delta(1),
        delta(2),
        delta(3),
    );
    // P428: the symmetric root `free_order_fold` object and the new split /
    // replay / digest fields close the fragment for every arm (real values
    // when the fold mode is ON, nulls when OFF; `replay_ns` is Sefer-only).
    format!(
        "\"free_window_ns\":{window_json},\"window_split\":{window_split_json},\"replay_ns\":{replay_json},\"flush_ablation\":{report},\"free_order_fold\":{fold_json},\"order_id_digest\":{digest_json}"
    )
}
