// expect: is not preceded
impl Drop for AllocCore {
    fn drop(&mut self) {
        PeakRetentionBudget::give_back(share);
    }
}
