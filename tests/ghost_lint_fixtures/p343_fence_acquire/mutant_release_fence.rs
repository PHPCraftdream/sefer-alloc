// expect: rule requires ["Acquire"]
// excerpt of thp_policy_cell.rs (read_bank_snapshot) for the ghost lint fixture
impl ThpPolicyCell {
    pub(super) fn read_bank_snapshot(&self, descriptor: u64) -> Option<(u64, [u64; 6])> {
        let bank = &self.banks[(descriptor & 1) as usize];
        let s1 = bank.seq.load(Ordering::Acquire);
        let words = [0; 5];
        let bank_version = bank.version.load(Ordering::Relaxed);
        fence(Ordering::Release);
        let s2 = bank.seq.load(Ordering::Relaxed);
        if s1 == s2 && bank_version == descriptor >> 1 {
            Some((descriptor >> 1, words))
        } else {
            None
        }
    }
}
