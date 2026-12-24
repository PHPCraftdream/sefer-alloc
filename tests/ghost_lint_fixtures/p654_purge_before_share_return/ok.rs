impl AllocCore {
    fn region_purge_slice(&mut self) {
        self.region_purge(base, before);
        self.region_return_share();
    }
}
