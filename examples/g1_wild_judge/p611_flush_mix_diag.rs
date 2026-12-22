//! P611 C1 `flush-mix` judge-side pre-check module: build identity and the
//! per-thread overflow-flush counter readout for the run window.
//!
//! Compiled ONLY under `all(feature = "flush-mix", feature =
//! "bench-internals")` (mounting cfg in `enabled.rs`); every other build,
//! including the production baseline, compiles zero lines of this module and
//! emits byte-identical output. `reset()` zeroes the thread-local
//! `flush-mix` counters strictly BEFORE the timer; `take()` reads-and-clears
//! them strictly AFTER the timer stopped. `json_suffix` appends exactly one
//! self-describing object; the counters are per-thread for the run window
//! only (no process-wide meaning).

/// Local copy of the counter pair (decoupled from the core's snapshot type
/// so the judge JSON format is owned here).
pub(super) struct Snapshot {
    pub(super) partition_events: u64,
    pub(super) hash_double_miss: u64,
}

/// Zero the current thread's `flush-mix` counters (before the timer).
pub(super) fn reset() {
    sefer_alloc::alloc_core::AllocCore::dbg_flush_mix_reset();
}

/// Read-and-clear the current thread's `flush-mix` counters (after the timer).
pub(super) fn take() -> Snapshot {
    let snap = sefer_alloc::alloc_core::AllocCore::dbg_flush_mix_take();
    Snapshot {
        partition_events: snap.partition_events,
        hash_double_miss: snap.hash_double_miss,
    }
}

/// Exactly one appended JSON object (no leading/trailing newline).
pub(super) fn json_suffix(s: Snapshot) -> String {
    format!(
        ",\"p611_flush_mix\":{{\"feature_enabled\":true,\"partition_events\":{},\"hash_double_miss\":{},\"scope\":\"per_thread_per_run_window\"}}",
        s.partition_events, s.hash_double_miss
    )
}
