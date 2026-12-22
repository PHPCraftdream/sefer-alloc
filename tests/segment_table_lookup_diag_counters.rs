//! Task #362 — enable/reset/snapshot semantics of the per-thread
//! canonical/bank lookup diagnostic observers
//! (`sefer_segment::support::counters_impl::lookup_diag`, exposed at
//! `AllocCore` as `dbg_lookup_diag_enable` / `dbg_lookup_diag_disable` /
//! `dbg_lookup_diag_active` / `dbg_lookup_diag_reset` /
//! `dbg_lookup_diag_snapshot` / `dbg_lookup_diag_take`).
//!
//! The counters instrument the read-only `SegmentTable::canonical_base_of`
//! memo → `own_cache` → `hash_find` chain plus the bank probe mechanism
//! (`bank_find` / `bank_probe_arm`). They are pure per-thread `Cell` state,
//! inactive (and bump-free) unless explicitly enabled on the current thread,
//! and never change what `canonical_base_of` returns.
//!
//! Driver of the read-only canonical path:
//! `AllocCore::dbg_live_count_for(ptr)` — the established `internals` diag
//! accessor whose only lookup primitive is `canonical_base_of`.
//!
//! All tests here require `bench-internals`; without it the counters, the
//! `dbg_lookup_diag_*` accessors and this file's body are compiled out.

#![cfg(all(
    feature = "alloc-core",
    feature = "bench-internals",
    feature = "internals"
))]

use core::alloc::Layout;
use sefer_alloc::alloc_core::AllocCore;
use std::sync::Mutex;

// The diagnostic state is PER-THREAD, but the driver allocators and the
// process-wide counters these tests orbit (`dbg_live_count_for` traffic on a
// shared `AllocCore`) are not: serialize with the SAME established
// `static TEST_LOCK: Mutex<()>` + guard pattern already used in
// `tests/segment_table_contains_base_tier1_counters.rs` and siblings for
// tests reading diagnostic counters.
static TEST_LOCK: Mutex<()> = Mutex::new(());

fn zeros() -> [u64; 8] {
    [0; 8]
}

/// While DISABLED, no canonical/bank lookup traffic moves any counter, and
/// `dbg_lookup_diag_active` reports false.
#[test]
fn disabled_diagnostic_does_not_count() {
    let _guard = TEST_LOCK.lock().unwrap();
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    AllocCore::dbg_lookup_diag_disable();
    AllocCore::dbg_lookup_diag_reset();

    let layout = Layout::from_size_align(16, 8).unwrap();
    let p = ac.alloc(layout);
    assert!(!p.is_null());

    assert!(!AllocCore::dbg_lookup_diag_active());

    for _ in 0..8 {
        let _ = ac.dbg_live_count_for(p);
    }

    let s = AllocCore::dbg_lookup_diag_snapshot();
    assert_eq!(
        [
            s.canonical_calls,
            s.memo_misses,
            s.own_cache_misses,
            s.hash_find_fallback,
            s.hash_find_bank_probe,
            s.bank_find_calls,
            s.bank_find_hits,
            s.bank_chance
        ],
        zeros(),
        "disabled diagnostic must not count any canonical/bank lookup"
    );
}

/// enable/reset/snapshot semantics: snapshot does NOT clear; reset clears
/// without changing the active state; disable flips `active` to false.
#[test]
fn enable_reset_snapshot_semantics() {
    let _guard = TEST_LOCK.lock().unwrap();
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    let layout = Layout::from_size_align(16, 8).unwrap();
    let p = ac.alloc(layout);
    assert!(!p.is_null());

    AllocCore::dbg_lookup_diag_reset();
    AllocCore::dbg_lookup_diag_enable();
    assert!(AllocCore::dbg_lookup_diag_active());

    let _ = ac.dbg_live_count_for(p);

    let a = AllocCore::dbg_lookup_diag_snapshot();
    assert!(a.canonical_calls >= 1, "canonical call must be counted");
    assert!(a.memo_misses >= 1, "cold memo must miss at least once");

    // snapshot does not clear: a second snapshot reads identical values.
    let b = AllocCore::dbg_lookup_diag_snapshot();
    assert_eq!(a, b, "snapshot must not clear the counters");

    // reset clears the counters but keeps the diagnostic active.
    AllocCore::dbg_lookup_diag_reset();
    let c = AllocCore::dbg_lookup_diag_snapshot();
    assert_eq!(
        [
            c.canonical_calls,
            c.memo_misses,
            c.own_cache_misses,
            c.hash_find_fallback,
            c.hash_find_bank_probe,
            c.bank_find_calls,
            c.bank_find_hits,
            c.bank_chance
        ],
        zeros(),
        "reset must zero every counter"
    );
    assert!(
        AllocCore::dbg_lookup_diag_active(),
        "reset must not disable"
    );

    // disable flips active off; counters are retained, not cleared.
    let _ = ac.dbg_live_count_for(p);
    AllocCore::dbg_lookup_diag_disable();
    assert!(!AllocCore::dbg_lookup_diag_active());
    let d = AllocCore::dbg_lookup_diag_snapshot();
    assert!(
        d.canonical_calls >= 1,
        "disable keeps the counted values (retention, not clear)"
    );
}

/// Tier accounting over the read-only `canonical_base_of` chain: every call
/// is a canonical call; the read-only path never fills the memo or the
/// own_cache, so repeated probes of the SAME live pointer miss memo and
/// own_cache each time and fall through to tier 2 exactly once per call
/// (split between ordinary fallback and bank-hit cost probes), with at
/// least one diagnostic `bank_find` probe per tier-2 fallback. The lookup
/// RESULT is identical with the diagnostic on and off.
#[test]
fn enabled_counts_follow_the_readonly_chain_and_result_is_unchanged() {
    let _guard = TEST_LOCK.lock().unwrap();
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    let layout = Layout::from_size_align(16, 8).unwrap();
    let p = ac.alloc(layout);
    assert!(!p.is_null());

    // Reference result with the diagnostic OFF.
    AllocCore::dbg_lookup_diag_disable();
    let off = ac.dbg_live_count_for(p);

    AllocCore::dbg_lookup_diag_reset();
    AllocCore::dbg_lookup_diag_enable();

    const N: u64 = 5;
    for _ in 0..N {
        let on = ac.dbg_live_count_for(p);
        assert_eq!(on, off, "the diagnostic must not change the lookup result");
    }

    let s = AllocCore::dbg_lookup_diag_take();
    AllocCore::dbg_lookup_diag_disable();

    assert_eq!(
        s.canonical_calls, N,
        "exactly one canonical_base_of call per dbg_live_count_for"
    );
    assert_eq!(
        s.memo_misses, N,
        "the read-only path never fills the memo: every call misses it"
    );
    assert_eq!(
        s.own_cache_misses, N,
        "the read-only path never fills own_cache: every call misses it"
    );
    assert_eq!(
        s.hash_find_fallback + s.hash_find_bank_probe,
        N,
        "exactly one attributed tier-2 hash_find per call"
    );
    assert!(
        s.bank_find_calls >= N,
        "each attributed fallback runs at least one diagnostic bank probe"
    );
    assert!(s.bank_find_hits <= s.bank_find_calls);

    // take() cleared the window: a fresh snapshot is zero.
    let after = AllocCore::dbg_lookup_diag_snapshot();
    assert_eq!(
        [
            after.canonical_calls,
            after.memo_misses,
            after.own_cache_misses,
            after.hash_find_fallback,
            after.hash_find_bank_probe,
            after.bank_find_calls,
            after.bank_find_hits,
            after.bank_chance
        ],
        zeros(),
        "take() must clear the window for the next run"
    );
    // Cleanup for the next test in this file (they are serialized anyway).
    AllocCore::dbg_lookup_diag_reset();
}
