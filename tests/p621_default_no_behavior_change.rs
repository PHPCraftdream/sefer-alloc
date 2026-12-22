#![cfg(all(feature = "carve-first", feature = "bench-internals"))]
//! Task P621 S0 (plan §2-S0 / §5.2) — the default is `Off` and the default
//! refill behavior/counters are UNCHANGED, pinned through the public face
//! only (`SeferAlloc::new()` + the passive mode/counter snapshots), in the
//! style of the P419 tests.
//!
//! ONE `#[test]` per file (the mode cell and all counters are process-global
//! and first-config-wins; each integration-test file is its own process).
//! This file deliberately never switches the mode: with one settle per
//! process, mode-switching assertions live in
//! `tests/p621_conditional_mode_readback.rs`.
//!
//! Counterfactuals pinned here:
//! - A default-On implementation (resolved mode != `Off` after a plain
//!   `new()` allocation) fails the mode readback assertion.
//! - A mutant that routes default (Off) refill traffic through the
//!   unconditional carve-first selection fails the zero-delta assertions on
//!   `CARVE_FIRST_ATTEMPTS`/`ISSUES`/`BLOCKS_BEFORE_FIRST_DISCOVERY`.
//! - A mutant that moved the conditional observation/classifier into the
//!   Off path (or made Off traffic unavailable to the eligible-miss
//!   instrumentation) fails the `eligible_misses` / zero-classifier
//!   assertions.

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::SeferAlloc;

#[test]
fn p621_default_off_no_behavior_change() {
    // Fresh process: nothing published yet — the passive mode readback is
    // still the unset sentinel before any bind.
    assert_eq!(
        SeferAlloc::dbg_carve_first_mode_readback(),
        None,
        "a fresh process must not have published any carve-first mode"
    );
    let (a0, i0, b0, r0, rb0, c0) = SeferAlloc::dbg_carve_first_counters();
    let (e0, ac0, re0, _sr0, wa0, wr0) = SeferAlloc::dbg_carve_cond_counters();

    // Default allocator (mode Off) with plain alloc/free traffic: the bind
    // settles the DEFAULT (Off) via the if-unset publication, and the refill
    // misses exercise the ordinary free-before-bump refill order.
    let alloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
    let layout = Layout::from_size_align(64, 8).unwrap();
    let mut keep = Vec::new();
    for _ in 0..4096 {
        // SAFETY: `SeferAlloc` is a sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(layout) };
        assert!(!p.is_null(), "default-off allocation must succeed");
        keep.push((p, layout));
    }
    // SAFETY: freed exactly once with the same layout.
    for &(p, l) in &keep {
        unsafe { alloc.dealloc(p, l) };
    }

    // Resolved mode after the default bind: `Off`; legacy projection `false`.
    assert_eq!(
        SeferAlloc::dbg_carve_first_mode_readback(),
        Some(sefer_alloc::CarveFirstMode::Off),
        "the default chain must resolve the process mode to Off (a default-On mutant fails here)"
    );
    assert_eq!(
        SeferAlloc::dbg_carve_first_readback(),
        Some(false),
        "the legacy bool projection of the Off default must be Some(false)"
    );

    // Unconditional carve-first diagnostics untouched by Off traffic.
    let (a1, i1, b1, r1, rb1, c1) = SeferAlloc::dbg_carve_first_counters();
    assert_eq!(
        (a1 - a0, i1 - i0, b1 - b0),
        (0, 0, 0),
        "default Off traffic must not take any Stage-0 carve attempt (attempts/issues/blocks deltas must be zero)"
    );
    assert_eq!(
        (r1 - r0, rb1 - rb0, c1 - c0),
        (0, 0, 0),
        "rescue fallbacks, rollbacks and config conflicts must stay untouched by plain default traffic"
    );

    // The conditional observation instrumentation lives on the cold refill
    // route in EVERY mode: eligible misses must move, while the classifier
    // (all-carve/reuse) and the would-verdict writer run ONLY on the
    // Conditional observe path — zero in Off.
    let (e1, ac1, re1, _sr1, wa1, wr1) = SeferAlloc::dbg_carve_cond_counters();
    assert!(
        e1 > e0,
        "the eligible-miss diagnostic must count cold refill misses even in Off mode (this proves the instrumentation is wired, not vacuous)"
    );
    assert_eq!(
        (ac1 - ac0, re1 - re0, wa1 - wa0, wr1 - wr0),
        (0, 0, 0, 0),
        "the all-carve/reuse classifier and would-verdict counters belong to the Conditional observe path only and must stay zero in Off"
    );
}
