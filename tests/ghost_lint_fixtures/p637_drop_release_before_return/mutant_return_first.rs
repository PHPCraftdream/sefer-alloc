// expect: is not preceded
impl Drop for AllocCore {
    fn drop(&mut self) {
        PeakRetentionBudget::give_back(share);
        for base in self.table.bases() {
            release_large_mapping(0, base, SEGMENT);
        }
    }
}
