// expect: found 0
impl ClassLeaves {
    pub(crate) fn reset_class_codes(&self) {
        self.tiles[0].store(0, Ordering::Release);
    }
}
