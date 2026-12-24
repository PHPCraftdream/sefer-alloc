// expect: rule requires ["Release"]
impl HeapIngress {
    fn notify(&self, slot: u32) {
        let s = slot as usize;
        self.post(s / 64, 1 << (s % 64), 1 << (s / 64));
    }

    fn post(&self, w: usize, bits: u64, words: u64) {
        self.mask[w].fetch_or(bits, Ordering::Release);
        self.summary.fetch_or(words, Ordering::Relaxed);
    }

    pub(crate) fn take(&self, mut each: impl FnMut(usize)) {
        if self.summary.load(Ordering::Relaxed) == 0 {
            return;
        }
        let mut words = self.summary.swap(0, Ordering::Acquire);
        while words != 0 {
            let w = words.trailing_zeros() as usize;
            words &= words - 1;
            let mut bits = self.mask[w].swap(0, Ordering::Acquire);
            while bits != 0 {
                let j = bits.trailing_zeros() as usize;
                bits &= bits - 1;
                each(w * 64 + j);
            }
        }
    }
}
