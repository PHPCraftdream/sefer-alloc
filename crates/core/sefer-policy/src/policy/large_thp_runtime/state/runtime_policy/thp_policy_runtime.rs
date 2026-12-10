//! `ThpPolicyRuntime` — namespace over the process-wide runtime huge-page
//! policy statics: the two-bank seqlock cell, the setter/getter entry points
//! the `SeferAlloc` facade forwards to, the single load the fresh Large
//! advice path performs, and the Auto control-observation token codec that
//! carries the policy version in the token's high bits (task #343 Stage B).
//!
//! No user callback exists anywhere in this design: the setter publishes a
//! whole policy value, and advice is resolved only from a coherent snapshot.

use super::thp_policy_cell::{BankRead, ThpPolicyCell};
use super::{HugePagePolicy, HugePagePolicyError, HugePagePolicyLoad, HugePagePolicySnapshot};
use crate::policy::large_thp::LargeThpGradient;
use crate::policy::large_thp_runtime::{ThpRuntime, ThpTuple};

// Production statics use core atomics through `super::AtomicU64`; the cell's
// constructor stays non-const for the model checker's atomic constructors.
static POLICY: ThpPolicyCell = ThpPolicyCell {
    lock: super::AtomicU64::new(0),
    descriptor: super::AtomicU64::new(0),
    banks: [
        super::thp_policy_cell::ThpPolicyBank {
            seq: super::AtomicU64::new(0),
            version: super::AtomicU64::new(0),
            w: [
                super::AtomicU64::new(0),
                super::AtomicU64::new(0),
                super::AtomicU64::new(0),
                super::AtomicU64::new(0),
                super::AtomicU64::new(0),
                super::AtomicU64::new(0),
            ],
        },
        super::thp_policy_cell::ThpPolicyBank {
            seq: super::AtomicU64::new(0),
            version: super::AtomicU64::new(0),
            w: [
                super::AtomicU64::new(0),
                super::AtomicU64::new(0),
                super::AtomicU64::new(0),
                super::AtomicU64::new(0),
                super::AtomicU64::new(0),
                super::AtomicU64::new(0),
            ],
        },
    ],
};

/// Process-wide runtime huge-page policy state; see the module doc.
pub struct ThpPolicyRuntime;

/// Legacy Auto control-observation tokens (`1..=6` success, `9..=14`
/// premise-failed, group-index encoded) stay in the token's low 16 bits; the
/// policy version the observation was taken under rides in bits 32..64. A
/// version-0 word therefore decodes to exactly the pre-Stage-B raw token.
/// The setter's version range is bounded to the same 32-bit field
/// ([`ThpPolicyCell::MAX_VERSION`]), so every publishable version is
/// encodable and the token encoding never wraps.
const LEGACY_SHIFT: u64 = 16;

impl ThpPolicyRuntime {
    /// Publish `policy` process-wide as the next monotonically increasing
    /// version. Serialized by the cell's CAS writer lock; the version never
    /// wraps — exhaustion returns [`HugePagePolicyError::VersionExhausted`].
    /// No callback is invoked, no ledger is reset, no existing VMA advice or
    /// ledger charge is revisited: the change affects new fresh Large
    /// reservations only. The first-config tuple accounting
    /// (`ThpTupleCell` / `thp_tuple_conflicts`) is untouched and the setter
    /// is never counted there.
    pub fn set(policy: &HugePagePolicy) -> Result<u64, HugePagePolicyError> {
        POLICY
            .publish(policy.as_tuple().pack())
            .map_err(|()| HugePagePolicyError::VersionExhausted)
    }

    /// The current coherent snapshot. Distinguishes the three process
    /// states through the version: `0` = the runtime setter has never
    /// published (the process is on its first-config tuple / defaults), `>=
    /// 1` = the returned policy is version N. Never exposes the internal
    /// SkipAdvice outcome: a contended read is retried until it resolves —
    /// the getter is outside allocation, so it may wait for the short
    /// setter instead of reporting a false state.
    ///
    /// A descriptor of `0` (the setter has never published) is NOT reported
    /// as the default tuple: the public getter reports the EFFECTIVE policy
    /// — version 0 paired with the current first-config tuple
    /// ([`ThpRuntime::current`], converted via `HugePagePolicy::from_tuple`),
    /// including a config tuple explicitly published before the first
    /// setter. The SkipAdvice outcome stays internal to `fresh_load`, and
    /// the Auto training path is deliberately different:
    /// [`coherent_snapshot_for`] keeps yielding the UNPUBLISHED snapshot for
    /// `version == 0` on an unpublished descriptor, so Stage-A
    /// config-gradient behavior is preserved there.
    pub fn snapshot() -> HugePagePolicySnapshot {
        loop {
            match POLICY.read_state() {
                BankRead::Words(version, words) => {
                    return HugePagePolicySnapshot::of(
                        version,
                        HugePagePolicy::from_tuple(ThpTuple::unpack(words)),
                    );
                }
                // Descriptor 0: the setter has never published. The public
                // getter reports the EFFECTIVE policy — the current
                // first-config tuple at version 0 (see the doc above); the
                // unpublished snapshot remains exclusive to the Auto
                // training path (`coherent_snapshot_for`).
                BankRead::Unpublished => {
                    return HugePagePolicySnapshot::of(
                        0,
                        HugePagePolicy::from_tuple(ThpRuntime::current()),
                    );
                }
                // Bounded retry exhausted; the setter window is short, so
                // re-read (each attempt re-loads the descriptor, picking up
                // the publication as soon as it lands).
                BankRead::Contended => {}
            }
        }
    }

    /// The one policy load per fresh Large reservation (call site:
    /// `advise_fresh_large`, after the platform gate, exactly once). See
    /// [`HugePagePolicyLoad`] for the contract; [`Skip`](HugePagePolicyLoad::Skip)
    /// must abort the reservation's advice with no side effects.
    #[doc(hidden)]
    pub fn fresh_load() -> HugePagePolicyLoad {
        match POLICY.read_state() {
            BankRead::Words(version, words) => {
                HugePagePolicyLoad::Runtime(ThpTuple::unpack(words), version)
            }
            BankRead::Unpublished => HugePagePolicyLoad::Unpublished,
            BankRead::Contended => HugePagePolicyLoad::Skip,
        }
    }

    /// A coherent snapshot for EXACTLY `version`, for the Auto training
    /// path (task #343 Stage B gradient-source rule). `Some(snapshot)` only
    /// when a coherent cell read yields that same version: `version == 0`
    /// with descriptor 0 yields the unpublished snapshot (the caller then
    /// keeps Stage-A config-gradient behavior), any published version
    /// yields that publication's own tuple. `None` means the token's
    /// version no longer matches, or the bounded read was contended: the
    /// owner has already consumed and cleared the token, so the caller must
    /// decline training and count the stale-observation diagnostic — never
    /// train under a foreign gradient. The learner and budget ledger are not
    /// reset.
    #[doc(hidden)]
    pub fn coherent_snapshot_for(version: u64) -> Option<HugePagePolicySnapshot> {
        match POLICY.read_state() {
            BankRead::Words(v, words) if v == version => Some(HugePagePolicySnapshot::of(
                v,
                HugePagePolicy::from_tuple(ThpTuple::unpack(words)),
            )),
            BankRead::Unpublished if version == 0 => Some(HugePagePolicySnapshot::unpublished()),
            _ => None,
        }
    }

    /// The current published version, or 0 when never published. One
    /// Relaxed load: a stale version only over-declines a stale Auto
    /// observation (the conservative direction), never admits one.
    #[doc(hidden)]
    pub fn current_version() -> u64 {
        POLICY.version_relaxed()
    }

    /// Encode an Auto control-observation token: the legacy group token in
    /// the low bits plus the snapshot's policy version in the high bits.
    /// A version-0 encoding is the legacy raw token itself.
    pub const fn encode_observation_token(legacy: u64, version: u64) -> u64 {
        (version << (8 * 4)) | legacy
    }

    /// Decode an Auto control-observation token into
    /// `(policy_version, legacy_token)`; see the encoding above.
    pub const fn decode_observation_token(token: u64) -> (u64, u64) {
        (token >> (8 * 4), token & ((1 << LEGACY_SHIFT) - 1))
    }

    /// Resolve the gradient used by a control observation. Version zero
    /// checks the setter descriptor once and then uses the first-config
    /// gradient; published versions check currentness once and take one
    /// coherent snapshot. All version probes are Relaxed.
    #[doc(hidden)]
    pub fn observation_gradient(version: u64) -> Option<LargeThpGradient> {
        if version == 0 {
            (POLICY.version_relaxed() == 0).then(|| ThpRuntime::current().gradient)
        } else if POLICY.version_relaxed() == version {
            Self::coherent_snapshot_for(version)
                .map(|snapshot| snapshot.policy().as_tuple().gradient)
        } else {
            None
        }
    }

    /// Whether an observation taken under `version` still matches the
    /// current policy version and may train the estimator. On mismatch, the
    /// caller declines training and counts the stale diagnostic. Neither the
    /// learner nor budget ledger is reset.
    #[doc(hidden)]
    pub fn observation_is_current(version: u64) -> bool {
        if version == 0 {
            // Version-zero tokens remain current only while no setter version
            // has been published. Probe the descriptor version once, Relaxed.
            POLICY.version_relaxed() == 0
        } else {
            version == Self::current_version()
        }
    }
}
