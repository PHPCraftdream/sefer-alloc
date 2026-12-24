// expect: is not preceded
impl AllocCore {
    fn region_purge_slice(&mut self) {
        self.region_return_share();
    }
}
