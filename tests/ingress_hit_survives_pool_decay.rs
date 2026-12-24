//! Task #608: the segment `process_ingress` found must survive the rest of
//! its own loop. Segments emptied by another thread enter the small pool one
//! by one, and with a zero decay interval every admission may release the
//! oldest pooled segment, which is the hit.
//!
//! Red without the fix: the hit is unmapped inside the loop and its header is
//! read afterwards (access violation), or a later segment is returned.
//! Own binary: one claimed heap with its own config.
#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "alloc-decommit",
    feature = "small-pool-adaptive",
    feature = "fastbin",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    not(miri)
))]

use std::alloc::{GlobalAlloc, Layout};
use std::collections::HashSet;

use sefer_alloc::alloc_core::LargeCacheConfig;
use sefer_alloc::registry::{bootstrap, HeapRegistry};
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc, SegmentLayout};

const BLOCK: usize = 1024;
/// Segments between the primordial one and the current one; three suffice.
const EMPTIED: usize = 5;

fn seg(p: *mut u8) -> usize {
    SegmentLayout::segment_base_of(p as usize)
}

#[test]
fn a_hit_emptied_by_another_thread_stays_mapped() {
    let _ = bootstrap::ensure();
    let layout = Layout::from_size_align(BLOCK, 16).unwrap();
    let config = LargeCacheConfig::new(CachedPayloadDecommit::Keep).decay_interval_ms(0);
    let mut lease = HeapRegistry::dbg_claim_lease_with_config(config).expect("claim");
    let heap = lease.core();
    let class = heap.dbg_class_for(layout).expect("small class");

    // Fill the primordial segment, EMPTIED more, and start the next one.
    let mut order: Vec<usize> = Vec::new();
    let mut blocks: Vec<*mut u8> = Vec::new();
    while order.len() < EMPTIED + 2 {
        let p = heap.alloc(layout);
        assert!(!p.is_null());
        if !order.contains(&seg(p)) {
            order.push(seg(p));
        }
        blocks.push(p);
    }
    let emptied = &order[1..=EMPTIED];
    let (freed, held): (Vec<_>, Vec<_>) = blocks.iter().partition(|&&p| emptied.contains(&seg(p)));

    // Another thread frees every block of those segments.
    let remote: Vec<usize> = freed.iter().map(|&p: &*mut u8| p as usize).collect();
    std::thread::spawn(move || {
        let face = SeferAlloc::new(CachedPayloadDecommit::Keep);
        for p in remote {
            // SAFETY: a live block of `layout`, handed over and freed once.
            unsafe { face.dealloc(p as *mut u8, layout) };
        }
    })
    .join()
    .unwrap();

    // One discovery drains all of them and must return the first.
    let hit = heap.dbg_find_segment_with_free(class).expect("free blocks");
    assert_eq!(
        hit as usize, order[1],
        "the first drained segment is the hit"
    );

    // The heap goes on serving distinct, writable blocks.
    let mut seen: HashSet<usize> = held.iter().map(|&p| p as usize).collect();
    let again: Vec<*mut u8> = (0..freed.len()).map(|_| heap.alloc(layout)).collect();
    for &p in &again {
        assert!(
            !p.is_null() && seen.insert(p as usize),
            "block issued twice"
        );
        // SAFETY: a live block of BLOCK bytes.
        unsafe { p.write_bytes(0xA5, BLOCK) };
    }
    assert!(again.iter().any(|&p| seg(p) == order[1]), "the hit serves");
    for &p in held.iter().chain(&again) {
        // SAFETY: live, freed once by its owner.
        unsafe { heap.dealloc(p, layout) };
    }
    drop(lease);
}
