impl AllocCore {
    fn return_peak_large_step(&mut self) {
        while self.more() {
            self.evict_one_at(slot);
        }
        self.trim_peak_large_share();
    }
}
