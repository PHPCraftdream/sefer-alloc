// expect: does not match
pub(crate) struct IngressSweepCursor {
    slot: usize,
    base: *mut u8,
    next_word: usize,
}

pub(crate) struct AllocCore {
    pub(in crate::alloc_core) ingress_sweep_resume: Option<core::sync::atomic::AtomicU64>,
}

impl AllocCore {
    fn bump(&mut self) {
        self.ingress_sweep_resume
            .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
    }
}
