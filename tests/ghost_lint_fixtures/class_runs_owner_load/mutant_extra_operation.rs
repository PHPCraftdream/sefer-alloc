// expect: not in the catalog table
impl ClassLeaves {
    pub(crate) fn own_run_word(&self, page: usize) -> RunWord {
        self.runs[page].store(0, Ordering::Relaxed);
        RunWord(self.runs[page].load(Ordering::Relaxed))
    }
}
