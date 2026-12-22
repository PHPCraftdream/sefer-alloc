//! TH-1 with the default config: the transparent-huge-page hint goes to the
//! FIRST ordinary small-segment reservation of the process
//! (`huge_page_after_segments` resolves to 1). The counters and the threshold
//! are process-global: one test in this binary. The primordial segment is not
//! an ordinary small-segment reservation, so the counter starts at 0 in a
//! fresh process and the first ordinary reservation must be exactly the first
//! hinted one; the test allocates until that first ordinary reservation is
//! observed instead of assuming any particular allocation reserves it. The
//! start is pinned to 0, so the final assertion is absolute equality.
//!
//! `dbg_thp_hinted_small_segments` counts hint/advice issues (attempts), not
//! kernel acceptance or residency; the advice itself is advisory and a no-op
//! where the platform does not support it.
#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "internals",
    not(feature = "numa-aware"),
    not(miri)
))]

use core::alloc::{GlobalAlloc, Layout};
use sefer_alloc::alloc_core::AllocCore;
use sefer_alloc::{LargeCacheConfig, SeferAlloc};

static A: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);

#[test]
fn hint_starts_at_the_first_small_segment() {
    assert_eq!(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .dbg_resolved_huge_page_after_segments(),
        1,
        "the shipped default threshold is the first small segment"
    );
    // The primordial mapping is not an ordinary small-segment reservation:
    // in a fresh process the counter must be 0 before this test allocates.
    assert_eq!(
        AllocCore::dbg_small_segments_reserved(),
        0,
        "ordinary small-segment reservation counter starts at 0 (primordial excluded)"
    );
    assert_eq!(
        AllocCore::dbg_thp_hinted_small_segments(),
        0,
        "no hint issued before the first ordinary reservation"
    );
    let l = Layout::from_size_align(1024, 8).unwrap();
    let mut v = Vec::new();
    // A fresh heap carves allocations out of the PRIMORDIAL 4 MiB segment
    // (`lifecycle_parts/bootstrap.rs`: `AllocCore::new_inner` sets
    // `small_cur = primordial_base`), which is NOT an ordinary
    // small-segment reservation and is excluded from
    // `SMALL_SEGMENTS_RESERVED`. So 1 KiB allocations do NOT necessarily
    // reserve anything at first: allocate and hold until the FIRST
    // ordinary reservation appears.
    while AllocCore::dbg_small_segments_reserved() < 1 {
        // SAFETY: `l` is non-zero-sized; every block is freed below with `l`.
        let p = unsafe { A.alloc(l) };
        assert!(!p.is_null());
        // SAFETY: `p` holds 1024 bytes.
        unsafe { p.write(0x5A) };
        v.push(p);
        assert!(v.len() < 1 << 20, "first ordinary reservation within 1 GiB");
    }
    // Exactly at the first ordinary reservation: the threshold-1 default
    // must have hinted it immediately (a threshold-4 mutation would leave
    // the hint counter still at 0 here).
    assert_eq!(
        AllocCore::dbg_small_segments_reserved(),
        1,
        "this is exactly the FIRST ordinary small-segment reservation"
    );
    assert_eq!(
        AllocCore::dbg_thp_hinted_small_segments(),
        1,
        "the first ordinary reservation got the hint immediately (default 1)"
    );
    // Keep going to ~8 whole small segments; from here on the hint must track
    // every reservation one-for-one.
    while AllocCore::dbg_small_segments_reserved() < 8 {
        // SAFETY: as above.
        let p = unsafe { A.alloc(l) };
        assert!(!p.is_null());
        // SAFETY: `p` holds 1024 bytes.
        unsafe { p.write(0x5A) };
        v.push(p);
        assert!(v.len() < 1 << 20, "8 small segments within 1 GiB");
    }
    let reserved = AllocCore::dbg_small_segments_reserved();
    assert!(reserved >= 8, "at least eight new small segments");
    assert_eq!(
        AllocCore::dbg_thp_hinted_small_segments(),
        reserved,
        "EVERY ordinary small-segment reservation of this process so far is hinted by the default"
    );
    for p in v {
        // SAFETY: allocated above with `l`, freed once.
        unsafe { A.dealloc(p, l) };
    }
}
