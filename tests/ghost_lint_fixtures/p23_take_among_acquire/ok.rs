impl HeapIngress {
    pub fn take_among(&self, w: usize, wanted: u64, mut each: impl FnMut(usize)) {
        let mut bits = self.mask[w].load(Ordering::Relaxed) & wanted;
        if bits == 0 {
            return;
        }
        self.mask[w].fetch_and(!bits, Ordering::Acquire);
        while bits != 0 {
            each(w * 64 + bits.trailing_zeros() as usize);
            bits &= bits - 1;
        }
    }
}
