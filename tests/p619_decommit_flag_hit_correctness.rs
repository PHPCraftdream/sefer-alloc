//! P619 test 3: a hit on a decommitted Large cache slot still obeys the
//! alloc_zeroed and realloc copy contracts; the ON phase also proves the
//! decommitted-hit path was exercised through the deposit counter.
#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals"
))]

use core::alloc::Layout;
use sefer_alloc::{AllocCore, LargeCacheConfig};

#[cfg(not(miri))]
const SIZE: usize = 2 * 1024 * 1024;
#[cfg(miri)]
const SIZE: usize = 1024 * 1024 + 4 * 1024;
const BIG: usize = 8 * 1024 * 1024;

fn assert_all_zero(ptr: *mut u8, len: usize, ctx: &str) {
    let bytes = unsafe { core::slice::from_raw_parts(ptr, len) };
    assert!(
        bytes.iter().all(|&b| b == 0),
        "{ctx}: memory is not all-zero"
    );
}

#[test]
fn decommitted_hit_keeps_calloc_and_realloc_copy_contract() {
    let platform_decommits = aligned_vmem::Reservation::decommit_reclaims_and_zeroes();
    let layout = Layout::from_size_align(SIZE, 8).unwrap();
    let big_layout = Layout::from_size_align(BIG, 8).unwrap();
    {
        let mut ac = AllocCore::new_with_config(
            LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
                .decommit_cached_payload(false),
        )
        .expect("primordial");
        let first = ac.alloc(layout);
        assert!(!first.is_null());
        unsafe { core::ptr::write_bytes(first, 0x5A, SIZE) };
        unsafe { ac.dealloc(first, layout) };
        let zeroed = ac.alloc_zeroed(layout);
        assert!(!zeroed.is_null());
        assert_all_zero(zeroed, SIZE, "OFF alloc_zeroed hit");
        unsafe { ac.dealloc(zeroed, layout) };
    }
    let mut ac = AllocCore::new_with_config(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .decommit_cached_payload(true),
    )
    .expect("primordial");
    let before = AllocCore::dbg_large_payload_decommit_count();
    let first = ac.alloc(layout);
    assert!(!first.is_null());
    unsafe { core::ptr::write_bytes(first, 0x5A, SIZE) };
    unsafe { ac.dealloc(first, layout) };
    let zeroed = ac.alloc_zeroed(layout);
    assert!(!zeroed.is_null());
    assert_all_zero(zeroed, SIZE, "ON alloc_zeroed hit");
    unsafe { ac.dealloc(zeroed, layout) };
    let big = ac.alloc(big_layout);
    assert!(!big.is_null());
    unsafe { ac.dealloc(big, big_layout) };
    let small = ac.alloc(layout);
    assert!(!small.is_null());
    unsafe { core::ptr::write_bytes(small, 0x2B, 4096) };
    let moved = unsafe { ac.realloc(small, layout, BIG) };
    assert!(!moved.is_null(), "realloc move returned null");
    let prefix = unsafe { core::slice::from_raw_parts(moved, 4096) };
    assert!(
        prefix.iter().all(|&b| b == 0x2B),
        "realloc copy did not preserve data"
    );
    unsafe { ac.dealloc(moved, big_layout) };
    let delta = AllocCore::dbg_large_payload_decommit_count().wrapping_sub(before);
    if platform_decommits {
        assert!(delta > 0, "ON phase must have decommitted cached payloads");
    } else {
        assert_eq!(delta, 0, "query-false platform is a documented no-op");
    }
}
