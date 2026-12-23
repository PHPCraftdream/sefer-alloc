// expect: only
impl RouteSlots {
    pub(super) fn arm_small(&self) {
        self.classes.note_foreign_drain(0);
    }

    pub(super) fn scan_small_from(&self, high_water: usize) {
        self.classes.note_foreign_drain(high_water);
    }
}
