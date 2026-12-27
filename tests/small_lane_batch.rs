//! `small-lane-batch`: grouped free-list links, the deeper magazine and zeroed
//! allocation after recycling. `hardened` compiles the whole bundle out.
//!
//! Activation oracle: `AllocCore::dbg_free_group_counts` reports
//! `(group heads written, blocks the drain issued from group words)`.

#![cfg(all(
    feature = "small-lane-batch",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "hardened")
))]

use std::alloc::Layout;
use std::collections::BTreeMap;
use std::io::Write;
use std::sync::{Mutex, MutexGuard};

use proptest::prelude::*;
use sefer_alloc::alloc_core::AllocCore;
use sefer_alloc::registry::{bootstrap, HeapCore, HeapLease, HeapRegistry};
use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig};

/// The group counters are process-wide and the cases below compare deltas.
static SERIAL: Mutex<()> = Mutex::new(());

fn serial() -> MutexGuard<'static, ()> {
    let guard = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let _ = bootstrap::ensure();
    guard
}

/// A heap without the depot overflow, so full magazines reach the free lists.
/// One config for the whole binary: a slot keeps its first one.
fn lease() -> HeapLease {
    let config = LargeCacheConfig::new(CachedPayloadDecommit::Keep).depot_budget_bytes(0);
    HeapRegistry::dbg_claim_lease_with_config(config).expect("claim heap")
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 8).unwrap()
}

fn core() -> AllocCore {
    AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial reservation")
}

/// `n` live blocks of `size` bytes, carved in one batch.
fn carve(ac: &mut AllocCore, size: usize, n: usize) -> (usize, Vec<*mut u8>) {
    let c = ac.dbg_layout_class_for(layout(size)).expect("small class");
    let mut blocks = vec![core::ptr::null_mut(); n];
    assert_eq!(ac.dbg_carve_batch(c, &mut blocks), n);
    (c, blocks)
}

/// The count in the low bits of a free block's link word.
fn link_tag(p: *mut u8) -> usize {
    // SAFETY: `p` is a free block on a list of a live core; its link word is
    // initialised and `p` keeps the segment provenance it was issued with.
    unsafe { p.cast::<*mut u8>().read() }.addr() & 15
}

/// `n` blocks, every second one of `blocks` (which holds at least `2 * n - 1`
/// adjacent ones): a run that is not contiguous, so a flush groups it.
fn every_other(blocks: &[*mut u8], n: usize) -> Vec<*mut u8> {
    blocks.iter().copied().step_by(2).take(n).collect()
}

/// `blocks` with every other one first: freed in this order, the batches of the
/// magazine's half flushes are spaced in memory and therefore grouped.
fn spread(blocks: &[*mut u8]) -> Vec<*mut u8> {
    let odd = blocks.iter().skip(1).step_by(2);
    blocks.iter().step_by(2).chain(odd).copied().collect()
}

/// The groups a flush of `n` blocks of `size` bytes forms when they are not one
/// contiguous run, by the documented format:
/// `(index of the head in the run, blocks its words name)`.
fn expected_groups(n: usize, size: usize) -> Vec<(usize, usize)> {
    let cap = ((size - 8) / 4).min(7) + 1;
    let mut groups = Vec::new();
    let mut hi = if n >= 4 { n } else { 0 };
    while hi >= 2 {
        let m = cap.min(hi);
        groups.push((hi - 1, m - 1));
        hi -= m;
    }
    groups
}

/// Drain up to `want` blocks of class `c` from the segment of `anchor`.
fn drain(ac: &mut AllocCore, anchor: *mut u8, c: usize, want: usize) -> Vec<*mut u8> {
    let mut out = vec![core::ptr::null_mut(); want];
    // SAFETY: `anchor` is a live block of this core, issued with segment-wide
    // permissions; `c` is its class and the list holds only blocks of `c`.
    let got = unsafe { ac.dbg_drain_freelist_batch(anchor, c, &mut out) };
    out.truncate(got);
    out
}

/// Red if a run is not grouped as documented (runs of 1..=3 not at all), if the
/// drain loses, repeats or reorders a block, or if it does not take the group
/// path (the member counter stays put).
#[test]
fn runs_form_the_documented_groups_and_drain_in_lifo_order() {
    let _guard = serial();
    let sizes: &[usize] = if cfg!(miri) {
        &[16, 64]
    } else {
        &[16, 32, 48, 64, 128, 1024, 4096]
    };
    let runs: &[usize] = if cfg!(miri) {
        &[3, 4, 9, 17]
    } else {
        &[1, 2, 3, 4, 5, 8, 9, 16, 17, 32, 33, 64]
    };
    for &size in sizes {
        for &n in runs {
            let mut ac = core();
            let (c, blocks) = carve(&mut ac, size, 2 * n);
            let (anchor, run) = (blocks[0], every_other(&blocks[1..], n));
            assert_eq!(run.len(), n);
            let groups = expected_groups(n, size);
            let before = AllocCore::dbg_free_group_counts();
            // SAFETY: distinct live blocks of class `c` of this core, freed once.
            unsafe { ac.flush_class(c, &run) };
            let sealed = AllocCore::dbg_free_group_counts().0 - before.0;
            assert_eq!(sealed, groups.len() as u64, "size {size}, run {n}");
            for (i, &p) in run.iter().enumerate() {
                let tag = groups.iter().find(|g| g.0 == i).map_or(0, |g| g.1);
                assert_eq!(link_tag(p), tag, "size {size}, run {n}, block {i}");
            }
            let got = drain(&mut ac, anchor, c, n + 2);
            let lifo: Vec<*mut u8> = run.iter().rev().copied().collect();
            assert_eq!(got, lifo, "size {size}, run {n}");
            let served = AllocCore::dbg_free_group_counts().1 - before.1;
            let named: usize = groups.iter().map(|g| g.1).sum();
            assert_eq!(served, named as u64, "size {size}, run {n}");
            assert_eq!(ac.dbg_freelist_head_for(anchor, c), u32::MAX);
        }
    }
}

/// Adjacent blocks, ascending or descending, keep ordinary links; one gap is
/// enough to group the same run. Red if the flush groups a contiguous run (the
/// condition removed or inverted, or one direction only) or skips the run with
/// the gap (inverted, or tolerating a gap).
#[test]
fn only_a_contiguous_run_keeps_ordinary_links() {
    let _guard = serial();
    for size in [16usize, 64] {
        for n in [4usize, 17] {
            for (gap, descending) in [(false, false), (false, true), (true, false), (true, true)] {
                let case = format!("size {size}, run {n}, gap {gap}, descending {descending}");
                let mut ac = core();
                let (c, mut blocks) = carve(&mut ac, size, n + 2);
                assert!(
                    blocks.windows(2).all(|w| w[1].addr() == w[0].addr() + size),
                    "{case}: the carved blocks are not adjacent"
                );
                let anchor = blocks.remove(0);
                // `n` adjacent blocks, or `n - 1` and the one past a hole.
                blocks.remove(if gap { n - 1 } else { n });
                if descending {
                    blocks.reverse();
                }
                let groups = if gap {
                    expected_groups(n, size)
                } else {
                    Vec::new()
                };
                let before = AllocCore::dbg_free_group_counts();
                // SAFETY: distinct live blocks of class `c` of this core, freed once.
                unsafe { ac.flush_class(c, &blocks) };
                let sealed = AllocCore::dbg_free_group_counts().0 - before.0;
                assert_eq!(sealed, groups.len() as u64, "{case}");
                for (i, &p) in blocks.iter().enumerate() {
                    let tag = groups.iter().find(|g| g.0 == i).map_or(0, |g| g.1);
                    assert_eq!(link_tag(p), tag, "{case}, block {i}");
                }
                let got = drain(&mut ac, anchor, c, n + 2);
                let lifo: Vec<*mut u8> = blocks.iter().rev().copied().collect();
                assert_eq!(got, lifo, "{case}");
                let served = AllocCore::dbg_free_group_counts().1 - before.1;
                let named: usize = groups.iter().map(|g| g.1).sum();
                assert_eq!(served, named as u64, "{case}");
                assert_eq!(ac.dbg_freelist_head_for(anchor, c), u32::MAX);
            }
        }
    }
}

/// Two runs (the first onto an empty list, the second onto its head) consumed
/// in pieces that end on heads and inside groups, with single pops in between.
/// Red if a short drain leaves a wrong head, if a pop follows a tagged word, or
/// if stale group words issue a block twice after it was freed again.
#[test]
fn partial_drains_and_pops_never_repeat_a_block() {
    let _guard = serial();
    let mut ac = core();
    let (c, blocks) = carve(&mut ac, 64, 80);
    let anchor = blocks[0];
    let run = every_other(&blocks[1..], 40);
    let (first, second) = run.split_at(12);
    let before = AllocCore::dbg_free_group_counts();
    // SAFETY: distinct live blocks of class `c` of this core, freed once.
    unsafe {
        ac.flush_class(c, first);
        ac.flush_class(c, second);
    }
    let sealed = AllocCore::dbg_free_group_counts().0 - before.0;
    let groups = expected_groups(12, 64).len() + expected_groups(28, 64).len();
    assert_eq!(sealed, groups as u64);
    let expected: Vec<*mut u8> = run.iter().rev().copied().collect();
    let base = anchor.addr() & !(4 * 1024 * 1024 - 1);
    let mut got = Vec::new();
    for want in [1usize, 3, 8, 1, 7, 2, 5, 13] {
        if want == 1 {
            let p = ac.alloc(layout(64));
            assert!(!p.is_null());
            got.push(p);
        } else {
            got.extend(drain(&mut ac, anchor, c, want));
        }
        assert_eq!(got, expected[..got.len()], "after a piece of {want}");
        let head = expected
            .get(got.len())
            .map_or(u32::MAX, |p| (p.addr() - base) as u32);
        assert_eq!(ac.dbg_freelist_head_for(anchor, c), head);
    }
    assert_eq!(got.len(), expected.len());

    // Former group heads are freed one at a time: an ordinary link each.
    for &p in &got {
        // SAFETY: a live block of this core with this layout, freed once.
        unsafe { ac.dealloc(p, layout(64)) };
        assert_eq!(link_tag(p), 0);
    }
    let again = drain(&mut ac, anchor, c, got.len() + 1);
    let lifo: Vec<*mut u8> = got.iter().rev().copied().collect();
    assert_eq!(again, lifo);
}

/// A run with an entry the guards reject keeps ordinary links: grouping it would
/// name the rejected block at a place where it was never linked. Under
/// `misuse-checks` only, the one configuration that rejects without aborting.
#[cfg(feature = "misuse-checks")]
#[test]
fn a_run_with_a_rejected_entry_is_not_grouped() {
    let _guard = serial();
    let mut ac = core();
    let (c, blocks) = carve(&mut ac, 64, 10);
    let anchor = blocks[0];
    // Spaced, so that only the rejected entry keeps the run ungrouped.
    let run = every_other(&blocks[1..], 5);
    // SAFETY: a live block, freed once here.
    unsafe { ac.dealloc(run[1], layout(64)) };
    let before = AllocCore::dbg_free_group_counts();
    // SAFETY: deliberate contract violation: `run[1]` is already free. The
    // `misuse-checks` guard of the flush skips it.
    unsafe { ac.flush_class(c, &run) };
    assert_eq!(AllocCore::dbg_free_group_counts(), before);
    let got = drain(&mut ac, anchor, c, 8);
    let mut addresses: Vec<usize> = got.iter().map(|p| p.addr()).collect();
    addresses.sort_unstable();
    let want: Vec<usize> = run.iter().map(|p| p.addr()).collect();
    assert_eq!(addresses, want);
}

/// Red if the magazine keeps its 16-slot depth, or if classes above a depth
/// boundary get the deeper one.
#[test]
fn the_magazine_holds_128_blocks_up_to_144_bytes_and_64_up_to_1024() {
    let _guard = serial();
    let mut lease = lease();
    let heap = lease.core();
    for size in [16, 64, 144, 192, 1024, 4096] {
        let depth = pinned_depth(size);
        let c = heap.dbg_class_for(layout(size)).expect("small class");
        assert_eq!(heap.dbg_free_park_cap(c), Some(depth), "size {size}");
        // A refill takes at most one exchange of 64.
        assert_eq!(heap.dbg_refill_n_for_class(c), depth.min(64), "size {size}");
    }
    let c = heap.dbg_class_for(layout(16)).expect("small class");
    let depth = heap.dbg_free_park_cap(c).expect("small class");
    let held: Vec<*mut u8> = (0..depth).map(|_| heap.alloc(layout(16))).collect();
    heap.dbg_flush_all();
    for &p in &held {
        // SAFETY: a live block of this heap, freed once.
        unsafe { heap.dealloc(p, layout(16)) };
    }
    assert_eq!(usize::from(heap.dbg_tcache_count(c)), depth);
    let again: Vec<*mut u8> = (0..depth).map(|_| heap.alloc(layout(16))).collect();
    let lifo: Vec<*mut u8> = held.iter().rev().copied().collect();
    assert_eq!(again, lifo);
    assert_eq!(heap.dbg_tcache_count(c), 0);
    release(heap, &again, 16);
}

/// The shared fallback heap is written in place under this feature. Under Miri
/// this is also what reads every field that write has to initialise.
#[test]
fn the_fallback_heap_is_built_in_place_and_serves() {
    let _guard = serial();
    let served = HeapCore::dbg_with_fallback_for_test(|heap| {
        let c = heap.dbg_class_for(layout(64)).expect("small class");
        assert_eq!(heap.dbg_free_park_cap(c), Some(pinned_depth(64)));
        assert_eq!(heap.dbg_tcache_count(c), 0);
        let held: Vec<*mut u8> = (0..130).map(|_| heap.alloc(layout(64))).collect();
        assert!(held.iter().all(|p| !p.is_null()));
        release(heap, &held, 64);
        heap.dbg_flush_all();
    });
    assert!(served.is_some());
}

/// Magazine depth of the `size` class.
fn pinned_depth(size: usize) -> usize {
    match size {
        ..=144 => 128,
        145..=1024 => 64,
        _ => 16,
    }
}

fn release(heap: &mut HeapCore, blocks: &[*mut u8], size: usize) {
    for &p in blocks {
        // SAFETY: a live block of this heap with this size, freed once.
        unsafe { heap.dealloc(p, layout(size)) };
    }
}

/// The heap's own free path (half flush of a full magazine) forms groups and its
/// own refill consumes them.
#[test]
fn the_heap_free_and_refill_paths_use_groups() {
    let _guard = serial();
    let mut lease = lease();
    let heap = lease.core();
    let held: Vec<*mut u8> = (0..400).map(|_| heap.alloc(layout(64))).collect();
    let before = AllocCore::dbg_free_group_counts();
    release(heap, &spread(&held), 64);
    assert!(AllocCore::dbg_free_group_counts().0 > before.0, "no group");
    let again: Vec<*mut u8> = (0..400).map(|_| heap.alloc(layout(64))).collect();
    assert!(
        AllocCore::dbg_free_group_counts().1 > before.1,
        "no group was consumed"
    );
    let mut addresses: Vec<usize> = again.iter().map(|p| p.addr()).collect();
    addresses.sort_unstable();
    addresses.dedup();
    assert_eq!(addresses.len(), again.len(), "a block was issued twice");
    release(heap, &again, 64);
    heap.dbg_flush_all();
}

/// `size` zero bytes at `p`, then dirtied for the next round.
fn check_zero_then_dirty(p: *mut u8, size: usize) {
    assert!(!p.is_null());
    // SAFETY: a live block of `size` bytes, initialised by `alloc_zeroed`.
    let bytes = unsafe { core::slice::from_raw_parts(p, size) };
    assert!(bytes.iter().all(|&b| b == 0), "block {p:p} is not zeroed");
    // SAFETY: the same live block.
    unsafe { p.write_bytes(0xA5, size) };
}

/// Zeroed allocation while virgin and dirty blocks share a magazine, across half
/// flushes and after recycling through grouped lists. Red if a virgin bit above
/// 15 is lost track of by the pop or by the half-flush shift, or if a block with
/// group words in its body is taken for a virgin one.
#[test]
fn zeroed_allocation_after_recycling_is_zero() {
    const SIZE: usize = 240;
    let _guard = serial();
    let mut lease = lease();
    let heap = lease.core();
    let mut held = Vec::new();
    let first = heap.alloc_zeroed(layout(SIZE));
    check_zero_then_dirty(first, SIZE);
    held.push(first);
    #[cfg(feature = "virgin-zero-skip")]
    if !cfg!(miri) {
        let c = heap.dbg_class_for(layout(SIZE)).expect("small class");
        assert_ne!(
            heap.dbg_tcache_virgin_mask(c) >> 16,
            0,
            "the first refill of an unused class is virgin above slot 15"
        );
    }
    // Empty the first refill, then start a second virgin one.
    while held.len() < 65 {
        let p = heap.alloc_zeroed(layout(SIZE));
        check_zero_then_dirty(p, SIZE);
        held.push(p);
    }
    // Dirty blocks over virgin ones: several half flushes.
    let before = AllocCore::dbg_free_group_counts();
    release(heap, &spread(&held), SIZE);
    held.clear();
    for _ in 0..3 {
        for _ in 0..200 {
            let p = heap.alloc_zeroed(layout(SIZE));
            check_zero_then_dirty(p, SIZE);
            held.push(p);
        }
        release(heap, &spread(&held), SIZE);
        held.clear();
        heap.dbg_flush_all();
    }
    let after = AllocCore::dbg_free_group_counts();
    assert!(after.0 > before.0, "no group was written into a body");
    assert!(after.1 > before.1, "no grouped block was reissued");
}

#[cfg(not(miri))]
const CASES: u32 = 64;
#[cfg(miri)]
const CASES: u32 = 2;

/// Upper bound (exclusive) on the steps of one case; Miri time grows with the live set.
const STEPS: usize = if cfg!(miri) { 5 } else { 16 };

const SIZES: [usize; 6] = [16, 32, 64, 256, 1024, 4096];

fn assert_filled(p: *mut u8, size: usize, fill: u8) {
    // SAFETY: a live block of `size` bytes, wholly written with `fill`.
    let bytes = unsafe { core::slice::from_raw_parts(p, size) };
    // One slice comparison: a per-byte loop took Miri up to 42 minutes.
    assert!(bytes == vec![fill; size], "live block {p:p} changed");
}

proptest! {
    #![proptest_config(ProptestConfig {
        cases: CASES,
        failure_persistence: None,
        ..ProptestConfig::default()
    })]

    /// Live blocks never overlap and are never written by the allocator.
    #[test]
    fn mixed_alloc_free_never_overlaps(
        ops in proptest::collection::vec((0..SIZES.len(), 1usize..100, any::<u64>()), 1..STEPS),
    ) {
        let _guard = serial();
        let mut lease = lease();
        let heap = lease.core();
        // address -> (pointer, size, fill byte)
        let mut live = BTreeMap::<usize, (*mut u8, usize, u8)>::new();
        for (step, (class, count, mut seed)) in ops.into_iter().enumerate() {
            let size = SIZES[class];
            let fill = step as u8 + 1;
            for _ in 0..count {
                let p = heap.alloc(layout(size));
                prop_assert!(!p.is_null());
                let at = p.addr();
                if let Some((&start, &(_, len, _))) = live.range(..=at).next_back() {
                    prop_assert!(start + len <= at, "overlaps the block below");
                }
                if let Some((&start, _)) = live.range(at..).next() {
                    prop_assert!(at + size <= start, "overlaps the block above");
                }
                // SAFETY: a live block of `size` bytes.
                unsafe { p.write_bytes(fill, size) };
                live.insert(at, (p, size, fill));
            }
            let keys: Vec<usize> = live.keys().copied().collect();
            for key in keys {
                seed ^= seed << 13;
                seed ^= seed >> 7;
                seed ^= seed << 17;
                if seed & 3 != 0 {
                    let (p, len, byte) = live.remove(&key).expect("live key");
                    assert_filled(p, len, byte);
                    // SAFETY: a live block of this heap with this size, freed once.
                    unsafe { heap.dealloc(p, layout(len)) };
                }
            }
            if seed & 16 != 0 {
                heap.dbg_flush_all();
            }
        }
        for (p, len, byte) in live.into_values() {
            assert_filled(p, len, byte);
            // SAFETY: as above.
            unsafe { heap.dealloc(p, layout(len)) };
        }
        heap.dbg_flush_all();
    }
}

const CASE_VAR: &str = "SEFER_SMALL_LANE_BATCH_CASE";

/// Builds one group of 64-byte blocks, damages the field `case` names, drains.
#[test]
fn corrupted_group_child() {
    let Ok(case) = std::env::var(CASE_VAR) else {
        return;
    };
    let mut ac = core();
    let (c, blocks) = carve(&mut ac, 64, 16);
    let (anchor, run) = (blocks[0], every_other(&blocks[1..], 8));
    // SAFETY: distinct live blocks of class `c` of this core, freed once.
    unsafe { ac.flush_class(c, &run) };
    let head = run[7];
    assert_eq!(link_tag(head), 7);
    let base = anchor.addr() & !(4 * 1024 * 1024 - 1);
    // Offset of `g2`, the first block named by a word.
    let g2 = (run[5].addr() - base) as u32;
    // SAFETY: deliberate corruption of a free block of this exclusively owned
    // core, through the pointer it was issued with: the link word and the first
    // group word lie inside the 64-byte block.
    unsafe {
        let link = head.cast::<*mut u8>().read();
        let word = head.add(8).cast::<u32>();
        assert_eq!(word.read(), g2);
        match case.as_str() {
            "healthy" => {}
            "count" => head.cast::<*mut u8>().write(link.map_addr(|a| a | 15)),
            "metadata_offset" => word.write(0),
            "far_offset" => word.write(0xFFFF_FFF0),
            "misaligned_offset" => word.write(g2 + 8),
            other => panic!("unknown case {other}"),
        }
    }
    println!("ARMED");
    std::io::stdout().flush().unwrap();
    let got = drain(&mut ac, anchor, c, 8);
    println!("SURVIVED {}", got.len());
}

/// A bad count or offset aborts before any block of the group is followed.
#[test]
#[cfg_attr(miri, ignore)]
fn corrupted_group_fields_are_fatal() {
    for case in [
        "healthy",
        "count",
        "metadata_offset",
        "far_offset",
        "misaligned_offset",
    ] {
        let output = std::process::Command::new(std::env::current_exe().unwrap())
            .args(["--exact", "corrupted_group_child", "--nocapture"])
            .env(CASE_VAR, case)
            .output()
            .unwrap();
        let stdout = String::from_utf8_lossy(&output.stdout);
        let stderr = String::from_utf8_lossy(&output.stderr);
        assert!(stdout.contains("ARMED"), "{case}: {stdout} {stderr}");
        let healthy = case == "healthy";
        assert_eq!(
            output.status.success(),
            healthy,
            "{case}: {stdout} {stderr}"
        );
        assert_eq!(stdout.contains("SURVIVED 8"), healthy, "{case}: {stdout}");
        if !healthy {
            assert_ne!(output.status.code(), Some(101), "{case}: {stderr}");
            assert!(stderr.contains("node: free-list"), "{case}: {stderr}");
        }
    }
}

// ── Task #692: a growing `realloc`'s move leg must not answer its one-block
// need with the deep refill of the destination class. With an EMPTY magazine
// it refills exactly one block; with resident blocks it pops one as before.
// The oracle is the MAG state-byte write counter: a refill of `n` blocks
// writes `n`, a magazine hit writes none. ──────────────────────────

/// The refill depth a magazine miss of `c` parks
/// (`dbg_refill_n_for_class` is the exact expression `alloc` evaluates).
fn refill_n(heap: &mut HeapCore, c: usize) -> usize {
    heap.dbg_refill_n_for_class(c)
}

/// Red without the fix: the move leg refilled the fresh destination class
/// (MAG delta == `refill_n`, `refill_n - 1` blocks parked). Green with it:
/// one block refilled, nothing parked, the moved prefix
/// intact, and a plain miss of another untouched class still refills deep
/// (the bundle itself is unchanged).
#[test]
fn realloc_move_leg_into_a_fresh_class_carves_one_block() {
    let _guard = serial();
    let _ = bootstrap::ensure();
    let mut lease = lease();
    let heap = lease.core();
    heap.dbg_flush_all();

    let old_layout = layout(64);
    let new_layout = layout(256);
    let new_c = heap
        .dbg_class_for(new_layout)
        .expect("256 B is a magazine class");
    // Both classes of this grow sit in the bundle's deep tiers.
    assert_eq!(refill_n(heap, new_c), 64, "256 B refill depth");

    // Warm only the source class; the destination class stays untouched.
    let p = {
        let p = heap.alloc(old_layout);
        assert!(!p.is_null(), "source alloc returned null");
        p
    };
    // SAFETY: `p` is a live block of this heap, `old_layout.size()` bytes.
    unsafe { p.write_bytes(0xA5, old_layout.size()) };
    assert_eq!(
        usize::from(heap.dbg_tcache_count(new_c)),
        0,
        "the destination class must be untouched"
    );

    let mag_before = HeapCore::dbg_s1_mag_byte_writes();
    // SAFETY: `p` is a live allocation of `old_layout` from this heap.
    let q = unsafe { heap.realloc(p, old_layout, 256) };
    assert!(!q.is_null(), "realloc to a fresh class returned null");

    // A deep refill commits `refill_n` MAG state bytes; the move leg's
    // refill commits one, the block it hands out.
    assert_eq!(
        HeapCore::dbg_s1_mag_byte_writes() - mag_before,
        1,
        "the move leg must refill one block, not the depth of the class"
    );
    assert_eq!(
        usize::from(heap.dbg_tcache_count(new_c)),
        0,
        "the destination magazine must stay empty (nothing parked)"
    );
    // SAFETY: `q` is the live grown block; the moved prefix is read once.
    let prefix = unsafe { core::slice::from_raw_parts(q, old_layout.size()) };
    assert!(
        prefix.iter().all(|&b| b == 0xA5),
        "the realloc lost the moved prefix"
    );

    // Guard the bundle, not just the bypass: a plain miss of another
    // untouched class still takes the deep refill.
    let other_layout = layout(512);
    let other_c = heap
        .dbg_class_for(other_layout)
        .expect("512 B is a magazine class");
    let mag_before = HeapCore::dbg_s1_mag_byte_writes();
    let r = heap.alloc(other_layout);
    assert!(!r.is_null(), "plain alloc returned null");
    assert_eq!(
        HeapCore::dbg_s1_mag_byte_writes() - mag_before,
        refill_n(heap, other_c) as u64,
        "a plain miss must still take the deep refill"
    );

    // SAFETY: live blocks of this heap, dropped once each.
    unsafe {
        heap.dealloc(q, new_layout);
        heap.dealloc(r, other_layout);
    }
}

/// The boundary of the route: with a WARM destination magazine the move leg
/// still pops a resident block (no refill, no MAG bytes, the resident count
/// drops by one). This holds with and without the fix; it pins that the
/// one-block refill fires only for the empty shape.
#[test]
fn realloc_move_leg_pops_a_warm_destination_magazine() {
    let _guard = serial();
    let _ = bootstrap::ensure();
    let mut lease = lease();
    let heap = lease.core();
    heap.dbg_flush_all();

    let old_layout = layout(64);
    let new_layout = layout(256);
    let new_c = heap
        .dbg_class_for(new_layout)
        .expect("256 B is a magazine class");

    // Warm the destination class: one alloc refills it and pops one block.
    let warm = heap.alloc(new_layout);
    assert!(!warm.is_null(), "warm-up alloc returned null");
    let resident = usize::from(heap.dbg_tcache_count(new_c));
    assert!(resident > 0, "the warm-up refill left nothing resident");

    let p = heap.alloc(old_layout);
    assert!(!p.is_null(), "source alloc returned null");

    let mag_before = HeapCore::dbg_s1_mag_byte_writes();
    // SAFETY: `p` is a live allocation of `old_layout` from this heap.
    let q = unsafe { heap.realloc(p, old_layout, 256) };
    assert!(!q.is_null(), "realloc to a warm class returned null");
    assert_eq!(
        HeapCore::dbg_s1_mag_byte_writes() - mag_before,
        0,
        "a magazine hit must not refill"
    );
    assert_eq!(
        usize::from(heap.dbg_tcache_count(new_c)),
        resident - 1,
        "the move leg must pop a resident block of the warm destination"
    );

    // SAFETY: live blocks of this heap, dropped once each.
    unsafe {
        heap.dealloc(q, new_layout);
        heap.dealloc(warm, new_layout);
    }
}
