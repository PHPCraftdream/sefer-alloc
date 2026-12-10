// expect: catalog site
#[cfg(feature = "bench-internals")]
impl Drop for crate::alloc_core::alloc_core::counters::P371MagCursorWindow {
    fn drop(&mut self) {
        let _ = self.0;
    }
}
