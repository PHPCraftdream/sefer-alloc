// expect: rule requires
impl ClassLeaves {
    fn put_run_word(&self, page: usize, word: RunWord) {
        crate::ghost::ghost_assert!(
            "class-runs/codes-only-grow",
            word.0 == 0 || self.own_run_word(page).0 != word.0,
            "changed code"
        );
        self.runs[page].store(word.0, Ordering::Relaxed);
    }
}
