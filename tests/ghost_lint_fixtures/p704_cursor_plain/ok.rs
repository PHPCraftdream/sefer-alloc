pub(crate) struct IngressSweepCursor {
    slot: usize,
    base: *mut u8,
    next_word: usize,
}

pub(crate) struct AllocCore {
    pub(in crate::alloc_core) ingress_sweep_resume: Option<IngressSweepCursor>,
}

impl AllocCore {
    fn clear(&mut self) {
        self.ingress_sweep_resume = None;
    }
}
