//! G1-K7: at the budget ceiling the 16 B class parks floor + overflow up to
//! exactly `u16::MAX` magazines without wrapping `PerClass::parked`, and every
//! block comes back once. Under `small-lane-batch` the byte ceiling is the same
//! and a magazine 4x, so it is 16 382 magazines. Own binary: its own config.
#![cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]

use sefer_alloc::alloc_core::LargeCacheConfig;
use sefer_alloc::registry::{bootstrap, HeapRegistry};
use std::alloc::Layout;
use std::collections::HashSet;

/// `small-lane-batch` (inert under `hardened`): exchanges of 64 and a floor of one.
const BATCH: bool = cfg!(all(feature = "small-lane-batch", not(feature = "hardened")));
const MAG: usize = if BATCH { 64 } else { 16 };
const FLOOR: usize = if BATCH { 1 } else { 8 };

#[test]
fn ceiling_budget_parks_u16_max_magazines_of_16_b() {
    let _ = bootstrap::ensure();
    let cfg = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .depot_budget_bytes(usize::MAX);
    let mut lease = HeapRegistry::dbg_claim_lease_with_config(cfg).expect("claim");
    let heap = lease.core();
    let (budget, _) = heap.dbg_depot_budget();
    let cap = budget / (16 * MAG);
    let depth = if BATCH { 16_382 } else { u16::MAX as usize };
    assert_eq!(FLOOR + cap, depth, "floor + ring at the ceiling");
    let parked_bytes = if BATCH { cap * 16 * MAG } else { budget };
    let layout = Layout::from_size_align(16, 8).unwrap();
    // Live magazine + floor + full ring + one exchange that must be refused.
    assert_eq!(heap.dbg_refill_n_for_class(0), MAG, "exchange size");
    let live = heap.dbg_free_park_cap(0).expect("small class");
    let n = live + MAG * (FLOOR + cap + 1);
    let blocks: Vec<_> = (0..n).map(|_| heap.alloc(layout)).collect();
    assert!(blocks.iter().all(|p| !p.is_null()));
    for &p in &blocks {
        // SAFETY: distinct live allocations, freed once.
        unsafe { heap.dealloc(p, layout) };
    }
    assert_eq!(heap.dbg_depot_len(0), depth);
    assert_eq!(heap.dbg_depot_overflow()[0] as usize, parked_bytes);
    let again: Vec<_> = (0..n).map(|_| heap.alloc(layout)).collect();
    let got: HashSet<usize> = again.iter().map(|p| *p as usize).collect();
    let freed: HashSet<usize> = blocks.iter().map(|p| *p as usize).collect();
    assert_eq!(got.len(), n);
    assert_eq!(got, freed);
    for &p in &again {
        // SAFETY: as above.
        unsafe { heap.dealloc(p, layout) };
    }
    heap.dbg_flush_all();
    assert_eq!(heap.dbg_depot_overflow()[0], 0);
    drop(lease);
}
