//! `HugePagePolicySnapshot` — the coherent `(version, policy)` pair the
//! process-wide getter returns (task #343 Stage B v1).

use super::huge_page_policy::HugePagePolicy;

/// A coherent runtime policy snapshot: the policy and the version of the
/// publication it came from. Closed fields; accessors only.
///
/// Coherence: the pair is read as one unit — a reader never observes a
/// policy torn across two publications.
///
/// `version == 0` means the runtime setter has never published — the process
/// is still on its effective first-config tuple / default. Versions start at
/// 1 and increase by exactly one per accepted publication; the setter's first
/// accepted publication produces version 1 and versions never wrap.
///
/// Runtime publications supersede the first-config tuple for later fresh
/// Large reservations only; the first-config tuple and its separate
/// conflict bookkeeping are unaffected by this snapshot path.
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct HugePagePolicySnapshot {
    version: u64,
    policy: HugePagePolicy,
}

impl HugePagePolicySnapshot {
    /// The no-publication snapshot: version 0 and the default policy.
    pub const fn unpublished() -> Self {
        Self {
            version: 0,
            policy: HugePagePolicy::new(),
        }
    }

    /// Crate-internal constructor keeping the fields closed publicly.
    #[cfg(not(feature = "numa-aware"))]
    pub(crate) const fn of(version: u64, policy: HugePagePolicy) -> Self {
        Self { version, policy }
    }

    /// The publication version (`0` = the runtime setter has never
    /// published; the process is on its config/default tuple).
    pub const fn version(&self) -> u64 {
        self.version
    }

    /// The current policy value.
    pub const fn policy(&self) -> HugePagePolicy {
        self.policy
    }
}
