//! Task #618: a Large block freed by another thread notifies its owner, which
//! then retires it at its next Large call or magazine miss, however many other
//! Large blocks are live.
#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "fastbin",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]

use core::alloc::Layout;
use std::sync::{Mutex, MutexGuard};

use sefer_alloc::registry::segment_route::RouteDirectory;
use sefer_alloc::registry::{HeapCore, HeapLease, HeapRegistry};
use sefer_alloc::{CachedPayloadDecommit, SegmentLayout};

/// The inspection counter is process-wide.
static SERIAL: Mutex<()> = Mutex::new(());

fn serial() -> MutexGuard<'static, ()> {
    SERIAL.lock().unwrap_or_else(|p| p.into_inner())
}

fn large() -> Layout {
    Layout::from_size_align(2 * 1024 * 1024, 8).unwrap()
}

fn heap() -> HeapLease {
    HeapRegistry::dbg_claim_lease(CachedPayloadDecommit::Keep).expect("claim")
}

fn blocks(heap: &mut HeapCore, count: usize) -> Vec<*mut u8> {
    let blocks: Vec<_> = (0..count).map(|_| heap.alloc(large())).collect();
    assert!(blocks.iter().all(|p| !p.is_null()));
    blocks
}

/// What `HeapCore::dealloc` of another thread does with a Large block.
fn free_elsewhere(blocks: &[*mut u8]) {
    let addresses: Vec<_> = blocks.iter().map(|p| p.expose_provenance()).collect();
    std::thread::spawn(move || {
        for address in addresses {
            let pin = RouteDirectory::global()
                .lookup(core::ptr::with_exposed_provenance_mut(address))
                .expect("live route");
            // SAFETY: a current Large issue, handed over once.
            assert!(unsafe { pin.publish_large() });
        }
    })
    .join()
    .unwrap();
}

fn inspections() -> u64 {
    HeapCore::dbg_large_sidecar_slot_inspections()
}

/// Rejects: a free without a notification, a round robin over the live blocks,
/// and a call that retires more than its budget.
#[test]
fn the_next_calls_retire_what_was_freed_and_nothing_else() {
    let _serial = serial();
    let mut lease = heap();
    let heap = lease.core();
    let mut live = blocks(heap, 64);
    let freed: Vec<_> = [60, 47, 33, 21, 9, 2]
        .into_iter()
        .map(|i| live.remove(i))
        .collect();
    free_elsewhere(&freed);
    let budget = HeapCore::dbg_large_hot_budget();
    let before = inspections();
    // Each call allocates one and first retires up to `budget`.
    live.extend(blocks(heap, 1));
    assert_eq!(heap.dbg_active_kind_census().1, 64 - budget + 1);
    live.extend(blocks(heap, 1));
    assert_eq!(heap.dbg_active_kind_census().1, live.len());
    assert_eq!(inspections() - before, freed.len() as u64);
    for p in live {
        // SAFETY: live blocks of this heap, freed once.
        unsafe { heap.dealloc(p, large()) };
    }
}

/// Rejects: a Small miss that takes the notification of a Large block and
/// drops it, or one that waits for a Large call.
#[test]
fn a_small_miss_retires_it_too() {
    let _serial = serial();
    let mut lease = heap();
    let heap = lease.core();
    let mut live = blocks(heap, 40);
    free_elsewhere(&[live.pop().unwrap()]);
    let small = Layout::from_size_align(64, 8).unwrap();
    assert_eq!(
        heap.dbg_tcache_count(SegmentLayout::class_for(64, 8).unwrap()),
        0
    );
    let p = heap.alloc(small);
    assert!(!p.is_null());
    assert_eq!(heap.dbg_active_kind_census().1, 39);
    // SAFETY: live blocks of this heap, freed once.
    unsafe {
        heap.dealloc(p, small);
        for p in live {
            heap.dealloc(p, large());
        }
    }
}

/// The full drain leaves the notification behind; the slot's next block must
/// not be harmed by it and must notify again.
#[test]
fn a_late_notification_does_not_touch_the_next_block() {
    let _serial = serial();
    let mut lease = heap();
    let heap = lease.core();
    let mut live = blocks(heap, 8);
    for _ in 0..3 {
        free_elsewhere(&[live.pop().unwrap()]);
        assert_eq!(heap.dbg_drain_sidecar_ingress(), 1);
        let next = blocks(heap, 1)[0];
        assert_eq!(heap.dbg_active_kind_census().1, 8);
        // SAFETY: the live block.
        unsafe { next.write_bytes(0x5a, large().size()) };
        live.push(next);
    }
    let last = live.pop().unwrap();
    // SAFETY: the live block.
    assert!(unsafe { core::slice::from_raw_parts(last, large().size()) }
        .iter()
        .all(|&b| b == 0x5a));
    free_elsewhere(&[last]);
    live.extend(blocks(heap, 1));
    assert_eq!(heap.dbg_active_kind_census().1, live.len());
    for p in live {
        // SAFETY: live blocks of this heap, freed once.
        unsafe { heap.dealloc(p, large()) };
    }
}
