//! `large-region`: foreign free and realloc of region runs (P654 design
//! section 2.4). Regions exist on 64-bit Linux only.
#![cfg(all(
    feature = "large-region",
    feature = "alloc-global",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "hardened"),
    not(feature = "numa-aware"),
    target_os = "linux",
    target_pointer_width = "64"
))]

use core::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{
    CachedPayloadDecommit, LargeCacheConfig, LargeRegionConfig, LargeRegionMode, LargeRegionStats,
    SeferAlloc,
};

const MIB: usize = 1 << 20;

static ALLOC: SeferAlloc = SeferAlloc::with_config(
    LargeCacheConfig::new(CachedPayloadDecommit::Keep).large_region(
        LargeRegionConfig::new()
            .mode(LargeRegionMode::Always)
            .region_bytes(64 * MIB),
    ),
);

fn layout() -> Layout {
    Layout::from_size_align(MIB + MIB / 4, 16).unwrap()
}

fn alloc() -> *mut u8 {
    // SAFETY: nonzero size.
    let p = unsafe { ALLOC.alloc(layout()) };
    assert!(!p.is_null());
    p
}

fn free(p: *mut u8) {
    // SAFETY: a live block of `ALLOC` with `layout()`, freed once.
    unsafe { ALLOC.dealloc(p, layout()) };
}

fn stats() -> LargeRegionStats {
    ALLOC.dbg_current_large_region().expect("a bound heap")
}

/// Large calls of the owner until its live run bytes are back at `live`. Each
/// call probes a few routes; its own run is freed before the check.
fn drain_until(live: usize) {
    for _ in 0..32 {
        free(alloc());
        if stats().live_bytes == live {
            return;
        }
    }
    panic!("foreign frees did not reach the owner: {:?}", stats());
}

/// Rejects: the second route probe missing, so a foreign free of a run is
/// lost; and a route left linked, so the slots cannot be registered again.
#[test]
fn foreign_frees_of_a_window_reach_the_owner() {
    free(alloc());
    let live = stats().live_bytes;
    let blocks = [alloc(), alloc(), alloc()];
    let addresses = blocks.map(|p| p.expose_provenance());
    std::thread::spawn(move || {
        for address in addresses {
            free(core::ptr::with_exposed_provenance_mut(address));
        }
    })
    .join()
    .unwrap();
    drain_until(live);
    let again = [alloc(), alloc(), alloc()];
    assert_eq!(again[0], blocks[0], "the slots and the route are reused");
    for p in again {
        free(p);
    }
}

/// Rejects: a foreign realloc that does not resolve the run, loses its
/// contents or does not give the old run back.
#[test]
fn a_foreign_realloc_moves_and_returns_the_run() {
    free(alloc());
    let live = stats().live_bytes;
    let p = alloc();
    // SAFETY: a live block of `layout()`.
    unsafe { p.write(5) };
    let address = p.expose_provenance();
    std::thread::spawn(move || {
        let p: *mut u8 = core::ptr::with_exposed_provenance_mut(address);
        // SAFETY: the block is transferred to this thread.
        let q = unsafe { ALLOC.realloc(p, layout(), 2 * MIB) };
        assert!(!q.is_null());
        // SAFETY: the prefix was copied; `q` is live with the new layout.
        unsafe {
            assert_eq!(q.read(), 5);
            ALLOC.dealloc(q, Layout::from_size_align(2 * MIB, 16).unwrap());
        }
    })
    .join()
    .unwrap();
    drain_until(live);
}
