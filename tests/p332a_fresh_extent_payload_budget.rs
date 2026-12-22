//! Task #332 stage A chunk 2: extent probe, `PayloadPrefix` scenario — one
//! process-global policy (Always, min 1 MiB, budget 4 MiB, extent
//! PayloadPrefix, origins Both). A fresh 1 MiB request inside a 4 MiB
//! (SEGMENT-rounded) usable span must attempt NO positive advice at all:
//! `payload_end = payload_offset + 1 MiB` sits below the first 2 MiB
//! granule, so the 2 MiB floor of the payload prefix is ZERO bytes — no
//! syscall attempt, no submitted bytes, no budget charge, no ledger change.
//! Negative control: reverting the extent packing (feeding the usable span)
//! would submit 4 MiB, and a granule-rounding-UP regression would submit
//! 2 MiB — both move the zero assertions below.
// `medium-classes` adds an EXACT 1 MiB size class, so a 1 MiB request is
// medium-classified there and would never reach the Large advice path
// (the 2 MiB granule-floor oracle below presumes a Large mapping).
#![cfg(all(
    target_os = "linux",
    not(miri),
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    not(feature = "exact-span-large"),
    not(feature = "medium-classes")
))]

use std::alloc::Layout;

use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpRuntime;
use sefer_alloc::{AllocCore, LargeCacheConfig, LargeThpMode, ThpExtent};

const MIB: usize = 1024 * 1024;

#[test]
fn payload_extent_below_granule_submits_nothing_and_budget_stays_untouched() {
    let config = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(MIB)
        .huge_page_budget_bytes(4 * MIB)
        .huge_page_extent(ThpExtent::PayloadPrefix);
    let mut core = AllocCore::new_with_config(config).expect("primordial bootstrap");
    let resolved = AllocCore::dbg_thp_tuple();
    assert_eq!(resolved.mode, LargeThpMode::Always);
    assert_eq!(resolved.extent, ThpExtent::PayloadPrefix);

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
    // `payload_end = payload_offset + 1 MiB` < 2 MiB, usable span = 4 MiB:
    // PayloadPrefix feeds `min(payload_end, span)` into the geometry, whose
    // 2 MiB floor is ZERO — no positive-advice syscall attempt is made on
    // ANY origin, so no bytes are submitted, nothing is charged and the
    // ledger is untouched. Feeding the usable span instead (the reverted
    // packing) would submit 4 MiB; rounding UP to one granule would submit
    // 2 MiB and record exactly one attempt — all rejected below.
    assert_eq!(
        after[0][0] - before[0][0],
        0,
        "payload floor 0: no Alloc-origin attempt"
    );
    assert_eq!(
        after[1][0] - before[1][0],
        0,
        "payload floor 0: no ReallocMove-origin attempt"
    );
    assert_eq!(
        after[0][1] - before[0][1],
        0,
        "payload floor 0: no submitted bytes"
    );
    assert_eq!(
        after[1][1] - before[1][1],
        0,
        "payload floor 0: no ReallocMove submitted bytes"
    );
    // Budget accounting: nothing was attempted, so nothing was charged and
    // the ledger holds nothing.
    assert_eq!(
        ThpRuntime::charged_total(),
        0,
        "payload floor 0: no budget charge"
    );
    assert_eq!(
        ThpRuntime::ledger().used(),
        0,
        "payload floor 0: ledger untouched"
    );
    // SAFETY: `p` holds 1 MiB bytes allocated with layout `l`.
    unsafe { core.dealloc(p, l) };
}
