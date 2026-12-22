//! Task #332 stage A chunk 2 (correction pass): actual Small/medium → Large
//! PROMOTION origin probe. The attribution test's move-to-Large step
//! exercises `AllocCore`'s move leg (`alloc_large_move_leg`) only; the real
//! HeapCore promotion (`try_promote_to_large`, gated by `medium-classes` and
//! reachable only without `exact-span-large` — see
//! `medium_promotion_reachable!`) carves its fresh Large destination via
//! `HeapCore::realloc` → `AllocCore::alloc_large` with origin
//! `ReallocMove`. This test drives the actual `SeferAlloc` public
//! realloc path and asserts the promotion destination adds EXACTLY ONE
//! `ReallocMove` advice attempt and no `Alloc` attempt.
//!
//! The process-global tuple is isolated to this test binary: this file is a
//! separate integration-test binary, and its single `#[test]` publishes the
//! one tuple (Always, min 64 KiB, origins Both) before any allocation.
#![cfg(all(
    target_os = "linux",
    not(miri),
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "medium-classes",
    not(feature = "numa-aware"),
    not(feature = "exact-span-large")
))]

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpRuntime;
use sefer_alloc::{AllocCore, LargeCacheConfig, LargeThpMode, SeferAlloc, ThpExtent};

const KIB: usize = 1024;

// Promotion-reachable predicate (`medium_promotion_reachable!`): this file
// compiles only where `try_promote_to_large` itself is compiled and called
// (`medium-classes` AND NOT `exact-span-large`; this row also excludes
// NUMA), so the promotion branch below cannot be silently dead.
#[test]
fn heapcore_promotion_destination_is_reallocmove_origin() {
    // Publish the process-global tuple (write-once; first publication wins).
    // Min 64 KiB so the 512 KiB promotion request passes the
    // `request_size >= min_bytes` eligibility gate and actually reaches the
    // positive-advice path; the temporary core is dropped immediately — the
    // tuple stays published.
    // Extent `UsablePrefix`: the 512 KiB promoted request lands on a fresh
    // SEGMENT-rounded 4 MiB usable span, so `min(payload_end, span)` floors
    // to 4 MiB of granules — positive advice is actually submitted and the
    // origin telemetry can observe WHICH origin (ReallocMove) submitted it.
    let config = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(64 * KIB)
        .huge_page_extent(ThpExtent::UsablePrefix);
    drop(AllocCore::new_with_config(config).expect("primordial bootstrap"));

    static A: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);

    // (1) Positive control: an ordinary 2 MiB allocation is a fresh Large
    // mapping with `Alloc` origin — exactly one attempt, no ReallocMove.
    let before = ThpRuntime::dbg_fresh_advice_telemetry();
    let l2m = Layout::from_size_align(2 * 1024 * 1024, 8).expect("2 MiB layout");
    // SAFETY: `A` is the process global allocator; layout is valid.
    let ctrl = unsafe { A.alloc(l2m) };
    assert!(!ctrl.is_null(), "2 MiB control allocation");
    let after_ctrl = ThpRuntime::dbg_fresh_advice_telemetry();
    assert_eq!(
        after_ctrl[0][0] - before[0][0],
        1,
        "control: exactly one Alloc-origin attempt"
    );
    assert_eq!(
        after_ctrl[1][0] - before[1][0],
        0,
        "control: no ReallocMove attempt"
    );

    // (2) The actual promotion: a 64 KiB Small block grown to 512 KiB (at or
    // above `MEDIUM_REALLOC_PROMOTION_THRESHOLD` = 256 KiB, below the
    // `medium-classes` Small ceiling) through `SeferAlloc::realloc` — the
    // public path that reaches `HeapCore::realloc`'s own-segment
    // `try_promote_to_large`. The promotion carves a fresh Large mapping as
    // the realloc's destination, so its advice attempt must be attributed to
    // `ReallocMove`, never `Alloc`.
    let l64k = Layout::from_size_align(64 * KIB, 8).expect("64 KiB layout");
    // SAFETY: `A` is the process global allocator; layout is valid.
    let small = unsafe { A.alloc(l64k) };
    assert!(!small.is_null(), "64 KiB small allocation");
    let promoted = unsafe { A.realloc(small, l64k, 512 * KIB) };
    assert!(!promoted.is_null(), "promotion realloc must succeed");
    assert_ne!(
        promoted.addr(),
        small.addr(),
        "promotion produces a new Large mapping (the Small block is freed)"
    );
    let after_promotion = ThpRuntime::dbg_fresh_advice_telemetry();
    assert_eq!(
        after_promotion[1][0] - after_ctrl[1][0],
        1,
        "promotion destination: exactly one ReallocMove attempt"
    );
    assert_eq!(
        after_promotion[0][0] - after_ctrl[0][0],
        0,
        "promotion destination: no Alloc attempt"
    );
    assert!(
        after_promotion[1][1] - after_ctrl[1][1] > 0,
        "promotion destination: ReallocMove origin must submit positive bytes"
    );

    // SAFETY: each pointer is live with exactly its layout's bytes.
    unsafe {
        A.dealloc(ctrl, l2m);
        A.dealloc(
            promoted,
            Layout::from_size_align(512 * KIB, 8).expect("512 KiB layout"),
        );
    }
}
