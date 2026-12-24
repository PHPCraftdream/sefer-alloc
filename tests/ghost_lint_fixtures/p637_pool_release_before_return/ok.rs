impl AllocCore {
    fn return_peak_pool_slice(&mut self) {
        while self.more() {
            self.release_pool_tail();
        }
        self.trim_peak_pool_share();
    }
}
