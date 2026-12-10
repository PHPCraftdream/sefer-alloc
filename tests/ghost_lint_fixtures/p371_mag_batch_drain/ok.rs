// P371 magazine events fire for MAG-issue_state refills only
// (issue_state == StateByte::MAG); the LIVE batch-API arm never touches the
// window. Shape below mirrors the MAG arm.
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
            Err(()) => {
                crate::alloc_core::P371_CURSOR_MISS_SHORT_REFILL.fetch_add(1, Ordering::Relaxed);
                Err(())
            }
        }
    }
}
