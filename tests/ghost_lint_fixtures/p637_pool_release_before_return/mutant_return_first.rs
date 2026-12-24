// expect: is not preceded
impl AllocCore {
    fn return_peak_pool_slice(&mut self) {
        self.trim_peak_pool_share();
        while self.more() {
            self.release_pool_tail();
        }
    }
}
