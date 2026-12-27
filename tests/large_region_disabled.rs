#![cfg(all(
    feature = "large-region",
    feature = "internals",
    feature = "bench-internals",
    any(feature = "hardened", feature = "numa-aware"),
    target_os = "linux",
    target_pointer_width = "64"
))]

use sefer_alloc::{
    AllocCore, CachedPayloadDecommit, LargeCacheConfig, LargeRegionConfig, LargeRegionMode,
    ResolvedLargeRegion,
};

#[test]
fn regions_stay_off_under_hardened_or_numa() {
    let config = LargeCacheConfig::new(CachedPayloadDecommit::Keep).large_region(
        LargeRegionConfig::new()
            .mode(LargeRegionMode::Always)
            .region_bytes(64 << 20),
    );
    assert_eq!(
        config.resolved_large_region().mode(),
        LargeRegionMode::Always
    );
    let core = AllocCore::new_with_config(config).expect("primordial");
    assert_eq!(core.dbg_large_region().in_force, ResolvedLargeRegion::OFF);
}
