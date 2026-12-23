impl ClassLeaves {
    pub(crate) fn note_foreign_drain(&self, bump: usize) {
        for page in 0..bump {
            for (lo, hi, class) in self.own_run_word(page).runs() {
                self.issue_local_run(&cursor, lo, 1, hi, class);
            }
        }
        self.leaf_coded_to.store(bump, Ordering::Relaxed);
    }
}
