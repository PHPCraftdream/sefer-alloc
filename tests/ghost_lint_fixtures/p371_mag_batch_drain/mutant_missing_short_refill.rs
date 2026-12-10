// expect: catalog site
struct AllocCore;
impl AllocCore {
    fn batch_drain_from_class_cursor(
        &mut self,
        class_idx: usize,
        out: &mut [*mut u8],
        issue_state: u8,
        window: &mut u8,
    ) -> Result<usize, ()> {
        if self.small_class_cursor[class_idx] == 0 {
            crate::alloc_core::P371_NO_CURSOR_THEN_DISCOVERY_MAGAZINE.fetch_add(1, Ordering::Relaxed);
            return Ok(0);
        }
        match self.try_drain_freelist_batch(base, class_idx, out, issue_state) {
            Ok(n) => Ok(n),
            Err(()) => Err(()),
        }
    }
}
