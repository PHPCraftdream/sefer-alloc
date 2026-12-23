//! WB-3: the depot fast lanes (`free_magazine_park` / `refill_magazine_miss`
//! with `DepotOverflow::park_simple` / `reload_simple`) keep the overflow's
//! decay, ingress and latch bookkeeping exactly as the generic
//! `park_overflow` / `reload_overflow_tick` chain does.
//!
//! Workload: class 64 B (class 3; magazine `MAG`, floor `FLOOR64`, ring of 16
//! records under a `MAG` KiB budget; `MAG` is the depot exchange size), repeated
//! bursts of `depth + MAG * (FLOOR + RING)`
//! allocations followed by freeing all of them. Each burst's frees park 8
//! magazines into the floor and `RING` into the overflow; the next burst's
//! allocations reload the floor first, then exactly the `RING` overflow
//! records, so the ring drains to empty on the burst's last reload and no
//! segment refill runs. Every overflow park counts one decay event, every
//! overflow reload that leaves bytes parked counts one, and every `PERIOD`th
//! overflow reload runs one ingress check — a fast lane that skipped or
//! doubled any of these, or took an event the generic path would have
//! spent on decay or an ingress check, breaks the exact counts below.

#![cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]

use sefer_alloc::alloc_core::LargeCacheConfig;
use sefer_alloc::registry::{bootstrap, HeapCore, HeapRegistry};
use std::alloc::Layout;

/// `small-lane-batch` (inert under `hardened`): 64 slots and a floor of one.
const BATCH: bool = cfg!(all(feature = "small-lane-batch", not(feature = "hardened")));
const MAG: usize = if BATCH { 64 } else { 16 };
/// 16 records of 64 B blocks.
const BUDGET: usize = MAG * 1024;
/// Overflow reloads per ingress check.
const PERIOD: u64 = (128 / MAG) as u64;
const C64: usize = 3;
const FLOOR64: usize = if BATCH { 1 } else { 8 };
/// Overflow records parked per burst: below the ring capacity (16) minus
/// one, so no park latches the class.
const RING: usize = 10;
/// Bursts: total decay events stay below `EPOCH_MIN` (256), so no epoch
/// ends and no decay runs during the test.
const BURSTS: usize = 12;

const BYTES: usize = 0;
const PARKS: usize = 1;
const RELOADS: usize = 2;
const DECAY: usize = 5;
const INGRESS: usize = 6;

fn l() -> Layout {
    Layout::from_size_align(64, 8).unwrap()
}

/// A full magazine, the floor and `RING` records.
fn burst(heap: &mut HeapCore) -> Vec<*mut u8> {
    assert_eq!(heap.dbg_refill_n_for_class(C64), MAG, "exchange size");
    let depth = heap.dbg_free_park_cap(C64).expect("small class");
    let n = depth + MAG * (FLOOR64 + RING);
    let v: Vec<_> = (0..n).map(|_| heap.alloc(l())).collect();
    assert!(v.iter().all(|p| !p.is_null()));
    v
}

fn free_all(heap: &mut HeapCore, v: &[*mut u8]) {
    for &p in v {
        // SAFETY: each pointer is a distinct live 64 B allocation of `heap`.
        unsafe { heap.dealloc(p, l()) };
    }
}

#[test]
fn fast_lanes_keep_decay_ingress_and_latch_bookkeeping_exact() {
    let _ = bootstrap::ensure();
    let mut lease = HeapRegistry::dbg_claim_lease_with_config(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).depot_budget_bytes(BUDGET),
    )
    .expect("claim");
    let heap = lease.core();
    // A failing assert must not unwind through the lease (dropping it while
    // panicking aborts and loses the message): catch, release, re-raise.
    let r = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| check(heap)));
    lease.core().dbg_flush_all();
    drop(lease);
    if let Err(e) = r {
        std::panic::resume_unwind(e);
    }
}

fn check(heap: &mut HeapCore) {
    heap.dbg_flush_all();
    let start = heap.dbg_depot_overflow();
    let (events0, epoch_len0, debt0, starved0, rsi0, _, _) =
        heap.dbg_depot_epoch(C64).expect("bound heap");
    assert_eq!(
        (events0, debt0, starved0, rsi0),
        (0, 0, 0, 0),
        "a drained depot starts clean"
    );
    // The overflow is reserved lazily: before its first park the epoch
    // length is 0; a reserved, drained overflow starts at the minimum epoch.
    assert!(
        epoch_len0 == 0 || epoch_len0 == 256,
        "a drained depot is unreserved (0) or starts with the minimum epoch, got {epoch_len0}"
    );

    let mut ring_parks = 0u64;
    let mut ring_reloads = 0u64;
    let mut emptying_reloads = 0u64;
    let mut live = burst(heap);
    for b in 0..BURSTS {
        free_all(heap, &live);
        ring_parks += RING as u64;
        let s = heap.dbg_depot_overflow();
        let (floor, ring, hint) = heap.dbg_depot_ring(C64);
        assert_eq!((floor, ring, hint), (FLOOR64, RING, 1), "burst {b}: parked");
        assert_eq!(
            s[BYTES] as usize,
            RING * 64 * MAG,
            "burst {b}: bytes == len * magazine"
        );
        assert_eq!(
            s[PARKS] - start[PARKS],
            ring_parks,
            "burst {b}: every ring park counted"
        );

        let (events, epoch_len, debt, starved, rsi, low, parked_in_epoch) =
            heap.dbg_depot_epoch(C64).unwrap();
        assert_eq!(
            events as u64,
            ring_parks + ring_reloads - emptying_reloads,
            "burst {b}: one decay event per ring park and per ring reload leaving bytes"
        );
        assert_eq!(epoch_len, 256, "burst {b}: no epoch ended");
        assert_eq!((debt, starved), (0, 0), "burst {b}: no debt, no latch");
        assert_eq!(s[DECAY], start[DECAY], "burst {b}: no decay ran");
        assert_eq!(
            rsi as u64,
            ring_reloads % PERIOD,
            "burst {b}: ingress counter"
        );
        assert_eq!(
            s[INGRESS] - start[INGRESS],
            ring_reloads / PERIOD,
            "burst {b}: one ingress check per {PERIOD} ring reloads"
        );
        assert!(low as usize <= ring, "burst {b}: low <= len");
        assert_ne!(
            parked_in_epoch & (1 << C64),
            0,
            "burst {b}: class parked this epoch"
        );

        if b + 1 == BURSTS {
            break;
        }
        live = burst(heap);
        ring_reloads += RING as u64;
        emptying_reloads += 1;
        let s = heap.dbg_depot_overflow();
        assert_eq!(
            heap.dbg_depot_ring(C64),
            (0, 0, 0),
            "burst {b}: drained, hint cleared"
        );
        assert_eq!(s[BYTES], 0, "burst {b}: no bytes left parked");
        assert_eq!(
            s[RELOADS] - start[RELOADS],
            ring_reloads,
            "burst {b}: every ring reload counted"
        );
        let (events, _, _, _, rsi, low, _) = heap.dbg_depot_epoch(C64).unwrap();
        assert_eq!(
            events as u64,
            ring_parks + ring_reloads - emptying_reloads,
            "burst {b}: the emptying reload counts no event"
        );
        assert_eq!(
            rsi as u64,
            ring_reloads % PERIOD,
            "burst {b}: ingress counter after reloads"
        );
        assert_eq!(low, 0, "burst {b}: low tracks the drained ring");
    }
}
