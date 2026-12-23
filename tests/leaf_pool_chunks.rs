// Off with `class-run-records`: a dense single-class heap promotes no leaf.
#![cfg(not(feature = "class-run-records"))]
#![cfg(all(feature = "alloc-global", feature = "internals"))]

//! #238: the class-code leaves of a dense heap live in chunks; from chunk 4 of
//! a segment's table on (Linux) the chunks come from the process-wide
//! huge-page-eligible pool instead of `System`. The pool changes where leaf
//! memory lives, not the protocol: every issued block must still read its
//! class code, and a dense heap must really promote past the pool threshold
//! (otherwise this test would not exercise the pool).

use core::alloc::Layout;
use sefer_alloc::registry::segment_route::{RouteRegistration, SmallSidecar};
use sefer_alloc::registry::HeapRegistry;

const LAYOUT_16: Layout = match Layout::from_size_align(16, 16) {
    Ok(layout) => layout,
    Err(_) => panic!("bad layout"),
};

/// 100,000 blocks of 16 B are 1.6 MB of payload: about 390 leaves and 24
/// chunks, far past the four chunks that still come from `System`.
const BLOCKS: usize = 100_000;

#[test]
fn dense_heap_publishes_class_codes_through_pool_chunks() {
    let mut lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("claim lease");
    let heap = lease.core();
    let (_, _, _, leaves_before, _) = SmallSidecar::system_totals_for_test();
    let (chunks_before, _) = SmallSidecar::chunk_totals_for_test();

    let mut held: Vec<*mut u8> = Vec::with_capacity(BLOCKS);
    for _ in 0..BLOCKS {
        let ptr = heap.alloc(LAYOUT_16);
        assert!(!ptr.is_null(), "a dense heap must keep issuing blocks");
        held.push(ptr);
    }

    let (_, _, _, leaves_after, _) = SmallSidecar::system_totals_for_test();
    let (chunks_after, _) = SmallSidecar::chunk_totals_for_test();
    assert!(
        leaves_after - leaves_before >= 300,
        "the run must promote hundreds of leaves, got {}",
        leaves_after - leaves_before
    );
    assert!(
        chunks_after - chunks_before >= 20,
        "the run must take far more than four chunks, got {}",
        chunks_after - chunks_before
    );

    for &ptr in &held {
        assert_eq!(
            RouteRegistration::class_at_global_address_for_test(ptr.addr()),
            Some(0),
            "every issued 16-byte block reads its class code, in any chunk"
        );
    }
    let mut addrs: Vec<usize> = held.iter().map(|p| p.addr()).collect();
    addrs.sort_unstable();
    addrs.dedup();
    assert_eq!(addrs.len(), BLOCKS, "blocks are distinct");

    for &ptr in held.iter().rev() {
        // SAFETY: each pointer is a live, uniquely owned 16-byte block of
        // this heap.
        unsafe { heap.dealloc(ptr, LAYOUT_16) };
    }
    #[cfg(feature = "fastbin")]
    heap.dbg_flush_all();
    drop(lease);
}
