impl HeapIngress {
    fn post(&self, w: usize, bits: u64, words: u64) {
        self.mask[w].fetch_or(bits, Ordering::Release);
        self.summary.fetch_or(words, Ordering::Release);
    }
}
