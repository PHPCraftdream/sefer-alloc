impl AllocCore {
    fn return_peak_large_slice(&mut self) {
        while self.more() {
            self.evict_one_at(slot);
        }
        self.trim_peak_large_share();
    }
}
