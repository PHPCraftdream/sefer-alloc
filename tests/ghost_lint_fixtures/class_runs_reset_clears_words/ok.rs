impl ClassLeaves {
    pub(crate) fn reset_class_codes(&self) {
        for page in 0..LEAVES {
            self.put_run_word(page, RunWord(0));
        }
    }
}
