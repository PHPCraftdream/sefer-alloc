// expect: rule requires ["Acquire"]
// excerpt of thp_policy_cell.rs (read_state) for the ghost lint fixture
impl ThpPolicyCell {
    /// Bounded reader attempt; see the module doc for the protocol and the
    /// [`BankRead`] contract. Never loops unboundedly and never blocks.
    pub(super) fn read_bank_snapshot(&self) -> BankRead {
        const RETRIES: u32 = 8;
        let mut retries = 0;
        while retries < RETRIES {
            retries += 1;
            let descriptor = self.descriptor.load(Ordering::Acquire);
            if descriptor == 0 {
                return BankRead::Unpublished;
            }
            let bank = &self.banks[(descriptor & 1) as usize];
            let version = descriptor >> 1;
            // Acquire on the seqlock start: pairs with the writer's even-seq
            // Release so the words below are the completed snapshot's.
            let s1 = bank.seq.load(Ordering::Acquire);
            if s1 % 2 == 1 {
                continue;
            }
            let words = [
                bank.w[0].load(Ordering::Relaxed),
                bank.w[1].load(Ordering::Relaxed),
                bank.w[2].load(Ordering::Relaxed),
                bank.w[3].load(Ordering::Relaxed),
                bank.w[4].load(Ordering::Relaxed),
            ];
            let bank_version = bank.version.load(Ordering::Relaxed);
            // Acquire fence: the words/version loads above must not be
            // reordered with the seq re-validation below.
            fence(Ordering::Release);
            let s2 = bank.seq.load(Ordering::Relaxed);
            if s1 == s2 && bank_version == version {
                return BankRead::Words(version, words);
            }
            // Stale or torn: retry with a fresh descriptor read.
        }
        BankRead::Contended
    }
}
}
