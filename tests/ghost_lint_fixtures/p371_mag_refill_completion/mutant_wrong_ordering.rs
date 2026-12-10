// expect: ordering
#[cfg(feature = "bench-internals")]
impl Drop for crate::alloc_core::alloc_core::counters::P371MagCursorWindow {
    fn drop(&mut self) {
        crate::alloc_core::P371_CURSOR_HIT_REFILL_COMPLETED.fetch_add(self.0, Ordering::AcqRel);
    }
}
