// expect: only
impl ClassLeaves {
    pub(crate) fn issue_run(&self, page: usize, word: RunWord) {
        self.put_run_word(page, word);
    }

    pub(crate) fn reset_class_codes(&self) {
        self.put_run_word(0, RunWord(0));
    }

    pub(crate) fn encoded(&self, page: usize) -> u8 {
        self.put_run_word(page, RunWord(0));
        0
    }
}
