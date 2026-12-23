//! P590 — the same-segment overflow half-flush of the own-thread free lane
//! (`HeapCore::free_magazine_half_at_root` → `AllocCore::flush_class_at_root`).
//!
//! When a full magazine (`count == cap`, 16 slots, or 64 under
//! `small-lane-batch`) meets a depot that declines it (`parked >= limit`) and
//! the oldest half of the slots lies in the segment of the block being freed,
//! the lane flushes that half at the freed block's canonical root without a
//! segment lookup. This file drives exactly that
//! state through the real `HeapCore::dealloc` lane (64-byte blocks freed in
//! allocation order, as in the G1 `grow64` scenario) and checks every such
//! overflow against a model of the magazine:
//!
//! - the magazine holds the newer half plus the freed block afterwards;
//! - the segment's `live_count` drops by exactly half a magazine (the batched
//!   credit retirement of one run);
//! - in builds that keep state bytes, the flushed blocks read FREE and the
//!   resident ones MAG (the freed block's body is never written:
//!   it enters the magazine, not the free list).
//!
//! It then drains every magazine and checks conservation (no segment keeps a
//! credit) and that a full re-allocation hands out distinct blocks (a broken
//! free-list splice would duplicate or lose blocks).
//!
//! Feature gate: the lane and its full-magazine exit compile under
//! `alloc-global` + `fastbin` without `hardened`; `alloc-decommit` gates
//! `dbg_live_count_for`; `internals` gates the `dbg_*` accessors. All are in
//! `production internals`.

#![cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "alloc-decommit",
    feature = "internals",
    not(feature = "hardened")
))]

use std::alloc::Layout;
use std::collections::{HashSet, VecDeque};
use std::sync::atomic::{AtomicBool, Ordering};

use sefer_alloc::registry::{bootstrap, HeapRegistry};

// Serialise all tests in this file: the registry is a process-global static
// (same discipline as `tests/regression_r1_01_magazine_free_budget.rs`).
static SERIAL: AtomicBool = AtomicBool::new(false);

struct SerialGuard;
impl SerialGuard {
    fn acquire() -> Self {
        while SERIAL
            .compare_exchange(false, true, Ordering::Acquire, Ordering::Relaxed)
            .is_err()
        {
            std::hint::spin_loop();
        }
        SerialGuard
    }
}
impl Drop for SerialGuard {
    fn drop(&mut self) {
        SERIAL.store(false, Ordering::Release);
    }
}

/// Full magazine depth of the 64 B class.
const PINNED_DEPTH: usize = if cfg!(all(feature = "deep-magazine", not(feature = "hardened"))) {
    128
} else if cfg!(feature = "small-lane-batch") {
    64
} else {
    16
};
/// 64-byte blocks: four segments' worth at 4 MiB per segment, so the depot
/// fills early and most overflows meet a declining depot.
const N: usize = 4 * 64 * 1024;
/// State-byte encodings of `dbg_state_byte_state_for`.
const MAG: u8 = 1;
const FREE: u8 = 2;

#[test]
fn same_segment_half_flush_retires_half_a_magazine_and_keeps_the_freed_block() {
    let _serial = SerialGuard::acquire();
    let _ = bootstrap::ensure();

    let mut lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("HeapRegistry::claim returned None");
    let heap = lease.core();
    heap.dbg_flush_all();

    let layout = Layout::from_size_align(64, 8).unwrap();
    let c = heap
        .dbg_class_for(layout)
        .expect("64 B is a magazine class");
    // The free-side cap mirrors the refill budget; the half-flush (not the
    // R1-01 swap-top) runs only for a class whose cap is the full depth.
    let depth = heap.dbg_free_park_cap(c).expect("small class");
    assert_eq!(depth, PINNED_DEPTH);
    let half_depth = depth / 2;
    // Blocks one park takes out of the magazine.
    let exchange = heap.dbg_refill_n_for_class(c);
    let state_bytes = cfg!(any(debug_assertions, feature = "misuse-checks"));

    let ptrs: Vec<*mut u8> = (0..N)
        .map(|i| {
            let p = heap.alloc(layout);
            assert!(!p.is_null(), "alloc returned null at i={i}");
            p
        })
        .collect();
    // Return the refill leftovers, so the magazine holds only freed blocks
    // of `ptrs` from here on and the model below is exact.
    heap.dbg_flush_all();
    assert_eq!(heap.dbg_tcache_count(c), 0);

    let mut model: VecDeque<*mut u8> = VecDeque::with_capacity(depth);
    let (mut parks, mut flushes, mut same_segment_flushes) = (0usize, 0usize, 0usize);
    for (i, &p) in ptrs.iter().enumerate() {
        let before = heap.dbg_tcache_count(c) as usize;
        assert_eq!(before, model.len(), "magazine model diverged at i={i}");
        if before < depth {
            // SAFETY: `p` is a live block this heap allocated above, freed once.
            unsafe { heap.dealloc(p, layout) };
            model.push_back(p);
            continue;
        }
        let half: Vec<*mut u8> = model.iter().take(half_depth).copied().collect();
        let root = heap.dbg_segment_base_of_ptr(p);
        let same = half
            .iter()
            .all(|&q| heap.dbg_segment_base_of_ptr(q) == root);
        let live_before = heap.dbg_live_count_for(p).expect("own small segment");
        let parked_before = heap.dbg_depot_len(c);
        // SAFETY: as above.
        unsafe { heap.dealloc(p, layout) };
        let parked = heap.dbg_depot_len(c) > parked_before;
        match heap.dbg_tcache_count(c) as usize {
            // The depot took the oldest blocks; `p` was pushed on the rest.
            n if parked && n == depth - exchange + 1 => {
                parks += 1;
                model.drain(..exchange);
                model.push_back(p);
            }
            // Overflow half-flush: the oldest half left, `p` was pushed.
            n if !parked && n == depth - half_depth + 1 => {
                flushes += 1;
                model.drain(..half_depth);
                model.push_back(p);
                if same {
                    same_segment_flushes += 1;
                    let live_after = heap.dbg_live_count_for(p).expect("own small segment");
                    assert_eq!(
                        live_before - live_after,
                        half_depth as u32,
                        "a same-segment half-flush retires exactly {half_depth} credits (i={i})"
                    );
                    if state_bytes {
                        for &q in &half {
                            assert_eq!(heap.dbg_state_byte_state_for(q), Some(FREE), "i={i}");
                        }
                        for &q in &model {
                            assert_eq!(heap.dbg_state_byte_state_for(q), Some(MAG), "i={i}");
                        }
                    }
                }
            }
            n => panic!("unexpected magazine count {n} after a full-magazine free (i={i})"),
        }
    }
    eprintln!(
        "p590: {parks} parks, {flushes} half-flushes ({same_segment_flushes} same-segment), \
         state bytes checked: {state_bytes}"
    );
    assert!(parks > 0, "the depot never took a magazine");
    assert!(
        same_segment_flushes >= 1000,
        "too few same-segment half-flushes to exercise P590: {same_segment_flushes} of \
         {flushes} flushes ({parks} parks)"
    );

    // Conservation: with every magazine and the depot drained, no segment
    // keeps a credit for the N blocks freed above.
    heap.dbg_flush_all();
    for &p in &ptrs {
        assert!(
            !matches!(heap.dbg_live_count_for(p), Some(n) if n > 0),
            "block {p:p}'s segment still holds credits after the drain"
        );
    }

    // Reuse: a full re-allocation hands out N distinct blocks.
    let again: Vec<*mut u8> = (0..N)
        .map(|i| {
            let p = heap.alloc(layout);
            assert!(!p.is_null(), "re-alloc returned null at i={i}");
            p
        })
        .collect();
    let distinct: HashSet<usize> = again.iter().map(|&p| p as usize).collect();
    assert_eq!(distinct.len(), N, "re-allocation handed out a block twice");
    for &p in &again {
        // SAFETY: `p` is a live block this heap allocated just above, freed once.
        unsafe { heap.dealloc(p, layout) };
    }
    heap.dbg_flush_all();
    drop(lease);
}
