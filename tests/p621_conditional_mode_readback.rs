#![cfg(all(
    feature = "carve-first",
    feature = "bench-internals",
    feature = "alloc-global"
))]
//! Task P621 S0 (plan §2-S0 / §5.2) — the three-state `CarveFirstMode`
//! surface pinned through the public face only (`SeferAlloc::with_carve_config`
//! / `with_sefer_config` + the passive
//! `dbg_carve_first_mode_readback` / `dbg_carve_first_readback` /
//! `dbg_carve_first_counters` API), never by touching registry internals.
//!
//! ONE `#[test]` per file: the mode cell and all counters are process-global
//! and first-config-wins, so exactly ONE settle per process — the phases are
//! strictly ordered inside this single test body (each integration-test file
//! is its own process, but sibling tests within this binary share it).
//!
//! Counterfactuals pinned here:
//! - Phase 1 fails a default-On implementation (a mutant that publishes a
//!   mode at construction, or defaults anything but `Off`, fails the fresh
//!   `None` assertion).
//! - Phases 2-3 fail a bool-only implementation with no mode readback (the
//!   settled value is `Conditional`, which the legacy bool projection
//!   CANNOT represent: it keeps reading `Some(false)` while the mode
//!   readback reads `Some(Conditional)`).
//! - Phase 4 fails a last-config-wins implementation (a later differing
//!   publication must NOT reconfigure; it is absorbed and counted).
//! - Phase 5 fails a mutant that counts same-mode republications as
//!   conflicts.
//! - Phase 6 fails the S0 pre-fix bool-conflict rule (which compared only
//!   against SET_TRUE): a bool(`false`) publication projects to `Off` and
//!   must count a mode-inequality conflict against the settled
//!   `Conditional` (it did not before the fix), while the settled mode
//!   stays put. The legacy Off/Unconditional semantics are unchanged
//!   (Off-vs-false and Unconditional-vs-true are no-conflicts, both were
//!   and stay).
//!
//! Ordering note: because first-config-wins allows exactly one settle per
//! process, `Some(Unconditional)` and `Some(Conditional)` cannot BOTH be
//! asserted in one binary; this file settles `Conditional` (the mode-only
//! surface) and checks the legacy bool path as an absorbed conflicting
//! publication instead.

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{CarveFirstMode, SeferAlloc, SeferCarveConfig, SeferConfig};

/// The conditional-mode config, built at static-init time (`const fn`s).
static COND_CFG: SeferCarveConfig = SeferCarveConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
    .carve_first_mode(CarveFirstMode::Conditional);

/// The default-mode (Off) config for the conflicting-publication phase.
static OFF_CFG: SeferCarveConfig = SeferCarveConfig::new(sefer_alloc::CachedPayloadDecommit::Keep);

/// A cold-bind allocation through the sound `GlobalAlloc` face; this is the
/// only allocator traffic in the process (the test harness runs on `System`).
fn bind(alloc: &SeferAlloc) {
    let layout = Layout::from_size_align(64, 8).unwrap();
    // SAFETY: `SeferAlloc` is a sound `GlobalAlloc` face.
    let p = unsafe { alloc.alloc(layout) };
    assert!(!p.is_null(), "cold-bind allocation must succeed");
    // SAFETY: `p` freed with exactly the layout it was allocated with.
    unsafe { alloc.dealloc(p, layout) };
}

/// Bind on a genuinely fresh thread: this test thread already OWNS the
/// settled config in TLS after its own bind, so a later conflicting bind on
/// the same thread would take the TLS `Own` fast path and never reach the
/// process-level publication site (the p388/p419 precedent).
fn bind_fresh_thread(alloc: SeferAlloc) {
    let h = std::thread::spawn(move || bind(&alloc));
    h.join().expect("cold-bind thread must not panic");
}

#[test]
fn p621_mode_readback_first_wins_bool_compat_conflict() {
    // ── Phase 1: fresh process, nothing published → mode readback `None` ─
    // Constructing `SeferAlloc::new()` publishes NOTHING: publication happens
    // ONLY after a successful materialization/bind on the cold chain, so the
    // fresh readback is the unset sentinel. Unset resolves as `Off` on the
    // dispatch (the ordinary refill order), but the passive readback stays
    // `None` until a config actually wins.
    let _default_alloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
    assert_eq!(
        SeferAlloc::dbg_carve_first_mode_readback(),
        None,
        "no config has run in this fresh process: mode readback must still be unset (a default-On or construction-publishing mutant fails here)"
    );
    assert_eq!(
        SeferAlloc::dbg_carve_first_readback(),
        None,
        "legacy bool readback must agree: unset stays None before any publication"
    );

    // ── Phase 2: the mode wrapper settles `Conditional` (the one settle) ──
    let (a0, _i0, _b0, _r0, _rb0, c0) = SeferAlloc::dbg_carve_first_counters();
    let cond = SeferAlloc::with_carve_config(&COND_CFG);
    bind(&cond);
    assert_eq!(
        SeferAlloc::dbg_carve_first_mode_readback(),
        Some(CarveFirstMode::Conditional),
        "the first (and only) settle must fix the process mode to Conditional"
    );
    // Legacy projection of Conditional: `Some(false)` — it is NOT
    // unconditional; a bool-only implementation has no way to express this.
    assert_eq!(
        SeferAlloc::dbg_carve_first_readback(),
        Some(false),
        "legacy bool projection of Conditional must stay Some(false)"
    );

    // ── Phase 3: legacy bool `carve_first(true)` attempts `Unconditional` ─
    // First-config-wins: the differing publication is ABSORBED, the settled
    // mode stays `Conditional`, and exactly one conflict is counted. (This
    // is the bool-compatibility surface: the bool still maps to
    // Unconditional and still attempts publication, but cannot reconfigure.)
    let uncond = SeferAlloc::with_sefer_config(
        SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(true),
    );
    bind_fresh_thread(uncond);
    assert_eq!(
        SeferAlloc::dbg_carve_first_mode_readback(),
        Some(CarveFirstMode::Conditional),
        "a later bool(true) publication must NOT reconfigure the settled Conditional mode"
    );
    let (_a1, _i1, _b1, _r1, _rb1, c1) = SeferAlloc::dbg_carve_first_counters();
    assert_eq!(
        c1 - c0,
        1,
        "exactly one absorbed conflict for the differing bool(true) publication"
    );

    // ── Phase 4: a differing MODE publication is absorbed and counted ────
    // `Off` differs from the settled `Conditional`: absorbed, one conflict.
    let off = SeferAlloc::with_carve_config(&OFF_CFG);
    bind_fresh_thread(off);
    assert_eq!(
        SeferAlloc::dbg_carve_first_mode_readback(),
        Some(CarveFirstMode::Conditional),
        "first-config-wins: a later Off publication must NOT reconfigure"
    );
    let (_a2, _i2, _b2, _r2, _rb2, c2) = SeferAlloc::dbg_carve_first_counters();
    assert_eq!(
        c2 - c1,
        1,
        "exactly one absorbed conflict for the differing Off mode publication"
    );

    // ── Phase 5: same-mode republication is a no-op (no conflict event) ──
    let again = SeferAlloc::with_carve_config(&COND_CFG);
    bind_fresh_thread(again);
    assert_eq!(
        SeferAlloc::dbg_carve_first_mode_readback(),
        Some(CarveFirstMode::Conditional),
        "same-mode republication changes nothing"
    );
    let (_a3, _i3, _b3, _r3, _rb3, c3) = SeferAlloc::dbg_carve_first_counters();
    assert_eq!(
        c3 - c2,
        0,
        "same-mode republication must not count any conflict event"
    );

    // ── Phase 6: bool(false) publication projects to Off and CONFLICTS ───
    // S0 review fix: `publish_carve_first` compares by mode inequality
    // (false → Off, true → Unconditional), so a bool(false) publication
    // against the settled `Conditional` counts a conflict — the pre-fix
    // rule (settled != SET_TRUE only) counted nothing here. The legacy
    // semantics for Off/Unconditional are untouched (verified by the doc
    // table on `publish_carve_first`): settled Off vs false and settled
    // Unconditional vs true remain no-conflicts, settled Unconditional vs
    // false stays a conflict. Driven through the doc-hidden
    // `sefer_registry::registry::carve_first_flag` surface because the
    // public facade only exposes the mode wrapper (which already used the
    // mode rule).
    sefer_registry::registry::carve_first_flag::publish_carve_first(false);
    assert_eq!(
        SeferAlloc::dbg_carve_first_mode_readback(),
        Some(CarveFirstMode::Conditional),
        "a bool(false) publication must NOT reconfigure the settled Conditional mode"
    );
    let (_a4, _i4, _b4, _r4, _rb4, c4) = SeferAlloc::dbg_carve_first_counters();
    assert_eq!(
        c4 - c3,
        1,
        "bool(false) against settled Conditional must count exactly one mode-inequality conflict"
    );
    let _ = a0;
}
