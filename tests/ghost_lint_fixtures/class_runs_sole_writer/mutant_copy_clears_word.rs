// expect: only
impl ClassLeaves {
    pub(crate) fn issue_run(&self, page: usize, word: RunWord) {
        self.put_run_word(page, word);
    }

    pub(crate) fn reset_class_codes(&self) {
        self.put_run_word(0, RunWord(0));
    }

    pub(crate) fn encoded(&self, page: usize) -> u8 {
        self.run_word(page).code(page)
    }

    pub(crate) fn note_foreign_drain(&self, page: usize) {
        self.issue_local_run(page);
        self.put_run_word(page, RunWord(0));
    }
}
