//! P619/P623 test 5: the `decommit_cached_payload` contract has no range or
//! clamp — `new(Keep)` resolves `false`, `new(Release)` resolves `true`, the
//! builder setter stores the matching `CachedPayloadDecommit` variant, and
//! that choice survives `Copy`/`Debug` round-trips.
#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals"
))]

use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig};

#[test]
fn boolean_resolves_with_no_clamp_and_agrees_with_dbg_form() {
    let keep = LargeCacheConfig::new(CachedPayloadDecommit::Keep);
    assert!(!keep.resolved_decommit_cached_payload());
    assert_eq!(
        keep.dbg_resolved_decommit_cached_payload(),
        keep.resolved_decommit_cached_payload()
    );

    let release = LargeCacheConfig::new(CachedPayloadDecommit::Release);
    assert!(release.resolved_decommit_cached_payload());
    assert_eq!(
        release.dbg_resolved_decommit_cached_payload(),
        release.resolved_decommit_cached_payload()
    );

    for start in [CachedPayloadDecommit::Keep, CachedPayloadDecommit::Release] {
        for value in [false, true] {
            let cfg = LargeCacheConfig::new(start).decommit_cached_payload(value);
            let copy = cfg;
            let formatted = format!("{cfg:?}");
            let expected_choice = if value {
                CachedPayloadDecommit::Release
            } else {
                CachedPayloadDecommit::Keep
            };
            assert_eq!(cfg.decommit_cached_payload, expected_choice);
            assert_eq!(copy.decommit_cached_payload, expected_choice);
            assert_eq!(copy.resolved_decommit_cached_payload(), value);
            assert_eq!(cfg.resolved_decommit_cached_payload(), value);
            assert_eq!(cfg.dbg_resolved_decommit_cached_payload(), value);
            assert_eq!(
                cfg.dbg_resolved_decommit_cached_payload(),
                cfg.resolved_decommit_cached_payload()
            );
            let expected_debug = if value {
                "decommit_cached_payload: Release"
            } else {
                "decommit_cached_payload: Keep"
            };
            assert!(
                formatted.contains(expected_debug),
                "Debug output {formatted} must contain {expected_debug}"
            );
        }
    }
}
