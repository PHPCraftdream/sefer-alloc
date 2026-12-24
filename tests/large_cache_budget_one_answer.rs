//! `LargeCacheConfig::resolved_budget_bytes()` answers what the running heap
//! enforces, with and without `large-cache-adaptive`.
#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals"
))]

use sefer_alloc::{AllocCore, CachedPayloadDecommit, LargeCacheConfig};

fn assert_one_answer(config: LargeCacheConfig, expected: Option<usize>) {
    let core = AllocCore::new_with_config(config).expect("primordial reservation");
    assert_eq!(config.resolved_budget_bytes(), expected, "config");
    assert_eq!(core.dbg_large_cache_effective_budget(), expected, "heap");
    assert_eq!(core.dbg_large_cache_budget(), expected, "stored");
}

#[test]
fn unset_budget() {
    let expected = if cfg!(all(
        feature = "large-cache-extended",
        not(feature = "large-cache-adaptive")
    )) {
        Some(256 * 1024 * 1024)
    } else {
        None
    };
    assert_one_answer(LargeCacheConfig::new(CachedPayloadDecommit::Keep), expected);
}

#[test]
fn explicit_budget() {
    let bytes = 64 * 1024 * 1024;
    assert_one_answer(
        LargeCacheConfig::new(CachedPayloadDecommit::Keep).budget_bytes(bytes),
        Some(bytes),
    );
}
