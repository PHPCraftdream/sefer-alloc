struct AllocCore;
impl AllocCore {
    fn pop_from_class_cursor(&mut self, class_idx: usize) -> Result<Option<*mut u8>, ()> {
        if self.small_class_cursor[class_idx] == 0 {
            crate::alloc_core::P371_NO_CURSOR_THEN_DISCOVERY_SCALAR.fetch_add(1, Ordering::Relaxed);
            return Ok(None);
        }
        let Some(base) = self.cursor_probe_base(class_idx) else {
            crate::alloc_core::P371_CURSOR_MISS_THEN_DISCOVERY_SCALAR.fetch_add(1, Ordering::Relaxed);
            return Ok(None);
        };
        let popped = self.pop_free(base, class_idx);
        match &popped {
            Ok(Some(_)) => {
                crate::alloc_core::P371_CURSOR_HIT_ALLOC_COMPLETED.fetch_add(1, Ordering::Relaxed);
            }
            Ok(None) => {
                crate::alloc_core::P371_CURSOR_MISS_THEN_DISCOVERY_SCALAR.fetch_add(1, Ordering::Relaxed);
            }
            Err(()) => {
                crate::alloc_core::P371_CURSOR_MISS_SCALAR_ERROR_PROPAGATED.fetch_add(1, Ordering::Relaxed);
            }
        }
        popped
    }
}
