//! `dense-large-huge` (task #592): trim keeps the gate; a thread exit closes it
//! for the slot's next claimant.
#![cfg(all(
    target_os = "linux",
    feature = "alloc-global",
    feature = "dense-large-huge",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    not(miri)
))]

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::alloc_core::dense_large_gate_stats::DenseLargeGateStats;
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

#[cfg(not(feature = "large-region"))]
static ALLOC: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);
/// Regions off: an open gate would send the blocks there instead of advising.
#[cfg(feature = "large-region")]
static ALLOC: SeferAlloc = SeferAlloc::with_config(
    sefer_alloc::LargeCacheConfig::new(CachedPayloadDecommit::Keep).large_region(
        sefer_alloc::LargeRegionConfig::new().mode(sefer_alloc::LargeRegionMode::Off),
    ),
);
const BLOCK: usize = 2 * 1024 * 1024 + 512 * 1024;

fn layout() -> Layout {
    Layout::from_size_align(BLOCK, 16).unwrap()
}

fn dense() -> *mut u8 {
    // SAFETY: nonzero layout.
    let p = unsafe { ALLOC.alloc(layout()) };
    assert!(!p.is_null());
    // SAFETY: a live block of `BLOCK` bytes.
    unsafe { p.write_bytes(1, BLOCK) };
    p
}

fn stats() -> DenseLargeGateStats {
    ALLOC.dbg_current_dense_large_gate().expect("bound heap")
}

/// Mutants: trim closes the gate or breaks its watched block; the next thread
/// inherits an open gate.
#[test]
fn trim_keeps_the_gate_and_thread_exit_closes_it() {
    let first = std::thread::spawn(|| {
        let blocks = [dense(), dense(), dense()];
        ALLOC.trim_current_thread();
        let before = stats();
        let extra = dense();
        let after = stats();
        for p in blocks.into_iter().chain([extra]) {
            // SAFETY: live blocks of this allocator, each freed once.
            unsafe { ALLOC.dealloc(p, layout()) };
        }
        assert!(
            before.eligible || std::env::var_os("SEFER_REQUIRE_THP_MADVISE").is_none(),
            "the host must run THP `madvise`"
        );
        if before.eligible {
            assert!(before.open && after.open);
            assert!(after.advised_bytes > before.advised_bytes);
        }
        after
    })
    .join()
    .unwrap();
    std::thread::spawn(move || {
        // SAFETY: nonzero layout; freed below.
        unsafe {
            let small = Layout::from_size_align(64, 8).unwrap();
            let p = ALLOC.alloc(small);
            ALLOC.dealloc(p, small);
        }
        let g = stats();
        // The same slot: its counters are those the first thread left.
        assert_eq!(g.opened, first.opened);
        assert!(!g.open);
    })
    .join()
    .unwrap();
}
