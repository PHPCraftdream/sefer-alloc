#![cfg(all(
    feature = "production",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]
//! Task #371: P371 slow-path callsite-event counter regression test (P395
//! §5.1 matrix, `SeferAlloc::dbg_slow_path_counters` positional order).
//!
//! ONE deterministic test over an explicit single-threaded [`AllocCore`]
//! (the same routed-core pattern as `tests/b4_class_cursor_discovery_burst.rs`;
//! a direct `AllocCore` never enters the magazine refill, so the magazine
//! events must stay zero — a real negative assertion, not a vacuous one).
//! Process-global atomics require serialization: this file holds exactly one
//! `#[test]`, and each integration-test file is its own process, so no
//! sibling test can interleave allocator traffic into the measured windows.
//!
//! Fixed sequence (block counts hand-computed; the class is ≥ 64 KiB, which
//! keeps the segment count below the directory-materialisation threshold, so
//! the linear scan is the only discovery mechanism and
//! `find_segment_with_free` is counted exactly once per discovery call):
//!
//! 1. FILL until a second non-primordial segment base (the victim) holds ≥ 3
//!    live blocks AND a later segment has taken over the carve (so the victim
//!    is not `small_cur`); FREE exactly 3 of the victim's live blocks — its `BinTable` bin now holds
//!    exactly 3 blocks; every other bin holds only `small_cur` refill
//!    leftovers.
//! 2. DRAIN: repeat `{ invalidate all cursors; alloc }` until an alloc
//!    returns a victim-segment block. Such an alloc can only be served by
//!    discovery (victim ≠ `small_cur`), and discovery only runs after
//!    `pop_free` step 1 found `small_cur`'s free list EMPTY — so at the
//!    break point the victim bin is down to 2 blocks (the discovery pop),
//!    the freshly recorded cursor was just cleared, and `small_cur`'s free
//!    list is empty.
//! 3. WINDOW alloc #1: cursor NONE → `no_cursor_then_discovery_scalar` +
//!    one discovery call (serves the victim bin → 1 block left).
//!    WINDOW alloc #2: cursor PRESENT, bin nonempty → scalar
//!    `cursor_hit_alloc_completed`, NO discovery (bin → 0).
//!    WINDOW alloc #3: victim bin EMPTY but the segment is valid (never a
//!    trusted negative) → `cursor_miss_then_discovery_scalar` + one
//!    discovery call (which finds nothing and carves the caller block plus
//!    the 31-block refill batch into `small_cur`'s bin).
//!    WINDOW alloc #4: `small_cur` refill leftover pop straight from
//!    `pop_free` step 1 — NO cursor event, NO discovery (negative cohort:
//!    every counter flat).
//!
//! Hand-computed expected deltas per window step (indices are the
//! `dbg_slow_path_counters` positions):
//! - after alloc #1: `[0]`=+1, `[10]`=+1, every other counter = 0;
//! - after alloc #2: `[1]`=+1 (coarse B4 hit cohort) and `[3]`=+1, every other counter = 0;
//! - after alloc #3: `[0]`=+1, `[2]`=+1 (coarse B4 miss cohort) and `[6]`=+1, every other counter = 0;
//! - after alloc #4: all 13 counters = 0.
//!   The magazine events (`[4]`,`[5]`,`[7]`,`[8]`,`[11]`) and the
//!   forced-rescue counter (`[12]`) are zero over the WHOLE window: the
//!   direct `AllocCore` scalar path cannot reach the magazine refill or the
//!   OOM rescue, which is exactly the cohort separation P395 §5.1 requires.

use core::alloc::Layout;

use sefer_alloc::{AllocCore, SegmentLayout};

/// Smallest class whose block is ≥ 64 KiB (bounds memory: ~64 blocks per
/// 4 MiB segment; below the directory threshold), else the `SMALL_MAX` class.
fn pick_class(core: &AllocCore) -> (usize, Layout) {
    for i in 0..AllocCore::dbg_small_class_count() {
        let size = AllocCore::dbg_block_size(i);
        if size >= 64 * 1024 {
            let layout = Layout::from_size_align(size, 8).expect("block layout valid");
            assert_eq!(
                core.dbg_layout_class_for(layout),
                Some(i),
                "block-size layout must classify back to its own class"
            );
            return (i, layout);
        }
    }
    let layout =
        Layout::from_size_align(SegmentLayout::SMALL_MAX, 8).expect("SMALL_MAX layout is valid");
    let class = core
        .dbg_layout_class_for(layout)
        .expect("SMALL_MAX must classify to a small class");
    (class, layout)
}

#[test]
fn p371_slow_path_counters_scalar_event_matrix_is_exact() {
    let mut core = AllocCore::dbg_new_routed_for_test().expect("routed core");
    let (_class_idx, layout) = pick_class(&core);

    // ── FILL: live blocks grouped by owning segment base ─────────────────
    let mut by_base: std::collections::HashMap<usize, Vec<*mut u8>> =
        std::collections::HashMap::new();
    let mut live: Vec<*mut u8> = Vec::new();
    let mut first_base: Option<usize> = None;
    let mut victim_opt: Option<usize> = None;
    loop {
        let ptr = core.alloc(layout);
        assert!(!ptr.is_null(), "fill alloc must not OOM");
        live.push(ptr);
        let cur_base = SegmentLayout::segment_base_of(ptr as usize);
        if first_base.is_none() {
            first_base = Some(cur_base);
        }
        by_base.entry(cur_base).or_default().push(ptr);
        if victim_opt.is_none() {
            victim_opt = by_base
                .keys()
                .copied()
                .filter(|b| Some(*b) != first_base)
                .find(|b| by_base[b].len() >= 3);
        }
        // The victim must NOT be `small_cur`: keep filling until a LATER
        // segment has taken over the carve (its first block lies in a base
        // other than the victim), so freed victim blocks sit in a bin that
        // only discovery can reach.
        if let Some(v) = victim_opt {
            if cur_base != v {
                break;
            }
        }
        assert!(live.len() < 4000, "fill must produce a third segment");
    }
    let victim = victim_opt.expect("a victim segment must exist");

    // ── FREE: exactly 3 blocks of the victim base ─────────────────────────
    let mut freed: Vec<*mut u8> = Vec::new();
    for ptr in by_base[&victim].iter() {
        // SAFETY: each pointer is a live `layout` block from this allocator.
        unsafe { core.dealloc(*ptr, layout) };
        freed.push(*ptr);
        if freed.len() == 3 {
            break;
        }
    }
    assert_eq!(freed.len(), 3, "victim must give up exactly 3 blocks");

    // ── DRAIN: reach `victim served by discovery, small_cur bin empty` ────
    let mut guard = 0;
    loop {
        // Clear whatever cursor a previous discovery recorded: the next
        // victim-serving alloc must be the FIRST victim recording.
        core.invalidate_all_class_cursors();
        let ptr = core.alloc(layout);
        assert!(!ptr.is_null(), "drain alloc must not OOM");
        live.push(ptr);
        if SegmentLayout::segment_base_of(ptr as usize) == victim {
            break;
        }
        guard += 1;
        assert!(guard < 4000, "drain must reach the victim cursor");
    }
    // Break-point invariant: the victim bin holds exactly 2 blocks and
    // `small_cur`'s free list is empty. Clear the recorded cursor WITHOUT
    // touching any bin so the window starts at cursor == NONE.
    core.invalidate_all_class_cursors();

    let snap = || sefer_alloc::SeferAlloc::dbg_slow_path_counters();
    let before = snap();

    // ── WINDOW alloc #1: no cursor → discovery serves the victim bin ─────
    let p1 = core.alloc(layout);
    assert!(!p1.is_null());
    assert_eq!(
        SegmentLayout::segment_base_of(p1 as usize),
        victim,
        "alloc #1 must be served from the victim bin by discovery"
    );
    let d1 = snap();
    let e = |i: usize| d1[i] - before[i];
    assert_eq!(e(10), 1, "alloc #1: no-cursor-then-discovery (scalar)");
    assert_eq!(e(0), 1, "alloc #1: exactly one discovery call");
    assert_eq!(e(11), 0, "alloc #1: no magazine no-cursor event");
    assert_eq!(e(3), 0, "alloc #1: a discovery pop is NOT a cursor hit");
    assert_eq!(e(6), 0, "alloc #1: not a cursor-present miss");
    assert_eq!(e(9), 0, "alloc #1: no error propagation");
    for i in [1usize, 2, 4, 5, 7, 8, 12] {
        assert_eq!(e(i), 0, "alloc #1: counter {i} must stay flat");
    }

    // ── WINDOW alloc #2: cursor PRESENT, victim bin == 1 → scalar HIT ────
    let p2 = core.alloc(layout);
    assert!(!p2.is_null());
    assert_eq!(
        SegmentLayout::segment_base_of(p2 as usize),
        victim,
        "alloc #2 must be the cursor hit on the victim bin"
    );
    let d2 = snap();
    let e = |i: usize| d2[i] - d1[i];
    assert_eq!(e(3), 1, "alloc #2: scalar cursor hit completes the alloc");
    assert_eq!(e(0), 0, "alloc #2: a hit must NOT call discovery");
    assert_eq!(
        e(1),
        1,
        "alloc #2: the coarse B4 hit cohort counts the same hit"
    );
    for i in [2usize, 4, 5, 6, 7, 8, 9, 10, 11, 12] {
        assert_eq!(e(i), 0, "alloc #2: counter {i} must stay flat");
    }

    // ── WINDOW alloc #3: victim bin EMPTY (valid segment) → miss + discovery
    let p3 = core.alloc(layout);
    assert!(!p3.is_null());
    assert_ne!(
        SegmentLayout::segment_base_of(p3 as usize),
        victim,
        "alloc #3 must NOT come from the drained victim bin"
    );
    let d3 = snap();
    let e = |i: usize| d3[i] - d2[i];
    assert_eq!(
        e(6),
        1,
        "alloc #3: cursor-present miss falls into discovery"
    );
    assert_eq!(
        e(0),
        1,
        "alloc #3: the miss runs exactly one discovery call"
    );
    assert_eq!(
        e(2),
        1,
        "alloc #3: the coarse B4 miss cohort counts the same miss"
    );
    assert_eq!(e(3), 0, "alloc #3: not a hit");
    assert_eq!(
        e(9),
        0,
        "alloc #3: the miss is Ok(None), not an Err propagation"
    );
    for i in [1usize, 4, 5, 7, 8, 10, 11, 12] {
        assert_eq!(e(i), 0, "alloc #3: counter {i} must stay flat");
    }

    // ── WINDOW alloc #4: `small_cur` refill leftover pop — all flat ───────
    // alloc #3 carved its caller block plus the 31-block refill batch into
    // `small_cur`'s bin, so this alloc exits at `pop_free` step 1: no cursor
    // probe, no discovery.
    let p4 = core.alloc(layout);
    assert!(!p4.is_null());
    let d4 = snap();
    let e = |i: usize| d4[i] - d3[i];
    for i in 0..13 {
        assert_eq!(e(i), 0, "alloc #4: counter {i} must stay flat");
    }
    // The window blocks stay live until after the last snapshot: the
    // allocator state is never perturbed inside a measured window.
    let _ = (p1, p2, p3, p4, &live);
}
