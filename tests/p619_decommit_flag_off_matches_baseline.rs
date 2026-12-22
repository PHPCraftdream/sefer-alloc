//! P619 test 2: explicit OFF must leave the process-wide decommit counter
//! unchanged; ON must issue deposits on a query-true platform.
#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals"
))]

use core::alloc::Layout;
use sefer_alloc::{AllocCore, LargeCacheConfig};

const SIZE: usize = 2 * 1024 * 1024;

fn churn(cfg: LargeCacheConfig) -> u64 {
    let mut ac = AllocCore::new_with_config(cfg).expect("primordial");
    let layout = Layout::from_size_align(SIZE, 8).unwrap();
    let before = AllocCore::dbg_large_payload_decommit_count();
    for _ in 0..4 {
        let ptr = ac.alloc(layout);
        assert!(!ptr.is_null(), "large alloc returned null");
        unsafe { core::ptr::write_bytes(ptr, 0xA5, 256) };
        unsafe { ac.dealloc(ptr, layout) };
    }
    AllocCore::dbg_large_payload_decommit_count().wrapping_sub(before)
}

#[test]
fn off_matches_baseline_and_on_decommits_when_platform_allows() {
    let platform_decommits = aligned_vmem::Reservation::decommit_reclaims_and_zeroes();
    let off_delta = churn(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .decommit_cached_payload(false),
    );
    assert_eq!(
        off_delta, 0,
        "explicit OFF must not issue a payload decommit"
    );
    let on_delta = churn(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .decommit_cached_payload(true),
    );
    if platform_decommits {
        assert!(
            on_delta > 0,
            "ON must issue deposit decommits on a query-true platform"
        );
    } else {
        assert_eq!(on_delta, 0, "query-false platform is a documented no-op");
    }
}
