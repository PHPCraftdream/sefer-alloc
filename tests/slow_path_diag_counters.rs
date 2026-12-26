//! #669 diagnostic-counter test: the per-heap non-atomic `ingress_keep`
//! counter, read through `SeferAlloc::dbg_current_ingress_keep_passes`.
//!
//! A foreign Large free posts an ingress notification; the owner's next
//! discovery answers `Taken::Keep` and bumps the counter — one Keep per
//! discovery pass, not per notification slot.
//!
//! Deltas only — internal allocator traffic shares the heap, so no assertion
//! pins an exact total (except the single-pass `== 1` below).
#![cfg(all(
    feature = "production",
    feature = "bench-internals",
    feature = "internals",
    not(feature = "numa-aware"),
    not(miri)
))]

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::SeferAlloc;

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);

const LARGE: usize = 5 * 1024 * 1024;
const BLOCKS: usize = 16384;
const LIVE: usize = 1536;

fn keep_passes() -> u64 {
    GLOBAL
        .dbg_current_ingress_keep_passes()
        .expect("the calling thread's heap is bound (it allocates)")
}

#[test]
fn foreign_large_free_notifies_and_the_owner_counts_keeps() {
    let large_layout = Layout::from_size_align(LARGE, 16).unwrap();
    let live_layout = Layout::from_size_align(LIVE, 16).unwrap();
    // Preallocated so no Vec growth allocates during the observation window.
    let mut blocks: Vec<*mut u8> = Vec::with_capacity(BLOCKS);
    // 32 live 5 MiB Large blocks: one Keep per discovery call, not per slot.
    // SAFETY: nonzero layouts; ownership moves to the freer thread below.
    let larges: [usize; 32] = std::array::from_fn(|_| {
        let p = unsafe { GLOBAL.alloc(large_layout) };
        assert!(!p.is_null());
        p.expose_provenance()
    });
    let freer = std::thread::spawn(move || {
        for &addr in &larges {
            // SAFETY: address + provenance round-trip of the allocation above.
            let large: *mut u8 = core::ptr::with_exposed_provenance_mut(addr);
            // SAFETY: remote free of the block allocated above, exactly once —
            // posts an owner ingress notification.
            unsafe { GLOBAL.dealloc(large, large_layout) };
        }
    });
    freer.join().unwrap();
    let before = keep_passes();
    // First allocation: exactly one Keep — the counter counts distinct
    // discovery calls, not notification slots (hot.rs drains the backlog).
    {
        // SAFETY: nonzero layout; kept live below.
        let p = unsafe { GLOBAL.alloc(live_layout) };
        assert!(!p.is_null());
        blocks.push(p);
    }
    let first = keep_passes();
    assert_eq!(
        first,
        before + 1,
        "exactly one Keep for the first discovery: {before} -> {first}"
    );
    for _ in 0..BLOCKS - 1 {
        // SAFETY: nonzero layout; kept live for the whole observation window.
        let p = unsafe { GLOBAL.alloc(live_layout) };
        assert!(!p.is_null());
        blocks.push(p);
    }
    let after = keep_passes();
    assert!(
        after >= before + 2,
        "further discoveries must Keep again: {before} -> {after}"
    );
    for &p in &blocks {
        // SAFETY: allocated above with `live_layout`, freed exactly once.
        unsafe { GLOBAL.dealloc(p, live_layout) };
    }
}
