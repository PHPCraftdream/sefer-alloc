// expect: is not preceded
impl AllocCore {
    fn region_decay_step(&mut self) {
        self.region_return_share();
        self.region_purge(base, before);
    }
}
