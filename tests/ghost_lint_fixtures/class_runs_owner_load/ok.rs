impl ClassLeaves {
    pub(crate) fn own_run_word(&self, page: usize) -> RunWord {
        RunWord(self.runs[page].load(Ordering::Relaxed))
    }
}
