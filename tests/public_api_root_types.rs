//! Types returned by public methods are nameable at the crate root.

/// The handle stores by the names and features the README gives.
#[test]
fn region_types_have_root_names() {
    let mut region = sefer_alloc::Region::new();
    let handle: sefer_alloc::Handle<u8> = region.insert(1);
    assert_eq!(region.get(handle), Some(&1));
    let values: sefer_alloc::Iter<'_, u8> = region.iter();
    assert_eq!(values.count(), 1);
    let values: sefer_alloc::IterMut<'_, u8> = region.iter_mut();
    values.for_each(|value| *value += 1);
    let grown: Result<(), sefer_alloc::TryReserveError> = region.try_reserve(usize::MAX);
    assert!(grown.is_err());
    fn exhausted(
        error: &sefer_alloc::TryReserveError,
    ) -> Option<&sefer_alloc::RegionIdExhaustedError> {
        match error {
            sefer_alloc::TryReserveError::RegionIdExhausted(inner) => Some(inner),
            _ => None,
        }
    }
    assert!(exhausted(&grown.unwrap_err()).is_none());
    #[cfg(feature = "std")]
    {
        let region = sefer_alloc::SyncRegion::new();
        let handle = region.insert(2_u8);
        assert_eq!(region.get_cloned(handle), Some(2));
    }
}

#[cfg(feature = "experimental")]
#[allow(deprecated)]
#[test]
fn concurrent_region_types_have_root_names() {
    use sefer_alloc::{EpochHandle, LockFreeHandle, ShardedHandle};
    let region = sefer_alloc::EpochRegion::with_capacity(1);
    let handle: EpochHandle<u8> = region.insert(1).unwrap();
    assert_eq!(region.get_cloned(handle), Some(1));
    let region = sefer_alloc::ShardedRegion::with_shards(1, 1);
    let handle: ShardedHandle<u8> = region.insert(2).unwrap();
    assert_eq!(region.get_cloned(handle), Some(2));
    let region = sefer_alloc::LockFreeRegion::new();
    let handle: LockFreeHandle<u8> = region.insert(3);
    assert_eq!(region.get(handle).as_deref(), Some(&3));
}

#[cfg(feature = "pinning")]
#[test]
fn pinned_runner_has_a_root_name() {
    assert!(std::any::type_name::<sefer_alloc::PinnedRunner>().ends_with("PinnedRunner"));
}

#[cfg(all(feature = "alloc-core", feature = "alloc-decommit"))]
#[test]
fn resolved_thp_tuple_has_a_root_name() {
    use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, ThpTuple};
    let tuple: ThpTuple = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
        .huge_page_budget_bytes(4096)
        .resolved_thp_tuple();
    let mut expected = ThpTuple::DEFAULT;
    expected.budget_bytes = 4096;
    assert_eq!(tuple, expected);
}

/// The recipes of `docs/CONFIGURATION.md` compile as constants and mean what
/// the text says. The document is compared line by line below.
#[cfg(all(feature = "production", not(feature = "numa-aware")))]
#[test]
fn configuration_recipes_compile_and_resolve() {
    use sefer_alloc::{
        CachedPayloadDecommit, LargeCacheConfig, SeferAlloc, SmallSegmentPoolConfig,
    };

    const POOL: SmallSegmentPoolConfig = SmallSegmentPoolConfig::new().adaptive_pool_segments(2);
    const CONTAINER: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Release)
        .budget_bytes(16 << 20) // address range only: Release gives the pages back
        .headroom_bytes(8 << 20)
        .pool(POOL) // at most 8 MiB per thread
        .route_pin_cache_slots(8)
        .huge_page_after_segments(0) // Linux: do not ask for huge pages
        .huge_page_mode(sefer_alloc::LargeThpMode::Off);
    const SERVER: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
        .budget_bytes(32 << 20)
        .headroom_bytes(16 << 20)
        .pool(SmallSegmentPoolConfig::new().adaptive_pool_segments(8)); // 32 MiB per thread

    assert_eq!(CONTAINER.resolved_budget_bytes(), Some(16 << 20));
    assert_eq!(CONTAINER.resolved_route_pin_cache_slots(), 8);
    assert_eq!(CONTAINER.resolved_huge_page_after_segments(), 0);
    assert_eq!(CONTAINER.pool.resolved_adaptive_pool_segments(), 2);
    assert_eq!(SERVER.resolved_headroom_bytes(), 16 << 20);
    assert_eq!(SERVER.pool.resolved_adaptive_pool_segments(), 8);

    // The last line of the container recipe.
    static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONTAINER);
    assert_eq!(GLOBAL.fallback_config_conflicts(), 0);

    let doc = include_str!("../docs/CONFIGURATION.md").replace("\r\n", "\n");
    let source = include_str!("public_api_root_types.rs").replace("\r\n", "\n");
    for name in ["POOL", "CONTAINER", "SERVER"] {
        let start = format!("    const {name}: ");
        let block = &source[source.find(&start).expect("recipe in this file")..];
        let block = &block[..=block.find(';').expect("recipe ends")];
        let block = block
            .replace("\n    ", "\n")
            .replace("CONTAINER", "CONFIG")
            .replace("SERVER", "CONFIG");
        assert!(
            doc.contains(block.trim_start()),
            "{name} differs from docs/CONFIGURATION.md"
        );
    }
}
