//! `HugePagePolicyError` — the setter's failure reason (task #343 Stage B v1).

/// Why [`ThpPolicyRuntime::set`](super::thp_policy_runtime::ThpPolicyRuntime::set)
/// refused a publication. A refused publication changes nothing: the
/// previously published policy stays in force.
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum HugePagePolicyError {
    /// The version range is exhausted (every encodable version has been
    /// published); the policy was not published. The next version would
    /// exceed the 32-bit field the Auto control-observation token reserves
    /// for the policy version, so the setter refuses instead of wrapping.
    VersionExhausted,
    /// The build has no huge-page advice for Large blocks: `numa-aware` is on.
    Unsupported,
}
