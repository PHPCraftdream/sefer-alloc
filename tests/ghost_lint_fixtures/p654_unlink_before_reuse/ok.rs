impl AllocCore {
    fn region_release_run(&mut self) {
        unsafe { self.table.unregister(root) };
        if !state.release_consumed(generation) {
            fatal(b"release");
        }
        set.give(index, slot);
    }
}
