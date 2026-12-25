//! P682: every writer of a magazine keeps `heads[c]` equal to its top block.
//! Checked after each operation; debug assertions also check it before a push,
//! a refill tail and a teardown flush, which covers the writes a later one
//! overwrites (depot park and reload).
#![cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "small-lane-batch",
    not(feature = "hardened")
))]

use sefer_alloc::alloc_core::LargeCacheConfig;
use sefer_alloc::registry::{bootstrap, HeapCore, HeapRegistry};
use std::alloc::Layout;

/// Depot overflow budget: enough for a ring in every parking class used here.
const BUDGET: usize = 256 * 1024;

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 8).unwrap()
}

#[track_caller]
fn check(heap: &HeapCore, c: usize) {
    assert!(heap.dbg_tcache_head_in_step(c), "class {c}: stale head");
}

fn alloc_n(heap: &mut HeapCore, size: usize, c: usize, n: usize) -> Vec<*mut u8> {
    (0..n)
        .map(|i| {
            let p = if i % 2 == 0 {
                heap.alloc(layout(size))
            } else {
                heap.alloc_zeroed(layout(size))
            };
            assert!(!p.is_null());
            check(heap, c);
            p
        })
        .collect()
}

fn free_all(heap: &mut HeapCore, size: usize, c: usize, blocks: &[*mut u8]) {
    for &p in blocks {
        // SAFETY: each pointer is a distinct live allocation of `size`.
        unsafe { heap.dealloc(p, layout(size)) };
        check(heap, c);
    }
}

#[test]
fn heads_follow_every_magazine_writer() {
    let _ = bootstrap::ensure();
    let mut lease = HeapRegistry::dbg_claim_lease_with_config(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).depot_budget_bytes(BUDGET),
    )
    .expect("claim");
    let heap = lease.core();
    heap.dbg_flush_all();
    let (mut parks, mut reloads) = (0, 0);
    // Deep, depot and half-flush classes; 32 KiB takes the swap of the top.
    for (size, n) in [
        (16, 1600),
        (64, 1600),
        (512, 1600),
        (2048, 96),
        (32 * 1024, 12),
    ] {
        let c = heap.dbg_class_for(layout(size)).expect("small class");
        check(heap, c);
        let before = heap.dbg_depot_overflow();
        // Refill misses and hits, then pushes, parks and flushes.
        let blocks = alloc_n(heap, size, c, n);
        free_all(heap, size, c, &blocks);
        // Hits, floor and ring reloads.
        let blocks = alloc_n(heap, size, c, n);
        free_all(heap, size, c, &blocks);
        let after = heap.dbg_depot_overflow();
        parks += after[1] - before[1];
        reloads += after[2] - before[2];
        // Teardown drain with magazines still parked.
        heap.dbg_flush_all();
        assert_eq!(heap.dbg_tcache_count(c), 0);
        check(heap, c);
        let blocks = alloc_n(heap, size, c, 3);
        free_all(heap, size, c, &blocks);

        #[cfg(feature = "batch-api")]
        {
            let mut out = [core::ptr::null_mut(); 200];
            let out = &mut out[..n.min(200)];
            for _ in 0..2 {
                assert_eq!(heap.alloc_batch(layout(size), out), out.len());
                check(heap, c);
                // SAFETY: the batch just issued these, each once.
                unsafe { heap.dealloc_batch(layout(size), out) };
                check(heap, c);
            }
            // A batch smaller than the magazine leaves blocks behind.
            assert_eq!(heap.alloc_batch(layout(size), &mut out[..2]), 2);
            check(heap, c);
            free_all(heap, size, c, &out[..2]);
        }
        heap.dbg_flush_all();
        check(heap, c);
    }
    // The overflow paths ran.
    assert!(parks > 0 && reloads > 0, "parks {parks}, reloads {reloads}");
}
