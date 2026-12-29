//! Types returned by public methods are nameable at the crate root.

/// The handle stores by the names and features the README gives.
#[test]
fn region_types_have_root_names() {
    let mut region = sefer_alloc::Region::new();
    let handle: sefer_alloc::Handle<u8> = region.insert(1);
    assert_eq!(region.get(handle), Some(&1));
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
