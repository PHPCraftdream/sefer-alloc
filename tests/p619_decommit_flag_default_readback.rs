//! P619 test 1: the decommit_cached_payload default resolves to
//! DEFAULT_DECOMMIT_CACHED_PAYLOAD and explicit builder values win.
#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals"
))]

use sefer_alloc::alloc_core::large_cache_config::DEFAULT_DECOMMIT_CACHED_PAYLOAD;
use sefer_alloc::LargeCacheConfig;

#[test]
fn default_resolves_to_constant_and_explicit_values_win() {
    let new_cfg = LargeCacheConfig::new();
    let default_cfg = LargeCacheConfig::DEFAULT;
    assert_eq!(
        new_cfg.resolved_decommit_cached_payload(),
        DEFAULT_DECOMMIT_CACHED_PAYLOAD
    );
    assert_eq!(
        new_cfg.dbg_resolved_decommit_cached_payload(),
        DEFAULT_DECOMMIT_CACHED_PAYLOAD
    );
    assert_eq!(
        default_cfg.resolved_decommit_cached_payload(),
        DEFAULT_DECOMMIT_CACHED_PAYLOAD
    );
    assert_eq!(
        default_cfg.dbg_resolved_decommit_cached_payload(),
        DEFAULT_DECOMMIT_CACHED_PAYLOAD
    );
    let explicit_off = LargeCacheConfig::new().decommit_cached_payload(false);
    let explicit_on = LargeCacheConfig::new().decommit_cached_payload(true);
    assert!(!explicit_off.resolved_decommit_cached_payload());
    assert!(!explicit_off.dbg_resolved_decommit_cached_payload());
    assert!(explicit_on.resolved_decommit_cached_payload());
    assert!(explicit_on.dbg_resolved_decommit_cached_payload());
}
