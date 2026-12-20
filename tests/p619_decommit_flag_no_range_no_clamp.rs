//! P619 test 5: the boolean form has no range or clamp; None resolves to
//! the constant and Some(false)/Some(true) survive Copy/Debug round-trips.
#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals"
))]

use sefer_alloc::alloc_core::large_cache_config::DEFAULT_DECOMMIT_CACHED_PAYLOAD;
use sefer_alloc::LargeCacheConfig;

#[test]
fn boolean_resolves_with_no_clamp_and_agrees_with_dbg_form() {
    let none = LargeCacheConfig::new();
    assert_eq!(
        none.resolved_decommit_cached_payload(),
        DEFAULT_DECOMMIT_CACHED_PAYLOAD
    );
    assert_eq!(
        none.dbg_resolved_decommit_cached_payload(),
        none.resolved_decommit_cached_payload()
    );
    for value in [false, true] {
        let cfg = LargeCacheConfig::new().decommit_cached_payload(value);
        let copy = cfg;
        let formatted = format!("{cfg:?}");
        assert!(formatted.contains("decommit_cached_payload: Some("));
        assert_eq!(copy.decommit_cached_payload, Some(value));
        assert_eq!(cfg.resolved_decommit_cached_payload(), value);
        assert_eq!(cfg.dbg_resolved_decommit_cached_payload(), value);
    }
}
