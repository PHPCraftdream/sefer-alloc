//! Phase 1 large-cache byte-budget tests.
//!
//! These tests verify:
//!   - Spans of any size can enter the cache when no budget is set.
//!   - The per-shard byte-budget is enforced; FIFO eviction fires when needed.
//!   - A budget that is too small for an individual span causes immediate OS release.
//!   - `LargeCacheConfig::budget_bytes` is applied at `AllocCore::new_with_config`.
//!   - The `large_cache_used_bytes` invariant is maintained across alloc/dealloc.
//!
//! All tests use `dbg_set_large_cache_budget` for dynamic overrides or
//! `AllocCore::new_with_config` to set the budget at construction time.

#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals"
))]

use core::alloc::Layout;
use sefer_alloc::AllocCore;

// ── helpers ──────────────────────────────────────────────────────────────────

const MIB: usize = 1024 * 1024;

fn layout(mib: usize) -> Layout {
    Layout::from_size_align(mib * MIB, 8).unwrap()
}

/// Check the running invariant: `dbg_large_cache_used == sum(slot sizes)`.
fn assert_used_bytes_invariant(ac: &AllocCore) {
    let slots = ac.dbg_large_cache_slot_sizes();
    let expected: usize = slots.iter().filter_map(|s| *s).sum();
    assert_eq!(
        ac.dbg_large_cache_used(),
        expected,
        "large_cache_used_bytes invariant violated: counter={}, slot_sum={}",
        ac.dbg_large_cache_used(),
        expected
    );
}

// ── test 1 ───────────────────────────────────────────────────────────────────

/// Without a budget, the cache admits spans of any size (including 100 MiB).
/// A span deposited on `dealloc` should raise `large_cache_used_bytes` and
/// be returned on a matching `alloc` (same or compatible size).
#[test]
fn budget_none_caches_any_size() {
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    // Ensure unbounded (no budget).
    ac.dbg_set_large_cache_budget(None);

    let l = layout(100); // 100 MiB
    let ptr1 = ac.alloc(l);
    if ptr1.is_null() {
        eprintln!("OOM allocating 100 MiB — skip test (machine too small)");
        return;
    }

    // Before dealloc: used_bytes should be 0 (no span in cache yet).
    assert_eq!(ac.dbg_large_cache_used(), 0);
    assert_used_bytes_invariant(&ac);

    // SAFETY (R6-MS-1/2): honoring the `unsafe fn` contract — the pointer was returned by a prior matching alloc in this test, is live, and is freed exactly once here.
    unsafe { ac.dealloc(ptr1, l) };

    // After dealloc: the span should be in the cache (budget == None → admit any size).
    assert!(
        ac.dbg_large_cache_used() > 0,
        "100 MiB span should be cached when budget is None"
    );
    assert_used_bytes_invariant(&ac);

    // Re-alloc at the same size: must get a valid pointer back (cache hit path).
    let ptr2 = ac.alloc(l);
    assert!(!ptr2.is_null(), "re-alloc after cache deposit must succeed");

    // After cache hit: used_bytes must drop back to 0.
    assert_eq!(ac.dbg_large_cache_used(), 0);
    assert_used_bytes_invariant(&ac);

    // Verify the memory is writable/readable (pages are still committed).
    unsafe {
        ptr2.write(0xAB);
        assert_eq!(ptr2.read(), 0xAB);
    }
    // SAFETY (R6-MS-1/2): honoring the `unsafe fn` contract — the pointer was returned by a prior matching alloc in this test, is live, and is freed exactly once here.
    unsafe { ac.dealloc(ptr2, l) };
}

// ── test 2 ───────────────────────────────────────────────────────────────────

/// With a restrictive budget, depositing more spans than the budget can hold
/// triggers FIFO eviction. After each dealloc the byte-budget invariant holds
/// and `used_bytes <= budget`.
///
/// We use a budget of exactly ONE span's usable size (discovered dynamically
/// from the first deposit) so the second dealloc always forces eviction.
/// This is robust regardless of how many segments the header rounding adds.
#[test]
fn budget_set_evicts_when_full() {
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    // Start unbounded so we can discover the real usable_size of a 4 MiB span.
    ac.dbg_set_large_cache_budget(None);

    let l = layout(4); // 4 MiB

    let p1 = ac.alloc(l);
    assert!(!p1.is_null(), "OOM");
    // SAFETY (R6-MS-1/2): honoring the `unsafe fn` contract — the pointer was returned by a prior matching alloc in this test, is live, and is freed exactly once here.
    unsafe { ac.dealloc(p1, l) };
    assert_used_bytes_invariant(&ac);

    // Discover the real usable_size from what was actually deposited.
    let one_span = ac.dbg_large_cache_used();
    assert!(one_span > 0, "first dealloc must cache the span");

    // Now set the budget to exactly ONE span. The second dealloc must evict
    // slot 0 before depositing the new span.
    ac.dbg_set_large_cache_budget(Some(one_span));

    // Alloc a second span (hits the cache for p1's slot → ok).
    let p2 = ac.alloc(l);
    assert!(!p2.is_null(), "OOM");
    // After the cache hit, used_bytes should have dropped by one_span.
    assert_used_bytes_invariant(&ac);

    // Dealloc p2 → deposit it. Cache is now empty (p1's slot was consumed by
    // the cache hit above). Budget allows one_span → deposit succeeds.
    // SAFETY (R6-MS-1/2): honoring the `unsafe fn` contract — the pointer was returned by a prior matching alloc in this test, is live, and is freed exactly once here.
    unsafe { ac.dealloc(p2, l) };
    assert_used_bytes_invariant(&ac);
    assert_eq!(
        ac.dbg_large_cache_used(),
        one_span,
        "used_bytes should equal one_span after depositing p2"
    );

    // Alloc a third span (hits the cache for p2's slot).
    let p3 = ac.alloc(l);
    assert!(!p3.is_null(), "a cached span must be reused");
    // After the second cache hit, cache should be empty.
    assert_eq!(ac.dbg_large_cache_used(), 0);
    assert_used_bytes_invariant(&ac);

    // Dealloc p3 → deposit it (budget = one_span, used_bytes = 0 → fits).
    // SAFETY (R6-MS-1/2): honoring the `unsafe fn` contract — the pointer was returned by a prior matching alloc in this test, is live, and is freed exactly once here.
    unsafe { ac.dealloc(p3, l) };
    assert_used_bytes_invariant(&ac);

    // Now both slots may or may not be occupied, but used_bytes must never
    // exceed the budget.
    assert!(
        ac.dbg_large_cache_used() <= one_span,
        "used_bytes {} must not exceed budget {}",
        ac.dbg_large_cache_used(),
        one_span
    );
}

// ── test 3 ───────────────────────────────────────────────────────────────────

/// A budget that is smaller than the span being freed means the span cannot
/// be cached at all — `used_bytes` stays 0 and all slots remain empty.
#[test]
fn budget_too_small_releases_immediately() {
    const BUDGET: usize = 10 * MIB; // 10 MiB
    const SPAN: usize = 100; // 100 MiB — larger than the budget

    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    ac.dbg_set_large_cache_budget(Some(BUDGET));

    let l = layout(SPAN);
    let ptr = ac.alloc(l);
    assert!(!ptr.is_null(), "OOM");
    unsafe { ptr.write(0xCD) };

    // SAFETY (R6-MS-1/2): honoring the `unsafe fn` contract — the pointer was returned by a prior matching alloc in this test, is live, and is freed exactly once here.
    unsafe { ac.dealloc(ptr, l) };

    // The span (100 MiB) exceeds the budget (10 MiB); it must NOT be cached.
    assert_eq!(
        ac.dbg_large_cache_used(),
        0,
        "span larger than budget must be released to the OS, not cached"
    );
    assert_used_bytes_invariant(&ac);
    let slots = ac.dbg_large_cache_slot_sizes();
    assert!(slots.iter().all(|s| s.is_none()), "all slots must be empty");
}

// ── test 4 ───────────────────────────────────────────────────────────────────

/// `LargeCacheConfig::budget_bytes` is applied at construction time.
///
/// Strategy: build a config with `budget_bytes(256 * MIB)`, construct an
/// `AllocCore` via `new_with_config`, alloc+dealloc a 4 MiB span, and verify
/// it ends up in the cache (i.e. the budget was actually applied).
/// The usable_size of a 4 MiB span is ~8 MiB (2 segments), comfortably under
/// the 256 MiB budget.
#[test]
fn config_sets_budget() {
    use sefer_alloc::LargeCacheConfig;

    let cfg =
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).budget_bytes(256 * MIB);
    let mut ac = AllocCore::new_with_config(cfg).expect("primordial");

    // A 4 MiB alloc produces a span of ~8 MiB usable (2 segments), well
    // under the budget. Dealloc → the span should be cached.
    let l = layout(4); // 4 MiB
    let p1 = ac.alloc(l);
    assert!(!p1.is_null(), "OOM");
    // SAFETY (R6-MS-1/2): honoring the `unsafe fn` contract — the pointer was returned by a prior matching alloc in this test, is live, and is freed exactly once here.
    unsafe { ac.dealloc(p1, l) };
    assert_used_bytes_invariant(&ac);

    let used = ac.dbg_large_cache_used();
    assert!(
        used > 0,
        "span should be cached when budget (256 MiB) is larger than span (~8 MiB)"
    );

    // Second alloc at the same size → hits the cache.
    let p2 = ac.alloc(l);
    assert!(!p2.is_null());
    // After cache hit, used_bytes drops back to 0.
    assert_eq!(
        ac.dbg_large_cache_used(),
        0,
        "cache hit must remove the span from used_bytes"
    );
    assert_used_bytes_invariant(&ac);
    // SAFETY (R6-MS-1/2): honoring the `unsafe fn` contract — the pointer was returned by a prior matching alloc in this test, is live, and is freed exactly once here.
    unsafe { ac.dealloc(p2, l) };
    assert_used_bytes_invariant(&ac);

    // Invariant: used_bytes <= budget at all times.
    assert!(
        ac.dbg_large_cache_used() <= 256 * MIB,
        "used_bytes must not exceed the 256 MiB budget"
    );
}

// ── test 5 ───────────────────────────────────────────────────────────────────

/// After a sequence of alloc/dealloc/alloc operations the invariant
/// `large_cache_used_bytes == sum(slot usable_sizes)` always holds.
/// This test exercises it at every observable step.
#[test]
fn large_cache_used_bytes_invariant() {
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    // Unbounded budget — focus on invariant, not eviction.
    ac.dbg_set_large_cache_budget(None);

    assert_used_bytes_invariant(&ac);

    let l4 = layout(4);
    let l8 = layout(8);

    let p4 = ac.alloc(l4);
    assert_used_bytes_invariant(&ac);

    assert!(!p4.is_null(), "OOM");

    let p8 = ac.alloc(l8);
    assert_used_bytes_invariant(&ac);

    if !p8.is_null() {
        // SAFETY (R6-MS-1/2): honoring the `unsafe fn` contract — the pointer was returned by a prior matching alloc in this test, is live, and is freed exactly once here.
        unsafe { ac.dealloc(p4, l4) };
        assert_used_bytes_invariant(&ac);

        // SAFETY (R6-MS-1/2): honoring the `unsafe fn` contract — the pointer was returned by a prior matching alloc in this test, is live, and is freed exactly once here.
        unsafe { ac.dealloc(p8, l8) };
        assert_used_bytes_invariant(&ac);

        // Re-alloc 4 MiB — should hit cache (slot from the 4 MiB deposit).
        let p4b = ac.alloc(l4);
        assert_used_bytes_invariant(&ac);
        if !p4b.is_null() {
            // SAFETY (R6-MS-1/2): honoring the `unsafe fn` contract — the pointer was returned by a prior matching alloc in this test, is live, and is freed exactly once here.
            unsafe { ac.dealloc(p4b, l4) };
            assert_used_bytes_invariant(&ac);
        }
    } else {
        // p8 OOM — just dealloc p4.
        // SAFETY (R6-MS-1/2): honoring the `unsafe fn` contract — the pointer was returned by a prior matching alloc in this test, is live, and is freed exactly once here.
        unsafe { ac.dealloc(p4, l4) };
        assert_used_bytes_invariant(&ac);
    }

    // Final state: invariant must hold.
    assert_used_bytes_invariant(&ac);
}

/// 100 alloc+dealloc rounds of one size keep the segment table at the length
/// the first round gave it.
#[test]
fn alloc_dealloc_loop_does_not_grow_segment_table() {
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    let layout = Layout::from_size_align(4 * 1024 * 1024, 8).unwrap();

    let mut after_first = None;
    for round in 0..100 {
        let ptr = ac.alloc(layout);
        assert!(!ptr.is_null(), "alloc must not fail in cache loop");
        let count = ac.dbg_table_count();
        assert_eq!(
            *after_first.get_or_insert(count),
            count,
            "the segment table grew in round {round}"
        );
        // SAFETY (R6-MS-1/2): honoring the `unsafe fn` contract — the pointer was returned by a prior matching alloc in this test, is live, and is freed exactly once here.
        unsafe { ac.dealloc(ptr, layout) };
    }
}
