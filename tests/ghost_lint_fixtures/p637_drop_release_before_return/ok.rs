impl Drop for AllocCore {
    fn drop(&mut self) {
        for base in self.table.bases() {
            release_large_mapping(0, base, SEGMENT);
        }
        PeakRetentionBudget::give_back(share);
    }
}
