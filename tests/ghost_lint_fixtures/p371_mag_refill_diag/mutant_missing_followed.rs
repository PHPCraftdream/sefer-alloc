// expect: catalog site
struct AllocCore;
impl AllocCore {
    fn refill_class_bump_impl(
        &mut self,
        class_idx: usize,
        out: &mut [*mut u8],
        issue_state: u8,
        window: &mut u8,
    ) -> usize {
        crate::alloc_core::alloc_core::S1_REFILL_EVENTS.fetch_add(1, Ordering::Relaxed);
        crate::alloc_core::P371_CURSOR_MISS_THEN_DISCOVERY_MAGAZINE.fetch_add(1, Ordering::Relaxed);
        0
    }
}
