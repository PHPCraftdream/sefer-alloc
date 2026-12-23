// expect: not in the catalog table
impl ClassLeaves {
    pub(crate) fn run_word(&self, page: usize) -> RunWord {
        RunWord(self.runs[page].load(Ordering::Relaxed))
    }
}
