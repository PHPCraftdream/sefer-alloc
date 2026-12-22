//! Task #364 (P410) acceptance: the NEW ReallocMove-only advice threshold
//! knob `LargeCacheConfig::huge_page_realloc_min_bytes(usize)` —
//! config-resolution facts plus Linux behavior gated on the
//! `dbg_fresh_advice_telemetry()` counters (tests/p332a sampling pattern).
//!
//! One test, one process-global policy: this file is a separate
//! integration-test binary, and its single `#[test]` publishes the one tuple
//! before any allocation. The first (and only) published config sets ONLY the
//! new knob (`huge_page_realloc_min_bytes(1 MiB)`) and NO origin filter —
//! origins stay at the `ThpTuple::DEFAULT` value (`Both`), so the mechanism
//! cannot be attributed to any origin restriction. Because the knob affects
//! ONLY the ReallocMove gate, the Alloc-origin threshold stays at the shipped
//! default `ThpTuple::DEFAULT_MIN_BYTES` (8 MiB), so an ordinary fresh 4 MiB
//! Large allocation stays BELOW the normal minimum and must attempt no
//! advice at all — asserted with an ordinary 4 MiB alloc on both directions
//! (before and after the positive control, so a stuck-at-zero telemetry is
//! excluded). The positive control is a REAL realloc whose Large destination
//! is 4 MiB (Small → Large move through the public realloc path): its
//! request passes the 1 MiB ReallocMove threshold, so at least one positive
//! advice attempt MUST be attributed to `ReallocMove` (and none to `Alloc`).
//! NOTE: this binary covers ONLY the at/above-threshold side; the
//! threshold-ABOVE case (knob above the request, zero ReallocMove attempts)
//! is NOT covered here — it is tested by the companion binary
//! tests/p410_realloc_move_thp_min_above_size.rs (its isolated process can
//! publish the 8 MiB knob that this binary's 1 MiB publication precludes).
//!
//! Kernel acceptance is deliberately NOT asserted: the telemetry counters
//! record attempts BEFORE the madvise outcome, so only attempt-count facts
//! are checked here.
#![cfg(all(
    target_os = "linux",
    not(miri),
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-global",
    not(feature = "numa-aware"),
    not(feature = "exact-span-large")
))]

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::alloc_core::policy::large_thp_runtime::{ThpRuntime, ThpTuple};
use sefer_alloc::{AllocCore, LargeCacheConfig, SeferAlloc};

const MIB: usize = 1024 * 1024;
/// The new knob's published value: every ReallocMove destination at or above
/// 1 MiB is eligible (4 MiB destinations below clear it easily).
const REALLOC_MOVE_MIN: usize = MIB;
/// Fresh-Alloc negative-control size: a Large request strictly BELOW the
/// untouched default Alloc gate (`ThpTuple::DEFAULT_MIN_BYTES` = 8 MiB) —
/// the P410 knob must not lower the Alloc-origin threshold.
const FRESH_CTRL: usize = 4 * MIB;
/// The positive-control realloc grows a Small block to a 4 MiB Large
/// destination: at/above the 1 MiB ReallocMove threshold.
const MOVE_DST: usize = 4 * MIB;
const MOVE_SRC: usize = 64 * 1024;

#[test]
fn realloc_move_min_knob_defaults_resolution_and_move_only_advice() {
    // (1) Fresh process: pre-publication reads use the shipped default tuple
    // and the default config resolves EXACTLY to that tuple — the new knob
    // adds no deviation when unset.
    assert_eq!(AllocCore::dbg_thp_tuple(), ThpTuple::DEFAULT);
    assert_eq!(AllocCore::dbg_thp_tuple_conflicts(), 0);
    assert_eq!(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).dbg_resolved_thp_tuple(),
        ThpTuple::DEFAULT,
        "default config must resolve to the tuple default"
    );

    // (2) The new knob accepts `0` (the "never hint on realloc moves" floor)
    // and at-least-one values without panicking, and a knob-only config
    // resolves to a well-formed tuple.
    let zero = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_realloc_min_bytes(0)
        .dbg_resolved_thp_tuple();
    let _ = zero.pack();
    let one = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_realloc_min_bytes(1)
        .dbg_resolved_thp_tuple();
    let _ = one.pack();

    // (3) Explicit FIRST publication: the config sets ONLY the new knob —
    // no mode, no origin filter, no extent, no budget — so the published
    // tuple must equal that config's own resolution (first-config-wins,
    // zero conflicts). Dropping the bootstrap core leaves the tuple
    // published process-wide.
    let first_cfg = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_realloc_min_bytes(REALLOC_MOVE_MIN);
    let resolved = first_cfg.dbg_resolved_thp_tuple();
    drop(AllocCore::new_with_config(first_cfg).expect("primordial bootstrap"));
    assert_eq!(
        AllocCore::dbg_thp_tuple(),
        resolved,
        "first publication must publish the knob-only config's resolved tuple"
    );
    assert_eq!(
        AllocCore::dbg_thp_tuple_conflicts(),
        0,
        "the first (and only) publication must not count conflicts"
    );

    static A: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);

    // (4) Negative control (pre): an ordinary fresh 4 MiB Large allocation —
    // Alloc origin, requested size strictly below the UNCHANGED default
    // Alloc threshold (8 MiB; the P410 knob only affects ReallocMove). NO
    // advice attempt on either origin.
    let l_src = Layout::from_size_align(MOVE_SRC, 8).expect("64 KiB layout");
    let l_ctrl = Layout::from_size_align(FRESH_CTRL, 8).expect("4 MiB layout");
    let before = ThpRuntime::dbg_fresh_advice_telemetry();
    // SAFETY: `A` is the process global allocator; layout is valid.
    let ctrl_pre = unsafe { A.alloc(l_ctrl) };
    assert!(!ctrl_pre.is_null(), "4 MiB control allocation");
    let after_pre = ThpRuntime::dbg_fresh_advice_telemetry();
    assert_eq!(
        after_pre[0][0] - before[0][0],
        0,
        "fresh Alloc 4 MiB below the untouched 8 MiB Alloc gate: no Alloc attempt"
    );
    assert_eq!(
        after_pre[0][1] - before[0][1],
        0,
        "fresh Alloc 4 MiB: no submitted Alloc bytes"
    );
    assert_eq!(
        after_pre[1][0] - before[1][0],
        0,
        "a plain alloc must never attempt the ReallocMove origin"
    );
    assert_eq!(
        after_pre[1][1] - before[1][1],
        0,
        "a plain alloc must never submit ReallocMove bytes"
    );

    // (5) Positive control: a REAL realloc growing a Small 64 KiB block to a
    // 4 MiB LARGE destination (public realloc path; Small → Large move, a
    // new mapping — asserted by pointer identity). Requested size 4 MiB >=
    // the 1 MiB ReallocMove threshold, so the destination carving MUST
    // attempt positive advice attributed to ReallocMove (counted pre-outcome
    // — kernel acceptance is never asserted here) and never to Alloc.
    // SAFETY: `A` is the process global allocator; layout is valid.
    let small = unsafe { A.alloc(l_src) };
    assert!(!small.is_null(), "64 KiB source allocation");
    // SAFETY: `A` is the process global allocator; layout is valid.
    let moved = unsafe { A.realloc(small, l_src, MOVE_DST) };
    assert!(!moved.is_null(), "64 KiB → 4 MiB realloc must succeed");
    assert_ne!(
        moved.addr(),
        small.addr(),
        "Small → 4 MiB Large destination must be a real move (new mapping)"
    );
    let after_move = ThpRuntime::dbg_fresh_advice_telemetry();
    assert!(
        after_move[1][0] - after_pre[1][0] >= 1,
        "ReallocMove destination 4 MiB >= 1 MiB knob: at least one advice attempt"
    );
    assert!(
        after_move[1][1] - after_pre[1][1] > 0,
        "ReallocMove attempt must submit positive bytes (pre-outcome)"
    );
    assert_eq!(
        after_move[0][0] - after_pre[0][0],
        0,
        "the move leg must carry no Alloc-origin attempt (P410 knob is ReallocMove-only)"
    );
    assert_eq!(
        after_move[0][1] - after_pre[0][1],
        0,
        "no Alloc-origin submitted bytes on the move leg"
    );

    // (6) Negative control (post, mirrored): ANOTHER ordinary fresh 4 MiB
    // allocation still attempts nothing on either origin — with the positive
    // control having just moved the ReallocMove counter, this zero proves
    // the knob lowered ONLY the ReallocMove threshold and the Alloc gate
    // stays at the shipped 8 MiB default (not a dead-telemetry artifact).
    let before_post = ThpRuntime::dbg_fresh_advice_telemetry();
    // SAFETY: `A` is the process global allocator; layout is valid.
    let ctrl_post = unsafe { A.alloc(l_ctrl) };
    assert!(!ctrl_post.is_null(), "second 4 MiB control allocation");
    let after_post = ThpRuntime::dbg_fresh_advice_telemetry();
    assert_eq!(
        after_post[0][0] - before_post[0][0],
        0,
        "fresh Alloc 4 MiB stays below the 8 MiB Alloc threshold after the knob"
    );
    assert_eq!(
        after_post[1][0] - before_post[1][0],
        0,
        "fresh Alloc 4 MiB: no ReallocMove attempt"
    );

    // SAFETY: each pointer is live with exactly its layout's bytes.
    unsafe {
        A.dealloc(ctrl_pre, l_ctrl);
        A.dealloc(ctrl_post, l_ctrl);
        A.dealloc(
            moved,
            Layout::from_size_align(MOVE_DST, 8).expect("4 MiB layout"),
        );
    }
}
