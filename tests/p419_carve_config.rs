#![cfg(feature = "carve-first")]
#![cfg(feature = "bench-internals")]
//! Task #388 / P419 §1 (Stage 1) — the `carve_first` config switch:
//! default OFF, true readback through the cold chain, first-config-wins
//! conflict absorption.
//!
//! Pinned behavior (each phase a real counterfactual, not a getter-only
//! check):
//!
//! 1. `default false / unpublished` — `SeferConfig::new()` carries
//!    `carve_first == false` AND, before any cold bind in this fresh test
//!    process, the process-level readback is the unset sentinel `None`:
//!    a mutant that defaults the flag ON, or publishes a default on
//!    construction, fails.
//! 2. `true config publishes and reaches the miss path` — constructing with
//!    `carve_first(true)` and driving a cold bind settles the readback to
//!    `Some(true)`, and refill-miss traffic increments the attempt
//!    diagnostic (the flag was consulted on the refill-miss path, not
//!    merely stored): a stored-but-unread dummy flag fails.
//! 3. `first-config-wins absorbs conflicts` — a later `carve_first(false)`
//!    instance + cold bind is ABSORBED: the readback stays `Some(true)` and
//!    exactly ONE `config_conflicts` event is counted (delta, never a
//!    total); a same-value republication counts nothing.
//!
//! ONE `#[test]` per file: the flag cell and all counters are process-wide
//! and the phase-1 `None` assertion is only valid before any publication,
//! so the phases are strictly ordered inside a single test body (each
//! integration-test file is its own process, but sibling tests within this
//! binary share the process).

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{SeferAlloc, SeferConfig};

fn bind(alloc: &SeferAlloc) {
    let layout = Layout::from_size_align(64, 8).unwrap();
    // SAFETY: `SeferAlloc` is a sound `GlobalAlloc` face.
    let p = unsafe { alloc.alloc(layout) };
    assert!(!p.is_null(), "cold-bind allocation must succeed");
    // SAFETY: `p` freed with exactly the layout it was allocated with.
    unsafe { alloc.dealloc(p, layout) };
}

/// Drive enough refill-miss traffic that the miss path runs at least once
/// (the flag's only read site).
fn refill_traffic(alloc: &SeferAlloc) {
    let layout = Layout::from_size_align(64, 8).unwrap();
    let mut keep = Vec::new();
    for _ in 0..4096 {
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(layout) };
        assert!(!p.is_null());
        keep.push((p, layout));
    }
    // SAFETY: freed exactly once with the same layout.
    for &(p, l) in &keep {
        unsafe { alloc.dealloc(p, l) };
    }
}

#[test]
fn carve_first_config_default_publish_and_first_wins_conflict() {
    // ── Phase 1: default OFF, nothing published yet ─────────────────────
    let cfg = SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep);
    assert!(
        !cfg.carve_first,
        "SeferConfig::new() must default carve_first to false (P419 §1: opt-in only)"
    );
    assert_eq!(
        SeferAlloc::dbg_carve_first_readback(),
        None,
        "no config has run in this fresh process: readback must still be the unset sentinel"
    );

    // ── Phase 2: true config publishes; the miss path consults the flag ──
    let (a0, _i0, _b0, _r0, _rb0, c0) = SeferAlloc::dbg_carve_first_counters();
    let alloc = SeferAlloc::with_sefer_config(
        SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(true),
    );
    bind(&alloc);
    assert_eq!(
        SeferAlloc::dbg_carve_first_readback(),
        Some(true),
        "carve_first(true)'s cold bind must settle the process readback to Some(true)"
    );
    refill_traffic(&alloc);
    let (a1, _i1, _b1, _r1, _rb1, _c1) = SeferAlloc::dbg_carve_first_counters();
    assert!(
        a1 > a0,
        "refill-miss traffic must query the settled flag (attempt diagnostic increments); a stored-but-unread dummy flag fails here"
    );

    // ── Phase 3: first-config-wins absorbs a conflicting publication ─────
    let conflicting = SeferAlloc::with_sefer_config(
        SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(false),
    );
    // Bind on a genuinely fresh thread: this thread already OWNS the settled
    // true config in TLS, so a conflicting bind here would take the TLS `Own`
    // fast path and never reach the process-level first-config-wins
    // publication site (no conflict event, no absorption decision).
    let h = std::thread::spawn(move || bind(&conflicting));
    h.join()
        .expect("conflicting cold-bind thread must not panic");
    assert_eq!(
        SeferAlloc::dbg_carve_first_readback(),
        Some(true),
        "first-config-wins: a later carve_first(false) must NOT reconfigure the process"
    );
    // Same-value republication is a no-op (no extra conflict events). Bind
    // on a genuinely fresh thread for the same reason as above: this test
    // thread already OWNS the settled config in TLS, so binding here would
    // take the TLS `Own` fast path and never exercise the publication path.
    let again = SeferAlloc::with_sefer_config(
        SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(true),
    );
    let h2 = std::thread::spawn(move || bind(&again));
    h2.join()
        .expect("same-value cold-bind thread must not panic");

    let (_a2, _i2, _b2, _r2, _rb2, c2) = SeferAlloc::dbg_carve_first_counters();
    assert_eq!(
        c2 - c0,
        1,
        "exactly one conflict event for the single differing publication; same-value republications must not count"
    );
}
