//! Task #611: other threads empty many segments of a heap; the next miss of the
//! owner drains one of them, not all, and the rest are found later. Bounded
//! ingress sweeps reclaim one slice at a time while the heap continues to grow.
#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "alloc-decommit",
    feature = "alloc-segment-directory",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    not(miri)
))]

use std::alloc::{GlobalAlloc, Layout};
use std::collections::BTreeMap;

use sefer_alloc::global::tls_heap::{current_for_alloc, CurrentHeap};
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

static ALLOC: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

const BLOCK: usize = 1024;
const SEGMENTS: usize = 12;
const COUNT: usize = SEGMENTS * (4 << 20) / BLOCK;

fn layout() -> Layout {
    Layout::from_size_align(BLOCK, 16).unwrap()
}

fn alloc() -> *mut u8 {
    // SAFETY: nonzero size.
    let p = unsafe { ALLOC.alloc(layout()) };
    assert!(!p.is_null());
    p
}

fn live(p: *mut u8) -> u32 {
    let CurrentHeap::Own(heap) = current_for_alloc() else {
        panic!("a bound heap");
    };
    // SAFETY: this thread's own live heap.
    unsafe { (*heap).dbg_live_count_for(p) }.unwrap_or(0)
}

/// Rejects: a miss that drains every notified segment (the longest call grows
/// with their number), and a rest that is dropped, so the heap grows.
#[test]
fn a_miss_drains_up_to_the_first_hit() {
    let blocks: Vec<_> = (0..COUNT).map(|_| alloc()).collect();
    let mut segments = BTreeMap::new();
    for &p in &blocks {
        segments.entry(p.addr() >> 22).or_insert(p);
    }
    let before: Vec<_> = segments.values().map(|&p| (p, live(p))).collect();
    let addresses: Vec<_> = blocks.iter().map(|p| p.expose_provenance()).collect();
    std::thread::spawn(move || {
        for a in addresses {
            // SAFETY: a live block of `ALLOC`, handed over, freed once.
            unsafe { ALLOC.dealloc(core::ptr::with_exposed_provenance_mut(a), layout()) };
        }
    })
    .join()
    .unwrap();

    let drained = || before.iter().filter(|&&(p, n)| live(p) < n / 2).count();
    assert_eq!(drained(), 0, "drained by nobody");
    let reserved = ALLOC.stats().segments_reserved_total;
    let mut again = Vec::with_capacity(COUNT);

    #[cfg(not(feature = "bounded-ingress-sweep"))]
    {
        while drained() == 0 {
            assert!(again.len() < 10_000, "the foreign frees never arrive");
            again.push(alloc());
        }
        let first = drained();
        assert!(
            first <= 2,
            "one miss drained {first} of {SEGMENTS} segments"
        );
    }

    #[cfg(feature = "bounded-ingress-sweep")]
    {
        #[cfg(feature = "fastbin")]
        let initial_magazine_count = {
            let CurrentHeap::Own(heap) = current_for_alloc() else {
                panic!("a bound heap");
            };
            // SAFETY: this thread's own live heap.
            unsafe { (*heap).dbg_tcache_count((*heap).dbg_class_for(layout()).unwrap()) as usize }
        };

        #[cfg(not(feature = "fastbin"))]
        let discoveries_before = SeferAlloc::dbg_b4_collapse_counters()[0];

        let (slots0, hits0) = ALLOC.dbg_ingress_sweep_counters();
        let records0 = sefer_alloc::AllocCore::dbg_ingress_records_reclaimed();
        while ALLOC.dbg_ingress_sweep_counters().0 == slots0 {
            assert!(again.len() < 10_000, "the ingress sweep never advances");
            let records_before = sefer_alloc::AllocCore::dbg_ingress_records_reclaimed();
            again.push(alloc());
            if ALLOC.dbg_ingress_sweep_counters().0 == slots0 {
                assert_eq!(
                    sefer_alloc::AllocCore::dbg_ingress_records_reclaimed(),
                    records_before,
                    "no records reclaimed before the first slice"
                );
                #[cfg(not(feature = "fastbin"))]
                assert_eq!(
                    SeferAlloc::dbg_b4_collapse_counters()[0],
                    discoveries_before,
                    "discovery skipped the first sweep"
                );
            }
        }
        let (slots1, hits1) = ALLOC.dbg_ingress_sweep_counters();
        let records1 = sefer_alloc::AllocCore::dbg_ingress_records_reclaimed();
        assert_eq!(slots1 - slots0, 1, "exactly one ingress slot per slice");
        assert_eq!(hits1 - hits0, 1, "exactly one ingress hit per slice");
        assert!(
            (1..=512).contains(&(records1 - records0)),
            "first slice reclaims 1..=512 records"
        );
        #[cfg(not(feature = "fastbin"))]
        assert_eq!(
            SeferAlloc::dbg_b4_collapse_counters()[0],
            discoveries_before + 1,
            "first discovery must perform the sweep"
        );
        #[cfg(feature = "fastbin")]
        assert_eq!(
            again.len(),
            initial_magazine_count + 1,
            "the first ingress slice is reached by the first miss"
        );
    }

    #[cfg(feature = "bounded-ingress-sweep")]
    let slots_after_first_slice = ALLOC.dbg_ingress_sweep_counters().0;

    while again.len() < COUNT {
        again.push(alloc());
    }
    let grown = ALLOC.stats().segments_reserved_total - reserved;
    assert!(grown <= 2, "{grown} new segments: the rest was lost");

    #[cfg(feature = "bounded-ingress-sweep")]
    {
        use std::collections::BTreeSet;

        let original: BTreeSet<_> = blocks.iter().map(|p| p.addr()).collect();
        let reissued: BTreeSet<_> = again.iter().map(|p| p.addr()).collect();
        assert_eq!(reissued.len(), again.len(), "duplicate reissued address");
        let reused = reissued.intersection(&original).count();
        assert!(
            reused >= COUNT - 2 * (4 << 20) / BLOCK,
            "only {reused} of {COUNT} original addresses were reused"
        );
        let (slots2, _) = ALLOC.dbg_ingress_sweep_counters();
        assert!(
            slots2 > slots_after_first_slice,
            "sweep made no continuing progress"
        );
    }

    for p in again {
        // SAFETY: a live block, freed once.
        unsafe { ALLOC.dealloc(p, layout()) };
    }
}
