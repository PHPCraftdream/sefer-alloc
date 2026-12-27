#![cfg(all(feature = "alloc-global", feature = "alloc-decommit"))]

use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, SeferAlloc, SmallSegmentPoolConfig};
use std::alloc::{GlobalAlloc, Layout};

#[test]
fn low_memory_preset_sets_zero_budget_and_pool() {
    const CFG: LargeCacheConfig = LargeCacheConfig::low_memory(CachedPayloadDecommit::Keep);
    assert_eq!(CFG.budget_bytes, Some(0));
    assert_eq!(CFG.pool.pool_segments, Some(0));
    assert_eq!(CFG.pool.pool_byte_cap, Some(0));
}

#[test]
fn current_retention_limits_reads_the_bound_heap() {
    let cfg = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
        .budget_bytes(123_456)
        .pool(
            SmallSegmentPoolConfig::new()
                .pool_segments(7)
                .pool_byte_cap(8 * 1024 * 1024),
        );
    let alloc = SeferAlloc::with_config(cfg);

    assert_eq!(alloc.current_retention_limits(), None);

    let layout = Layout::from_size_align(64, 16).unwrap();
    // SAFETY: `layout` has non-zero size and a power-of-two alignment.
    let ptr = unsafe { alloc.alloc(layout) };
    assert!(!ptr.is_null());

    // A different instance reads the same thread-bound live heap.
    let other = SeferAlloc::with_config(LargeCacheConfig::low_memory(CachedPayloadDecommit::Keep));
    assert_eq!(other.current_retention_limits(), Some((Some(123_456), 2)));

    // SAFETY: `ptr` came from `alloc` above with this same `layout`.
    unsafe { alloc.dealloc(ptr, layout) };
}
