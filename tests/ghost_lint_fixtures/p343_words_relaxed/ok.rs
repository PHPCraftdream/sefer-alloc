// excerpt of thp_policy_cell.rs for the ghost lint fixture
impl ThpPolicyCell {
    /// The highest publishable version; the setter returns exhaustion
    /// instead of wrapping past it (bounded by the 32-bit Auto token field).
    pub const MAX_VERSION: u64 = u32::MAX as u64;

    /// Pure version plan: `Ok(next)` when `current` is below
    /// [`Self::MAX_VERSION`], `Err(())` when the version range is exhausted.
    /// Exercised directly by the exhaustion test; the setter applies the
    /// same bound under the writer lock.
    pub const fn plan_version(current: u64) -> Result<u64, ()> {
        if current >= Self::MAX_VERSION {
            Err(())
        } else {
            Ok(current + 1)
        }
    }

    /// Publish `words` as the next version. Serialized by the CAS writer
    /// lock; returns the published version, or an error when the version
    /// range is exhausted (never wraps).
    pub fn publish(&self, words: [u64; 6]) -> Result<u64, ()> {
        // I1: exactly one writer at a time; Acquire on success joins any
        // prior writer's Release, Release on unlock publishes our stores.
        while self
            .lock
            .compare_exchange(LOCK_FREE, LOCK_HELD, Ordering::AcqRel, Ordering::Acquire)
            .is_err()
        {}
        let r = self.publish_locked(words);
        self.lock.store(LOCK_FREE, Ordering::Release);
        r
    }

    fn publish_locked(&self, words: [u64; 6]) -> Result<u64, ()> {
        // The lock makes this Relaxed read a private view of the descriptor.
        let current = self.descriptor.load(Ordering::Relaxed);
        let version = match Self::plan_version(current >> 1) {
            Ok(v) => v,
            Err(()) => return Err(()),
        };
        let bank = ((current & 1) ^ 1) as usize;
        let b = &self.banks[bank];
        // Odd seq first: readers of this bank take the retry path while the
        // words are being filled, never a mid-write mix. The lock makes an
        // odd residue unreachable (the previous writer of this bank left it
        // even before its descriptor store), but the bound stays total: one
        // store normalizes an even sequence into the odd window.
        let seq = b.seq.load(Ordering::Relaxed);
        b.seq.store(seq + 1, Ordering::Release);
        // Relaxed words: coherence is provided by the seqlock pair and the
        // descriptor, not by per-word ordering.
        b.w[0].store(words[0], Ordering::Relaxed);
        b.w[1].store(words[1], Ordering::Relaxed);
        b.w[2].store(words[2], Ordering::Relaxed);
        b.w[3].store(words[3], Ordering::Relaxed);
        b.w[4].store(words[4], Ordering::Relaxed);
        b.w[5].store(words[5], Ordering::Relaxed);
        b.version.store(version, Ordering::Relaxed);
        // Even seq: the bank is complete and stable for readers.
        b.seq.store(seq + 2, Ordering::Release);
        // Publication point: Release pairs with the reader's Acquire
        // descriptor load, publishing the bank and its version together.
        self.descriptor
            .store((version << 1) | bank as u64, Ordering::Release);
        Ok(version)
    }

    /// Bounded reader attempt; see the module doc for the protocol and the
    /// [`BankRead`] contract. Never loops unboundedly and never blocks.
    pub fn read(&self) -> BankRead {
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
                bank.w[5].load(Ordering::Relaxed),
            ];
            let bank_version = bank.version.load(Ordering::Relaxed);
            // Acquire fence: the words/version loads above must not be
            // reordered with the seq re-validation below.
            fence(Ordering::Acquire);
            let s2 = bank.seq.load(Ordering::Relaxed);
            if s1 == s2 && bank_version == version {
                return BankRead::Words(version, words);
            }
            // Stale or torn: retry with a fresh descriptor read.
        }
        BankRead::Contended
    }
}
