//! Task #332 stage A chunk 2: extent probe, `UsablePrefix` scenario — one
//! process-global policy (Always, min 1 MiB, `UsablePrefix` extent, origins
//! Both). A fresh Large mapping must submit EXACTLY its usable span
//! (including the rounding slack of the final huge page), never extending to
//! `reserved_capacity`; the charged budget stays within the limit. Negative
//! control: reverting to the `PayloadPrefix` behavior would submit only one
//! 2 MiB granule — the equality below pins the difference.
//!
//! Two feature rows, each its own `#[test]`:
//! - WITHOUT `large-reserved-capacity`: `reserved_capacity == usable_span`,
//!   so the submitted-equals-span equality is a pure GEOMETRY ORACLE ONLY —
//!   it can NOT discriminate a mutant that feeds `reserved_capacity` (the
//!   two are equal in this build). This limitation is explicit, not a
//!   claimed mutant catch.
//! - WITH `large-reserved-capacity` (implies `exact-span-large`): the
//!   mapping's `reserved_capacity` is a geometric multiple of `usable_span`,
//!   STRICTLY GREATER, and the budget sits strictly between the two — so a
//!   mutant feeding `reserved_capacity` submits the budget clamp (≠ the
//!   usable span) and the equality below FAILS. This row is the actual
//!   reserved-capacity-mutant killer.
#![cfg(all(
    target_os = "linux",
    not(miri),
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]
// Some feature rows (e.g. `medium-classes`) compile both tests below out; the
// shared imports and constant then go unused.
#![allow(unused_imports, dead_code)]

use std::alloc::Layout;

use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpRuntime;
use sefer_alloc::{AllocCore, LargeCacheConfig, LargeThpMode, ThpExtent};

const MIB: usize = 1024 * 1024;

#[test]
#[cfg(all(
    not(feature = "exact-span-large"),
    not(feature = "large-reserved-capacity"),
    // A 1 MiB request must be Large-classified for the 4 MiB span oracle
    // below; `medium-classes` adds an EXACT 1 MiB (medium) size class, so
    // this row is compiled out there.
    not(feature = "medium-classes")
))]
fn usable_extent_submits_the_whole_usable_span_and_budget_stays_within_limit() {
    let config = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(MIB)
        .huge_page_budget_bytes(4 * MIB)
        .huge_page_extent(ThpExtent::UsablePrefix);
    let mut core = AllocCore::new_with_config(config).expect("primordial bootstrap");
    let resolved = AllocCore::dbg_thp_tuple();
    assert_eq!(resolved.extent, ThpExtent::UsablePrefix);

    let before = ThpRuntime::dbg_fresh_advice_telemetry();
    let l = Layout::from_size_align(MIB, 8).expect("1 MiB layout");
    let p = core.alloc(l);
    assert!(!p.is_null(), "1 MiB Large allocation must succeed");
    let span = core.dbg_span_usable_of(p);
    assert_eq!(
        span,
        4 * MIB,
        "SEGMENT-rounded usable span for a 1 MiB request"
    );

    let after = ThpRuntime::dbg_fresh_advice_telemetry();
    assert_eq!(
        after[0][0] - before[0][0],
        1,
        "exactly one Alloc-origin advice attempt"
    );
    assert_eq!(
        after[1][0] - before[1][0],
        0,
        "no ReallocMove-origin attempt"
    );
    // UsablePrefix feeds EXACTLY `usable_span` (4 MiB) into the geometry, so
    // the submitted length is the whole span — two 2 MiB granules. A reverted
    // PayloadPrefix packing would submit 2 MiB; the budget-remainder clamp
    // would only ever shrink it, never grow it.
    let submitted = after[0][1] - before[0][1];
    // Counters are `u64`; spans and sizes are `usize`.
    let span64 = u64::try_from(span).expect("span fits u64");
    assert_eq!(
        submitted, span64,
        "usable extent submits exactly the usable span"
    );
    assert!(submitted <= span64);
    // LIMITATION (task #332 stage A review correction D): in THIS feature row
    // `reserved_capacity == usable_span`, so the equality above does NOT —
    // and CANNOT — catch a mutant that feeds `reserved_capacity` into the
    // advice geometry (both quantities are byte-identical here). That mutant
    // is caught by
    // `reserved_capacity_extent_submits_only_the_usable_span` in the
    // `large-reserved-capacity` row below.
    assert_eq!(
        core.dbg_reserved_capacity_of(p),
        span,
        "this row reserves exactly the usable span (geometry-oracle-only premise)"
    );
    // Budget accounting: charge equals the submitted reservation, within the
    // 4 MiB limit.
    assert_eq!(ThpRuntime::charged_total(), submitted);
    assert!(
        ThpRuntime::ledger().used() <= 4 * MIB,
        "budget limit respected"
    );
    // SAFETY: `p` holds 1 MiB bytes allocated with layout `l`.
    unsafe { core.dealloc(p, l) };
}

#[test]
#[cfg(feature = "large-reserved-capacity")]
fn reserved_capacity_extent_submits_only_the_usable_span() {
    // 6 MiB request: under `exact-span-large` the usable span is
    // page-exact (`page_round(header + 6 MiB)`), which floors to EXACTLY
    // 6 MiB of 2 MiB advice granules. Budget strictly BETWEEN the usable
    // span and the reserved capacity: `submitted == 6 MiB` proves the
    // geometry consumed the usable span; a mutant feeding
    // `reserved_capacity` (> span, > budget here) would clamp to the
    // 8 MiB budget and break the equality.
    const REQUEST: usize = 6 * MIB;
    const BUDGET: usize = 8 * MIB;
    let config = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(MIB)
        .huge_page_budget_bytes(BUDGET)
        .huge_page_extent(ThpExtent::UsablePrefix);
    let mut core = AllocCore::new_with_config(config).expect("primordial bootstrap");
    let resolved = AllocCore::dbg_thp_tuple();
    assert_eq!(resolved.extent, ThpExtent::UsablePrefix);

    let before = ThpRuntime::dbg_fresh_advice_telemetry();
    let l = Layout::from_size_align(REQUEST, 8).expect("6 MiB layout");
    let p = core.alloc(l);
    assert!(!p.is_null(), "6 MiB Large allocation must succeed");
    let span = core.dbg_span_usable_of(p);
    let reserved = core.dbg_reserved_capacity_of(p);
    assert!(
        reserved > span,
        "premise: reserved_capacity ({reserved}) must exceed usable_span ({span}) under \
         large-reserved-capacity"
    );
    // Host-independent premise: the usable span (header offset of one or
    // more runtime pages plus the request, page-rounded) floors to EXACTLY
    // the request in 2 MiB advice granules, whatever the page size.
    const GRANULE: usize = 2 * MIB;
    assert_eq!(
        span / GRANULE * GRANULE,
        REQUEST,
        "premise: the usable span floors to the request in 2 MiB granules ({span})"
    );
    assert!(
        BUDGET > span,
        "premise: budget must exceed the usable span so the positive path is unclamped"
    );

    let after = ThpRuntime::dbg_fresh_advice_telemetry();
    assert_eq!(
        after[0][0] - before[0][0],
        1,
        "exactly one Alloc-origin advice attempt"
    );
    assert_eq!(
        after[1][0] - before[1][0],
        0,
        "no ReallocMove-origin attempt"
    );
    // The MUTANT KILLER: the submitted length is the usable span's granule
    // floor (exactly 6 MiB for this geometry) ONLY. A reserved-capacity feed
    // would submit min(reserved, budget) floored = 8 MiB — strictly greater
    // — and fail here.
    let submitted = after[0][1] - before[0][1];
    assert_eq!(
        submitted, REQUEST as u64,
        "usable extent submits the usable span's granules, never reserved_capacity"
    );
    assert_eq!(ThpRuntime::charged_total(), submitted);
    assert!(
        ThpRuntime::ledger().used() <= BUDGET,
        "budget limit respected"
    );
    // SAFETY: `p` holds 6 MiB bytes allocated with layout `l`.
    unsafe { core.dealloc(p, l) };
}
