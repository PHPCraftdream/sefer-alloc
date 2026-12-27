/// O-26 — owner release-cause tags for RELEASED events (three-bit tag
/// space, `AdviceEvent::RELEASE_CAUSE_SHIFT`). Bench-internals diagnostic
/// attribution ONLY: a tag never changes a native outcome, a retry, or any
/// allocator policy. `0` = unspecified (every release that is not explicitly
/// tagged by a cause-recording call site).
pub struct AdviceReleaseCause;

impl AdviceReleaseCause {
    pub const UNSPECIFIED: u8 = 0;
    /// P416 §4.2 idle policy: one FIFO-oldest whole cached span released by
    /// the opt-in owner-idle-release mode after a full quiet interval.
    pub const IDLE_RELEASE: u8 = 1;
    /// Admission-pressure FIFO eviction: the byte-budget/slot-capacity
    /// evict-and-retry loop on a Large deposit (P416 §4.2 rule 4).
    pub const FIFO_ADMISSION: u8 = 2;
    /// Existing Lazy-decay step release (`run_decay_step`/`evict_at_least`).
    pub const LAZY_DECAY: u8 = 3;
    /// Full-cache teardown/trim release (`evict_all` / full trim paths).
    pub const TRIM: u8 = 4;
}
