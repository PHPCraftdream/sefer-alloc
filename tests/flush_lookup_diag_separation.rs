//! Task #362 — FLUSH-specific per-thread lookup diagnostic window
//! (`sefer_segment::support::counters_impl::flush_lookup_diag`, exposed at
//! `AllocCore` as `dbg_flush_lookup_reset` / `dbg_flush_lookup_snapshot` /
//! `dbg_flush_lookup_take`).
//!
//! The mechanism-wide lookup counters (`dbg_lookup_diag_*`) aggregate every
//! `canonical_base_of` caller on the thread; the flush-specific counters
//! cover ONLY the magazine flush candidate lookup
//! (`flush_class_internal`'s single `canonical_base_of` call, wrapped in the
//! pure-closure `with_flush_lookup` scope). These tests prove that
//! separation and that the flush lookup result is identical with the
//! diagnostic off and on.
//!
//! All tests here require `bench-internals` + `internals` (the flush path
//! and every accessor are compiled out otherwise).

#![cfg(all(
    feature = "alloc-core",
    feature = "bench-internals",
    feature = "internals"
))]

use core::alloc::Layout;
use sefer_alloc::alloc_core::AllocCore;
use std::sync::Mutex;

// Per-thread diagnostic state vs shared allocators: same established
// serialization pattern as `tests/segment_table_lookup_diag_counters.rs`.
static TEST_LOCK: Mutex<()> = Mutex::new(());

fn zeros() -> [u64; 7] {
    [0; 7]
}

/// While the diagnostic is DISABLED, a flush performs its candidate lookups
/// but no flush counter moves (the window records nothing).
#[test]
fn disabled_flush_window_records_nothing() {
    let _guard = TEST_LOCK.lock().unwrap();
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    AllocCore::dbg_lookup_diag_disable();
    AllocCore::dbg_lookup_diag_reset();
    AllocCore::dbg_flush_lookup_reset();

    let layout = Layout::from_size_align(16, 8).unwrap();
    let mut blocks = [core::ptr::null_mut(); 8];
    for b in blocks.iter_mut() {
        *b = ac.alloc(layout);
        assert!(!b.is_null());
    }
    // SAFETY: every block is a live 16-byte allocation of class 0 owned by
    // `ac` (same contract as the established `flush_class` tests).
    unsafe { ac.flush_class(0, &blocks) };

    let s = AllocCore::dbg_flush_lookup_snapshot();
    assert_eq!(
        [
            s.canonical_calls,
            s.memo_misses,
            s.own_cache_misses,
            s.bank_probe_calls,
            s.bank_probe_hits,
            s.hash_find_bank_probe,
            s.hash_find_fallback
        ],
        zeros(),
        "disabled diagnostic: the flush window must record nothing"
    );
}

/// SEPARATION: mechanism-wide lookup traffic OUTSIDE the flush window moves
/// the mechanism counters but NOT the flush counters; the flush candidate
/// lookups then move BOTH (the flush counters are a strict subset window of
/// the same instrumentation sites).
#[test]
fn flush_counters_count_only_flush_site_lookups() {
    let _guard = TEST_LOCK.lock().unwrap();
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    let layout = Layout::from_size_align(16, 8).unwrap();
    let p = ac.alloc(layout);
    assert!(!p.is_null());

    // Non-flush mechanism traffic through the read-only canonical path
    // (`dbg_live_count_for`'s only lookup primitive is `canonical_base_of`).
    AllocCore::dbg_lookup_diag_reset();
    AllocCore::dbg_flush_lookup_reset();
    AllocCore::dbg_lookup_diag_enable();
    assert!(AllocCore::dbg_lookup_diag_active());
    const N: u64 = 4;
    for _ in 0..N {
        let _ = ac.dbg_live_count_for(p);
    }

    let before = AllocCore::dbg_lookup_diag_snapshot();
    let flush_before = AllocCore::dbg_flush_lookup_snapshot();
    assert_eq!(
        [
            flush_before.canonical_calls,
            flush_before.memo_misses,
            flush_before.own_cache_misses,
            flush_before.bank_probe_calls,
            flush_before.bank_probe_hits,
            flush_before.hash_find_bank_probe,
            flush_before.hash_find_fallback
        ],
        zeros(),
        "non-flush canonical lookups must NOT move any flush counter"
    );
    assert!(
        before.canonical_calls >= N,
        "mechanism-wide counters must count the non-flush traffic"
    );

    // FLUSH-window traffic: the same per-thread mechanism counters move AND
    // the flush-specific counters move in lockstep (each flush candidate
    // lookup is counted by both windows).
    let mut blocks = [core::ptr::null_mut(); 8];
    for b in blocks.iter_mut() {
        *b = ac.alloc(layout);
        assert!(!b.is_null());
    }
    // SAFETY: live, owned, class-0, freed at most once (flush contract).
    unsafe { ac.flush_class(0, &blocks) };

    let after = AllocCore::dbg_lookup_diag_snapshot();
    let flush_after = AllocCore::dbg_flush_lookup_take();
    AllocCore::dbg_lookup_diag_disable();

    assert!(
        flush_after.canonical_calls >= 1,
        "the flush candidate lookup must be counted by the flush window"
    );
    assert_eq!(
        flush_after.canonical_calls,
        after.canonical_calls - before.canonical_calls,
        "every canonical call inside the flush window is counted by BOTH \
         windows in lockstep (the flush window is an exact subset scope)"
    );
    assert_eq!(
        flush_after.memo_misses, flush_after.canonical_calls,
        "the read-only flush path never fills the memo: one miss per call"
    );
    assert_eq!(
        flush_after.hash_find_bank_probe + flush_after.hash_find_fallback,
        flush_after.canonical_calls,
        "exactly one attributed tier-2 hash_find per flush candidate lookup"
    );
    assert!(flush_after.bank_probe_calls <= flush_after.canonical_calls + 1);

    // take() cleared the flush window; the mechanism counters are untouched
    // by the flush take (independent windows).
    let cleared = AllocCore::dbg_flush_lookup_snapshot();
    assert_eq!(
        [
            cleared.canonical_calls,
            cleared.memo_misses,
            cleared.own_cache_misses,
            cleared.bank_probe_calls,
            cleared.bank_probe_hits,
            cleared.hash_find_bank_probe,
            cleared.hash_find_fallback
        ],
        zeros(),
        "flush take() must clear the flush window only"
    );
    assert!(
        AllocCore::dbg_lookup_diag_snapshot().canonical_calls >= before.canonical_calls,
        "the flush take() must not disturb the mechanism-wide counters"
    );
}

/// ACCUMULATION ACROSS CALLS: `with_flush_lookup` wraps EACH flush candidate
/// lookup, so its per-run counters must ACCUMULATE over sequential
/// outermost entries (the judge resets once before the measured run) —
/// entry must never zero the counters, or the totals would degenerate to
/// the final candidate lookup. Two separate single-block flushes produce
/// exactly two candidate lookups (one non-null block per call => exactly
/// one segment run and one `canonical_base_of` probe per call), so the
/// exact totals are known: 2/2/2 under the invariants below.
#[test]
fn counters_accumulate_across_multiple_candidate_lookups() {
    let _guard = TEST_LOCK.lock().unwrap();
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    let layout = Layout::from_size_align(16, 8).unwrap();

    // Two independent live blocks (each its own flush call => one candidate
    // lookup each, from whatever segments they landed on).
    let b1 = ac.alloc(layout);
    let b2 = ac.alloc(layout);
    assert!(!b1.is_null() && !b2.is_null());

    AllocCore::dbg_lookup_diag_enable();
    AllocCore::dbg_flush_lookup_reset();
    assert_eq!(AllocCore::dbg_flush_lookup_snapshot().canonical_calls, 0);

    // Flush candidate lookup #1 (one non-null block => exactly one run and
    // one instrumented `canonical_base_of` call).
    let one = [b1];
    // SAFETY: live, owned, class-0, freed at most once (flush contract).
    unsafe { ac.flush_class(0, &one) };
    let after_first = AllocCore::dbg_flush_lookup_snapshot();
    assert_eq!(
        after_first.canonical_calls, 1,
        "exactly one instrumented candidate lookup for a single-block flush"
    );
    assert_eq!(after_first.memo_misses, 1);
    assert_eq!(
        after_first.hash_find_bank_probe + after_first.hash_find_fallback,
        1
    );

    // Flush candidate lookup #2: a SEPARATE outermost `with_flush_lookup`
    // entry must ACCUMULATE, not overwrite the first lookup's counts.
    let two = [b2];
    // SAFETY: live, owned, class-0, freed at most once (flush contract).
    unsafe { ac.flush_class(0, &two) };
    let after_second = AllocCore::dbg_flush_lookup_take();
    AllocCore::dbg_lookup_diag_disable();

    assert_eq!(
        [
            after_second.canonical_calls,
            after_second.memo_misses,
            after_second.hash_find_bank_probe + after_second.hash_find_fallback
        ],
        [2, 2, 2],
        "two sequential candidate lookups must accumulate to exact totals \
         (pre-fix zero-on-entry would have left only the final lookup's 1s)"
    );
    // Bank-probe side counters are lookup-coupled but not necessarily 1:1;
    // keep the established containment bounds instead of exact values.
    assert!(after_second.own_cache_misses <= 2);
    assert!(after_second.bank_probe_calls <= 2);
    assert!(after_second.bank_probe_hits <= after_second.bank_probe_calls);

    // And a third window after an explicit reset starts from zero again
    // (reset-only-on-explicit-reset, accumulation within a window).
    AllocCore::dbg_lookup_diag_enable();
    AllocCore::dbg_flush_lookup_reset();
    let b3 = ac.alloc(layout);
    assert!(!b3.is_null());
    let three = [b3];
    // SAFETY: live, owned, class-0, freed at most once (flush contract).
    unsafe { ac.flush_class(0, &three) };
    let after_reset = AllocCore::dbg_flush_lookup_take();
    AllocCore::dbg_lookup_diag_disable();
    assert_eq!(
        after_reset.canonical_calls, 1,
        "explicit reset starts fresh"
    );
}

/// RESULT IDENTITY: flushing a batch with the diagnostic (and the flush
/// window) active frees the blocks exactly like a diagnostic-off flush —
/// same live-count oracle for every block afterwards.
#[test]
fn flush_result_is_identical_with_diagnostic_off_and_on() {
    let _guard = TEST_LOCK.lock().unwrap();
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    let layout = Layout::from_size_align(16, 8).unwrap();

    let run = |ac: &mut AllocCore| -> [Option<u32>; 8] {
        let mut blocks = [core::ptr::null_mut(); 8];
        for b in blocks.iter_mut() {
            *b = ac.alloc(layout);
            assert!(!b.is_null());
        }
        // SAFETY: live, owned, class-0, freed at most once.
        unsafe { ac.flush_class(0, &blocks) };
        core::array::from_fn(|i| ac.dbg_live_count_for(blocks[i]))
    };

    // Reference run with the diagnostic OFF.
    AllocCore::dbg_lookup_diag_disable();
    let off = run(&mut ac);

    // Identical run with the diagnostic (and thus the flush window) ON.
    AllocCore::dbg_lookup_diag_reset();
    AllocCore::dbg_flush_lookup_reset();
    AllocCore::dbg_lookup_diag_enable();
    let on = run(&mut ac);
    let flush = AllocCore::dbg_flush_lookup_take();
    AllocCore::dbg_lookup_diag_disable();

    assert_eq!(off, on, "the diagnostic must not change the flush result");
    assert!(
        flush.canonical_calls >= 1,
        "the identical flush ran through the instrumented candidate lookup"
    );
}
