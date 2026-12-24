// expect: is not preceded
impl AllocCore {
    fn return_peak_large_slice(&mut self) {
        self.trim_peak_large_share();
    }
}
