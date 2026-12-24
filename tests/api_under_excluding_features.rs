//! Task #612: a feature that has no use for an API leaves the API in place.
//! Cargo unites features over the whole graph, so removing it would break an
//! unrelated crate.
#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    any(feature = "numa-aware", feature = "large-cache-idle-release")
))]

/// Rejects: the setter gone or accepting a policy nobody applies.
#[cfg(feature = "numa-aware")]
#[test]
fn numa_aware_refuses_a_huge_page_policy() {
    use sefer_alloc::{HugePagePolicy, HugePagePolicyError, LargeThpMode, SeferAlloc};

    let set = SeferAlloc::set_huge_page_policy(HugePagePolicy::new().mode(LargeThpMode::Always));
    assert_eq!(set, Err(HugePagePolicyError::Unsupported));
    assert_eq!(SeferAlloc::huge_page_policy().version(), 0);
}

/// Rejects: the mode in force where its runtime is compiled out, or `Lazy`
/// where it is compiled in.
#[cfg(feature = "large-cache-idle-release")]
#[test]
fn idle_release_resolves_to_what_the_build_can_do() {
    use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, LargeCacheMode};

    let config = LargeCacheConfig::new(CachedPayloadDecommit::Keep).release_after_idle();
    assert_eq!(config.mode, Some(LargeCacheMode::IdleRelease));
    let expected = if cfg!(any(
        feature = "large-cache-adaptive",
        feature = "numa-aware"
    )) {
        LargeCacheMode::Lazy
    } else {
        LargeCacheMode::IdleRelease
    };
    assert_eq!(config.resolved_mode(), expected);
}
