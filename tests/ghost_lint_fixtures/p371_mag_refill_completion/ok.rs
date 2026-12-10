// P371: the pending hit/miss EVENT counts window; the cfg(bench-internals)-gated
// Drop at the refill exit adds EVERY still-pending hit to REFILL_COMPLETED
// (pending misses are discarded — no discovery followed). MAG-issue_state
// refills only: the LIVE batch-API refill arm never accumulates, so its Drop
// adds zero events.
#[cfg(feature = "bench-internals")]
impl Drop for crate::alloc_core::alloc_core::counters::P371MagCursorWindow {
    fn drop(&mut self) {
        // Guard: LIVE refills never accumulate; empty windows issue no RMW.
        if self.0 != 0 {
            crate::alloc_core::P371_CURSOR_HIT_REFILL_COMPLETED.fetch_add(self.0, Ordering::Relaxed);
        }
    }
}
