// expect: ordering
struct AllocCore;
impl AllocCore {
    fn pop_from_class_cursor(&mut self, class_idx: usize) -> Result<Option<*mut u8>, ()> {
        if self.small_class_cursor[class_idx] == 0 {
            crate::alloc_core::P371_NO_CURSOR_THEN_DISCOVERY_SCALAR.fetch_add(1, Ordering::Release);
            return Ok(None);
        }
        let popped: Result<Option<*mut u8>, ()> = Ok(None);
        popped
    }
}
