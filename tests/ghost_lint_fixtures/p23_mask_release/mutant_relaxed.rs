// expect: rule requires ["Release"]
impl HeapIngress {
    fn post(&self, w: usize, bits: u64, words: u64) {
        self.mask[w].fetch_or(bits, Ordering::Relaxed);
        self.summary.fetch_or(words, Ordering::Release);
    }
}
