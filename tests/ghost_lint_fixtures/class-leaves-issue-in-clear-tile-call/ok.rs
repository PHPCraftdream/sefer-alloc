// expect: expected 1 matching site(s), found 0
impl ClassLeaves {
    fn issue_in(&self, granule: usize) {
        self.clear_tile_if_this_start(granule);
    }

    fn clear_tile_if_this_start(&self, granule: usize) {
        let _ = granule;
    }
}
