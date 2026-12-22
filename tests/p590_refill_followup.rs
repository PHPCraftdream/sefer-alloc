//! P590 follow-up (refill plumbing) correctness tests.
//!
//! The change under test removes fixed per-refill cost on a growing heap
//! without changing any decision the refill makes:
//!
//! 1. `drain_large_sidecar_ingress_hot_bounded` answers "no active Large slot"
//!    from the active-kind index's summary word (`SegmentTable::any_active`)
//!    instead of walking the index twice. The skip must never hide a Large
//!    slot that is active, and must leave the cursor exactly where the walk
//!    would have left it.
//! 2. `find_segment_with_free` answers the armed-heap trusted negative (a
//!    materialised directory whose per-class summary is zero, a heap with an
//!    ingress cell, no notified slot hit) inline, and hands every other case
//!    (non-zero summary, streak at the re-validation period, unarmed heap,
//!    absent directory) to the unchanged full discovery.
//!
//! Tests:
//!
//! * `hot_large_probe_front_never_skips_a_published_large_slot` — a live
//!   Large block whose publication is pending must still be reclaimed by the
//!   bounded probe (counterfactual: an `any_active` that reports "none" while
//!   a Large slot is set makes the probe return 0 and strands the block); a
//!   Small-only table leaves the cursor normalised exactly as the walk did.
//! * `armed_heap_reuses_free_blocks_of_older_segments` — on an owned registered
//!   (armed) heap past the directory threshold, half-freed segments must be
//!   reused before any new segment is reserved (counterfactual: a front that
//!   answers "empty" for a non-empty class summary carves 2+ extra segments,
//!   so the slot count grows).
//! * `armed_heap_trusted_negative_revalidates_at_the_period` — on the same
//!   kind of heap, the miss streak of a never-populated class climbs to
//!   `period - 1`, resets to 0 at the period and climbs again (counterfactual:
//!   a front that never defers to the full discovery lets the streak run past
//!   the period up to the u8 cap, so the periodic self-heal pass never fires).
//!
//! `bench-internals` is required only for the standalone routed-core
//! constructor (`dbg_new_routed_for_test`) of the first test.
//!
//! The `SegmentTable::any_active` exactness (summary word equals "some slot is
//! set" through every set/clear, including the last slot of a word and of the
//! index) is asserted in `tests/r10_active_kind_logical.rs::check`.

#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "alloc-segment-directory",
    feature = "fastbin",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]

use core::alloc::Layout;
use std::sync::{Arc, Barrier};

use sefer_alloc::registry::segment_route::RouteDirectory;
use sefer_alloc::registry::HeapRegistry;
use sefer_alloc::AllocCore;

#[test]
fn hot_large_probe_front_never_skips_a_published_large_slot() {
    let mut core = AllocCore::dbg_new_routed_for_test().unwrap();
    let small = Layout::from_size_align(64, 8).unwrap();
    let small_ptr = core.alloc(small);
    assert!(!small_ptr.is_null());
    assert!(core.dbg_table_count() >= 1);

    // Small-only table: nothing to probe. The cursor is normalised into the
    // table range and left there, as the walk did.
    let mut cursor = 0usize;
    assert_eq!(core.drain_large_sidecar_ingress_hot_bounded(&mut cursor), 0);
    assert_eq!(cursor, 0);
    cursor = 1_000_000;
    assert_eq!(core.drain_large_sidecar_ingress_hot_bounded(&mut cursor), 0);
    assert_eq!(
        cursor, 0,
        "an out-of-range cursor must be normalised to 0 even when the probe is skipped"
    );

    // A live Large block, nothing published yet: the probe inspects the slot
    // and finds nothing to reclaim.
    let large = Layout::from_size_align(2 * 1024 * 1024, 8).unwrap();
    let large_ptr = core.alloc(large);
    assert!(!large_ptr.is_null());
    assert_eq!(core.drain_large_sidecar_ingress_hot_bounded(&mut cursor), 0);
    assert!(cursor < core.dbg_table_count() as usize);

    // A foreign thread publishes the Large block's free through its route.
    let address = large_ptr.expose_provenance();
    let ready = Arc::new(Barrier::new(2));
    let go = Arc::new(Barrier::new(2));
    let foreign = {
        let ready = ready.clone();
        let go = go.clone();
        std::thread::spawn(move || {
            let pin = RouteDirectory::global()
                .lookup(core::ptr::with_exposed_provenance_mut(address))
                .expect("issued Large route");
            ready.wait();
            go.wait();
            // SAFETY: the pointer is the one live Large issue, transferred once.
            unsafe { pin.publish_large() }
        })
    };
    ready.wait();
    go.wait();
    assert!(foreign.join().unwrap());

    // The Large slot is active, so the front must hand over to the walk,
    // which reclaims exactly the one published block; then the table is
    // Small-only again.
    assert_eq!(
        core.drain_large_sidecar_ingress_hot_bounded(&mut cursor),
        1,
        "the bounded probe skipped an active Large slot with a pending publication"
    );
    assert!(cursor < core.dbg_table_count() as usize);
    assert_eq!(core.drain_large_sidecar_ingress_hot_bounded(&mut cursor), 0);

    // SAFETY: `small_ptr` is a live block of `core` allocated with `small`.
    unsafe { core.dealloc(small_ptr, small) };
}

/// Allocate `layout` blocks on `heap` until its slot high-water count
/// reaches `slots`, returning the live pointers.
fn grow_to_slots(
    heap: &mut sefer_alloc::registry::HeapCore,
    layout: Layout,
    slots: u32,
) -> Vec<*mut u8> {
    let mut live = Vec::new();
    let cap = (slots as usize + 2) * (4 * 1024 * 1024 / layout.size());
    while heap.dbg_table_count() < slots {
        let p = heap.alloc(layout);
        assert!(!p.is_null(), "setup alloc returned null");
        live.push(p);
        assert!(live.len() < cap, "slot count never reached {slots}");
    }
    live
}

#[test]
fn armed_heap_reuses_free_blocks_of_older_segments() {
    let mut lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("claim lease");
    let heap = lease.core();
    let layout = Layout::from_size_align(1024, 8).unwrap();
    let slots = AllocCore::dbg_directory_materialize_threshold() + 4;
    let live = grow_to_slots(heap, layout, slots);
    let grown = heap.dbg_table_count();

    // Free every other block: no segment empties (so none is pooled or
    // released and the slot count stays a live-segment count), and every
    // older segment ends up with a non-empty class-1024 bin.
    let mut kept = Vec::with_capacity(live.len() / 2);
    let mut freed = 0usize;
    for (i, p) in live.into_iter().enumerate() {
        if i % 2 == 0 {
            // SAFETY: live block of this heap with `layout`, freed once.
            unsafe { heap.dealloc(p, layout) };
            freed += 1;
        } else {
            kept.push(p);
        }
    }
    assert!(
        freed > 4 * 1024,
        "the setup must free several segments' worth of blocks (freed {freed})"
    );

    // Discovery must keep finding a segment while those bins are non-empty:
    // each call runs the real front (armed heap, materialised directory).
    // A front that answered "empty" without consulting the per-class summary
    // could only hit through the first call's notified slots, and then
    // reports a miss.
    let class = heap.dbg_class_for(layout).expect("small class");
    for round in 0..6 {
        assert!(
            heap.dbg_find_segment_with_free(class).is_some(),
            "round {round}: discovery found no segment although older segments hold freed blocks"
        );
    }

    // The last segment's untouched bump room is about one segment; the freed
    // blocks are several. A heap that does not discover them carves new
    // segments instead.
    let mut regrown = Vec::with_capacity(freed);
    for _ in 0..freed {
        let p = heap.alloc(layout);
        assert!(!p.is_null(), "regrow alloc returned null");
        regrown.push(p);
    }
    assert_eq!(
        heap.dbg_table_count(),
        grown,
        "the heap reserved new segments instead of reusing {freed} freed blocks of its older ones"
    );

    for p in kept.into_iter().chain(regrown) {
        // SAFETY: each pointer is a distinct live block of this heap.
        unsafe { heap.dealloc(p, layout) };
    }
}

#[test]
fn armed_heap_trusted_negative_revalidates_at_the_period() {
    let mut lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("claim lease");
    let heap = lease.core();
    let fill = Layout::from_size_align(1024, 8).unwrap();
    let slots = AllocCore::dbg_directory_materialize_threshold() + 2;
    let live = grow_to_slots(heap, fill, slots);
    let mut probes = Vec::new();

    // A class no block of which was ever carved: every discovery for it is a
    // trusted negative (zero summary, armed heap).
    let probe = Layout::from_size_align(512, 8).unwrap();
    let class = heap.dbg_class_for(probe).expect("small class");
    assert_ne!(class, heap.dbg_class_for(fill).expect("small class"));
    let fixed = AllocCore::dbg_directory_miss_full_scan_period();
    let max_period = u32::from(u8::MAX);
    let refill_n = heap.dbg_refill_n_for_class(class);

    let mut prev = heap.dbg_directory_miss_streak_for_class(class);
    let mut max_streak = prev;
    let mut resets = 0u32;
    let allocs = (3 * max_period as usize + 8) * refill_n;
    for i in 0..allocs {
        let before = heap.dbg_table_count();
        let p = heap.alloc(probe);
        assert!(!p.is_null(), "probe alloc {i} returned null");
        probes.push(p);
        let after = heap.dbg_table_count();
        let cur = heap.dbg_directory_miss_streak_for_class(class);
        // A refill that crosses a segment boundary can run two discoveries
        // (partial carve, then the loop's next round).
        let boundary = after != before;
        let period = after.clamp(fixed, max_period);
        assert!(
            cur < period,
            "alloc {i}: streak {cur} reached the re-validation period {period} without a reset"
        );
        if cur >= prev {
            let step = if boundary { 2 } else { 1 };
            assert!(
                cur - prev <= step,
                "alloc {i}: streak jumped {prev} -> {cur}"
            );
        } else {
            assert_eq!(
                cur, 0,
                "alloc {i}: a reset must go to 0 (was {prev}, now {cur})"
            );
            let step = if boundary { 2 } else { 1 };
            assert!(
                prev + step >= before.clamp(fixed, max_period),
                "alloc {i}: reset from {prev} before the streak reached the period"
            );
            resets += 1;
        }
        max_streak = max_streak.max(cur);
        prev = cur;
        if resets >= 2 {
            break;
        }
    }
    assert!(
        resets >= 2,
        "the periodic re-validation must fire repeatedly (resets seen {resets})"
    );
    assert!(
        max_streak + 2 >= fixed,
        "non-vacuity: the streak must climb to the period (max seen {max_streak}, period {fixed})"
    );

    for p in live {
        // SAFETY: live block of this heap allocated with `fill`, freed once.
        unsafe { heap.dealloc(p, fill) };
    }
    for p in probes {
        // SAFETY: live block of this heap allocated with `probe`, freed once.
        unsafe { heap.dealloc(p, probe) };
    }
}
