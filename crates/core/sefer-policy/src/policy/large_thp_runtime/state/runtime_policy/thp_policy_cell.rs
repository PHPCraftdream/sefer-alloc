//! `ThpPolicyCell` — the process-wide two-bank seqlock cell of the runtime
//! huge-page policy (task #343 Stage B v1).
//!
//! Layout: two snapshot banks, each holding six packed [`ThpTuple`]-words,
//! a bank-local `version` and a bank-local seqlock `seq`; plus a CAS writer
//! lock and a process descriptor `AtomicU64` packing `(version << 1) | bank`.
//! A descriptor of `0` means the runtime setter has never published: readers
//! then fall back to the pre-existing first-config tuple behavior.
//!
//! Writer protocol (serialized by the CAS lock, Acquire/Release):
//! 1. read the descriptor, take the NON-current bank;
//! 2. store an odd `seq` (Release), then a Release fence;
//! 3. store the six words and bank `version` (all Relaxed);
//! 4. store an even `seq` (Release) — the bank is now a complete snapshot;
//! 5. store the descriptor `(next_version << 1) | bank` (Release) — the
//!    publication point.
//!
//! A mutant that publishes the descriptor before the bank is complete is
//! caught by the reader coherence oracle in `tests/loom_thp_policy_bank.rs`.
//! No ordering rule expresses this sequence property.
//!
//! Reader protocol (fresh Large advice only): load the descriptor (Acquire),
//! then bounded-retry: bank `seq` (Acquire), words + version (Relaxed), an
//! Acquire fence, `seq` again (Relaxed). The snapshot is coherent when both
//! `seq` loads agree, are even, and the bank version equals the descriptor
//! version. Retry exhaustion is reported by the internal read-state and the
//! caller must treat it as conservative SkipAdvice with no side effects —
//! never as a hybrid of two versions.
//!
//! The version never wraps: [`ThpPolicyCell::MAX_VERSION`] is the highest
//! publishable version (bounded by the Auto observation-token encoding, which
//! stores the policy version in the token's high bits); a setter that would
//! exceed it reports exhaustion instead of wrapping.

use super::{fence, spin_loop, AtomicU64, Ordering};

/// Writer-lock state: 0 = free, 1 = held.
const LOCK_FREE: u64 = 0;
const LOCK_HELD: u64 = 1;

/// One snapshot bank: six packed words, the bank's version and its seqlock.
/// Module-internal: it exists only inside [`ThpPolicyCell`].
pub(super) struct ThpPolicyBank {
    /// Seqlock sequence: odd = being written, even = stable.
    pub(super) seq: AtomicU64,
    /// The version this bank's words belong to (Relaxed; coherence comes
    /// from the seqlock pair and the descriptor).
    pub(super) version: AtomicU64,
    /// The packed six-word policy payload (see [`ThpTuple::pack`]).
    pub(super) w: [AtomicU64; 6],
}

/// The two-bank seqlock cell; see the module doc for the protocol.
pub struct ThpPolicyCell {
    /// CAS writer lock (0 free / 1 held, Acquire/Release).
    pub(super) lock: AtomicU64,
    /// Process descriptor `(version << 1) | bank`; 0 = never published.
    pub(super) descriptor: AtomicU64,
    /// The two snapshot banks; index 0/1 selected by descriptor bit 0.
    pub(super) banks: [ThpPolicyBank; 2],
}

/// Internal read state of a bounded reader attempt; see the module doc.
pub(super) enum BankRead {
    /// A coherent `(version, words)` snapshot of the descriptor's version.
    Words(u64, [u64; 6]),
    /// Descriptor 0: the runtime setter has never published.
    Unpublished,
    /// Bounded retries exhausted: no coherent snapshot was obtained. The
    /// caller must skip advice conservatively with no side effects.
    Contended,
}

impl Default for ThpPolicyCell {
    fn default() -> Self {
        Self::new()
    }
}

impl ThpPolicyCell {
    /// Non-allocating initializer: a fresh cell with a free writer lock, an
    /// unpublished descriptor (0) and two zeroed banks. Non-const so it also
    /// supports the model checker's atomic constructors; production statics initialize
    /// the same fields directly with core atomics.
    pub fn new() -> Self {
        Self {
            lock: AtomicU64::new(LOCK_FREE),
            descriptor: AtomicU64::new(0),
            banks: [
                ThpPolicyBank {
                    seq: AtomicU64::new(0),
                    version: AtomicU64::new(0),
                    w: [
                        AtomicU64::new(0),
                        AtomicU64::new(0),
                        AtomicU64::new(0),
                        AtomicU64::new(0),
                        AtomicU64::new(0),
                        AtomicU64::new(0),
                    ],
                },
                ThpPolicyBank {
                    seq: AtomicU64::new(0),
                    version: AtomicU64::new(0),
                    w: [
                        AtomicU64::new(0),
                        AtomicU64::new(0),
                        AtomicU64::new(0),
                        AtomicU64::new(0),
                        AtomicU64::new(0),
                        AtomicU64::new(0),
                    ],
                },
            ],
        }
    }

    pub const MAX_VERSION: u64 = u32::MAX as u64;

    /// Pure version plan: `Ok(next)` when `current` is below
    /// [`Self::MAX_VERSION`], `Err(())` when the version range is exhausted.
    /// Exercised directly by the exhaustion test; the setter applies the
    /// same bound under the writer lock. `Err(())` is the internal
    /// exhaustion signal (the public surface maps it onto
    /// `HugePagePolicyError::VersionExhausted`).
    #[allow(clippy::result_unit_err)]
    pub const fn plan_version(current: u64) -> Result<u64, ()> {
        if current >= Self::MAX_VERSION {
            Err(())
        } else {
            Ok(current + 1)
        }
    }

    /// Publish `words` as the next version. Serialized by the CAS writer
    /// lock; returns the published version, or an error when the version
    /// range is exhausted (never wraps). `Err(())` is the internal
    /// exhaustion signal; the public setter maps it onto
    /// `HugePagePolicyError::VersionExhausted`.
    #[allow(clippy::result_unit_err)]
    pub(super) fn publish(&self, words: [u64; 6]) -> Result<u64, ()> {
        // I1: exactly one writer at a time; Acquire on success joins any
        // prior writer's Release, Release on unlock publishes our stores.
        while self
            .lock
            .compare_exchange(LOCK_FREE, LOCK_HELD, Ordering::AcqRel, Ordering::Acquire)
            .is_err()
        {
            // Relax hint (a scheduling yield under the model checker: a spin without it exhausts the model's branch bound).
            spin_loop();
        }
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
        // words are being filled. The following Release fence is required
        // because the Release store alone does not order later Relaxed stores
        // before it on weak-memory targets.
        let seq = b.seq.load(Ordering::Relaxed);
        b.seq.store(seq + 1, Ordering::Release);
        // A Release store does not order following Relaxed stores before it
        // on weak-memory targets; the fence keeps the odd marker first.
        fence(Ordering::Release);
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

    /// Load the current publication descriptor. Kept separate so an actual-source
    /// model can retain a descriptor across bank reuse.
    pub(super) fn read_descriptor(&self) -> u64 {
        self.descriptor.load(Ordering::Acquire)
    }

    /// Validate one bank snapshot against a previously acquired descriptor.
    /// `None` means the bank is stale, being written, or otherwise invalid.
    pub(super) fn read_bank_snapshot(&self, descriptor: u64) -> Option<(u64, [u64; 6])> {
        if descriptor == 0 {
            return None;
        }
        let bank = &self.banks[(descriptor & 1) as usize];
        let version = descriptor >> 1;
        // Acquire on the seqlock start: pairs with the writer's even-seq
        // Release so the words below are the completed snapshot's.
        let s1 = bank.seq.load(Ordering::Acquire);
        if s1 % 2 == 1 {
            return None;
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
            Some((version, words))
        } else {
            None
        }
    }

    /// Bounded reader attempt; see the module doc for the protocol and the
    /// [`BankRead`] contract. Never loops unboundedly and never blocks.
    /// Module-internal (sibling `ThpPolicyRuntime`); the test surface uses
    /// [`Self::read`].
    pub(super) fn read_state(&self) -> BankRead {
        const RETRIES: u32 = 8;
        let mut retries = 0;
        while retries < RETRIES {
            retries += 1;
            let descriptor = self.read_descriptor();
            if descriptor == 0 {
                return BankRead::Unpublished;
            }
            if let Some((version, words)) = self.read_bank_snapshot(descriptor) {
                return BankRead::Words(version, words);
            }
            // Stale or torn: retry with a fresh descriptor read.
        }
        BankRead::Contended
    }

    /// The current published descriptor version, one Relaxed load: a stale
    /// version only over-declines a stale Auto observation (the conservative
    /// direction), never admits one. Module-internal.
    #[allow(dead_code)]
    pub(super) fn version_relaxed(&self) -> u64 {
        self.descriptor.load(Ordering::Relaxed) >> 1
    }

    /// Public test-facing read: the coherent `(version, words)` snapshot of
    /// the descriptor's version, or `None` when the setter has never
    /// published or the bounded retries were exhausted. No allocation.
    pub fn read(&self) -> Option<(u64, [u64; 6])> {
        match self.read_state() {
            BankRead::Words(version, words) => Some((version, words)),
            _ => None,
        }
    }
}
