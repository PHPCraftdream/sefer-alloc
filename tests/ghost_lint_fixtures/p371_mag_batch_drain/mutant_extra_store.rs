// expect: not in the catalog table
struct AllocCore;
impl AllocCore {
    fn batch_drain_from_class_cursor(
        &mut self,
        class_idx: usize,
        out: &mut [*mut u8],
        issue_state: u8,
        window: &mut u8,
    ) -> Result<usize, ()> {
        crate::alloc_core::P371_NO_CURSOR_THEN_DISCOVERY_MAGAZINE.fetch_add(1, Ordering::Relaxed);
        crate::alloc_core::P371_CURSOR_MISS_SHORT_REFILL.fetch_add(1, Ordering::Relaxed);
        window.store(1, Ordering::Relaxed);
        Err(())
    }
}
