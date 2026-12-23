// expect: no ghost_assert!/ghost_event! with id class-runs/codes-only-grow
impl ClassLeaves {
    fn put_run_word(&self, page: usize, word: RunWord) {
        self.runs[page].store(word.0, Ordering::Release);
    }
}
