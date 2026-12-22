//! P619 test 6: the refused-recommit fallback releases the cached reservation
//! and falls back to a fresh mapping without touching old payload bytes.
//! The internals-only injection seam drives the same arm on Linux CI because
//! native Windows commit-charge exhaustion cannot be forced deterministically.
#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals"
))]

use core::alloc::Layout;
use sefer_alloc::{AllocCore, LargeCacheConfig};

const SIZE: usize = 2 * 1024 * 1024;

struct ResetInject;

impl Drop for ResetInject {
    fn drop(&mut self) {
        AllocCore::dbg_set_inject_large_recommit_fail(false);
    }
}

#[test]
fn refused_recommit_releases_slot_and_allocates_fresh() {
    let platform_decommits = aligned_vmem::Reservation::decommit_reclaims_and_zeroes();
    let mut ac = AllocCore::new_with_config(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .decommit_cached_payload(true),
    )
    .expect("primordial");
    let layout = Layout::from_size_align(SIZE, 8).unwrap();
    let first = ac.alloc(layout);
    assert!(!first.is_null(), "large alloc returned null");
    unsafe { core::ptr::write_bytes(first, 0x3C, SIZE) };
    unsafe { ac.dealloc(first, layout) };
    assert!(
        ac.dbg_large_cache_used() > 0,
        "precondition: deposit admitted"
    );
    let _reset = ResetInject;
    AllocCore::dbg_set_inject_large_recommit_fail(true);
    let second = ac.alloc(layout);
    assert!(!second.is_null(), "fallback must allocate a fresh mapping");
    if platform_decommits {
        assert_eq!(
            ac.dbg_large_cache_used(),
            0,
            "refused-recommit slot was released"
        );
        let bytes = unsafe { core::slice::from_raw_parts(second, SIZE) };
        assert!(
            bytes.iter().all(|&b| b == 0),
            "fresh fallback must not expose old payload bytes"
        );
        unsafe { core::ptr::write_bytes(second, 0x7E, SIZE) };
    }
    unsafe { ac.dealloc(second, layout) };
}
