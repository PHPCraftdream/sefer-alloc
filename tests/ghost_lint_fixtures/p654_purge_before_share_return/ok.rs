impl AllocCore {
    fn region_decay_step(&mut self) {
        self.region_purge(base, before);
        self.region_return_share();
    }
}
