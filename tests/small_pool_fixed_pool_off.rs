#![cfg(all(
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "small-pool-adaptive")
))]

use core::alloc::Layout;
use sefer_alloc::{AllocCore, LargeCacheConfig, SmallSegmentPoolConfig};

const SEGMENT: usize = 4 * 1024 * 1024;

static SERIAL: std::sync::Mutex<()> = std::sync::Mutex::new(());

#[test]
fn fixed_pool_cap_retention_is_unchanged_when_adaptive_feature_is_off() {
    let _lock = SERIAL.lock().unwrap();
    let config = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
        SmallSegmentPoolConfig::new()
            .pool_segments(2)
            .pool_byte_cap(2 * SEGMENT),
    );
    let mut core = AllocCore::new_with_config(config).expect("allocator init");
    let layout = Layout::from_size_align(256, 8).unwrap();
    let mut pointers = Vec::with_capacity(140_000);
    for _ in 0..140_000 {
        let ptr = core.alloc(layout);
        assert!(!ptr.is_null());
        pointers.push(ptr);
    }
    for ptr in pointers {
        // SAFETY: pointer was returned live by the matching allocation/layout.
        unsafe { core.dealloc(ptr, layout) };
    }
    assert_eq!(core.dbg_pool_cap(), 2);
    assert_eq!(core.dbg_pooled_count(), 2);
}
