// expect: expected 1 matching site(s), found 0
// excerpt of thp_policy_cell.rs (read_bank_snapshot) for the ghost lint fixture
impl ThpPolicyCell {
    pub(super) fn read_bank_snapshot(&self, descriptor: u64) -> Option<(u64, [u64; 6])> {
        let bank = &self.banks[(descriptor & 1) as usize];
        let version = descriptor >> 1;
        let s1 = bank.seq.load(Ordering::Relaxed);
        let words = [
            bank.w[0].load(Ordering::Relaxed),
            bank.w[1].load(Ordering::Relaxed),
            bank.w[2].load(Ordering::Relaxed),
            bank.w[3].load(Ordering::Relaxed),
            bank.w[4].load(Ordering::Relaxed),
            bank.w[5].load(Ordering::Relaxed),
        ];
        let bank_version = bank.version.load(Ordering::Relaxed);
        fence(Ordering::Acquire);
        let s2 = bank.seq.load(Ordering::Relaxed);
        if s1 == s2 && bank_version == version {
            Some((version, words))
        } else {
            None
        }
    }
}
