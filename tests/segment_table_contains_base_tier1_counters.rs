//! R32-10 (task #501, F2) — coverage for the new
//! `CONTAINS_BASE_TIER1_HITS`/`CONTAINS_BASE_TIER1_MISSES` path-activation
//! oracle: `AllocCore::dbg_contains_base_tier1_hits` /
//! `dbg_contains_base_tier1_misses` (and their `HeapCore` delegations).
//!
//! Two counterfactual-shaped tests: one proves a REPEATED free of the SAME
//! recently-touched segment is observed as an all-hits run (the cache slot
//! stays warm across mutable canonical lookups); the other proves that
//! calling `SegmentTable::dbg_hash_contains_only` (the Tier-2-only bypass
//! hook used by the pre-existing R23-3 isolation gate) does NOT move these
//! new counters at all — confirming the counters are wired to the mutable
//! canonical Tier-1 check, not to Tier-2 traffic in general
//! (a wiring bug that swapped which function increments would otherwise be
//! silently invisible: both hooks ultimately touch the same hash table).
//!
//! Both tests require `bench-internals`; without it, the counters and this
//! integration test's body are compiled out.

#![cfg(all(
    all(feature = "alloc-core", feature = "bench-internals"),
    feature = "internals"
))]

use core::alloc::Layout;
use sefer_alloc::alloc_core::AllocCore;
use std::sync::Mutex;

// `CONTAINS_BASE_TIER1_HITS`/`CONTAINS_BASE_TIER1_MISSES` are PROCESS-WIDE
// static atomics shared across every `AllocCore` in the process. `cargo test`
// runs the two tests in this file in parallel by default, and both read a
// before/after delta on these same counters — a parallel sibling test's
// mutable canonical lookup traffic mid-sequence would pollute the other's delta,
// exactly the pre-existing flaky-test class already documented in
// `docs/CORRECTNESS_OPEN_ITEMS.md`'s "Recently resolved" item 1. Found here
// via `npm run check`'s own `--all-features` step: one flaky repro,
// `hits_delta=31 misses_delta=2` against an expected `N=32`; confirmed as a
// parallelism artifact (passed clean under `--test-threads=1`), then fixed
// with this serialization and reverified with 5 full multi-threaded reruns
// (default `cargo test` scheduling), all clean. Serializes with the SAME
// established `static TEST_LOCK: Mutex<()>` + guard pattern already used in
// `tests/directory_authoritative_miss.rs`,
// `tests/alloc_zeroed_fresh_large_skip.rs`,
// `tests/r13_3_magazine_virgin_hit_skips_zero.rs`,
// `tests/r21_2_opt_h_stage1_precondition_probe.rs`, and
// `tests/r14_4_promotion_free_correctness.rs` for tests reading process-wide
// diagnostic counters.
static TEST_LOCK: Mutex<()> = Mutex::new(());

/// Repeated own-thread frees of blocks from the SAME segment must be
/// observed as Tier-1 HITS after the first touch establishes the cache
/// entry: `AllocCore::dealloc` calls the cache-filling
/// `canonical_block_of` on every dealloc, the same owner-root lookup used by
/// `HeapCore::dealloc_routing` under `alloc-xthread`. Thus N
/// deallocs of blocks living in ONE segment (well within `OWN_CACHE_SIZE`)
/// must show `hits >= N-1` (the very first call may be a genuine miss if
/// this is the first-ever probe for that base; every call after the base is
/// cached must hit).
#[test]
fn repeated_same_segment_frees_are_observed_as_tier1_hits() {
    let _guard = TEST_LOCK.lock().unwrap();
    let mut ac = AllocCore::new().expect("primordial");
    AllocCore::dbg_reset_contains_base_tier1_counters();

    let layout = Layout::from_size_align(16, 8).unwrap();
    const N: usize = 32;
    let mut ptrs = Vec::with_capacity(N);
    for _ in 0..N {
        let p = ac.alloc(layout);
        assert!(!p.is_null());
        ptrs.push(p);
    }

    let hits_before = AllocCore::dbg_contains_base_tier1_hits();
    let misses_before = AllocCore::dbg_contains_base_tier1_misses();

    for &p in &ptrs {
        // SAFETY (R6-MS-1/2): honoring the `unsafe fn` contract — each
        // pointer was returned by a prior matching alloc above, is live, and
        // is freed exactly once here.
        unsafe { ac.dealloc(p, layout) };
    }

    let hits_after = AllocCore::dbg_contains_base_tier1_hits();
    let misses_after = AllocCore::dbg_contains_base_tier1_misses();
    let hits_delta = hits_after - hits_before;
    let misses_delta = misses_after - misses_before;

    assert_eq!(
        hits_delta + misses_delta,
        N as u64,
        "expected exactly one mutable canonical lookup per dealloc (N={N}); \
         hits_delta={hits_delta} misses_delta={misses_delta}"
    );
    // All N blocks live in the SAME (primordial) segment, well within
    // OWN_CACHE_SIZE. The first dealloc may miss (the cache starts all-null;
    // see `SegmentTable::from_primordial`); every call after that
    // first one must hit, since the base was just proven present and cached.
    assert!(
        misses_delta <= 1,
        "expected at most one cold-start Tier-2 fallback for the very first \
         probe of this segment's base, then all-hits thereafter \
         (misses_delta={misses_delta}, hits_delta={hits_delta})"
    );
    assert_eq!(
        hits_delta + misses_delta,
        N as u64,
        "sanity: every dealloc must produce exactly one mutable canonical lookup"
    );
    assert!(
        hits_delta >= (N as u64) - 1,
        "same-segment repeated frees must be Tier-1 hits after the first \
         cold-start probe (hits_delta={hits_delta}, N={N})"
    );
}

/// `SegmentTable::dbg_hash_contains_only` (exposed at `AllocCore` as
/// `dbg_hash_contains_only`) is the PRE-EXISTING R23-3 Tier-2-only bypass
/// hook: it calls `hash_contains` directly, deliberately skipping the
/// Tier-1 `own_cache` check `canonical_base_of_mut` performs. The counters must
/// NOT move when this bypass hook is called — they are wired specifically
/// inside `canonical_base_of_mut`, not inside `hash_contains` (if
/// they had been wired into `hash_contains`, calling the bypass hook would
/// wrongly inflate `misses`, corrupting the hit-rate this oracle exists to
/// report honestly).
#[test]
fn hash_contains_only_bypass_hook_does_not_move_the_new_counters() {
    let _guard = TEST_LOCK.lock().unwrap();
    let mut ac = AllocCore::new().expect("primordial");
    let layout = Layout::from_size_align(16, 8).unwrap();
    let p = ac.alloc(layout);
    assert!(!p.is_null());

    // `dbg_hash_contains_only` takes a segment BASE (compared by value only,
    // never dereferenced -- see its own doc comment), not an arbitrary
    // in-segment pointer. `p` itself need not be a true segment base for
    // this test's actual claim ("calling this OTHER function never moves
    // the new Tier-1 counters") to hold -- the claim is about which
    // function's body increments the statics, independent of whether the
    // probe itself would find a match. `dbg_contains_base(p)` (which DOES
    // derive the base internally via `os::segment_base_of_ptr`) is used
    // first only to prove `p`'s segment is genuinely registered, i.e. that
    // this is a realistic, non-degenerate probe target.
    assert!(ac.dbg_contains_base(p), "p must be registered");

    AllocCore::dbg_reset_contains_base_tier1_counters();
    let hits_before = AllocCore::dbg_contains_base_tier1_hits();
    let misses_before = AllocCore::dbg_contains_base_tier1_misses();

    // Call the Tier-2-only bypass hook several times. It takes a BASE, not
    // an arbitrary pointer; `p` itself is not necessarily segment-aligned,
    // but `dbg_hash_contains_only` only compares the value against table
    // entries (no dereference), so passing `p` unmodified is a well-defined
    // (if guaranteed-`false`) call that still proves the counters are inert
    // for this function -- the interesting claim is "the new statics never
    // move from calling this OTHER function", which holds regardless of
    // whether the probe itself hits or misses inside hash_contains.
    for _ in 0..8 {
        let _ = ac.dbg_hash_contains_only(p);
    }

    let hits_after = AllocCore::dbg_contains_base_tier1_hits();
    let misses_after = AllocCore::dbg_contains_base_tier1_misses();
    assert_eq!(
        hits_after, hits_before,
        "dbg_hash_contains_only (the Tier-2-only bypass) must not move CONTAINS_BASE_TIER1_HITS"
    );
    assert_eq!(
        misses_after, misses_before,
        "dbg_hash_contains_only (the Tier-2-only bypass) must not move CONTAINS_BASE_TIER1_MISSES"
    );

    // SAFETY (R6-MS-1/2): `p` is a live allocation owned by `ac`, freed
    // exactly once here.
    unsafe { ac.dealloc(p, layout) };
}

/// Task #247: a heap of more segments than `own_cache` has slots must still resolve its own
/// frees from Tier-1 once each segment has been looked up: the own-segment bank holds the exact
/// bases beyond the 32 `own_cache` slots. The first pass over the segments fills the caches (it
/// may miss), the second pass over the same segments must not fall to the hash table again.
///
/// The 48 segments are chosen so that their bases map to pairwise distinct bank slots (the
/// operating system decides the addresses; more segments are allocated until enough qualify), so
/// no entry of the first pass can be displaced and the second pass must not miss at all.
///
/// Counterfactual: without the bank only the 32 `own_cache` slots and the one-entry memo can hold
/// a base, so at most 33 of the 48 keys are cached when the second pass starts and a lookup never
/// warms a key that is still to come: at least 15 misses on any address layout.
#[cfg(not(miri))]
#[test]
fn frees_across_more_segments_than_own_cache_slots_hit_tier1_on_the_second_pass() {
    const SEGMENTS: usize = 48;
    const SEGMENT_SHIFT: usize = 22;
    // Mirror of `OWN_BANK_SIZE` (`pub(crate)` in sefer-segment): used only to choose the
    // segments, never as the value under test (that is the counters).
    const BANK_SLOTS: usize = 512;
    let _guard = TEST_LOCK.lock().unwrap();
    let mut ac = AllocCore::new().expect("primordial");
    let layout = Layout::from_size_align(4096, 8).unwrap();

    let mut by_segment: std::collections::BTreeMap<usize, Vec<*mut u8>> = Default::default();
    let chosen: Vec<usize> = loop {
        let p = ac.alloc(layout);
        assert!(!p.is_null());
        by_segment
            .entry(p as usize >> SEGMENT_SHIFT)
            .or_default()
            .push(p);
        let mut taken = std::collections::BTreeSet::new();
        let chosen: Vec<usize> = by_segment
            .iter()
            .filter(|(key, blocks)| blocks.len() >= 2 && taken.insert(**key % BANK_SLOTS))
            .map(|(key, _)| *key)
            .collect();
        if chosen.len() >= SEGMENTS {
            break chosen.into_iter().take(SEGMENTS).collect();
        }
    };

    for key in &chosen {
        // SAFETY (R6-MS-1/2): the pointer was returned by a prior matching alloc, is live and
        // is freed exactly once here.
        unsafe { ac.dealloc(by_segment[key][0], layout) };
    }
    AllocCore::dbg_reset_contains_base_tier1_counters();
    for key in &chosen {
        // SAFETY: as above, a different live block of the same segment.
        unsafe { ac.dealloc(by_segment[key][1], layout) };
    }
    let hits = AllocCore::dbg_contains_base_tier1_hits();
    let misses = AllocCore::dbg_contains_base_tier1_misses();
    assert_eq!(
        hits + misses,
        SEGMENTS as u64,
        "one mutable canonical lookup per dealloc (hits={hits} misses={misses})"
    );
    assert_eq!(
        misses, 0,
        "second pass over {SEGMENTS} segments with distinct bank slots fell to the hash table {misses} times"
    );
}
