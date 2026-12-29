//! T706 bounded-ingress resume integration tests.
#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "alloc-segment-directory",
    feature = "bounded-ingress-sweep",
    feature = "bench-internals",
    feature = "internals",
    not(feature = "numa-aware"),
    not(miri)
))]

#[path = "support/child_process.rs"]
mod child_process;

use std::alloc::{GlobalAlloc, Layout};
use std::collections::{BTreeMap, BTreeSet};
use std::thread;

use sefer_alloc::alloc_core::{AllocCore, SegmentLayout};
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

static GLOBAL: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);
const CHILD: &str = "SEFER_T706_CHILD";
const TARGET_SIZE: usize = 1024;
const PROBES: [usize; 9] = [128, 256, 512, 2048, 4096, 6144, 8192, 12288, 16384];

const _: () = assert!(PROBES[PROBES.len() - 1] <= SegmentLayout::SMALL_MAX);

fn current_heap_id() -> u32 {
    let heap = sefer_alloc::global::tls_heap::current_for_trim().expect("owner heap is bound");
    // SAFETY: current_for_trim returns this thread's live owned heap.
    unsafe { (*heap).id() }
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 16).unwrap()
}

fn isolated(name: &'static str, body: impl FnOnce()) {
    if std::env::var(CHILD).as_deref() == Ok("1") {
        body();
        println!("T706_SCENARIO_OK={name}");
    } else {
        let out = child_process::child_process()
            .args(["--exact", name, "--nocapture", "--test-threads=1"])
            .env(CHILD, "1")
            .output()
            .expect("t706 self-spawn");
        let stdout = String::from_utf8_lossy(&out.stdout);
        assert!(
            out.status.success(),
            "{name}: {stdout}\n{}",
            String::from_utf8_lossy(&out.stderr)
        );
        assert!(
            stdout.contains(&format!("T706_SCENARIO_OK={name}")),
            "missing marker: {stdout}"
        );
    }
}

/// Fill the first segment through its end; keep the first allocation in the
/// next segment as an anchor so the fixture can identify the boundary.
fn fill_full_first_segment(size: usize) -> (Vec<usize>, usize) {
    let mut blocks = Vec::new();
    let mut first_base = None;
    let mut next_base = None;
    let limit = SegmentLayout::SEGMENT / size + 8;
    for _ in 0..limit {
        // SAFETY: nonzero layout; test owns every returned block.
        let p = unsafe { GLOBAL.alloc(layout(size)) };
        assert!(!p.is_null(), "fill OOM");
        let base = SegmentLayout::segment_base_of(p as usize);
        match first_base {
            None => first_base = Some(base),
            Some(first) if base != first => {
                next_base = Some(base);
                blocks.push(p as usize);
                break;
            }
            _ => {}
        }
        blocks.push(p as usize);
    }
    let first = first_base.expect("first segment");
    let next_base = next_base.expect("allocation did not cross segment");
    let next = blocks
        .iter()
        .copied()
        .find(|p| SegmentLayout::segment_base_of(*p) == next_base)
        .expect("next-segment allocation");
    let first_blocks: Vec<usize> = blocks
        .iter()
        .copied()
        .filter(|p| SegmentLayout::segment_base_of(*p) == first)
        .collect();
    assert!(first_blocks.len() > 8, "segment was not filled");
    (blocks, next)
}

fn segment_blocks(blocks: &[usize], base: usize) -> Vec<usize> {
    blocks
        .iter()
        .copied()
        .filter(|p| SegmentLayout::segment_base_of(*p) == base)
        .collect()
}

fn remote_free(addrs: Vec<usize>, l: Layout) {
    remote_free_with(&GLOBAL, addrs, l);
}

fn remote_free_with(allocator: &'static SeferAlloc, addrs: Vec<usize>, l: Layout) {
    thread::spawn(move || {
        for addr in addrs {
            let p = core::ptr::with_exposed_provenance_mut(addr);
            // SAFETY: each address is a live allocation, transferred once.
            unsafe { allocator.dealloc(p, l) };
        }
    })
    .join()
    .unwrap();
}

/// Each fresh mismatched class allocation is a probe; distinct offsets avoid
/// reusing hot classes across resumed batches. Magazine hits may skip the
/// ingress slow path, so this helper retains probes without asserting a sweep.
fn drive_slices(start: usize, count: usize) -> Vec<(*mut u8, Layout)> {
    drive_slices_with(&GLOBAL, start, count)
}

fn drive_slices_with(allocator: &SeferAlloc, start: usize, count: usize) -> Vec<(*mut u8, Layout)> {
    let mut out = Vec::new();
    let mut classes = BTreeSet::new();
    for &size in PROBES.iter().skip(start).take(count) {
        let class = SegmentLayout::class_for(size, 16).unwrap();
        assert!(classes.insert(class), "probe classes must be distinct");
        assert_ne!(class, SegmentLayout::class_for(TARGET_SIZE, 16).unwrap());
        let l = layout(size);
        let (before, _) = allocator.dbg_ingress_sweep_counters();
        // SAFETY: nonzero; caller frees probes.
        let p = unsafe { allocator.alloc(l) };
        assert!(!p.is_null(), "mismatched probe OOM");
        let (after, _) = allocator.dbg_ingress_sweep_counters();
        if after != before {
            assert_eq!(after - before, 1, "one bounded slice per slow miss");
        }
        out.push((p, l));
    }
    out
}

fn recover(pending: &BTreeSet<usize>, l: Layout) -> (Vec<usize>, Vec<usize>) {
    recover_with(&GLOBAL, pending, l)
}

fn recover_with(
    allocator: &SeferAlloc,
    pending: &BTreeSet<usize>,
    l: Layout,
) -> (Vec<usize>, Vec<usize>) {
    let mut seen = BTreeSet::new();
    let mut recovered = Vec::new();
    let mut extras = Vec::new();
    for _ in 0..pending.len() * 32 + SegmentLayout::SEGMENT / l.size() + 64 {
        // SAFETY: nonzero; caller tracks each allocation for cleanup.
        let p = unsafe { allocator.alloc(l) };
        assert!(!p.is_null(), "recovery alloc OOM");
        let addr = p as usize;
        assert!(seen.insert(addr), "duplicate allocation {addr:#x}");
        if pending.contains(&addr) {
            recovered.push(addr);
            if recovered.len() == pending.len() {
                return (recovered, extras);
            }
        } else {
            extras.push(addr);
        }
    }
    panic!("recovered {} of {} blocks", recovered.len(), pending.len());
}

fn free_live(addrs: &[usize], l: Layout) {
    free_live_with(&GLOBAL, addrs, l);
}

fn free_live_with(allocator: &SeferAlloc, addrs: &[usize], l: Layout) {
    // SAFETY: caller supplies distinct live blocks.
    unsafe {
        for &p in addrs {
            allocator.dealloc(p as *mut u8, l);
        }
    }
}

#[test]
fn partial_resume_and_competing_frees_conserve_exactly() {
    isolated(
        "partial_resume_and_competing_frees_conserve_exactly",
        || {
            let l = layout(TARGET_SIZE);
            let (blocks, next) = fill_full_first_segment(TARGET_SIZE);
            let base = SegmentLayout::segment_base_of(blocks[0]);
            let seg = segment_blocks(&blocks, base);
            let anchor = *seg.last().expect("segment anchor");
            // Records of the first window: 512 words of 64 granules of 16 bytes.
            let behind: Vec<usize> = seg.iter().copied().take(8).collect();
            assert!(behind.iter().all(|p| p - base < 512 * 64 * 16));
            let ahead: Vec<usize> = seg
                .iter()
                .copied()
                .skip(8)
                .filter(|p| *p != anchor)
                .collect();
            let mut pending = BTreeSet::new();
            let records0 = AllocCore::dbg_ingress_records_reclaimed();
            let mut probes = Vec::new();
            // The second batch lands behind the active cursor: only its own
            // notification can bring it back.
            for (batch_index, batch) in [&ahead, &behind].into_iter().enumerate() {
                remote_free(batch.clone(), l);
                pending.extend(batch.iter().copied());
                let start = probes.len();
                let count = if batch_index == 0 { 1 } else { 7 };
                probes.extend(drive_slices(start, count));
                let consumed = AllocCore::dbg_ingress_records_reclaimed() - records0;
                assert!(consumed > 0, "bounded worker must reclaim between slices");
            }
            assert_eq!(
                AllocCore::dbg_ingress_records_reclaimed() - records0,
                ahead.len() as u64,
                "the pass must not reach records freed behind its cursor"
            );
            let (got, extras) = recover(&pending, l);
            assert_eq!(got.iter().copied().collect::<BTreeSet<_>>(), pending);
            assert_eq!(
                got.len(),
                pending.len(),
                "every remotely freed address once"
            );
            let records1 = AllocCore::dbg_ingress_records_reclaimed();
            assert_eq!(records1 - records0, pending.len() as u64);
            let mut all_live = got;
            all_live.extend(extras);
            all_live.push(anchor);
            all_live.push(next);
            free_live(&all_live, l);
            for (p, pl) in probes {
                // SAFETY: probe is live and retained exactly once.
                unsafe { GLOBAL.dealloc(p, pl) };
            }
            for &p in &blocks {
                if !pending.contains(&p) && p != next && p != anchor {
                    free_live(&[p], l);
                }
            }
        },
    );
}

#[test]
fn resume_precedes_new_segment_notification() {
    isolated("resume_precedes_new_segment_notification", || {
        let l = layout(TARGET_SIZE);
        let mut blocks = Vec::new();
        let mut bases = Vec::new();
        for _ in 0..(2 * SegmentLayout::SEGMENT / TARGET_SIZE + 16) {
            // SAFETY: nonzero; cleanup below.
            let p = unsafe { GLOBAL.alloc(l) };
            let base = SegmentLayout::segment_base_of(p as usize);
            if !bases.contains(&base) {
                bases.push(base);
            }
            blocks.push(p as usize);
            if bases.len() >= 2 && segment_blocks(&blocks, bases[1]).len() >= 4 {
                break;
            }
        }
        let a = segment_blocks(&blocks, bases[0]);
        let b = segment_blocks(&blocks, bases[1]);
        let anchor_a = *a.last().expect("first segment anchor");
        let anchor_b = *b.last().expect("second segment anchor");
        let a_set: BTreeSet<_> = a.iter().copied().take(a.len().saturating_sub(1)).collect();
        let b_set: BTreeSet<_> = b.iter().copied().take(2).collect();
        let records0 = AllocCore::dbg_ingress_records_reclaimed();
        remote_free(a_set.iter().copied().collect(), l);
        let (a0, _) = GLOBAL.dbg_ingress_sweep_counters();
        let probes_a = drive_slices(0, 2);
        let (a1, _) = GLOBAL.dbg_ingress_sweep_counters();
        assert_eq!(
            a1 - a0,
            2,
            "two fresh probes each consume the sole notification"
        );
        assert!(
            AllocCore::dbg_ingress_records_reclaimed() - records0 < a_set.len() as u64,
            "first slices must leave this segment pending"
        );
        remote_free(b_set.iter().copied().collect(), l);
        let probes_b = drive_slices(2, 6);
        assert_eq!(
            AllocCore::dbg_ingress_records_reclaimed() - records0,
            a_set.len() as u64,
            "resume must finish A before consuming B's notification"
        );
        let all: BTreeSet<_> = a_set.union(&b_set).copied().collect();
        let (got, extras) = recover(&all, l);
        assert!(
            got.iter().all(|addr| all.contains(addr)),
            "unexpected address returned"
        );
        assert_eq!(
            got.iter().copied().collect::<BTreeSet<_>>(),
            all,
            "each pending address exactly once"
        );
        assert_eq!(
            AllocCore::dbg_ingress_records_reclaimed() - records0,
            (a_set.len() + b_set.len()) as u64,
            "active cursor plus continued re-notify must reclaim exactly both sets"
        );
        let mut live = got;
        live.extend(extras);
        live.extend(
            blocks
                .iter()
                .copied()
                .filter(|p| !all.contains(p) && *p != anchor_a && *p != anchor_b),
        );
        live.push(anchor_a);
        live.push(anchor_b);
        free_live(&live, l);
        for (p, pl) in probes_a.into_iter().chain(probes_b) {
            // SAFETY: probe is live and retained once.
            unsafe { GLOBAL.dealloc(p, pl) };
        }
    });
}

#[test]
fn rotating_cursor_does_not_starve_later_notification() {
    isolated("rotating_cursor_does_not_starve_later_notification", || {
        let l = layout(TARGET_SIZE);
        assert!(PROBES.iter().all(|size| *size <= SegmentLayout::SMALL_MAX));
        assert!(PROBES.windows(2).all(|pair| pair[0] < pair[1]));
        let mut blocks = Vec::new();
        let mut by_slot: BTreeMap<u32, Vec<usize>> = BTreeMap::new();
        for _ in 0..(12 * SegmentLayout::SEGMENT / TARGET_SIZE + 64) {
            let p = unsafe { GLOBAL.alloc(l) };
            assert!(!p.is_null(), "fixture fill OOM");
            let id = GLOBAL.dbg_current_segment_id(p).expect("live segment id");
            let addr = p as usize;
            blocks.push(addr);
            by_slot.entry(id).or_default().push(addr);
            if id > 9 {
                break;
            }
        }
        let a = by_slot.get(&1).expect("A must be observed in slot 1");
        let b = by_slot.get(&9).expect("B must be observed in slot 9");
        assert!(
            by_slot.contains_key(&2) && a.len() > 8,
            "observing slot 2 requires the chosen A segment to have filled"
        );
        assert!(
            by_slot.contains_key(&10) && b.len() > 8,
            "observing slot 10 requires the chosen B segment to have filled"
        );
        let a_first = a[0];
        let a_late = a[1];
        let b_first = b[0];
        let b_second = b[1];
        let pending: BTreeSet<_> = [a_first, a_late, b_first, b_second].into_iter().collect();
        assert_eq!(pending.len(), 4);

        let records0 = AllocCore::dbg_ingress_records_reclaimed();
        let (slots0, hits0) = GLOBAL.dbg_ingress_sweep_counters();
        remote_free(vec![a_first, b_first, b_second], l);
        let first = drive_slices(0, 1);
        assert_eq!(
            AllocCore::dbg_ingress_records_reclaimed() - records0,
            1,
            "first slice consumes only A's first-window record"
        );
        remote_free(vec![a_late], l);
        let middle = drive_slices(1, 7);
        assert_eq!(
            AllocCore::dbg_ingress_records_reclaimed() - records0,
            1,
            "seven resumed slices must not reach later notifications or A's re-notify"
        );
        let ninth = drive_slices(8, 1);
        let (slots1, hits1) = GLOBAL.dbg_ingress_sweep_counters();
        assert_eq!(slots1 - slots0, 9, "each fresh miss spends one slice");
        assert_eq!(hits1 - hits0, 0, "all nine probes miss the target class");
        assert_eq!(
            AllocCore::dbg_ingress_records_reclaimed() - records0,
            3,
            "ninth miss must drain both B records, not A's re-notified record"
        );

        let (recovered, extras) = recover(&pending, l);
        assert_eq!(recovered.len(), pending.len());
        assert_eq!(recovered.iter().copied().collect::<BTreeSet<_>>(), pending);
        assert_eq!(
            AllocCore::dbg_ingress_records_reclaimed() - records0,
            pending.len() as u64,
            "A's re-notified address must be reclaimed exactly once after B"
        );
        let mut live = recovered;
        live.extend(extras);
        live.extend(blocks.iter().copied().filter(|p| !pending.contains(p)));
        free_live(&live, l);
        for (p, pl) in first.into_iter().chain(middle).chain(ninth) {
            unsafe { GLOBAL.dealloc(p, pl) };
        }
    });
}

#[cfg(feature = "class-run-records")]
#[test]
fn eighth_fresh_pass_copies_small_run_records_once_and_resumes() {
    isolated(
        "eighth_fresh_pass_copies_small_run_records_once_and_resumes",
        || {
            use sefer_alloc::registry::segment_route::SmallSidecar;

            let l = layout(512);
            let (blocks, _next) = fill_full_first_segment(l.size());
            let base = SegmentLayout::segment_base_of(blocks[0]);
            let segment = segment_blocks(&blocks, base);
            let early: Vec<_> = segment
                .iter()
                .copied()
                .filter(|p| *p - base < 512 * 1024)
                .take(8)
                .collect();
            let late: Vec<_> = segment
                .iter()
                .copied()
                .filter(|p| *p - base >= 7 * 512 * 1024)
                .take(8)
                .collect();
            assert_eq!(
                early.len(),
                8,
                "need eight blocks before the first half-MiB"
            );
            assert_eq!(late.len(), 8, "need eight blocks in the final half-MiB");

            let l_probe = layout(128);
            let copies0 = SmallSidecar::dbg_leaf_copy_totals();
            let records0 = AllocCore::dbg_ingress_records_reclaimed();
            let slots0 = GLOBAL.dbg_ingress_sweep_counters().0;
            let mut pending = BTreeSet::new();
            let mut probes = Vec::new();
            let mut copy_at_slice_56 = None;
            for pass in 0..8 {
                let pair = [early[pass], late[pass]];
                remote_free(pair.to_vec(), l);
                pending.extend(pair);
                for slice in 0..8 {
                    let index = pass * 8 + slice;
                    let before_slots = GLOBAL.dbg_ingress_sweep_counters().0;
                    let before_records = AllocCore::dbg_ingress_records_reclaimed();
                    let mut attempts = 0;
                    loop {
                        attempts += 1;
                        assert!(attempts <= 512, "could not force a cold bounded slice");
                        // SAFETY: nonzero layout; retain each returned allocation.
                        let p = unsafe { GLOBAL.alloc(l_probe) };
                        assert!(!p.is_null(), "probe allocation OOM");
                        probes.push(p);
                        if GLOBAL.dbg_ingress_sweep_counters().0 != before_slots {
                            break;
                        }
                    }
                    assert_eq!(
                        GLOBAL.dbg_ingress_sweep_counters().0 - before_slots,
                        1,
                        "one probe event must consume exactly one bounded slice"
                    );
                    let want_reclaimed = if slice == 0 || slice == 7 { 1 } else { 0 };
                    assert_eq!(
                        AllocCore::dbg_ingress_records_reclaimed() - before_records,
                        want_reclaimed,
                        "each pass reclaims only its early and late record slices"
                    );
                    let copied = SmallSidecar::dbg_leaf_copy_totals();
                    if index < 56 {
                        assert_eq!(copied, copies0, "copy must wait for the eighth fresh pass");
                    } else if index == 56 {
                        assert_eq!(copied.0 - copies0.0, 1, "one segment copied exactly once");
                        assert!(copied.1 > copies0.1, "run records were copied");
                        copy_at_slice_56 = Some(copied);
                    } else {
                        assert_eq!(copied, copy_at_slice_56.expect("slice-56 copy totals"));
                    }
                }
            }
            assert_eq!(GLOBAL.dbg_ingress_sweep_counters().0 - slots0, 64);
            assert_eq!(
                AllocCore::dbg_ingress_records_reclaimed() - records0,
                pending.len() as u64,
                "all sixteen blocks reclaimed once across resumed slices"
            );
            let (recovered, extras) = recover(&pending, l);
            assert_eq!(recovered.len(), pending.len());
            assert_eq!(recovered.iter().copied().collect::<BTreeSet<_>>(), pending);
            assert_eq!(
                AllocCore::dbg_ingress_records_reclaimed() - records0,
                pending.len() as u64,
                "recovery must not reclaim a pending block twice"
            );
            let mut live = recovered;
            live.extend(extras);
            live.extend(blocks.into_iter().filter(|p| !pending.contains(p)));
            let mut unique_live = BTreeSet::new();
            assert!(
                live.iter().all(|p| unique_live.insert(*p)),
                "recovered, extra, and kept blocks must be unique"
            );
            assert!(
                probes.iter().all(|p| unique_live.insert(p.addr())),
                "probe blocks must be unique from each other and live target blocks"
            );
            free_live(&live, l);
            for p in probes {
                // SAFETY: each probe is live and retained exactly once.
                unsafe { GLOBAL.dealloc(p, l_probe) };
            }
        },
    );
}

#[cfg(all(target_os = "windows", feature = "aligned-medium-classes"))]
#[test]
fn bounded_slice_reclaims_over_aligned_medium_remote_free() {
    isolated(
        "bounded_slice_reclaims_over_aligned_medium_remote_free",
        || {
            const MEDIUM: usize = 300 * 1024;
            const ALIGN: usize = 64 * 1024;
            let target = Layout::from_size_align(MEDIUM, ALIGN).unwrap();
            let class = SegmentLayout::class_for(MEDIUM, ALIGN)
                .expect("Windows aligned medium class must exist");
            assert!(class >= 49, "fixture must use a medium class");

            let mut blocks = Vec::new();
            let mut base = None;
            for _ in 0..(SegmentLayout::SEGMENT / MEDIUM + 4) {
                // SAFETY: nonzero; all returned blocks are tracked for cleanup.
                let p = unsafe { GLOBAL.alloc(target) };
                assert!(!p.is_null(), "medium fixture fill OOM");
                assert_eq!(p.addr() % ALIGN, 0);
                let this_base = SegmentLayout::segment_base_of(p.addr());
                if let Some(first) = base {
                    if this_base != first {
                        // SAFETY: `p` is a live target-layout block, freed once.
                        unsafe { GLOBAL.dealloc(p, target) };
                        break;
                    }
                } else {
                    base = Some(this_base);
                }
                blocks.push(p.addr());
            }
            let first_base = base.expect("first segment must exist");
            let target_addr = *blocks.first().expect("first segment must hold target");
            assert_eq!(SegmentLayout::segment_base_of(target_addr), first_base);
            let target_window = (target_addr - first_base) / (512 * 64 * 16);
            assert!(
                target_window < PROBES.len(),
                "target window must have a distinct unrelated probe"
            );

            let records0 = AllocCore::dbg_ingress_records_reclaimed();
            let (slots0, _) = GLOBAL.dbg_ingress_sweep_counters();
            remote_free(vec![target_addr], target);
            let mut probes = Vec::new();
            for window in 0..=target_window {
                let before_records = AllocCore::dbg_ingress_records_reclaimed();
                let (before_slots, _) = GLOBAL.dbg_ingress_sweep_counters();
                probes.extend(drive_slices_with(&GLOBAL, window, 1));
                let (after_slots, _) = GLOBAL.dbg_ingress_sweep_counters();
                assert_eq!(
                    after_slots - before_slots,
                    1,
                    "one unrelated probe must consume exactly one bounded slice"
                );
                let want_reclaimed = u64::from(window == target_window);
                assert_eq!(
                    AllocCore::dbg_ingress_records_reclaimed() - before_records,
                    want_reclaimed,
                    "earlier windows must reclaim zero; the target window reclaims once"
                );
            }
            let (slots1, _) = GLOBAL.dbg_ingress_sweep_counters();
            assert_eq!(slots1 - slots0, (target_window + 1) as u64);
            assert_eq!(
                AllocCore::dbg_ingress_records_reclaimed() - records0,
                1,
                "target record must be reclaimed exactly once"
            );
            let (recovered, extras) = recover_with(&GLOBAL, &BTreeSet::from([target_addr]), target);
            assert_eq!(recovered, vec![target_addr]);
            assert_eq!(
                AllocCore::dbg_ingress_records_reclaimed() - records0,
                1,
                "recovery must not reclaim the target twice"
            );

            let mut live = blocks;
            live.extend(extras);
            free_live_with(&GLOBAL, &live, target);
            for (p, pl) in probes {
                // SAFETY: each probe is live and freed once with its layout.
                unsafe { GLOBAL.dealloc(p, pl) };
            }
        },
    );
}

#[cfg(feature = "alloc-decommit")]
static RELEASE_GLOBAL: SeferAlloc = SeferAlloc::with_config(
    sefer_alloc::LargeCacheConfig::new(CachedPayloadDecommit::Keep)
        .pool(sefer_alloc::SmallSegmentPoolConfig::new().pool_segments(0)),
);

#[cfg(feature = "alloc-decommit")]
#[test]
fn drained_non_primordial_segment_releases() {
    isolated("drained_non_primordial_segment_releases", || {
        let allocator = &RELEASE_GLOBAL;
        let l = layout(TARGET_SIZE);
        let mut blocks = Vec::new();
        let mut bases = Vec::new();
        for _ in 0..(3 * SegmentLayout::SEGMENT / TARGET_SIZE + 256) {
            let p = unsafe { allocator.alloc(l) };
            assert!(!p.is_null());
            let p = p as usize;
            let b = SegmentLayout::segment_base_of(p);
            if !bases.contains(&b) {
                bases.push(b);
            }
            blocks.push(p);
            // Past a whole refill batch: no block of the target segment is left
            // in the magazine.
            if bases.len() >= 3 && segment_blocks(&blocks, bases[2]).len() > 128 {
                break;
            }
        }
        assert!(
            bases.len() >= 3,
            "fixture needs two full segments and a later anchor"
        );
        let first = segment_blocks(&blocks, bases[0]);
        let target_seg = segment_blocks(&blocks, bases[1]);
        let pending: BTreeSet<_> = target_seg.iter().copied().collect();
        let released_id = allocator
            .dbg_current_segment_id(target_seg[0] as *mut u8)
            .expect("current heap segment id");
        let released0 = allocator.stats().segments_released_total;
        let records0 = AllocCore::dbg_ingress_records_reclaimed();
        remote_free_with(allocator, pending.iter().copied().collect(), l);
        let probes = drive_slices_with(allocator, 0, 8);
        assert_eq!(
            AllocCore::dbg_ingress_records_reclaimed() - records0,
            pending.len() as u64,
            "ordinary bounded sweeps must consume every record before trim"
        );
        assert!(
            allocator.stats().segments_released_total > released0,
            "empty segment must release on ordinary drain before exhaustive trim"
        );
        let mut refill = Vec::new();
        let mut republish = None;
        for _ in 0..(3 * SegmentLayout::SEGMENT / TARGET_SIZE + 256) {
            let p = unsafe { allocator.alloc(l) };
            assert!(!p.is_null());
            let id = allocator
                .dbg_current_segment_id(p)
                .expect("refill segment id");
            if id == released_id {
                republish = Some(p as usize);
                refill.push(p as usize);
                break;
            }
            refill.push(p as usize);
        }
        let republish = republish.expect("released segment id must be republished");
        remote_free_with(allocator, vec![republish], l);
        let fresh_probe = drive_slices_with(allocator, 8, 1);
        let (recovered, extras) = recover_with(allocator, &BTreeSet::from([republish]), l);
        assert_eq!(
            recovered,
            vec![republish],
            "republished address recovered exactly"
        );
        let mut live = first.clone();
        live.extend(
            blocks
                .iter()
                .copied()
                .filter(|p| !pending.contains(p) && !first.contains(p)),
        );
        live.extend(refill.into_iter().filter(|p| *p != republish));
        live.extend(extras);
        live.extend(recovered);
        free_live_with(allocator, &live, l);
        for (p, pl) in probes.into_iter().chain(fresh_probe) {
            unsafe { allocator.dealloc(p, pl) };
        }
    });
}

#[cfg(feature = "alloc-decommit")]
#[test]
fn released_pool_slot_reuse_is_observed_and_republished() {
    isolated(
        "released_pool_slot_reuse_is_observed_and_republished",
        || {
            let l = layout(TARGET_SIZE);
            let reuse_before = GLOBAL.dbg_current_small_pool_reuses();
            let mut blocks = Vec::new();
            let mut bases = Vec::new();
            for _ in 0..(3 * SegmentLayout::SEGMENT / TARGET_SIZE + 256) {
                let p = unsafe { GLOBAL.alloc(l) };
                assert!(!p.is_null());
                let addr = p as usize;
                let base = SegmentLayout::segment_base_of(addr);
                if !bases.contains(&base) {
                    bases.push(base);
                }
                blocks.push(addr);
                // Past a whole refill batch, as in the release test.
                if bases.len() >= 3 && segment_blocks(&blocks, bases[2]).len() > 128 {
                    break;
                }
            }
            assert!(bases.len() >= 3);
            let pending: Vec<_> = segment_blocks(&blocks, bases[1]);
            let released_id = GLOBAL
                .dbg_current_segment_id(pending[0] as *mut u8)
                .expect("current heap segment id");
            let records0 = AllocCore::dbg_ingress_records_reclaimed();
            remote_free_with(&GLOBAL, pending.clone(), l);
            let probes = drive_slices(0, 8);
            assert_eq!(
                AllocCore::dbg_ingress_records_reclaimed() - records0,
                pending.len() as u64,
                "ordinary worker must finish drain before any trim"
            );

            let mut refill = Vec::new();
            let mut republish = None;
            for _ in 0..(3 * SegmentLayout::SEGMENT / TARGET_SIZE + 256) {
                let p = unsafe { GLOBAL.alloc(l) };
                assert!(!p.is_null());
                let id = GLOBAL.dbg_current_segment_id(p).expect("refill segment id");
                refill.push(p as usize);
                if id == released_id {
                    republish = Some(p as usize);
                    break;
                }
            }
            assert!(
                GLOBAL.dbg_current_small_pool_reuses() > reuse_before,
                "must observe actual pooled-slot reuse"
            );
            let republish = republish.expect("pooled segment must be republished");
            assert_eq!(SegmentLayout::segment_base_of(republish), bases[1]);
            const SLICE: usize = 512 * 64 * SegmentLayout::MIN_BLOCK;
            let window = (republish - bases[1]) / SLICE;
            assert!(window < SegmentLayout::SEGMENT.div_ceil(SLICE));
            let class = SegmentLayout::class_for(TARGET_SIZE, 16).unwrap();
            let mut used: BTreeSet<_> = PROBES[..8]
                .iter()
                .map(|&size| SegmentLayout::class_for(size, 16).unwrap())
                .collect();
            used.insert(class);
            let mut cold = SegmentLayout::SIZE_CLASS_TABLE
                .iter()
                .copied()
                .filter(|&size| used.insert(SegmentLayout::class_for(size, 16).unwrap()));
            let mut probes = probes;
            let records1 = AllocCore::dbg_ingress_records_reclaimed();
            remote_free_with(&GLOBAL, vec![republish], l);
            for i in 0..=window {
                let probe = layout(cold.next().expect("fresh class"));
                let before = GLOBAL.dbg_ingress_sweep_counters().0;
                // SAFETY: nonzero layout; retained probe is freed below.
                let p = unsafe { GLOBAL.alloc(probe) };
                assert!(!p.is_null());
                probes.push((p, probe));
                assert_eq!(GLOBAL.dbg_ingress_sweep_counters().0 - before, 1);
                assert_eq!(
                    AllocCore::dbg_ingress_records_reclaimed() - records1,
                    u64::from(i == window)
                );
            }

            #[cfg(feature = "fastbin")]
            let depth = {
                let heap =
                    sefer_alloc::global::tls_heap::current_for_trim().expect("owner heap is bound");
                // SAFETY: current_for_trim returns this thread's live owned heap.
                unsafe { (*heap).dbg_refill_n_for_class(class) }
            };
            #[cfg(not(feature = "fastbin"))]
            let depth = 1;
            let capacity = (SegmentLayout::SEGMENT - SegmentLayout::SMALL_META_END) / TARGET_SIZE;
            let mut live: Vec<_> = blocks
                .into_iter()
                .filter(|p| !pending.contains(p))
                .chain(refill.into_iter().filter(|p| *p != republish))
                .collect();
            for _ in 0..capacity + depth {
                // SAFETY: nonzero layout; every returned allocation is retained and freed below.
                let p = unsafe { GLOBAL.alloc(l) };
                assert!(!p.is_null(), "target bound allocation OOM");
                live.push(p as usize);
            }
            assert_eq!(live.iter().filter(|&&p| p == republish).count(), 1);
            let mut seen = BTreeSet::new();
            assert!(live
                .iter()
                .copied()
                .chain(probes.iter().map(|(p, _)| p.addr()))
                .all(|addr| seen.insert(addr)));
            assert_eq!(AllocCore::dbg_ingress_records_reclaimed() - records1, 1);

            free_live_with(&GLOBAL, &live, l);
            for (p, pl) in probes {
                // SAFETY: probe is live and retained exactly once.
                unsafe { GLOBAL.dealloc(p, pl) };
            }
        },
    );
}

#[test]
fn exited_owner_with_active_cursor_loses_no_record() {
    isolated("exited_owner_with_active_cursor_loses_no_record", || {
        let l = layout(TARGET_SIZE);
        let records0 = AllocCore::dbg_ingress_records_reclaimed();
        let (blocks, next, pending, owner_id) = thread::spawn(move || {
            let (blocks, next) = fill_full_first_segment(TARGET_SIZE);
            let base = SegmentLayout::segment_base_of(blocks[0]);
            let seg = segment_blocks(&blocks, base);
            let pending: Vec<_> = seg.iter().copied().rev().take(8).collect();
            remote_free(pending.clone(), l);
            let records_before_slice = AllocCore::dbg_ingress_records_reclaimed();
            let (slots_before_slice, _) = GLOBAL.dbg_ingress_sweep_counters();
            let probes = drive_slices(0, 1);
            let (slots_after_slice, _) = GLOBAL.dbg_ingress_sweep_counters();
            assert_eq!(
                slots_after_slice - slots_before_slice,
                1,
                "owner's first probe must actually sweep one slice before exit"
            );
            assert_eq!(
                AllocCore::dbg_ingress_records_reclaimed() - records_before_slice,
                0,
                "first slice must miss target records in last window"
            );
            let owner_id = current_heap_id();
            for (p, pl) in probes {
                unsafe { GLOBAL.dealloc(p, pl) };
            }
            (blocks, next, pending, owner_id)
        })
        .join()
        .unwrap();
        let pending_set: BTreeSet<_> = pending.iter().copied().collect();
        assert_eq!(
            AllocCore::dbg_ingress_records_reclaimed() - records0,
            pending_set.len() as u64,
            "thread exit must drain the words behind and ahead of the cursor"
        );
        let probes = drive_slices(1, 7);
        assert_eq!(
            current_heap_id(),
            owner_id,
            "fresh owner must receive the exited heap's recycled registry slot"
        );
        let (pending, extras) = recover(&pending_set, l);
        assert_eq!(
            AllocCore::dbg_ingress_records_reclaimed() - records0,
            pending_set.len() as u64
        );
        assert_eq!(
            pending.len(),
            pending_set.len(),
            "exited-owner ledger mismatch"
        );
        assert_eq!(
            pending.iter().copied().collect::<BTreeSet<_>>(),
            pending_set
        );
        let mut live = pending;
        live.extend(extras);
        live.extend(
            blocks
                .iter()
                .copied()
                .filter(|p| !pending_set.contains(p) && *p != next),
        );
        live.push(next);
        free_live(&live, l);
        for (p, pl) in probes {
            unsafe { GLOBAL.dealloc(p, pl) };
        }
    });
}

#[test]
fn oom_rescue_recovers_pending_partial_record() {
    isolated("oom_rescue_recovers_pending_partial_record", || {
        let target = layout(TARGET_SIZE);
        let (blocks, _) = fill_full_first_segment(TARGET_SIZE);
        let base = SegmentLayout::segment_base_of(blocks[0]);
        let seg = segment_blocks(&blocks, base);
        let target_addr = *seg.last().expect("target is in last window");
        let pending: BTreeSet<_> = [target_addr].into_iter().collect();

        AllocCore::dbg_refuse_next_reserves(u32::MAX);
        let mut owned: BTreeSet<usize> = blocks.iter().copied().collect();
        let mut exhausted = false;
        for _ in 0..(SegmentLayout::SEGMENT / TARGET_SIZE + 64) {
            let p = unsafe { GLOBAL.alloc(target) };
            if p.is_null() {
                exhausted = true;
                break;
            }
            assert!(owned.insert(p as usize), "live fill address repeated");
        }
        assert!(
            exhausted,
            "reservation refusal must confirm target-class exhaustion"
        );

        let records0 = AllocCore::dbg_ingress_records_reclaimed();
        let (slots0, hits0) = GLOBAL.dbg_ingress_sweep_counters();
        remote_free(vec![target_addr], target);
        #[cfg(feature = "alloc-stats")]
        let rescue0 = AllocCore::dbg_directory_rescue_oom_avoided();
        let rescued = unsafe { GLOBAL.alloc(target) };
        let (slots1, hits1) = GLOBAL.dbg_ingress_sweep_counters();
        #[cfg(feature = "alloc-stats")]
        let rescue1 = AllocCore::dbg_directory_rescue_oom_avoided();
        AllocCore::dbg_refuse_next_reserves(0);

        assert!(!rescued.is_null(), "same allocation must OOM-rescue target");
        assert_eq!(
            rescued as usize, target_addr,
            "rescue must return exact target address"
        );
        assert!(pending.contains(&(rescued as usize)));
        assert_eq!(
            slots1 - slots0,
            1,
            "ordinary attempt spends exactly one slice"
        );
        assert_eq!(hits1 - hits0, 0, "the last-window slice misses");
        assert_eq!(
            AllocCore::dbg_ingress_records_reclaimed() - records0,
            1,
            "forced exhaustive rescue consumes the remaining target record"
        );
        #[cfg(feature = "alloc-stats")]
        assert!(rescue1 > rescue0, "production OOM rescue path must run");

        unsafe { GLOBAL.dealloc(rescued, target) };
        owned.remove(&target_addr);
        free_live(&owned.iter().copied().collect::<Vec<_>>(), target);
    });
}
