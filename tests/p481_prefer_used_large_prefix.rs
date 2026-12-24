#![cfg(all(
    feature = "large-dense-levers",
    feature = "bench-internals",
    feature = "internals",
    not(feature = "carve-first"),
    not(feature = "numa-aware"),
    not(feature = "exact-span-large"),
    not(miri)
))]
//! Task #427 (P481) — Handle B (`prefer_used_large_prefix`) scope test,
//! deterministic equal-slot choice: with the selector ON, an equal
//! best-fit cache-candidate pair with DIFFERENT payload-prefix histories
//! must be served from the greater-prefix slot — observable as (a) one
//! independent cache-hit count and (b) exactly one tie-break DEVIATION
//! (the ON selector chose a slot the historical first-slot tie-break would
//! NOT have chosen). The OFF-choice invariance half is pinned by
//! `tests/p481_dense_defaults_off.rs` (same scenario, zero counters, fresh
//! process).
//!
//! Determinism argument: without `exact-span-large` a 1 MiB and a 2 MiB
//! request both round to ONE 4 MiB SEGMENT span, so freeing the 1 MiB block
//! first (cache slot 0, payload_prefix = 1 MiB) and the 2 MiB block second
//! (slot 1, payload_prefix = 2 MiB) creates two candidates with IDENTICAL
//! `usable_size` and strictly ordered history; the next 2 MiB request's
//! best-fit scan sees usable 4 MiB == 4 MiB for both and must take slot 1.
//!
//! ONE `#[test]` per file (process-global atomics require serialization).

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{SeferAlloc, SeferDenseConfig};

/// Allocate `size` bytes (8-byte align), touch both ends, free.
fn churn(alloc: &SeferAlloc, size: usize, tag: u8) {
    let layout = Layout::from_size_align(size, 8).unwrap();
    // SAFETY: `SeferAlloc` is a sound `GlobalAlloc` face; the block is freed
    // below with the matching layout on the same instance's dealloc route.
    let p = unsafe { alloc.alloc(layout) };
    assert!(!p.is_null(), "{size}-byte Large allocation must succeed");
    unsafe {
        *p = tag;
        *p.add(size - 1) = tag.wrapping_add(1);
    }
    // SAFETY: `p` came from `alloc.alloc` with exactly this layout.
    unsafe { alloc.dealloc(p, layout) };
}

#[test]
fn p481_prefer_used_prefix_equal_slot_choice_is_deterministic() {
    // 1. Enable ONLY Handle B and settle it with one cold bind.
    let alloc = SeferAlloc::with_dense_config(
        SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .prefer_used_large_prefix(true),
    );
    churn(&alloc, 9 << 20, 0x01);
    assert!(
        SeferAlloc::dbg_large_dense_readback().1,
        "the first config's prefer_used_large_prefix=true must settle the resolved readback"
    );

    let (_t0, _act0, _ref0, h0, d0, _c0) = SeferAlloc::dbg_large_dense_counters();

    // 2. Build the deterministic equal-candidate pair. Both requests round
    //    to the same 4 MiB SEGMENT span (no `exact-span-large` in this
    //    test's feature set). BOTH blocks are allocated first (so the
    //    second cannot be served by the first — it takes a fresh
    //    reservation), THEN freed in prefix order: the 1 MiB block
    //    deposits first (lower slot, history 1 MiB), the 2 MiB block
    //    second (higher slot, history 2 MiB).
    let layout_small = Layout::from_size_align(1 << 20, 8).unwrap();
    let layout_big = Layout::from_size_align(2 << 20, 8).unwrap();
    // SAFETY: sound `GlobalAlloc` face; freed below with matching layouts.
    let small = unsafe { alloc.alloc(layout_small) };
    assert!(!small.is_null());
    // SAFETY: sound `GlobalAlloc` face; freed below with matching layouts.
    let big = unsafe { alloc.alloc(layout_big) };
    assert!(!big.is_null());
    // SAFETY: `small` came from `alloc.alloc` with exactly this layout.
    unsafe { alloc.dealloc(small, layout_small) }; // slot: history 1 MiB
                                                   // SAFETY: `big` came from `alloc.alloc` with exactly this layout.
    unsafe { alloc.dealloc(big, layout_big) }; // slot: history 2 MiB

    // 3. The 2 MiB re-request hits the cache among the two EQUAL 4 MiB
    //    candidates. The ON dense-prefix selector must choose the
    //    GREATER-history slot (the 2 MiB one), which is NOT the slot the
    //    historical first-slot tie-break would have taken.
    churn(&alloc, 2 << 20, 0x33);

    let (_t1, _act1, _ref1, h1, d1, _c1) = SeferAlloc::dbg_large_dense_counters();
    assert_eq!(
        h1 - h0,
        1,
        "exactly one independent cache-hit count for the equal-candidate hit"
    );
    assert_eq!(
        d1 - d0,
        1,
        "exactly one tie-break deviation: the ON selector must have chosen \
         the greater-payload-prefix slot, which is not the first-slot \
         tie-break's choice"
    );

    // 4. The hint contract: the chosen slot's mapping serves the request
    //    normally (step 3's churn already wrote and freed it cleanly) —
    //    the history is ONLY a dense-placement hint, never a guarantee
    //    about touched/resident/zero data. The cache still holds the
    //    1 MiB-history slot 0 and the re-deposited 2 MiB-history slot 1,
    //    so one more 1 MiB churn again prefers slot 1 (deviation), and its
    //    free re-deposits with a 1 MiB history — from then on BOTH
    //    candidates carry EQUAL 1 MiB histories and the first-slot tie
    //    holds: a hit with NO deviation.
    churn(&alloc, 1 << 20, 0x44);
    let (_t2, _act2, _ref2, h2, d2, _c2) = SeferAlloc::dbg_large_dense_counters();
    assert_eq!(
        h2 - h1,
        1,
        "the greater-history preference repeats while it can"
    );
    assert_eq!(
        d2 - d1,
        1,
        "the 2 MiB-history slot is still preferred deterministically"
    );
    churn(&alloc, 1 << 20, 0x45);
    let (_t3, _act3, _ref3, h3, d3, _c3) = SeferAlloc::dbg_large_dense_counters();
    assert_eq!(
        h3 - h2,
        1,
        "equal-history candidates keep serving cache hits"
    );
    assert_eq!(
        d3 - d2,
        0,
        "equal payload-prefix histories keep the first-slot tie"
    );
}
