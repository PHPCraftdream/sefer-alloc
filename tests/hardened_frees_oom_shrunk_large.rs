//! Task #610: a Large block that `realloc` shrank in place, because the small
//! block could not be allocated, is freed by its own small layout. `hardened`
//! took that layout for a mismatch and leaked the block.
#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "hardened",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    not(miri)
))]

use std::alloc::Layout;

use sefer_alloc::alloc_core::LargeCacheConfig;
use sefer_alloc::registry::{bootstrap, HeapRegistry};
use sefer_alloc::{AllocCore, CachedPayloadDecommit};

struct NoRefusals;

impl Drop for NoRefusals {
    fn drop(&mut self) {
        AllocCore::dbg_refuse_next_reserves(0);
    }
}

#[test]
fn a_large_block_shrunk_on_oom_is_freed_by_its_new_layout() {
    let _ = bootstrap::ensure();
    let config = LargeCacheConfig::new(CachedPayloadDecommit::Keep).decay_interval_ms(3_600_000);
    let mut lease = HeapRegistry::dbg_claim_lease_with_config(config).expect("claim");
    let heap = lease.core();
    // Large in every feature set; the target is a small class.
    let old = Layout::from_size_align(4 << 20, 16).unwrap();
    let new = Layout::from_size_align(200 << 10, 16).unwrap();
    let ptr = heap.alloc(old);
    assert!(!ptr.is_null());

    // Use up the room for small blocks of that class, then refuse segments.
    let _reset = NoRefusals;
    AllocCore::dbg_refuse_next_reserves(u32::MAX);
    let mut filler = Vec::new();
    loop {
        let p = heap.alloc(new);
        if p.is_null() {
            break;
        }
        filler.push(p);
        assert!(filler.len() < 1000, "segments are refused");
    }
    // SAFETY: a live block of `old`.
    let shrunk = unsafe { heap.realloc(ptr, old, new.size()) };
    assert_eq!(shrunk, ptr, "kept in place on OOM");
    AllocCore::dbg_refuse_next_reserves(0);

    let large_before = heap.dbg_active_kind_census().1;
    // SAFETY: the same block under its current layout, freed once.
    unsafe { heap.dealloc(shrunk, new) };
    assert_eq!(heap.dbg_active_kind_census().1, large_before - 1, "leaked");
    for p in filler {
        // SAFETY: live, freed once.
        unsafe { heap.dealloc(p, new) };
    }
    drop(lease);
}
