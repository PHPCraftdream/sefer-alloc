//! Task #362: proof that the `hash_find_after_bank_probe_hit` measurement
//! shim cannot be entered by a mechanism-wide (non-flush) lookup.
//!
//! The hit-case dispatch in `SegmentTable::canonical_base_of` (bench-internals
//! only) routes to the `#[inline(never)]` helper iff
//! `bank_probe_hit && flush_lookup_diag::is_scoped()`. The helper itself is a
//! private single-call shim, so its entry is not directly observable without
//! new counters — but its ONLY gate is the flush-window predicate tested
//! here. These tests pin that predicate's semantics with no new counters:
//!
//! 1. no flush window exists outside `with_flush_lookup` (so every
//!    mechanism-wide bank hit, however triggered, takes the direct
//!    `hash_find` path);
//! 2. `record_hash_find` (and the other `record_*` mirrors) are no-ops
//!    outside a window, so mechanism-wide lookups contribute nothing to the
//!    flush counters the Callgrind judge reads;
//! 3. inside a window `is_scoped()` is true (helper path reachable) and the
//!    window restores exactly on nested and normal exits.
//!
//! `#![cfg(feature = "bench-internals")]`: the whole flush-lookup module is
//! compiled out on normal builds, where no dispatch branch exists at all.

#![cfg(feature = "bench-internals")]

use sefer_segment::support::counters_impl::flush_lookup_diag::{
    is_scoped, record_hash_find, reset, snapshot, with_flush_lookup,
};

/// Outside any `with_flush_lookup` window the dispatch predicate is false:
/// a mechanism-wide bank hit cannot reach the helper. (1) + (2).
#[test]
fn non_flush_lookup_is_unscoped_and_records_nothing() {
    reset();
    assert!(!is_scoped());
    // Mechanism-wide tier-2 lookup attributed to a bank probe hit: the
    // record mirror must be a no-op with no window open (the dispatch's
    // `is_scoped()` gate is false for the same reason).
    record_hash_find(true);
    assert_eq!(snapshot().hash_find_bank_probe, 0);
    assert_eq!(snapshot().hash_find_fallback, 0);
}

/// Inside a flush window the dispatch predicate is true (helper path
/// reachable for bank hits) and the window closes exactly on exit (3).
#[test]
fn flush_window_scopes_and_restores_exactly() {
    reset();
    assert!(!is_scoped());
    with_flush_lookup(|| {
        assert!(is_scoped());
        // Nested windows net out; the outermost exit restores depth 0.
        with_flush_lookup(|| assert!(is_scoped()));
        assert!(is_scoped());
    });
    assert!(!is_scoped());
}
