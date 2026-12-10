//! `WJ_PROF=1` profiler buckets of the G1 wild judge, extracted verbatim from
//! `enabled.rs` (no behavior change; code transfer only).

/// `WJ_PROF=1` buckets (WILD-1): (ns, count[, moved]). Per-op timers only for blocks
/// above 256 KiB and for realloc; bursts are timed as units (a per-op timer costs about
/// as much as a small alloc); `rest` is the run's wall time minus all buckets.
#[derive(Default, Clone, Copy)]
pub(super) struct Prof {
    pub(super) burst_alloc: (u64, u64),
    pub(super) burst_free: (u64, u64),
    pub(super) large_alloc: (u64, u64),
    pub(super) large_free: (u64, u64),
    pub(super) large_realloc: (u64, u64, u64),
    pub(super) small_realloc: (u64, u64, u64),
    pub(super) teardown: (u64, u64),
}

impl Prof {
    /// WILD-1 (`WJ_PROF=1`): appended `wall_ns` + `prof` JSON object, moved
    /// verbatim from `enabled.rs` (same key order, same values).
    pub(super) fn json(self, wall_ns: u128) -> String {
        format!(
            ",\"wall_ns\":{},\"prof\":{{\"burst_alloc\":[{},{}],\"burst_free\":[{},{}],\"large_alloc\":[{},{}],\"large_free\":[{},{}],\"large_realloc\":[{},{},{}],\"small_realloc\":[{},{},{}],\"teardown\":[{},{}]}}",
            wall_ns,
            self.burst_alloc.0,
            self.burst_alloc.1,
            self.burst_free.0,
            self.burst_free.1,
            self.large_alloc.0,
            self.large_alloc.1,
            self.large_free.0,
            self.large_free.1,
            self.large_realloc.0,
            self.large_realloc.1,
            self.large_realloc.2,
            self.small_realloc.0,
            self.small_realloc.1,
            self.small_realloc.2,
            self.teardown.0,
            self.teardown.1
        )
    }
}
