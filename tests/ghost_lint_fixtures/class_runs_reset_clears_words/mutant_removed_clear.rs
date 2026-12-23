// expect: found 0
impl ClassLeaves {
    pub(crate) fn reset_class_codes(&self) {
        for i in 0..TILES {
            self.tiles[i].store(0, Ordering::Release);
        }
    }
}
