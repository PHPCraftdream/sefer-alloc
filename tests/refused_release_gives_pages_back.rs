//! A release the OS refuses is not counted as released, and on Linux its pages
//! are still returned. The refusal is the backend-result surrogate: no release
//! syscall runs, so the mapping stays.
#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "lazy-commit-fault-injection",
    not(miri)
))]

use sefer_alloc::{AllocCore, CachedPayloadDecommit, LargeCacheConfig, LargeThpMode};
use std::alloc::Layout;

const BYTES: usize = 16 * 1024 * 1024;

#[test]
fn refused_release_is_not_counted_and_returns_pages() {
    let config =
        LargeCacheConfig::new(CachedPayloadDecommit::Keep).huge_page_mode(LargeThpMode::Off);
    let mut core = AllocCore::new_with_config(config).expect("bootstrap");
    core.dbg_set_large_cache_budget(Some(0));
    let layout = Layout::from_size_align(BYTES, 8).unwrap();

    let ptr = core.alloc(layout);
    assert!(!ptr.is_null());
    // SAFETY: `BYTES` writable bytes.
    unsafe { ptr.write_bytes(0xAB, BYTES) };
    let before = AllocCore::dbg_segments_released_total();
    aligned_vmem::fault_injection::arm_fail_next_release_backend_result(1);
    // SAFETY: live block with its layout, freed once.
    unsafe { core.dealloc(ptr, layout) };
    aligned_vmem::fault_injection::arm_fail_next_release_backend_result(0);
    assert_eq!(AllocCore::dbg_segments_released_total(), before);
    // SAFETY: the surrogate ran no release syscall, so the range is mapped.
    #[cfg(any(target_os = "linux", target_os = "android"))]
    unsafe {
        assert_eq!(ptr.add(BYTES / 2).read_volatile(), 0);
    }

    // Control: the same free without the refusal is counted.
    let ptr = core.alloc(layout);
    assert!(!ptr.is_null());
    let before = AllocCore::dbg_segments_released_total();
    // SAFETY: live block with its layout, freed once.
    unsafe { core.dealloc(ptr, layout) };
    assert!(AllocCore::dbg_segments_released_total() > before);
}
