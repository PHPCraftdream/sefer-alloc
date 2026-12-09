// expect: rule requires ["Acquire"]
// excerpt of thp_policy_cell.rs (read_descriptor) for the ghost lint fixture
impl ThpPolicyCell {
    pub(super) fn read_descriptor(&self) -> u64 {
        self.descriptor.load(Ordering::Relaxed)
    }
}
