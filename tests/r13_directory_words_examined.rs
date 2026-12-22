#![cfg(all(
    feature = "production",
    feature = "internals",
    not(feature = "numa-aware")
))]
// R13-01 regression: `directory_words_examined` must count EVERY u64 word
// inspected by the per-class directory bitmap scan — including the
// all-zero words the pre-fix code skipped after its `bits == 0` `continue`,
// so a negative lookup over an empty materialized bitmap reported a zero
// delta. Increments are `alloc-stats`-gated: this file compiles with and
// without the feature and asserts delta == inspected words (on) / delta
// == 0 (off), with identical search outcomes. Setup mirrors
// tests/r12_03_routed_directory_negative.rs on a plain non-routed owner
// core — the counter is exercised by the shared directory scan, not routed
// trust-negative semantics.
//
// P265 (task #229) extension: the walk is now BOUNDED to
// `ceil(SegmentTable::count() / 64)` words — `count` is the slot
// high-water mark, so words at or beyond that index can only name slots
// that were never registered. Scenario B asserts the empty-directory miss
// examines exactly the bound; scenario D asserts a candidate at the
// HIGH slot (`count - 1`) is still found; scenario E asserts a sparse
// table with recycled slots uses the HIGH-WATER count (not the live
// count) for both the empty miss and a candidate re-registered into the
// top recycled slot.

use core::alloc::Layout;
use sefer_alloc::{AllocCore, SegmentLayout};

/// One `#[test]` fn on purpose: the three scenarios share the
/// process-global diagnostic counter, so they run sequentially inside a
/// single test with a delta snapshot taken around each probed call (no
/// same-binary cross-test races, independent of `--test-threads`).
#[test]
fn words_examined_counts_every_inspected_directory_word() {
    // ── Scenario A: absent directory ────────────────────────────────────
    // A fresh core has no materialised sidecar: the class-0 lookup must
    // attribute no word examinations. This distinguishes "no directory"
    // from "directory with an all-zero bitmap" (scenario B). The search
    // OUTCOME is deliberately not asserted here — bootstrap primordial
    // state is not this slice's contract; only the counter attribution is.
    let mut core = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("core");
    assert!(
        !core.dbg_directory_is_materialised(),
        "fresh core must not start with a materialised directory"
    );
    let before = AllocCore::dbg_directory_words_examined();
    let _ = core.dbg_find_segment_with_free(0);
    assert_eq!(
        AllocCore::dbg_directory_words_examined() - before,
        0,
        "absent directory must examine no words"
    );

    // ── Scenario B: materialised directory, all-zero class-0 bitmap ─────
    // Allocate distinct largest-small-class roots until the sidecar is
    // materialised, without populating class zero. The negative class-0
    // lookup walks only the in-bound prefix — `ceil(table count / 64)`
    // words (see the P265 assertion below); the pre-P265 implementation
    // scanned the whole word array and counted every zero word. On the
    // pre-fix code this delta was 0 — that historical R13 zero-counter
    // regression note is unrelated to the P265 bound checked here.
    let large_class = Layout::from_size_align(SegmentLayout::SMALL_MAX, 1).unwrap();
    let mut large_class_live = Vec::new();
    for _ in 0..4096 {
        let ptr = core.alloc(large_class);
        assert!(!ptr.is_null(), "setup allocation failed");
        large_class_live.push(ptr);
        if core.dbg_directory_is_materialised() {
            break;
        }
    }
    assert!(
        core.dbg_directory_is_materialised(),
        "setup crosses directory threshold"
    );
    let slots = core.dbg_table_count() as usize;
    for slot in 0..slots {
        assert_eq!(
            core.dbg_directory_get_bit(0, slot),
            Some(false),
            "class-0 bit must be unset for every registered slot"
        );
    }
    core.dbg_directory_reset_miss_streak();
    #[cfg(feature = "alloc-stats")]
    let words_per_class =
        u64::try_from(AllocCore::dbg_words_per_class()).expect("bounded word count fits u64");
    let before = AllocCore::dbg_directory_words_examined();
    assert!(
        core.dbg_find_segment_with_free(0).is_none(),
        "all-zero class-0 bitmap must yield a negative lookup"
    );
    let empty_delta = AllocCore::dbg_directory_words_examined() - before;
    #[cfg(feature = "alloc-stats")]
    {
        // P265 (task #229): the materialized-directory walk is BOUNDED to
        // `ceil(table high-water / 64)` words — words at or beyond that
        // index can only name slots `>= count` (`count` is the slot
        // high-water mark: `register` recycles a slot strictly below it or
        // appends AT it and increments; recycle never shrinks it), so those
        // words are skipped AND un-counted. With `slots` well under
        // `MAX_SEGMENTS` this is strictly smaller than the full
        // `words_per_class` the pre-P265 code walked.
        let bound = u64::try_from(slots.div_ceil(64)).expect("bounded word count fits u64");
        assert!(
            bound < words_per_class,
            "setup intends a count whose bound sits strictly inside the word array"
        );
        assert_eq!(
            empty_delta, bound,
            "empty materialized bitmap must count exactly the ceil(count/64) \
             in-bound words (empty-directory miss bound)"
        );
    }
    #[cfg(not(feature = "alloc-stats"))]
    assert_eq!(
        empty_delta, 0,
        "with alloc-stats off the counter must read 0"
    );

    // ── Scenario C: nonempty bitmap, early return at the set word ───────
    // Two class-0 blocks land on one fresh root; freeing one publishes its
    // root's bit while the other stays live (root not released). The
    // positive lookup must stop at that word: delta == target word index
    // + 1, with every earlier word verified zero — the scan returns at the
    // winning word instead of walking on.
    let class_zero = Layout::from_size_align(AllocCore::dbg_block_size(0), 8).unwrap();
    let a = core.alloc(class_zero);
    let b = core.alloc(class_zero);
    assert!(
        !a.is_null() && !b.is_null(),
        "class-0 setup allocation failed"
    );
    assert_eq!(
        SegmentLayout::segment_base_of(a as usize),
        SegmentLayout::segment_base_of(b as usize),
        "back-to-back allocations should share a root"
    );
    // SAFETY: `a` is a live class-zero allocation, freed exactly once.
    unsafe { core.dealloc(a, class_zero) };
    let target_slot = core.dbg_segment_id_of(a) as usize;
    assert_eq!(
        core.dbg_directory_get_bit(0, target_slot),
        Some(true),
        "freed class-0 block must publish its root's bit"
    );
    let target_word = target_slot / 64;
    for slot in 0..target_word * 64 {
        assert_eq!(
            core.dbg_directory_get_bit(0, slot),
            Some(false),
            "slot {slot} precedes the set word and must be unset"
        );
    }
    core.dbg_directory_reset_miss_streak();
    let before = AllocCore::dbg_directory_words_examined();
    let found = core.dbg_find_segment_with_free(0);
    assert!(found.is_some(), "published class-0 bit must validate");
    let hit_delta = AllocCore::dbg_directory_words_examined() - before;
    #[cfg(feature = "alloc-stats")]
    assert_eq!(
        hit_delta,
        u64::try_from(target_word + 1).expect("bounded word count fits u64"),
        "positive lookup must count the winning word and stop there"
    );
    #[cfg(not(feature = "alloc-stats"))]
    assert_eq!(hit_delta, 0, "with alloc-stats off the counter must read 0");

    // ── Scenario D: a candidate at the HIGH slot is found ────────────────
    // (P265, task #229.) The bounded window names the slots `[0, count)`; the
    // highest slot it can name is `count - 1`. The candidate class is the
    // LARGEST small class: its refill batch fills the bin of the very segment
    // its own allocation opens, so the allocation that grows the table by one
    // slot returns a block of the fresh segment and leaves free blocks of the
    // same class there, whatever the size-class composition is (`medium-classes`
    // included). A second block keeps that segment live while the first is
    // freed, which leaves the class bit of the high-water slot set, exactly as
    // scenario C does for class 0. After force-clearing every OTHER set bit of
    // the class (test-only `dbg_directory_force_clear_bit` seam, the
    // manufactured-drift discipline of tests/directory_authoritative_miss.rs
    // test 3) the bounded lookup must still reach the highest in-bound word and
    // return exactly that segment, examining exactly `ceil(count / 64)` words.
    let large_idx = core
        .dbg_layout_class_for(large_class)
        .expect("the largest small class has a class index");
    let count_before_d = core.dbg_table_count() as usize;
    let mut d_tries = 0usize;
    let d_first = loop {
        let ptr = core.alloc(large_class);
        assert!(!ptr.is_null(), "scenario D setup allocation failed");
        if core.dbg_table_count() as usize > count_before_d {
            break ptr;
        }
        large_class_live.push(ptr);
        d_tries += 1;
        assert!(d_tries < 4096, "scenario D never opened a fresh segment");
    };
    let d_count = core.dbg_table_count() as usize;
    let d_slot = core.dbg_segment_id_of(d_first) as usize;
    assert_eq!(
        d_slot,
        d_count - 1,
        "the fresh segment must sit at the high-water slot"
    );
    let d_second = core.alloc(large_class);
    assert!(!d_second.is_null(), "scenario D second allocation failed");
    large_class_live.push(d_second);
    assert_eq!(
        SegmentLayout::segment_base_of(d_first as usize),
        SegmentLayout::segment_base_of(d_second as usize),
        "back-to-back allocations should share the fresh segment"
    );
    // SAFETY: `d_first` is a live allocation of `large_class`, freed exactly once.
    unsafe { core.dealloc(d_first, large_class) };
    assert_eq!(
        core.dbg_directory_get_bit(large_idx, d_slot),
        Some(true),
        "the class bit of the high-water slot must be set"
    );
    for slot in 0..d_slot {
        if core.dbg_directory_get_bit(large_idx, slot) == Some(true) {
            assert!(
                core.dbg_directory_force_clear_bit(large_idx, slot),
                "force-clear of the competing class bit at slot {slot}"
            );
        }
    }
    core.dbg_directory_reset_miss_streak();
    let before = AllocCore::dbg_directory_words_examined();
    let found = core.dbg_find_segment_with_free(large_idx);
    assert!(found.is_some(), "the high-slot candidate must be found");
    assert_eq!(
        found.expect("checked above") as usize,
        SegmentLayout::segment_base_of(d_second as usize),
        "the lookup must return the high-slot segment"
    );
    let d_delta = AllocCore::dbg_directory_words_examined() - before;
    #[cfg(feature = "alloc-stats")]
    assert_eq!(
        d_delta,
        u64::try_from(d_count.div_ceil(64)).expect("bounded word count fits u64"),
        "the bounded walk must examine exactly the ceil(count/64) in-bound words"
    );
    #[cfg(not(feature = "alloc-stats"))]
    let _ = d_delta;

    // ── Scenario E: sparse table with RECYCLED slots — the bound uses the
    //    HIGH-WATER count, not the live count ─────────────────────────────
    // (P265, task #229.) Grow the high-water into a second word with LARGE
    // segments (one table slot each; only the header page is touched), then
    // free them: each free UNREGISTERS the large segment — slot NULLed, index
    // pushed on the recycle free-list, `count` UNCHANGED (recycle never
    // shrinks the high-water mark; tests/segment_table_o1.rs pins this). The
    // table is now sparse inside its window. Two observable consequences:
    //   (a) an empty-class miss examines exactly `ceil(high-water / 64)`
    //       words — strictly MORE than the words a live-slot-count bound would
    //       name, because the recycled slots sit beyond the live window (the
    //       counterfactual assertion below);
    //   (b) a candidate re-registered INTO the top recycled slot (free-list
    //       LIFO: the last-freed large's slot) is STILL found, in the last
    //       in-bound word — a live-count bound would stop one word short.
    let large_layout = Layout::from_size_align(SegmentLayout::SMALL_MAX + 1, 1).unwrap();
    let mut larges: Vec<*mut u8> = Vec::new();
    while core.dbg_table_count() <= 65 {
        let p = core.alloc(large_layout);
        assert!(!p.is_null(), "scenario E large setup allocation failed");
        larges.push(p);
    }
    assert!(
        larges.len() >= 3,
        "scenario E needs several large segments to make the table sparse"
    );
    let high_water = core.dbg_table_count() as usize;
    for p in &larges {
        // SAFETY: each pointer is a live large allocation, freed exactly once.
        unsafe { core.dealloc(*p, large_layout) };
    }
    // High-water preserved; slots recycled (sparse window).
    assert_eq!(
        core.dbg_table_count() as usize,
        high_water,
        "recycle must not shrink the high-water count"
    );
    assert!(
        !core.dbg_contains_base(larges[0]),
        "a freed large segment must be recycled (slot NULLed)"
    );
    // Counterfactual: after one re-registration into a recycled slot the LIVE
    // count is `high_water - larges.len() + 1`; a bound derived from it must
    // name strictly fewer words than the high-water bound, and the top
    // recycled slot (`high_water - 1`) must sit beyond it.
    let live_after_rereg = high_water - (larges.len() - 1);
    assert!(
        live_after_rereg.div_ceil(64) < high_water.div_ceil(64) && live_after_rereg < high_water,
        "setup must make a live-count bound strictly smaller than the high-water bound"
    );

    let fresh_class = 1usize;
    assert_ne!(
        fresh_class, large_idx,
        "the empty class must differ from the candidate class"
    );
    // (a) empty-directory miss on a never-used class: exactly
    //     `ceil(high-water / 64)` words over the sparse table.
    core.dbg_directory_reset_miss_streak();
    let before = AllocCore::dbg_directory_words_examined();
    assert!(
        core.dbg_find_segment_with_free(fresh_class).is_none(),
        "a never-used class bitmap must be empty"
    );
    let e_miss_delta = AllocCore::dbg_directory_words_examined() - before;
    #[cfg(feature = "alloc-stats")]
    assert_eq!(
        e_miss_delta,
        u64::try_from(high_water.div_ceil(64)).expect("bounded word count fits u64"),
        "the empty miss over the sparse table must use the HIGH-WATER bound"
    );
    #[cfg(not(feature = "alloc-stats"))]
    let _ = e_miss_delta;

    // (b) candidate in a recycled slot at the top of the window. The recycle
    //     free-list is LIFO (the last-freed large owned exactly `top_slot`), so
    //     the allocations that need a fresh segment re-register recycled slots
    //     in turn until the top one is reached; the high-water must never grow
    //     meanwhile. The first block of that segment and a second one that
    //     keeps it live are allocated, the first is freed, and the class bit of
    //     `top_slot` is set as in scenario D.
    let top_slot = high_water - 1;
    let mut e_tries = 0usize;
    let e_first = loop {
        let p = core.alloc(large_class);
        assert!(!p.is_null(), "scenario E setup allocation failed");
        assert!(
            core.dbg_table_count() as usize <= high_water,
            "scenario E exhausted the recycle list before the top slot"
        );
        if core.dbg_segment_id_of(p) as usize == top_slot {
            break p;
        }
        large_class_live.push(p);
        e_tries += 1;
        assert!(
            e_tries < 4096,
            "scenario E never reached the top recycled slot"
        );
    };
    let e_second = core.alloc(large_class);
    assert!(!e_second.is_null(), "scenario E second allocation failed");
    large_class_live.push(e_second);
    assert_eq!(
        SegmentLayout::segment_base_of(e_first as usize),
        SegmentLayout::segment_base_of(e_second as usize),
        "back-to-back allocations should share the re-registered segment"
    );
    // SAFETY: `e_first` is a live allocation of `large_class`, freed exactly once.
    unsafe { core.dealloc(e_first, large_class) };
    assert_eq!(
        core.dbg_directory_get_bit(large_idx, top_slot),
        Some(true),
        "the class bit of the recycled top slot must be set"
    );
    for slot in 0..top_slot {
        if core.dbg_directory_get_bit(large_idx, slot) == Some(true) {
            assert!(
                core.dbg_directory_force_clear_bit(large_idx, slot),
                "force-clear of the competing class bit at slot {slot}"
            );
        }
    }
    core.dbg_directory_reset_miss_streak();
    let before = AllocCore::dbg_directory_words_examined();
    let found = core.dbg_find_segment_with_free(large_idx);
    assert!(found.is_some(), "the recycled-slot candidate must be found");
    assert_eq!(
        found.expect("checked above") as usize,
        SegmentLayout::segment_base_of(e_second as usize),
        "the lookup must return the recycled-slot segment"
    );
    let e_hit_delta = AllocCore::dbg_directory_words_examined() - before;
    #[cfg(feature = "alloc-stats")]
    assert_eq!(
        e_hit_delta,
        u64::try_from(high_water.div_ceil(64)).expect("bounded word count fits u64"),
        "the hit in the last in-bound word must examine exactly the bound"
    );
    #[cfg(not(feature = "alloc-stats"))]
    let _ = e_hit_delta;

    // ── Teardown: release the remaining live allocations. ───────────────
    for ptr in large_class_live {
        // SAFETY: each pointer is live, distinct, and freed once here.
        unsafe { core.dealloc(ptr, large_class) };
    }
    // SAFETY: `b` is a live class-zero allocation, freed exactly once.
    unsafe { core.dealloc(b, class_zero) };
}
