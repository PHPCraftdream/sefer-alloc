// expect: rule requires ["Relaxed"]
// excerpt of thp_policy_cell.rs for the ghost lint fixture
impl ThpPolicyCell {
    fn version_relaxed(&self) -> u64 {
        self.descriptor.load(Ordering::Acquire) >> 1
    }
}
