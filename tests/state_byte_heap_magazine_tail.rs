//! Continuation of `state_byte_heap_magazine.rs` for the final transition tests.

#![cfg(all(
    all(feature = "alloc-global", feature = "fastbin"),
    feature = "internals",
    feature = "alloc-xthread",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]
#![cfg_attr(not(feature = "misuse-checks"), allow(unused_imports, dead_code))]

use core::alloc::Layout;
use std::sync::atomic::{AtomicBool, Ordering};

use sefer_alloc::registry::{bootstrap, HeapRegistry};
use sefer_alloc::SegmentLayout;

const HAS_STATE_BYTE_REGION: bool = SegmentLayout::SMALL_META_END != 8 * 1024;

fn claim_floor_only() -> Option<sefer_alloc::registry::HeapLease> {
    #[cfg(feature = "alloc-decommit")]
    {
        HeapRegistry::dbg_claim_lease_with_config(
            sefer_alloc::alloc_core::LargeCacheConfig::new(
                sefer_alloc::CachedPayloadDecommit::Keep,
            )
            .depot_budget_bytes(0),
        )
    }
    #[cfg(not(feature = "alloc-decommit"))]
    {
        HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
    }
}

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

/// Magazine depth of the 16 B class.
#[cfg(feature = "misuse-checks")]
fn depth(heap: &sefer_alloc::registry::HeapCore) -> usize {
    heap.dbg_free_park_cap(0).expect("small class 0")
}

fn l16() -> Layout {
    Layout::from_size_align(16, 8).unwrap()
}

#[test]
#[cfg(feature = "batch-api")]
#[cfg(feature = "misuse-checks")]
fn ts1_batch_push_duplicate_exactly_once() {
    let _g = SerialGuard::acquire();
    let _ = bootstrap::ensure();
    let mut lease = claim_floor_only().expect("claim");
    let heap = lease.core();

    // (a) single-block batch free, then probe reclaim while p is MAG.
    // The registry heap is process-global: drain whatever earlier tests in
    // this binary left in the magazine so the count precondition holds.
    let mut drained = Vec::new();
    while heap.dbg_tcache_count(0) > 0 {
        let q = heap.alloc(l16());
        assert!(!q.is_null());
        drained.push(q);
    }
    let p = heap.alloc(l16());
    assert!(!p.is_null());
    // NOTE: `p`'s alloc may itself be a magazine MISS (refill parks up to
    // cap-1 blocks), so the baseline is measured AFTER the alloc.
    let c0 = heap.dbg_tcache_count(0);
    let live_before = heap.dbg_live_count_for(p);
    assert!(
        (c0 as usize) < depth(heap),
        "precondition: magazine not full"
    );
    let mag_before = heap.dbg_tcache_count(0);
    let class = heap.dbg_class_for(l16()).expect("l16 class") as u8;
    let mut mag_state = None;
    // SAFETY: live mapped block; batch free creates MAG before synthetic reclaim.
    unsafe {
        heap.dealloc_batch(l16(), &[p]);
        if HAS_STATE_BYTE_REGION {
            mag_state = Some(heap.dbg_state_byte_state_for(p));
        }
        let mag_count = heap.dbg_tcache_count(0);
        let resident = heap.dbg_tcache_contains(0, p);
        let live = heap.dbg_live_count_for(p);
        assert!(!heap.dbg_reclaim_sidecar_record_for_test(p, class));
        if HAS_STATE_BYTE_REGION {
            assert_eq!(
                heap.dbg_state_byte_state_for(p),
                mag_state.expect("state geometry")
            );
        }
        assert_eq!(heap.dbg_tcache_count(0), mag_count);
        assert_eq!(heap.dbg_tcache_contains(0, p), resident);
        assert_eq!(heap.dbg_live_count_for(p), live);
    }
    if HAS_STATE_BYTE_REGION {
        assert_eq!(heap.dbg_state_byte_state_for(p), Some(1));
    }
    assert_eq!(heap.dbg_live_count_for(p), live_before);
    assert_eq!(heap.dbg_tcache_count(0), mag_before + 1);
    assert!(heap.dbg_tcache_contains(0, p));
    // SAFETY: duplicate batch free of an owner-MAG block is the tested no-op.
    unsafe {
        heap.dealloc_batch(l16(), &[p, p]);
    }
    assert_eq!(heap.dbg_tcache_count(0), mag_before + 1);

    // (b) duplicate batch entry `[p, p]` → exactly ONE residency. Drain the
    // magazine again (kept live) so the count precondition holds.
    for &q in &drained {
        let r = heap.alloc(l16());
        assert_eq!(r, q, "drained blocks must reissue");
    }
    while heap.dbg_tcache_count(0) > 0 {
        let q = heap.alloc(l16());
        assert!(!q.is_null());
        drained.push(q);
    }
    let p2 = heap.alloc(l16());
    assert!(!p2.is_null());
    let c1 = heap.dbg_tcache_count(0);
    assert!(
        (c1 as usize) < depth(heap),
        "precondition: magazine not full"
    );
    // SAFETY: live block; the duplicate entry is the deliberate contract-
    // violation probe under test (must degrade to exactly one push).
    unsafe { heap.dealloc_batch(l16(), &[p2, p2]) };
    assert_eq!(
        heap.dbg_tcache_count(0),
        c1 + 1,
        "duplicate batch entry must add exactly one residency"
    );
    // Cleanup: free everything held live.
    // SAFETY: live blocks, single batch free.
    unsafe { heap.dealloc_batch(l16(), &drained) };
    drop(lease);
}

/// M11 (review): the REFILL-retained tail (`finish_magazine_refill`) must
/// commit MAG for the `n - 1` blocks retained in the magazine. COUNTERFACTUAL:
/// drop the MAG loop in `finish_magazine_refill` → a retained block's byte
/// still reads LIVE (the drain committed LIVE at pop) → the stale free of a
/// magazine-resident block is ACCEPTED by the LIVE-exact guard → count moves
/// and the block is parked twice (storm reissues it twice).
#[test]
#[cfg(feature = "misuse-checks")]
fn ts1_refill_retained_stale_double_free() {
    let _g = SerialGuard::acquire();
    let _ = bootstrap::ensure();
    let mut lease = claim_floor_only().expect("claim");
    let heap = lease.core();

    // Build the miss state: two magazines of freed blocks, all returned to the
    // bins (magazine and depot empty), with one block held so the segment
    // keeps its free lists.
    let anchor = heap.alloc(l16());
    assert!(!anchor.is_null());
    let mut ps = Vec::new();
    for _ in 0..2 * depth(heap) {
        let p = heap.alloc(l16());
        assert!(!p.is_null());
        ps.push(p);
    }
    for &p in &ps {
        // SAFETY: live, single free each.
        unsafe { heap.dealloc(p, l16()) };
    }
    heap.dbg_flush_all();
    assert_eq!(heap.dbg_tcache_count(0), 0, "magazine must be empty");
    assert_eq!(heap.dbg_depot_len(0), 0, "depot must be empty");

    // Miss → refill: freed blocks return into slots[0..n-1] as MAG.
    let issued = heap.alloc(l16());
    assert!(!issued.is_null());
    let resident: Vec<*mut u8> = ps
        .iter()
        .copied()
        .filter(|&p| heap.dbg_tcache_contains(0, p))
        .collect();
    assert!(!resident.is_empty(), "refill must retain freed blocks");
    let cnt = heap.dbg_tcache_count(0);

    // Stale free of a retained (MAG) block → no-op; count unchanged.
    let q = resident[0];
    let class = heap.dbg_class_for(l16()).expect("l16 class") as u8;
    let live_before = heap.dbg_live_count_for(q);
    let mag_before = heap.dbg_tcache_count(0);
    // SAFETY: q is an owner-MAG block in a mapped segment; probe real reclaim.
    unsafe {
        let state_before = if HAS_STATE_BYTE_REGION {
            Some(heap.dbg_state_byte_state_for(q))
        } else {
            None
        };
        let live = heap.dbg_live_count_for(q);
        let count = heap.dbg_tcache_count(0);
        let is_resident = heap.dbg_tcache_contains(0, q);
        assert!(!heap.dbg_reclaim_sidecar_record_for_test(q, class));
        if HAS_STATE_BYTE_REGION {
            assert_eq!(
                heap.dbg_state_byte_state_for(q),
                state_before.expect("state geometry")
            );
        }
        assert_eq!(heap.dbg_live_count_for(q), live);
        assert_eq!(heap.dbg_tcache_count(0), count);
        assert_eq!(heap.dbg_tcache_contains(0, q), is_resident);
    }
    if HAS_STATE_BYTE_REGION {
        assert_eq!(heap.dbg_state_byte_state_for(q), Some(1));
    }
    assert_eq!(heap.dbg_live_count_for(q), live_before);
    assert_eq!(heap.dbg_tcache_count(0), mag_before);
    assert!(heap.dbg_tcache_contains(0, q));
    assert_eq!(heap.dbg_tcache_count(0), cnt);

    // `q` is issued AT MOST once afterwards.
    let mut seen = 0usize;
    let mut live = Vec::new();
    // Past the magazine's depth, so a second copy of `q` would surface.
    for _ in 0..2 * depth(heap) {
        let p = heap.alloc(l16());
        assert!(!p.is_null());
        if p == q {
            seen += 1;
        }
        live.push(p);
    }
    assert!(
        seen <= 1,
        "refill-retained double free reissued `q` {seen}x"
    );
    for &p in &live {
        // SAFETY: live, single free each.
        unsafe { heap.dealloc(p, l16()) };
    }
    // SAFETY: both live, single free each.
    unsafe {
        heap.dealloc(anchor, l16());
        heap.dealloc(issued, l16());
    }
    drop(lease);
}
