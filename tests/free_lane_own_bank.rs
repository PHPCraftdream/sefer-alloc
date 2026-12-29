//! `free-lane-own-bank`: the own-thread small free lane finds the block's segment
//! with ONE lookup in the compact own-segment bank and writes neither the memo
//! nor `own_cache`.
//!
//! Activation oracle: `dbg_p496_route_probe` reports `(memo, own_cache, bank)`
//! for an address. Every other way of accepting a free writes one of the first
//! two when the memo does not already hold the segment (the memo-first lane's
//! second and third chances arm the memo, the chain fills `own_cache` or arms
//! the memo), so a free that leaves such a triple unchanged and returns the
//! block to the next allocation was accepted by the bank lane.
//!
//! `hardened` compiles the lane out.

#![cfg(all(
    feature = "free-lane-own-bank",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "hardened")
))]

use std::alloc::{GlobalAlloc, Layout, System};
use std::collections::BTreeMap;
use std::sync::{Mutex, MutexGuard};

use sefer_alloc::alloc_core::{AllocCore, SegmentHashHarness};
#[cfg(not(miri))]
use sefer_alloc::global::tls_heap;
#[cfg(not(miri))]
use sefer_alloc::registry::segment_route::RouteRegistration;
use sefer_alloc::registry::{bootstrap, HeapCore, HeapLease, HeapRegistry};
use sefer_alloc::{CachedPayloadDecommit, SegmentLayout};

const SEGMENT: usize = 4 * 1024 * 1024;

/// The counters are process-wide and the cases below compare deltas.
static SERIAL: Mutex<()> = Mutex::new(());

fn serial() -> MutexGuard<'static, ()> {
    let guard = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let _ = bootstrap::ensure();
    guard
}

fn lease() -> HeapLease {
    HeapRegistry::dbg_claim_lease(CachedPayloadDecommit::Keep).expect("claim heap")
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 8).unwrap()
}

fn base_of(p: *mut u8) -> usize {
    p.addr() & !(SEGMENT - 1)
}

/// `(tier-1 hits, tier-1 misses, second-chance hits)`.
fn counters() -> (u64, u64, u64) {
    (
        AllocCore::dbg_contains_base_tier1_hits(),
        AllocCore::dbg_contains_base_tier1_misses(),
        AllocCore::dbg_lane_second_chance_hits(),
    )
}

fn delta(before: (u64, u64, u64)) -> (u64, u64, u64) {
    let now = counters();
    (now.0 - before.0, now.1 - before.1, now.2 - before.2)
}

/// Allocate blocks until `segments` segments hold at least `per` of them.
fn spread(
    heap: &mut HeapCore,
    size: usize,
    segments: usize,
    per: usize,
) -> BTreeMap<usize, Vec<*mut u8>> {
    let mut by_base = BTreeMap::<usize, Vec<*mut u8>>::new();
    for _ in 0..100_000 {
        let p = heap.alloc(layout(size));
        assert!(!p.is_null());
        by_base.entry(base_of(p)).or_default().push(p);
        if by_base.values().filter(|v| v.len() >= per).count() >= segments {
            return by_base;
        }
    }
    panic!("100 000 blocks of {size} B did not span {segments} segments");
}

fn release(heap: &mut HeapCore, blocks: impl IntoIterator<Item = *mut u8>, size: usize) {
    for p in blocks {
        // SAFETY: every block is live with this layout and freed once.
        unsafe { heap.dealloc(p, layout(size)) };
    }
}

/// The primordial segment's bank slot is written by the bootstrap, not by
/// `register`. A bootstrap that wrote the pair encoding, or the wrong slot,
/// leaves the bank probe false.
#[test]
fn primordial_free_takes_the_bank_lane() {
    let _guard = serial();
    let mut held = Vec::new();
    let mut lease = loop {
        let mut candidate = lease();
        if candidate.core().dbg_table_count() == 1 {
            break candidate;
        }
        held.push(candidate);
        assert!(held.len() < 64, "no heap with only its primordial segment");
    };
    let heap = lease.core();
    let p = heap.alloc(layout(64));
    assert!(!p.is_null());
    assert_eq!(heap.dbg_kind_at_tag(p), 0, "must exercise Primordial");
    heap.dbg_flush_all();
    let route = heap.dbg_p496_route_probe(p.addr());
    assert!(
        route.2,
        "the bootstrap did not enter the primordial segment"
    );

    let before = counters();
    // SAFETY: live, freed once with its layout.
    unsafe { heap.dealloc(p, layout(64)) };
    assert_eq!(delta(before), (1, 0, 0));
    assert_eq!(heap.dbg_p496_route_probe(p.addr()), route);
    assert_eq!(heap.alloc(layout(64)), p);
    release(heap, [p], 64);
}

#[cfg(not(miri))]
/// Independent linear class oracle: first block >= max(size, align) divisible by align.
fn grid_class(size: usize, align: usize) -> Option<usize> {
    let limit = if cfg!(all(
        target_os = "windows",
        feature = "aligned-medium-classes",
        not(feature = "medium-classes")
    )) && align <= 16
    {
        49
    } else {
        SegmentLayout::SIZE_CLASS_TABLE.len()
    };
    SegmentLayout::SIZE_CLASS_TABLE[..limit]
        .iter()
        .position(|&block| block >= size.max(align) && block % align == 0)
}

#[cfg(not(miri))]
/// Mutant: send over-aligned Small frees through the chain or lose a Large free.
#[test]
fn mutant_class_grid_frees_take_the_bank_lane() {
    let _guard = serial();
    let mut lease = lease();
    let heap = lease.core();
    let anchors = spread(heap, 16384, 2, 1);
    let anchor_ptrs: Vec<*mut u8> = anchors.values().flatten().copied().collect();

    let mut sizes: Vec<usize> = SegmentLayout::SIZE_CLASS_TABLE.to_vec();
    sizes.extend([
        48, 80, 100, 300, 600, 1500, 20000, 24576, 30000, 32768, 100000,
    ]);
    let shifts: Vec<usize> = (0..=21).collect();
    let pairs: Vec<(usize, usize)> = sizes
        .into_iter()
        .flat_map(|size| shifts.iter().copied().map(move |shift| (size, shift)))
        .collect();

    for (size, shift) in pairs {
        let align = 1usize << shift;
        let l = Layout::from_size_align(size, align).unwrap();
        let class = grid_class(size, align);

        // Start empty so this single free cannot hit magazine capacity.
        heap.dbg_flush_all();
        let p = heap.alloc(l);
        assert!(!p.is_null(), "size={size} align={align}");
        assert_eq!(p.addr() & (align - 1), 0, "size={size} align={align}");
        let kind = heap.dbg_kind_at_tag(p);
        match class {
            Some(class) => {
                assert!(
                    matches!(kind, 0 | 1),
                    "size={size} align={align} kind={kind}"
                );
                assert_eq!(
                    RouteRegistration::class_at_global_address_for_test(p.addr()),
                    Some(u8::try_from(class).expect("class fits in route code")),
                    "issued class: size={size} align={align}"
                );
                let p_base = heap.dbg_segment_base_of_ptr(p);
                let anchor = anchor_ptrs
                    .iter()
                    .copied()
                    .find(|&anchor| heap.dbg_segment_base_of_ptr(anchor) != p_base)
                    .expect("an anchor must be in another segment");

                heap.dbg_flush_all();
                let anchor_base = heap.dbg_segment_base_of_ptr(anchor);
                assert!(heap.dbg_contains_base(anchor_base));
                assert!(heap.dbg_contains_base(anchor_base));
                let route = heap.dbg_p496_route_probe(p.addr());
                assert!(
                    !route.0 && route.2,
                    "size={size} align={align} route={route:?}"
                );

                let parked = heap.dbg_tcache_count(class);
                let before = counters();
                // SAFETY: p is live and freed once with its exact layout.
                unsafe { heap.dealloc(p, l) };
                assert_eq!(
                    heap.dbg_p496_route_probe(p.addr()),
                    route,
                    "bank route changed: size={size} align={align}"
                );
                assert_eq!(delta(before), (1, 0, 0), "size={size} align={align}");
                assert_eq!(heap.dbg_tcache_count(class), parked + 1);
            }
            None => {
                assert_eq!(kind, 2, "size={size} align={align}");
                assert!(!heap.dbg_p496_route_probe(p.addr()).2);
                let lookups_before = {
                    let counts = counters();
                    counts.0 + counts.1
                };
                // SAFETY: p is a live Large allocation with its exact layout.
                unsafe { heap.dealloc(p, l) };
                let lookups_after = {
                    let counts = counters();
                    counts.0 + counts.1
                };
                assert_eq!(
                    lookups_after - lookups_before,
                    1,
                    "Large free must perform one canonical lookup: size={size} align={align}"
                );
                assert!(
                    !heap.dbg_segment_registered_for(p),
                    "Large block survived its free: size={size} align={align}"
                );
            }
        }
    }

    release(heap, anchor_ptrs, 16384);
}

/// Frees alternating over several segments, then last-in-first-out reissue.
/// Red if the lane is not the bank lane (a second-chance count, or a memo or
/// `own_cache` write), if the bank returns another segment's root, or if
/// `register` filled the slot with the pair encoding.
#[test]
fn alternating_frees_take_the_bank_lane_and_reissue_lifo() {
    // Blocks per segment freed stay within the class's magazine: 16 slots at
    // 4 KiB, 4 at 16 KiB (the smaller run for Miri).
    let (size, segments, per) = if cfg!(miri) {
        (16384, 2, 2)
    } else {
        (4096, 3, 4)
    };
    let _guard = serial();
    let mut lease = lease();
    let heap = lease.core();
    // One spare segment natively.
    let by_base = spread(heap, size, segments + usize::from(!cfg!(miri)), per);
    // A segment whose slot a later one took (bases 1024 segments apart) is left out.
    let chosen: Vec<usize> = by_base
        .iter()
        .filter(|(_, v)| v.len() >= per && heap.dbg_p496_route_probe(v[0].addr()).2)
        .map(|(base, _)| *base)
        .take(segments)
        .collect();
    assert_eq!(chosen.len(), segments, "too few segments are in the bank");
    heap.dbg_flush_all();

    // Round-robin over the chosen segments.
    let freed: Vec<*mut u8> = (0..per * segments)
        .map(|i| by_base[&chosen[i % segments]][i / segments])
        .collect();
    let mut not_in_memo = 0;
    let before = counters();
    for &p in &freed {
        let route = heap.dbg_p496_route_probe(p.addr());
        // SAFETY: live, freed once with its layout.
        unsafe { heap.dealloc(p, layout(size)) };
        assert_eq!(
            heap.dbg_p496_route_probe(p.addr()),
            route,
            "the bank lane writes neither the memo nor own_cache"
        );
        not_in_memo += usize::from(!route.0);
    }
    assert!(not_in_memo > 0, "no free could tell the lanes apart");
    assert_eq!(delta(before), (freed.len() as u64, 0, 0));
    for &p in freed.iter().rev() {
        assert_eq!(heap.alloc(layout(size)), p, "LIFO reissue");
    }
    release(heap, by_base.into_values().flatten(), size);
}

/// The block pushed by the lane is rebuilt from the bank's root, so a freed
/// pointer that carries only an address is reissued as a usable one. Red (under
/// Miri strict provenance) if the lane parks the caller's pointer or forges the
/// root from an integer.
#[test]
fn address_only_pointer_is_reissued_with_the_bank_roots_provenance() {
    let _guard = serial();
    let mut lease = lease();
    let heap = lease.core();
    let p = heap.alloc(layout(64));
    assert!(!p.is_null());
    heap.dbg_flush_all();
    let route = heap.dbg_p496_route_probe(p.addr());
    assert!(route.2);
    let address_only = core::ptr::without_provenance_mut::<u8>(p.addr());
    // SAFETY: the address of a live block, freed once with its layout; the lane
    // reads only the address of the caller's pointer.
    unsafe { heap.dealloc(address_only, layout(64)) };
    assert_eq!(heap.dbg_p496_route_probe(p.addr()), route);
    let q = heap.alloc(layout(64));
    assert_eq!(q.addr(), p.addr());
    // SAFETY: a live 64-byte block of this heap.
    unsafe {
        q.write(0xA5);
        assert_eq!(q.read(), 0xA5);
    }
    release(heap, [q], 64);
}

/// Null has key 0: an empty slot holds null, which must not match it. Red (a
/// read through a garbage root) if the compare strips the low bits instead of
/// matching `key | (SEGMENT - 1)`.
#[test]
fn null_is_left_to_the_chain() {
    let _guard = serial();
    let mut lease = lease();
    let heap = lease.core();
    let parked = heap.dbg_tcache_count(0);
    let hits = counters().0;
    let foreign = AllocCore::dbg_foreign_or_unroutable_frees();
    // SAFETY: null is always a safe no-op.
    unsafe { heap.dealloc(core::ptr::null_mut(), layout(16)) };
    assert_eq!(heap.dbg_tcache_count(0), parked);
    assert_eq!(counters().0, hits, "null must not be accepted");
    assert_eq!(AllocCore::dbg_foreign_or_unroutable_frees(), foreign);
}

/// A block of another allocator misses the bank and reaches the foreign path
/// exactly once. Red if a miss drops the free, enters the magazine, or runs the
/// chain twice.
#[test]
fn foreign_block_reaches_the_foreign_path_once() {
    let _guard = serial();
    let mut lease = lease();
    let heap = lease.core();
    // SAFETY: nonzero size.
    let p = unsafe { System.alloc(layout(16)) };
    assert!(!p.is_null());
    let parked = heap.dbg_tcache_count(0);
    let hits = counters().0;
    let foreign = AllocCore::dbg_foreign_or_unroutable_frees();
    // SAFETY: a live block of another allocator; the chain classifies it as
    // unroutable and does not touch it.
    unsafe { heap.dealloc(p, layout(16)) };
    assert_eq!(AllocCore::dbg_foreign_or_unroutable_frees(), foreign + 1);
    assert_eq!(heap.dbg_tcache_count(0), parked);
    assert_eq!(counters().0, hits);
    // SAFETY: the System block was not consumed above.
    unsafe { System.dealloc(p, layout(16)) };
}

/// Two segments 1024 apart share a slot; addresses that far apart cannot be
/// forced from the OS, so the table is driven directly (`SegmentHashHarness`,
/// its own backing store). Red if the lookup ignores the address above the slot
/// index, if evicting the older segment removes the newer one, if removal leaves
/// the slot set, or if the returned root is not the stored pointer.
#[test]
fn one_slot_two_segments_and_removal() {
    let _guard = serial();
    let mut table = SegmentHashHarness::new();
    let segment = Layout::from_size_align(SEGMENT, SEGMENT).unwrap();
    // SAFETY: nonzero size.
    let a = unsafe { std::alloc::alloc(segment) };
    assert!(!a.is_null());
    // Same slot, never dereferenced.
    let b = a.wrapping_add(1024 * SEGMENT);

    assert_eq!(table.lane_lookup(0), None, "empty slot and null key");
    assert_eq!(table.lane_lookup(a.addr()), None);
    table.bank_fill_for_test(a);
    let root = table.lane_lookup(a.addr()).expect("filled slot");
    assert_eq!(root, a);
    // SAFETY: `root` is the live allocation behind `a`.
    unsafe {
        root.add(SEGMENT - 1).write(7);
        assert_eq!(a.add(SEGMENT - 1).read(), 7);
    }
    assert_eq!(table.lane_lookup(b.addr()), None);

    table.bank_fill_for_test(b);
    assert_eq!(table.lane_lookup(b.addr()), Some(b));
    assert_eq!(table.lane_lookup(a.addr()), None, "replaced");
    table.remove(a);
    assert_eq!(table.lane_lookup(b.addr()), Some(b));
    table.remove(b);
    assert_eq!(table.lane_lookup(b.addr()), None);

    // A root whose slot index is 0 still does not match key 0.
    let zero_slot = core::ptr::without_provenance_mut::<u8>(1024 * SEGMENT);
    table.bank_fill_for_test(zero_slot);
    assert_eq!(table.lane_lookup(0), None);
    assert_eq!(table.lane_lookup(zero_slot.addr()), Some(zero_slot));
    // SAFETY: allocated above with this layout.
    unsafe { std::alloc::dealloc(a, segment) };
}

/// Release empties the slot, and memory served afterwards is accepted through
/// the fresh entry. Red if `unregister`/`recycle` leave a compact slot behind
/// (the released address stays a bank hit).
#[cfg(feature = "alloc-decommit")]
#[cfg_attr(miri, ignore)]
#[test]
fn released_segments_leave_no_bank_entry() {
    use sefer_alloc::{LargeCacheConfig, SmallSegmentPoolConfig};
    const SIZE: usize = 16384;
    let _guard = serial();
    // No pool: an emptied segment is released at once. A recycled slot keeps its
    // first configuration, so hold leases until one reports the empty pool.
    let mut held = Vec::new();
    let mut lease = loop {
        let config = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
            .pool(SmallSegmentPoolConfig::new().pool_segments(0));
        let mut candidate = HeapRegistry::dbg_claim_lease_with_config(config).expect("claim heap");
        if candidate.core().dbg_pool_cap() == 0 {
            break candidate;
        }
        held.push(candidate);
        assert!(held.len() < 64, "no heap with the pool disabled");
    };
    let heap = lease.core();
    let by_base = spread(heap, SIZE, 6, 1);
    let firsts: Vec<*mut u8> = by_base.values().map(|v| v[0]).collect();
    let cached = firsts
        .iter()
        .filter(|p| heap.dbg_p496_route_probe(p.addr()).2)
        .count();
    assert!(cached >= 5, "only {cached} segments are in the bank");

    let released = AllocCore::dbg_segments_released_total();
    release(heap, by_base.into_values().flatten(), SIZE);
    heap.dbg_flush_all();
    assert!(AllocCore::dbg_segments_released_total() > released);
    let gone: Vec<usize> = firsts
        .iter()
        .filter(|&&p| !heap.dbg_segment_registered_for(p))
        .map(|p| p.addr())
        .collect();
    assert!(!gone.is_empty(), "no segment was released");
    for addr in gone {
        assert!(!heap.dbg_p496_route_probe(addr).2, "stale bank entry");
    }

    // Serve again (the OS may hand the same addresses back).
    let again = spread(heap, SIZE, 6, 1);
    heap.dbg_flush_all();
    let targets: Vec<*mut u8> = again
        .values()
        .map(|v| v[0])
        .filter(|p| heap.dbg_p496_route_probe(p.addr()).2)
        .take(4)
        .collect();
    assert!(!targets.is_empty());
    let before = counters();
    release(heap, targets.iter().copied(), SIZE);
    assert_eq!(delta(before), (targets.len() as u64, 0, 0));
    for &p in targets.iter().rev() {
        assert_eq!(heap.alloc(layout(SIZE)), p);
    }
    release(heap, again.into_values().flatten(), SIZE);
}

const SMALL_END: usize = SegmentLayout::SMALL_META_END;
const FIRST_END: usize = SegmentLayout::PRIMORDIAL_META_END;

/// The lookup accepts exactly the payload of a banked Small segment. Red if the
/// window starts in the metadata, ends early or late, matches an empty slot or a
/// segment 1024 apart, or survives removal.
#[test]
fn small_payload_edges() {
    let _guard = serial();
    let mut table = SegmentHashHarness::new();
    let segment = Layout::from_size_align(SEGMENT, SEGMENT).unwrap();
    // SAFETY: nonzero size.
    let a = unsafe { std::alloc::alloc(segment) };
    assert!(!a.is_null());
    let base = a.addr();
    let first = base + SMALL_END;

    for addr in [0, base, first, base + SEGMENT - 1] {
        assert_eq!(table.lane_payload(addr), None, "empty slot, {addr:#x}");
    }
    table.bank_fill_for_test(a);
    let payload = Some(a.wrapping_add(SMALL_END));
    assert_eq!(table.lane_payload(first - 1), None, "last metadata byte");
    assert_eq!(table.lane_payload(base), None);
    assert_eq!(table.lane_payload(first), payload);
    assert_eq!(table.lane_payload(base + SEGMENT - 1), payload);
    assert_eq!(table.lane_payload(base + SEGMENT), None, "next segment");
    assert_eq!(table.lane_payload(first + SEGMENT), None);
    assert_eq!(table.lane_payload(first + 1024 * SEGMENT), None);
    assert_eq!(table.lane_payload(0), None);
    table.remove(a);
    for addr in [first, base + SEGMENT - 1] {
        assert_eq!(table.lane_payload(addr), None, "left the table");
    }
    // SAFETY: allocated above with this layout.
    unsafe { std::alloc::dealloc(a, segment) };
}

/// The primordial slot is written by the bootstrap with its own, longer metadata
/// area. Red if it holds the Small payload start.
#[test]
fn primordial_payload_edges() {
    const { assert!(SMALL_END < FIRST_END) };
    let _guard = serial();
    let mut held = Vec::new();
    let mut lease = loop {
        let mut candidate = lease();
        if candidate.core().dbg_table_count() == 1 {
            break candidate;
        }
        held.push(candidate);
        assert!(held.len() < 64, "no heap with only its primordial segment");
    };
    let heap = lease.core();
    let p = heap.alloc(layout(64));
    assert!(!p.is_null());
    assert_eq!(heap.dbg_kind_at_tag(p), 0, "must exercise Primordial");
    let base = base_of(p);
    let first = base + FIRST_END;
    assert_eq!(heap.dbg_own_bank_payload(base + SMALL_END), None);
    assert_eq!(heap.dbg_own_bank_payload(first - 1), None);
    assert_eq!(heap.dbg_own_bank_payload(first), Some(first));
    assert_eq!(
        heap.dbg_own_bank_payload(base + SEGMENT - 1),
        Some(first),
        "last payload byte"
    );
    assert_eq!(heap.dbg_own_bank_payload(base + SEGMENT), None);
    assert_eq!(heap.dbg_own_bank_payload(0), None);
    release(heap, [p], 64);
}

#[cfg(all(feature = "alloc-xthread", not(miri)))]
static T723_REMOTE_ALLOC: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::new(CachedPayloadDecommit::Keep);

#[cfg(all(feature = "alloc-xthread", not(miri)))]
/// Mutant: drop a foreign-thread free instead of preserving it for owner recovery.
#[test]
fn task723_mutant_overaligned_remote_free_recovers_every_address() {
    use std::collections::HashSet;
    use std::sync::mpsc;
    use std::thread;
    const COUNT: usize = 12;
    const RECOVERY_LIMIT: usize = COUNT * 32 + 1024;
    let _guard = serial();
    let l = Layout::from_size_align(64, 64).unwrap();
    let (published_tx, published_rx) = mpsc::channel::<Vec<usize>>();
    let (freed_tx, freed_rx) = mpsc::channel::<()>();
    let owner = thread::spawn(move || {
        let mut targets = HashSet::with_capacity(COUNT);
        let mut addresses = Vec::with_capacity(COUNT);
        for _ in 0..COUNT {
            // SAFETY: nonzero layout; each block remains live until transfer.
            let p = unsafe { T723_REMOTE_ALLOC.alloc(l) };
            assert!(!p.is_null());
            let (slot, cell) = tls_heap::dbg_slot_and_cell();
            assert!(cell > 1, "no heap bound");
            assert_eq!(
                slot,
                if cfg!(all(windows, target_arch = "x86_64")) {
                    cell
                } else {
                    0
                }
            );
            assert_eq!(p.addr() & (l.align() - 1), 0);
            assert!(targets.insert(p.addr()));
            addresses.push(p.expose_provenance());
        }
        published_tx.send(addresses).expect("publish allocations");
        freed_rx.recv().expect("remote frees completed");
        let mut seen = HashSet::with_capacity(RECOVERY_LIMIT);
        let mut recovered = HashSet::with_capacity(COUNT);
        let mut live = Vec::with_capacity(RECOVERY_LIMIT);
        for _ in 0..RECOVERY_LIMIT {
            // SAFETY: nonzero layout; keep result live through uniqueness check.
            let p = unsafe { T723_REMOTE_ALLOC.alloc(l) };
            assert!(!p.is_null());
            assert!(seen.insert(p.addr()));
            if targets.contains(&p.addr()) {
                assert!(recovered.insert(p.addr()));
            }
            live.push(p);
            if recovered.len() == COUNT {
                break;
            }
        }
        assert_eq!(recovered, targets);
        for p in live {
            // SAFETY: every result is live with l.
            unsafe { T723_REMOTE_ALLOC.dealloc(p, l) };
        }
    });
    let addresses = published_rx.recv().expect("owner allocations published");
    let freer = thread::spawn(move || {
        // SAFETY: nonzero layout; local remains live through remote frees.
        let local = unsafe { T723_REMOTE_ALLOC.alloc(l) };
        assert!(!local.is_null());
        let (slot, cell) = tls_heap::dbg_slot_and_cell();
        assert!(cell > 1, "remote thread has no heap bound");
        assert_eq!(
            slot,
            if cfg!(all(windows, target_arch = "x86_64")) {
                cell
            } else {
                0
            }
        );
        for address in addresses {
            let p = core::ptr::with_exposed_provenance_mut(address);
            // SAFETY: transferred live allocation is freed once.
            unsafe { T723_REMOTE_ALLOC.dealloc(p, l) };
        }
        // SAFETY: local is live with l.
        unsafe { T723_REMOTE_ALLOC.dealloc(local, l) };
        freed_tx.send(()).expect("notify owner");
    });
    freer.join().expect("remote freer panicked");
    owner.join().expect("owner panicked");
}

#[cfg(not(miri))]
/// Mutant: lose accepted frees on full-magazine overflow.
#[test]
fn task723_mutant_overaligned_full_magazine_burst_recovers_every_address() {
    use std::collections::HashSet;
    const COUNT: usize = 260;
    const RECOVERY_LIMIT: usize = COUNT * 32 + 1024;
    let _guard = serial();
    let mut lease = lease();
    let heap = lease.core();
    let l = Layout::from_size_align(64, 64).unwrap();
    let mut targets = HashSet::with_capacity(COUNT);
    let mut first = Vec::with_capacity(COUNT);
    for _ in 0..COUNT {
        let p = heap.alloc(l);
        assert!(!p.is_null());
        assert_eq!(p.addr() & (l.align() - 1), 0);
        assert!(targets.insert(p.addr()));
        first.push(p);
    }
    for p in first {
        // SAFETY: live allocation, freed exactly once with l.
        unsafe { heap.dealloc(p, l) };
    }
    let mut seen = HashSet::with_capacity(RECOVERY_LIMIT);
    let mut recovered = HashSet::with_capacity(COUNT);
    let mut live = Vec::with_capacity(RECOVERY_LIMIT);
    for _ in 0..RECOVERY_LIMIT {
        let p = heap.alloc(l);
        assert!(!p.is_null());
        assert_eq!(p.addr() & (l.align() - 1), 0);
        assert!(seen.insert(p.addr()));
        if targets.contains(&p.addr()) {
            assert!(recovered.insert(p.addr()));
        }
        live.push(p);
        if recovered.len() == COUNT {
            break;
        }
    }
    assert_eq!(recovered, targets);
    for p in live {
        // SAFETY: every result is live with l.
        unsafe { heap.dealloc(p, l) };
    }
}
