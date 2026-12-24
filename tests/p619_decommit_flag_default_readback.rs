//! P619/P623 test 1: the `decommit_cached_payload` contract is a mandatory
//! explicit `CachedPayloadDecommit` choice — `Keep` resolves to `false`,
//! `Release` resolves to `true`, and explicit builder values win over either
//! constructor choice.
#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals"
))]

use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig};

#[test]
fn constructor_choice_resolves_and_explicit_values_win() {
    let keep_cfg = LargeCacheConfig::new(CachedPayloadDecommit::Keep);
    assert!(!keep_cfg.resolved_decommit_cached_payload());
    assert!(!keep_cfg.dbg_resolved_decommit_cached_payload());

    let release_cfg = LargeCacheConfig::new(CachedPayloadDecommit::Release);
    assert!(release_cfg.resolved_decommit_cached_payload());
    assert!(release_cfg.dbg_resolved_decommit_cached_payload());

    // Explicit builder values win over either constructor choice.
    let explicit_off_from_keep =
        LargeCacheConfig::new(CachedPayloadDecommit::Keep).decommit_cached_payload(false);
    assert!(!explicit_off_from_keep.resolved_decommit_cached_payload());
    assert!(!explicit_off_from_keep.dbg_resolved_decommit_cached_payload());

    let explicit_on_from_keep =
        LargeCacheConfig::new(CachedPayloadDecommit::Keep).decommit_cached_payload(true);
    assert!(explicit_on_from_keep.resolved_decommit_cached_payload());
    assert!(explicit_on_from_keep.dbg_resolved_decommit_cached_payload());

    let explicit_off_from_release =
        LargeCacheConfig::new(CachedPayloadDecommit::Release).decommit_cached_payload(false);
    assert!(!explicit_off_from_release.resolved_decommit_cached_payload());
    assert!(!explicit_off_from_release.dbg_resolved_decommit_cached_payload());

    let explicit_on_from_release =
        LargeCacheConfig::new(CachedPayloadDecommit::Release).decommit_cached_payload(true);
    assert!(explicit_on_from_release.resolved_decommit_cached_payload());
    assert!(explicit_on_from_release.dbg_resolved_decommit_cached_payload());
}
