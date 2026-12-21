//! P590 correctness tests for the small-refill discovery changes in the
//! segment directory:
//!
//! 1. `SegmentDirectory::class_set_bits[c]` — the per-class set-bit summary
//!    the empty-class directory answer reads instead of walking the class
//!    words — must equal the popcount of class `c`'s bits over every node
//!    bucket and every word, after incremental publish traffic, after
//!    manufactured drift (`dbg_directory_force_clear_bit`) and after a full
//!    rebuild. A summary that reads 0 while a bit is set would turn a
//!    findable free block into a trusted negative; one that never reaches 0
//!    would only cost the walk. Both directions are checked by equality.
//! 2. The trusted-negative periodic re-validation period scales with the
//!    slot high-water count: `count.clamp(DIRECTORY_MISS_FULL_SCAN_PERIOD,
//!    u8::MAX)`. With more than 64 slots the old fixed period (64) would
//!    reset the miss streak at the 64th consecutive miss; the scaled period
//!    keeps counting to `count` and resets there. Observed through the
//!    per-class miss streak (`dbg_directory_miss_streak_for_class`), which
//!    the periodic pass resets to 0.
//!
//! 3. The same summary equality, checked op by op against a set model on a
//!    bare `SegmentDirectory`, for all four mutators (`set_bit`,
//!    `clear_bit`, `clear_bit_all_nodes`, `clear_slot`) including no-op
//!    re-sets and re-clears. Test 1 reaches the allocator's own publish
//!    paths; `clear_bit` is only called by the cross-thread sidecar sync,
//!    which test 1 does not drive, so test 3 covers it directly.
//!
//! Counterfactuals: tests 1 and 3 fail if a set/clear path forgets to update
//! the summary (or updates it on a no-op re-set / re-clear), test 1 also if
//! the rebuild hook does not reset it; test 2 fails at its 64th miss on the
//! pre-P590 fixed period (the streak would read 0 instead of 64).
//!
//! Tests 2 and 3 are excluded under `numa-aware`: test 2 matches
//! `tests/directory_authoritative_miss.rs` (the trusted-negative streak
//! tests in this repo pin the non-NUMA production gate), and test 3's set
//! model has a single node bucket.

#![cfg(all(feature = "alloc-segment-directory", feature = "internals"))]

use std::alloc::Layout;

use sefer_alloc::{AllocCore, SegmentLayout};

/// Allocate `SMALL_MAX` blocks until the slot high-water count exceeds
/// `slots`, returning the live pointers (each SMALL_MAX carve fills a
/// segment in ~16 blocks, so this needs about `16 * slots` allocations).
fn push_slots_past(core: &mut AllocCore, slots: u32) -> Vec<(*mut u8, Layout)> {
    let layout = Layout::from_size_align(SegmentLayout::SMALL_MAX, 1).unwrap();
    let mut live = Vec::new();
    let max_allocs = (slots as usize + 5) * 64;
    for _ in 0..max_allocs {
        let p = core.alloc(layout);
        assert!(!p.is_null(), "setup alloc returned null");
        live.push((p, layout));
        if core.dbg_table_count() > slots {
            break;
        }
    }
    assert!(
        core.dbg_table_count() > slots,
        "failed to push the slot count past {slots}"
    );
    live
}

/// Assert `class_set_bits[c] == popcount(class c bits)` for every class,
/// over every node bucket and every slot of the word array. Returns the
/// number of classes with a non-zero summary (for non-vacuity checks).
fn assert_summary_matches_bitmap(core: &AllocCore, phase: &str) -> usize {
    let classes = AllocCore::dbg_small_class_count();
    let buckets = AllocCore::dbg_directory_node_bitmaps();
    let slots = AllocCore::dbg_words_per_class() * 64;
    let mut nonzero = 0;
    for c in 0..classes {
        let mut pop = 0u32;
        for b in 0..buckets {
            for s in 0..slots {
                if core
                    .dbg_directory_get_bit_bucket(b, c, s)
                    .expect("directory must be materialised")
                {
                    pop += 1;
                }
            }
        }
        let summary = core
            .dbg_directory_class_set_bits(c)
            .expect("directory must be materialised");
        assert_eq!(
            summary, pop,
            "{phase}: class {c} summary {summary} != popcount {pop} of its directory bits"
        );
        if summary != 0 {
            nonzero += 1;
        }
    }
    nonzero
}

/// Deterministic xorshift64* — no external RNG dependency.
fn next_rand(state: &mut u64) -> u64 {
    let mut x = *state;
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    *state = x;
    x.wrapping_mul(0x2545_F491_4F6C_DD1D)
}

#[test]
fn class_summary_equals_bitmap_popcount_through_publish_drift_and_rebuild() {
    let mut core = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).unwrap();
    let mut live = push_slots_past(&mut core, AllocCore::dbg_directory_materialize_threshold());
    assert!(core.dbg_directory_is_materialised());
    assert_summary_matches_bitmap(&core, "after materialisation");

    // Mixed traffic over several classes spread across the segments, then a
    // pseudo-random half freed back, so many (class, segment) bins go
    // non-empty (bit set) and some go empty again (bit cleared).
    let sizes = [16usize, 48, 128, 512, 2048, 8192, 32 * 1024];
    let mut rng = 0x9E37_79B9_7F4A_7C15u64;
    for round in 0..4 {
        for _ in 0..1500 {
            let size = sizes[(next_rand(&mut rng) % sizes.len() as u64) as usize];
            let layout = Layout::from_size_align(size, 8).unwrap();
            let p = core.alloc(layout);
            assert!(!p.is_null(), "mixed alloc returned null in round {round}");
            live.push((p, layout));
        }
        let mut i = 0;
        while i < live.len() {
            if next_rand(&mut rng) & 1 == 0 {
                let (p, layout) = live.swap_remove(i);
                // SAFETY: `p` is a live block of `core` allocated with
                // `layout`, freed exactly once (removed from `live`).
                unsafe { core.dealloc(p, layout) };
            } else {
                i += 1;
            }
        }
        let nonzero = assert_summary_matches_bitmap(&core, "after mixed traffic");
        assert!(
            nonzero > 0,
            "round {round}: the traffic must leave at least one non-empty class \
             summary (else the equality check is vacuous)"
        );
    }

    // Manufactured drift: clear one set bit directly (the periodic
    // re-validation's self-heal exists for exactly this); the summary must
    // follow the bit.
    let classes = AllocCore::dbg_small_class_count();
    let slots = core.dbg_table_count() as usize;
    let (c, s) = (0..classes)
        .flat_map(|c| (0..slots).map(move |s| (c, s)))
        .find(|&(c, s)| core.dbg_directory_get_bit(c, s) == Some(true))
        .expect("the traffic above left at least one set bit");
    let before = core.dbg_directory_class_set_bits(c).unwrap();
    assert!(core.dbg_directory_force_clear_bit(c, s));
    assert_eq!(
        core.dbg_directory_class_set_bits(c),
        Some(before - 1),
        "a forced clear of a set bit must decrement the class summary"
    );
    assert_summary_matches_bitmap(&core, "after forced drift");

    // Rebuild from the BinTables: bits and summary are recomputed together.
    assert!(core.dbg_rebuild_directory());
    assert_summary_matches_bitmap(&core, "after rebuild");

    for (p, layout) in live {
        // SAFETY: each pointer is a distinct live block of `core`.
        unsafe { core.dealloc(p, layout) };
    }
    assert_summary_matches_bitmap(&core, "after freeing everything");
}

#[cfg(not(feature = "numa-aware"))]
#[test]
fn periodic_revalidation_period_scales_with_slot_count() {
    let mut core = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).unwrap();
    // Well past the fixed 64-miss period, so the scaled period differs.
    let _live = push_slots_past(&mut core, 100);
    assert!(core.dbg_directory_is_materialised());
    let fixed = AllocCore::dbg_directory_miss_full_scan_period();
    let max_period = u32::from(u8::MAX);
    assert!(
        core.dbg_table_count().clamp(fixed, max_period) > fixed,
        "setup must reach a scaled period above the fixed one ({fixed})"
    );

    // class 0 (the smallest) is never populated by the SMALL_MAX setup, so
    // every lookup for it is a genuine trusted negative.
    let class_idx = 0usize;
    let size = AllocCore::dbg_block_size(class_idx);
    let layout = Layout::from_size_align(size, 8).unwrap();
    core.dbg_directory_reset_miss_streak();

    let mut drain_buf: Vec<*mut u8> = vec![std::ptr::null_mut(); 256];
    let mut last: *mut u8 = std::ptr::null_mut();
    let mut drive_one_miss = |core: &mut AllocCore, last: &mut *mut u8| {
        if !last.is_null() {
            // Drain the previous carve's refill so the next alloc reaches
            // discovery (same driver as directory_authoritative_miss.rs).
            // SAFETY: `*last` was returned by `core.alloc` and lies in a live
            // segment owned by `core`.
            unsafe {
                core.dbg_drain_freelist_batch(*last, class_idx, &mut drain_buf);
            }
        }
        let p = core.alloc(layout);
        assert!(!p.is_null(), "alloc returned null while driving misses");
        *last = p;
    };

    // Model of the policy: a trusted miss bumps the streak; when the bumped
    // streak reaches the period of the slot count AT THAT LOOKUP (read just
    // before the alloc — a carve after the miss may reserve one more
    // segment), the periodic pass runs and resets it to 0.
    let mut expected = 0u32;
    let mut max_streak = 0u32;
    let mut resets = 0u32;
    for miss in 1..=(2 * max_period) {
        let period = core.dbg_table_count().clamp(fixed, max_period);
        drive_one_miss(&mut core, &mut last);
        expected = if expected + 1 < period {
            expected + 1
        } else {
            0
        };
        let streak = core.dbg_directory_miss_streak_for_class(class_idx);
        assert_eq!(
            streak, expected,
            "miss {miss}: streak {streak} != model {expected} (period {period}); a \
             premature 0 means the periodic scan fired at the fixed period"
        );
        max_streak = max_streak.max(streak);
        if streak == 0 {
            resets += 1;
        }
    }
    assert!(
        max_streak >= fixed,
        "non-vacuity: the streak must run past the fixed period {fixed} without a \
         reset (max seen {max_streak})"
    );
    assert!(
        resets >= 2,
        "the scaled periodic pass must still fire and reset (resets seen {resets})"
    );
}

#[cfg(not(feature = "numa-aware"))]
#[test]
fn segment_directory_mutators_keep_class_summary_exact() {
    use sefer_segment::segment::segment_directory::{SegmentDirectory, WORDS_PER_CLASS};
    use std::collections::HashSet;

    // The directory is OS-zero valid (it is reserved zeroed in production),
    // so a zeroed heap allocation is a valid empty directory.
    let dir_layout = Layout::new::<SegmentDirectory>();
    // SAFETY: `dir_layout` has non-zero size; the zeroed bytes are a valid
    // `SegmentDirectory` (all fields are integer arrays) and the pointer
    // comes from the global allocator with that exact layout, as
    // `Box::from_raw` requires.
    let mut dir: Box<SegmentDirectory> = unsafe {
        let p = std::alloc::alloc_zeroed(dir_layout).cast::<SegmentDirectory>();
        assert!(!p.is_null(), "directory allocation failed");
        Box::from_raw(p)
    };
    let classes = dir.class_set_bits.len();
    // A small slot window so re-sets, re-clears and slot-wide clears collide
    // often; one slot sits in the last word to exercise the word index.
    let slot_pool: Vec<usize> = (0..96).chain([WORDS_PER_CLASS * 64 - 1]).collect();
    let mut model: HashSet<(usize, usize)> = HashSet::new();
    let mut rng = 0xD1B5_4A32_D192_ED03u64;
    let mut cleared_set_bits = 0u32;
    for op in 0..20_000 {
        let c = (next_rand(&mut rng) % classes as u64) as usize;
        let s = slot_pool[(next_rand(&mut rng) % slot_pool.len() as u64) as usize];
        match next_rand(&mut rng) % 8 {
            0..=3 => {
                dir.set_bit(0, c, s);
                model.insert((c, s));
            }
            4 | 5 => {
                dir.clear_bit(0, c, s);
                if model.remove(&(c, s)) {
                    cleared_set_bits += 1;
                }
            }
            6 => {
                dir.clear_bit_all_nodes(c, s);
                if model.remove(&(c, s)) {
                    cleared_set_bits += 1;
                }
            }
            _ => {
                dir.clear_slot(s);
                let before = model.len();
                model.retain(|&(_, slot)| slot != s);
                cleared_set_bits += (before - model.len()) as u32;
            }
        }
        let expected = model.iter().filter(|&&(mc, _)| mc == c).count() as u32;
        assert_eq!(
            dir.class_set_bits[c], expected,
            "op {op}: class {c} summary diverged from the set model"
        );
    }
    assert!(
        cleared_set_bits > 1000,
        "non-vacuity: the clear paths must remove many set bits ({cleared_set_bits})"
    );
    for c in 0..classes {
        let pop: u32 = dir.class_nonempty_by_node[0][c]
            .iter()
            .map(|w| w.count_ones())
            .sum();
        let expected = model.iter().filter(|&&(mc, _)| mc == c).count() as u32;
        assert_eq!(
            pop, expected,
            "class {c}: bitmap diverged from the set model"
        );
        assert_eq!(
            dir.class_set_bits[c], pop,
            "class {c}: summary != bitmap popcount at the end"
        );
    }
}
