//! R16 item84 activation receipt only, not proof of a mask optimization.
//! Hand-derived policy: capacity 16, half-flush 8; frees 17 and 25 overflow.
//! Under `small-lane-batch`: capacity 64, half-flush 32; frees 65 and 97.
//! Under `deep-magazine`: capacity 128, half-flush 64.
//! A no-op flush-all mutant must fail the final count assertion (not run here).
//! B4 depot (DP-3): a full magazine is parked whole while the depot has room,
//! so each round first fills the 16 B class's depot; the policy below is the
//! one that applies once the depot is full.
#![cfg(all(feature = "alloc-global", feature = "fastbin", feature = "internals"))]

use sefer_alloc::registry::{bootstrap, HeapRegistry};
use std::alloc::Layout;

/// `small-lane-batch` is inert under `hardened`.
const BATCHED: bool = cfg!(all(feature = "small-lane-batch", not(feature = "hardened")));
const PINNED_CAP: usize = if cfg!(all(feature = "deep-magazine", not(feature = "hardened"))) {
    128
} else if BATCHED {
    64
} else {
    16
};
/// Depot floor of the 16 B class, in records.
const DEPOT_K0: usize = if BATCHED { 1 } else { 8 };

/// G1-K7: heaps in this binary run with the depot overflow off (budget 0),
/// so a full magazine past the depot floor flushes to the substrate as these
/// checks expect; the overflow has its own binaries
/// (`tests/g1_k7_depot_overflow*.rs`). One config per binary.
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

#[test]
fn overflow_boundaries_and_flush_all_activation() {
    let _ = bootstrap::ensure();
    for case in 0..3 {
        let mut lease = claim_floor_only().expect("claim");
        let heap = lease.core();
        let layout = Layout::from_size_align(16, 8).unwrap();
        let class = heap.dbg_class_for(layout).expect("16 B class");
        let cap = heap.dbg_free_park_cap(class).expect("16 B class");
        assert_eq!(cap, PINNED_CAP);
        let half = cap / 2;
        let (frees, expected_events, expected_final) =
            [(cap, 0, cap), (cap + 1, 1, half + 1), (2 * cap, 2, cap)][case];
        let mut ptrs = vec![core::ptr::null_mut(); 4 * cap];
        for slot in &mut ptrs {
            *slot = heap.alloc(layout);
            assert!(!slot.is_null());
        }
        // Fill the depot from extra LIVE blocks, then pop the magazine empty
        // (magazine hits only, so the depot stays full).
        let mut depot_held = Vec::new();
        for _ in 0..cap * (DEPOT_K0 + 1) {
            let p = heap.alloc(layout);
            assert!(!p.is_null());
            depot_held.push(p);
        }
        let mut freed = 0;
        while heap.dbg_depot_len(class) < DEPOT_K0 {
            // SAFETY: live helper block of this lease, freed exactly once.
            unsafe { heap.dealloc(depot_held[freed], layout) };
            freed += 1;
        }
        let mut depot_held = depot_held.split_off(freed);
        while heap.dbg_tcache_count(class) > 0 {
            let p = heap.alloc(layout);
            assert!(!p.is_null());
            depot_held.push(p);
        }
        assert_eq!(heap.dbg_tcache_count(class), 0);
        let mut events = 0;
        for (i, &ptr) in ptrs[..frees].iter().enumerate() {
            let before = heap.dbg_tcache_count(class);
            // SAFETY: ptr is a non-null, live allocation of this exclusively
            // leased heap with exactly this layout; this is its only free.
            unsafe { heap.dealloc(ptr, layout) };
            let after = heap.dbg_tcache_count(class);
            // Independent boundary specification, not read from SUT constants.
            let expected = if i < cap {
                i + 1
            } else {
                half + 1 + (i - cap) % half
            };
            assert_eq!(usize::from(after), expected, "free {}", i + 1);
            if usize::from(before) == cap && usize::from(after) == half + 1 {
                events += 1;
            }
        }
        assert_eq!(events, expected_events);
        assert_eq!(usize::from(heap.dbg_tcache_count(class)), expected_final);
        heap.dbg_flush_all();
        assert_eq!(heap.dbg_tcache_count(class), 0);
        println!("activation frees={frees} overflow_events={events} before_flush={expected_final} after_flush=0");
        for &ptr in &ptrs[frees..] {
            // SAFETY: remaining blocks are still live, owned by this lease,
            // allocated with this layout, and each is freed exactly once.
            unsafe { heap.dealloc(ptr, layout) };
        }
        for &ptr in &depot_held {
            // SAFETY: live helper block of this lease, freed exactly once.
            unsafe { heap.dealloc(ptr, layout) };
        }
        heap.dbg_flush_all();
    }
}
