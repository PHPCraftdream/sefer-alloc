//! P611 C1 `flush-mix` — worked-behaviour + observable-equivalence test for
//! the magazine overflow-flush dispatch (`AllocCore::flush_class_mix`) against
//! the production base path (`AllocCore::flush_class` -> `flush_class_internal`).
//!
//! Two identical standalone cores each receive the same 4 KiB-class
//! population spanning several Small segments; a deterministic batch that
//! interleaves at least two segment roots (plus one null slot) is flushed
//! through each path on its OWN core. Anti-vacuity: the C1 path must move
//! `partition_events` exactly once. Correctness (per core): exactly the
//! flushed blocks retire credits, freed blocks read FREE, a refill larger than
//! the free room of one segment hands back EVERY flushed block, with no
//! duplicate and no still-live block, and base and C1 observable outcomes
//! (segment-relative offsets, live-count drops) are identical.

#![cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "flush-mix",
    feature = "bench-internals",
    feature = "internals",
    not(feature = "hardened")
))]

use core::alloc::Layout;
use core::ptr::null_mut;
use sefer_alloc::alloc_core::AllocCore;
use sefer_alloc::SegmentLayout;
use std::collections::HashSet;
use std::sync::Mutex;

static TEST_LOCK: Mutex<()> = Mutex::new(());

const N: usize = 2600;
/// Non-null blocks; with the null slot the batch is the magazine half (8).
const BATCH: usize = 7;
/// A refill serves the current segment (free list, then fresh carve) before the
/// free lists of other segments, so it must exceed one segment's 1024 pages.
const REFILL: usize = 1024 + BATCH;

/// Normalized per-core observable outcome (no raw addresses: the two cores
/// live at different addresses, so only offsets/amounts are comparable).
struct Outcome {
    flushed_offsets: Vec<usize>,
    got_offsets: Vec<usize>,
    live_drops: Vec<u32>,
}

fn offset(p: *mut u8) -> usize {
    p as usize - SegmentLayout::segment_base_of(p as usize)
}

/// Populate a fresh core with `N` live 4 KiB blocks spanning >= 2 segments.
fn fill_and_measure(core: &mut AllocCore) -> (usize, Vec<*mut u8>, HashSet<usize>) {
    let layout = Layout::from_size_align(4096, 8).unwrap();
    let c = core.dbg_layout_class_for(layout).expect("4 KiB class");
    let mut out = vec![null_mut::<u8>(); N];
    let n = core.refill_class(c, N, &mut out);
    assert_eq!(n, N, "refill must hand out all {N} blocks");
    let roots: HashSet<usize> = out
        .iter()
        .map(|&p| SegmentLayout::segment_base_of(p as usize))
        .collect();
    assert!(roots.len() >= 2, "must span at least 2 segments");
    (c, out, roots)
}

/// Deterministic batch selection in ALLOCATION order, independent of
/// addresses: group blocks by segment root in order of first appearance, then
/// round-robin one block per group per round up to `BATCH` blocks, plus one
/// null slot (skipped by both flush paths). Both cores allocate the same
/// sequence, so the chosen logical blocks/offsets match.
fn pick_batch(out: &[*mut u8]) -> Vec<*mut u8> {
    let mut groups: Vec<Vec<*mut u8>> = Vec::new();
    for &p in out {
        let r = SegmentLayout::segment_base_of(p as usize);
        match groups
            .iter_mut()
            .find(|g| SegmentLayout::segment_base_of(g[0] as usize) == r)
        {
            Some(g) => g.push(p),
            None => groups.push(vec![p]),
        }
    }
    assert!(
        groups.len() >= 2,
        "batch population must span >= 2 segments"
    );
    let mut batch: Vec<*mut u8> = Vec::new();
    let mut cursors = vec![0usize; groups.len()];
    while batch.len() < BATCH {
        let mut progressed = false;
        for (g, cur) in cursors.iter_mut().enumerate() {
            if batch.len() >= BATCH {
                break;
            }
            if let Some(&p) = groups[g].get(*cur) {
                *cur += 1;
                batch.push(p);
                progressed = true;
            }
        }
        if !progressed {
            break;
        }
    }
    assert!(batch.len() >= 2 && batch.len() < 8);
    batch.push(null_mut());
    batch
}

fn run_path(
    core: &mut AllocCore,
    c: usize,
    out: &[*mut u8],
    batch: &[*mut u8],
    mix: bool,
) -> Outcome {
    let roots: HashSet<usize> = batch
        .iter()
        .filter(|p| !p.is_null())
        .map(|&p| SegmentLayout::segment_base_of(p as usize))
        .collect();
    // Pre-state: one representative live count per unique batch segment, plus
    // the expected per-segment credit drop (the non-null batch blocks of it).
    let mut before: Vec<(usize, u32, usize)> = Vec::new();
    for &r in &roots {
        let rep = out
            .iter()
            .copied()
            .find(|&p| SegmentLayout::segment_base_of(p as usize) == r)
            .unwrap();
        let expected = batch
            .iter()
            .filter(|p| !p.is_null() && SegmentLayout::segment_base_of((**p) as usize) == r)
            .count();
        before.push((
            r,
            core.dbg_live_count_for(rep).expect("live count"),
            expected,
        ));
    }
    AllocCore::dbg_flush_mix_reset();
    if mix {
        let first = batch
            .first()
            .copied()
            .filter(|p| !p.is_null())
            .expect("non-null");
        let proven = core.canonical_root_for(first).expect("canonical root");
        // SAFETY: every batch entry is a live class-`c` block of this core.
        unsafe { core.flush_class_mix(c, proven, batch) };
    } else {
        // SAFETY: identical contract to the mix path above.
        unsafe { core.flush_class(c, batch) };
    }
    let snap = AllocCore::dbg_flush_mix_take();
    if mix {
        assert_eq!(
            snap.partition_events, 1,
            "C1 flush_class_mix did not execute"
        );
        assert!(snap.hash_double_miss <= 8);
    }
    let mut live_drops = Vec::new();
    for (r, pre, expected) in before {
        let rep = out
            .iter()
            .copied()
            .find(|&p| SegmentLayout::segment_base_of(p as usize) == r)
            .unwrap();
        let drop = pre - core.dbg_live_count_for(rep).expect("live count after");
        assert_eq!(
            drop, expected as u32,
            "segment {r:#x}: exactly the flushed blocks retire credits"
        );
        for &p in batch.iter().filter(|p| !p.is_null()) {
            if SegmentLayout::segment_base_of(p as usize) == r {
                if let Some(state) = core.dbg_state_byte_state_for(p) {
                    assert_eq!(state, 2, "flushed block must read FREE");
                }
            }
        }
        live_drops.push(drop);
    }
    let mut got = vec![null_mut::<u8>(); REFILL];
    let n = core.refill_class(c, REFILL, &mut got);
    assert_eq!(n, REFILL, "refill must be served in full");
    let flushed: HashSet<usize> = batch
        .iter()
        .filter(|p| !p.is_null())
        .map(|&p| p as usize)
        .collect();
    let got_set: HashSet<usize> = got.iter().map(|&p| p as usize).collect();
    assert_eq!(got_set.len(), REFILL, "no duplicates in the refill");
    assert!(
        flushed.is_subset(&got_set),
        "every flushed block must return: missing {:x?}",
        flushed.difference(&got_set).collect::<Vec<_>>()
    );
    assert!(
        out.iter()
            .map(|&p| p as usize)
            .filter(|p| !flushed.contains(p))
            .all(|p| !got_set.contains(&p)),
        "a still-live block was handed out again"
    );
    let mut flushed_offsets: Vec<usize> = flushed.iter().map(|&p| offset(p as *mut u8)).collect();
    flushed_offsets.sort_unstable();
    let mut got_offsets: Vec<usize> = got.iter().map(|&p| offset(p)).collect();
    got_offsets.sort_unstable();
    live_drops.sort_unstable();
    Outcome {
        flushed_offsets,
        got_offsets,
        live_drops,
    }
}

#[test]
fn flush_mix_equivalence() {
    let _guard = TEST_LOCK.lock().unwrap();
    let mut core_base =
        AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    let mut core_c1 = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    // Each core gets its OWN population and batch: pointers only ever flow
    // back to the core that issued them.
    let (c_base, out_base, _) = fill_and_measure(&mut core_base);
    let (c_c1, out_c1, _) = fill_and_measure(&mut core_c1);
    assert_eq!(c_base, c_c1, "same class in both cores");
    let c = c_base;
    let batch_base = pick_batch(&out_base);
    let batch_c1 = pick_batch(&out_c1);
    let base = run_path(&mut core_base, c, &out_base, &batch_base, false);
    let c1 = run_path(&mut core_c1, c, &out_c1, &batch_c1, true);
    assert_eq!(
        base.flushed_offsets, c1.flushed_offsets,
        "flushed offsets must match"
    );
    assert_eq!(
        base.got_offsets, c1.got_offsets,
        "refill outcomes must match"
    );
    assert_eq!(
        base.live_drops, c1.live_drops,
        "per-segment live-count drops must match"
    );
}
