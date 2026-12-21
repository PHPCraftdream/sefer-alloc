//! Task #388 (P336) — the process-level, **first-config-wins** runtime
//! `carve_first` switch (Stage 1), compiled ONLY under
//! `feature = "carve-first"`.
//!
//! The switch is deliberately OUTSIDE `HeapCore` (which must not grow — its
//! 9464/9472-byte size is pinned) and outside every per-heap state struct: it
//! is a single process-wide byte published at most once, on the cold
//! initialization chain (TLS bind slow path / fallback materialisation), so
//! the normal alloc / magazine-hit fast path never loads or branches on it.
//! Only the refill-miss path queries [`carve_first_enabled`] (an `Acquire`
//! load, itself already on a `#[cold]` route).
//!
//! # First-config-wins / conflict semantics
//!
//! [`publish_carve_first`] wins for exactly the first caller that observes
//! the unset state; every later call with a DIFFERENT value leaves the
//! settled value untouched and counts one
//! [`CARVE_FIRST_CONFIG_CONFLICTS`] event (bench-internals diagnostics, never
//! gating allocator behavior). Later calls with the SAME value are no-ops.
//!
//! # Atomic-site discipline (ghost-rules/inventory)
//!
//! Every atomic site in this file carries the `CARVE_FIRST_` receiver prefix
//! and is claimed by exactly one scope (`P388/carve-first-flag` in
//! `docs/verification/ghost-rules.json`; the diagnostic counter sites are
//! excluded from the generic `counter/statics` scope for the same reason the
//! P371 counters are). The publish CAS is a real cross-thread protocol site
//! (AcqRel-success publish with Relaxed failure; the read side uses
//! Acquire so a winner's publication is observed coherently by the miss
//! path); the counters are Relaxed wrapping diagnostics.

use core::sync::atomic::{AtomicU8, Ordering};

/// Unset sentinel: no config has published a choice yet.
const CARVE_FIRST_UNSET: u8 = 0;
/// The first config published `carve_first == false` (legacy encoding;
/// mode projection: [`CarveFirstMode::Off`]).
const CARVE_FIRST_SET_FALSE: u8 = 1;
/// The first config published `carve_first == true` (legacy encoding;
/// mode projection: [`CarveFirstMode::Unconditional`]).
const CARVE_FIRST_SET_TRUE: u8 = 2;
/// S0 (P621): the first config published the conditional mode. Additive
/// encoding — the legacy `SET_FALSE`/`SET_TRUE` bytes keep their exact
/// meaning (`false -> Off`, `true -> Unconditional`), so a value settled by
/// the pre-existing bool interface reads back identically through both
/// readbacks.
const CARVE_FIRST_SET_COND: u8 = 3;

/// The settled carve-first refill mode (S0, P621). Plain (NOT
/// `#[non_exhaustive]`) so later chunks can re-export it publicly and match
/// exhaustively; `Copy`/`Eq` keep readback moves and comparisons cheap.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum CarveFirstMode {
    /// Ordinary free-before-bump refill only (the default; an unset cell
    /// also reads as this).
    Off,
    /// Today's `carve_first(true)` path: unconditional Stage-0 selection.
    Unconditional,
    /// Staged conditional mode. S0: observe-only — the ordinary (Off) refill
    /// order runs unchanged and the owner-only predictor is updated after it
    /// returns; no Stage-0 attempt is ever selected in this mode yet.
    Conditional,
}

impl CarveFirstMode {
    /// Cell-byte projection (the unset byte `0` is not a mode; see
    /// [`carve_first_mode`]).
    const fn to_state(self) -> u8 {
        match self {
            CarveFirstMode::Off => CARVE_FIRST_SET_FALSE,
            CarveFirstMode::Unconditional => CARVE_FIRST_SET_TRUE,
            CarveFirstMode::Conditional => CARVE_FIRST_SET_COND,
        }
    }

    /// Inverse of [`CarveFirstMode::to_state`]; `None` for the unset byte.
    const fn from_state(state: u8) -> Option<Self> {
        match state {
            CARVE_FIRST_SET_FALSE => Some(CarveFirstMode::Off),
            CARVE_FIRST_SET_TRUE => Some(CarveFirstMode::Unconditional),
            CARVE_FIRST_SET_COND => Some(CarveFirstMode::Conditional),
            _ => None,
        }
    }
}

/// The process-level first-config-wins `carve_first` cell. FOUR states so
/// `false` is distinguishable from "never published" (readback returns
/// `Option<bool>`) AND from the S0 `Conditional` mode (readback returns
/// `Option<CarveFirstMode>`): unset, `false` (Off), `true` (Unconditional),
/// `Conditional`.
static CARVE_FIRST_FLAG: AtomicU8 = AtomicU8::new(CARVE_FIRST_UNSET);

/// Bench/diagnostic (bench-internals only at the increment sites): total
/// carve-first Stage-0 attempts taken on the refill-miss path.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
pub static CARVE_FIRST_ATTEMPTS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic: carve-first attempts whose Stage-0 outcome was a short
/// success (`Served(n)`, `n > 0`) — blocks were issued with NO discovery at
/// all.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
pub static CARVE_FIRST_ISSUES: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic: blocks carved BEFORE any discovery in a refill miss
/// where carve-first was selected (the Served prefix; 0 for every miss /
/// failure outcome).
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
pub static CARVE_FIRST_BLOCKS_BEFORE_FIRST_DISCOVERY: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic: capacity-miss outcomes that fell through to the
/// ordinary legacy free-before-bump refill (P419 §1 "any other outcome →
/// previous order"); the legacy tail's single tagged retry is the ONLY
/// allowed rescue-retry and it fires under the exact P419 §1.4 predicate
/// (capacity-miss entry, rescue progress > 0, zero prefix, once). This
/// population counts the fall-through, never the blocks.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
pub static CARVE_FIRST_RESCUE_FALLBACKS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic: outcomes that produced no blocks and were ROLLED BACK
/// with any retry prevented — a resource failure (commit / recommit /
/// sidecar-prepare, Stage 0's exact definition) NEVER re-runs the legacy
/// refill and never repeats a carve (the #342 partial-prepare review
/// blocker), and a capacity miss whose rescue drain made NO progress also
/// rolls back (predicate (b)) — that capacity-miss route is reachable only
/// through a failed small-segment RESERVATION (reserve exhaustion / table /
/// OOM), which classifies as CapacityMiss, never a resource failure.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
pub static CARVE_FIRST_ROLLBACKS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic: first-config conflicts — publications attempted with a
/// value different from the already-settled one (first-config-wins: the
/// settled value always stays).
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
pub static CARVE_FIRST_CONFIG_CONFLICTS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Publish `value` as the process-level `carve_first` choice (Stage 1).
/// First-config-wins: only the FIRST publisher's value settles; a later
/// differing value is ignored and counted as a conflict (bench-internals
/// counter). Safe to call from any cold initialization site, any number of
/// times; never allocates, never panics.
///
/// Conflict semantics (S0 review fix): the bool publication is PROJECTED
/// into its mode (`false` → [`CarveFirstMode::Off`], `true` →
/// [`CarveFirstMode::Unconditional`]) and the conflict is counted by
/// MODE inequality (`settled_mode != projected_mode`) — identical to the
/// settled-vs-requested rule of [`publish_carve_first_mode`]. Concretely:
/// settled Off vs publish `false` → no-op, NO conflict; settled
/// Unconditional vs publish `true` → no-op, NO conflict; settled
/// Unconditional vs publish `false` → conflict; settled Conditional vs
/// publish `false` → conflict (the S0 pre-fix rule compared only with the
/// SET_TRUE state and missed this); settled Conditional vs publish `true`
/// → conflict. The state-byte comparison below IS exactly that mode
/// inequality — the bool projection maps 1:1 onto the SET_TRUE/SET_FALSE
/// bytes, and SET_COND differs from both.
pub fn publish_carve_first(value: bool) {
    let new_state = if value {
        CARVE_FIRST_SET_TRUE
    } else {
        CARVE_FIRST_SET_FALSE
    };
    // Fast path: already settled — publish is a no-op (optionally counting a
    // conflict below). Relaxed is enough to observe SETTLEMENT because a
    // conflicting publisher only needs to know "some value settled"; the
    // Acquire readers below join the winner's AcqRel-success publication.
    if CARVE_FIRST_FLAG.load(Ordering::Relaxed) != CARVE_FIRST_UNSET {
        // Conflict accounting: only when the settled value differs.
        // S0 review fix: bool publication is projected into its mode
        // (`false` → Off, `true` → Unconditional) and the conflict is the
        // MODE inequality — settled Off vs publish false is a no-op, settled
        // Conditional vs publish false now counts (see the fn doc).
        #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
        {
            let settled = CARVE_FIRST_FLAG.load(Ordering::Relaxed);
            let projected_state = if value {
                CARVE_FIRST_SET_TRUE
            } else {
                CARVE_FIRST_SET_FALSE
            };
            if settled != projected_state {
                CARVE_FIRST_CONFIG_CONFLICTS.fetch_add(1, Ordering::Relaxed);
            }
        }
        #[cfg(not(all(feature = "carve-first", feature = "bench-internals")))]
        {
            // The feature gate is compile-time satisfied here (this whole
            // module is `carve-first`-only); without bench-internals the
            // conflict is silently absorbed, exactly like every other
            // first-config conflict in this allocator (task #95/N2 shape).
        }
        return;
    }
    // Race to settle. AcqRel on success publishes the config choice AND
    // joins any prior winner's publication; Relaxed failure ordering is
    // valid because the loser only re-enters the settled fast path (its
    // next observation is a fresh load, not a data dependency on the failed
    // CAS) and the failure ordering is never stronger than the success
    // ordering, as `compare_exchange` requires.
    match CARVE_FIRST_FLAG.compare_exchange(
        CARVE_FIRST_UNSET,
        new_state,
        Ordering::AcqRel,
        Ordering::Relaxed,
    ) {
        Ok(_) => {}
        // The `settled` payload is consumed only by the bench-internals
        // conflict counter below; under `carve-first` without
        // `bench-internals` the conflicting settle is silently absorbed
        // (see the fast-path twin above), so the binding is dead there.
        #[cfg_attr(
            not(all(feature = "carve-first", feature = "bench-internals")),
            allow(unused_variables)
        )]
        Err(settled) => {
            // S0 review fix: same mode-projection rule as the fast path
            // above — conflict iff the settled mode differs from the
            // bool-projected mode (state-byte inequality).
            #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
            {
                let projected_state = if value {
                    CARVE_FIRST_SET_TRUE
                } else {
                    CARVE_FIRST_SET_FALSE
                };
                if settled != projected_state {
                    CARVE_FIRST_CONFIG_CONFLICTS.fetch_add(1, Ordering::Relaxed);
                }
            }
        }
    }
}

/// Publish `value` ONLY while the cell is still UNSET (readback `None`).
/// Used by the DEFAULT config chains (`SeferAlloc::new()` / `with_config()`
/// — TLS cold bind, fallback entry, cold fallback materialisation): after
/// ANY settle — including an explicit `SeferConfig::carve_first(true)` —
/// this is a Relaxed-load no-op that NEVER counts a first-config conflict,
/// so a default config cannot spam the conflict counter against an
/// explicitly settled value on repeated fallback allocations, and the
/// default entry + the cold materialisation context can never double-count
/// (both route through this single if-unset publication). The explicit
/// publication path (`publish_carve_first`) keeps its own conflict
/// accounting for genuinely conflicting explicit configs.
pub fn publish_carve_first_if_unset(value: bool) {
    let new_state = if value {
        CARVE_FIRST_SET_TRUE
    } else {
        CARVE_FIRST_SET_FALSE
    };
    if CARVE_FIRST_FLAG.load(Ordering::Relaxed) != CARVE_FIRST_UNSET {
        return;
    }
    // Same settle as `publish_carve_first`: AcqRel success publishes and
    // joins any prior winner's publication; Relaxed failure is valid because
    // the loser only re-enters the settled fast path. A losing DEFAULT
    // publication counts nothing — the winner of the race carries the
    // process value, which is exactly the first-config-wins contract.
    let _ = CARVE_FIRST_FLAG.compare_exchange(
        CARVE_FIRST_UNSET,
        new_state,
        Ordering::AcqRel,
        Ordering::Relaxed,
    );
}

/// The miss-path query (Stage 2): `true` only when the settled process-level
/// choice is `carve_first == true`. Never published → `false` (the prototype
/// is off). `Acquire` so a concurrent first publication is observed
/// coherently; this runs only on the cold refill-miss route.
#[inline]
pub fn carve_first_enabled() -> bool {
    CARVE_FIRST_FLAG.load(Ordering::Acquire) == CARVE_FIRST_SET_TRUE
}

/// Passive readback for the judge/tests: `Some(settled)` once any config has
/// published, `None` while the process is still on the unset sentinel. Never
/// allocates; passive (no allocation-path interaction).
///
/// Legacy bool projection over the mode encoding (S0, P621):
/// `Off -> Some(false)`, `Unconditional -> Some(true)`, `Conditional ->
/// Some(false)` (the conditional mode runs the ordinary, non-carve refill in
/// S0, so the legacy bool answer stays `false`); unset stays `None`.
pub fn carve_first_readback() -> Option<bool> {
    match CARVE_FIRST_FLAG.load(Ordering::Acquire) {
        CARVE_FIRST_SET_FALSE => Some(false),
        CARVE_FIRST_SET_TRUE => Some(true),
        CARVE_FIRST_SET_COND => Some(false),
        _ => None,
    }
}

/// The settled carve-first mode (S0, P621): `Off` while no config has
/// published. `Acquire`, matching [`carve_first_enabled`]'s read ordering;
/// cold refill-miss path only.
#[inline]
pub fn carve_first_mode() -> CarveFirstMode {
    match CARVE_FIRST_FLAG.load(Ordering::Acquire) {
        CARVE_FIRST_SET_FALSE => CarveFirstMode::Off,
        CARVE_FIRST_SET_TRUE => CarveFirstMode::Unconditional,
        CARVE_FIRST_SET_COND => CarveFirstMode::Conditional,
        // Unset: the process default — the ordinary refill order.
        _ => CarveFirstMode::Off,
    }
}

/// Passive mode readback: `Some(settled mode)` once any config has
/// published (including a legacy bool publication — `false` reads as
/// [`CarveFirstMode::Off`], `true` as [`CarveFirstMode::Unconditional`]),
/// `None` while unset.
pub fn carve_first_mode_readback() -> Option<CarveFirstMode> {
    CarveFirstMode::from_state(CARVE_FIRST_FLAG.load(Ordering::Acquire))
}

/// Publish `mode` as the process-level carve-first choice (S0, P621).
/// First-config-wins, exactly like [`publish_carve_first`]: the first
/// publisher's mode settles; a later DIFFERING mode is absorbed and counted
/// as one [`CARVE_FIRST_CONFIG_CONFLICTS`] (bench-internals); a later
/// SAME-mode call is a no-op. Safe on any cold init site, any number of
/// times; never allocates, never panics.
pub fn publish_carve_first_mode(mode: CarveFirstMode) {
    publish_mode_impl(mode.to_state());
}

/// Publish `mode` ONLY while the cell is still UNSET (mode readback `None`).
/// Default-chain sibling of [`publish_carve_first_if_unset`]: after ANY
/// settle — bool or mode — this is a Relaxed-load no-op that NEVER counts a
/// first-config conflict.
pub fn publish_carve_first_mode_if_unset(mode: CarveFirstMode) {
    let new_state = mode.to_state();
    if CARVE_FIRST_FLAG.load(Ordering::Relaxed) != CARVE_FIRST_UNSET {
        return;
    }
    // Same settle discipline as `publish_carve_first_if_unset` (AcqRel
    // success / Relaxed failure); a losing default publication counts
    // nothing.
    let _ = CARVE_FIRST_FLAG.compare_exchange(
        CARVE_FIRST_UNSET,
        new_state,
        Ordering::AcqRel,
        Ordering::Relaxed,
    );
}

/// Shared settle for the explicit mode publication. First-config-wins with
/// the same conflict accounting as the bool entry (a differing settled value
/// counts one conflict, bench-internals only).
fn publish_mode_impl(new_state: u8) {
    // Fast path: already settled — absorb, counting a conflict only when the
    // settled mode differs (identical shape to `publish_carve_first`).
    if CARVE_FIRST_FLAG.load(Ordering::Relaxed) != CARVE_FIRST_UNSET {
        #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
        {
            let settled = CARVE_FIRST_FLAG.load(Ordering::Relaxed);
            if settled != new_state {
                CARVE_FIRST_CONFIG_CONFLICTS.fetch_add(1, Ordering::Relaxed);
            }
        }
        return;
    }
    match CARVE_FIRST_FLAG.compare_exchange(
        CARVE_FIRST_UNSET,
        new_state,
        Ordering::AcqRel,
        Ordering::Relaxed,
    ) {
        Ok(_) => {}
        #[cfg_attr(
            not(all(feature = "carve-first", feature = "bench-internals")),
            allow(unused_variables)
        )]
        Err(settled) => {
            #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
            {
                if settled != new_state {
                    CARVE_FIRST_CONFIG_CONFLICTS.fetch_add(1, Ordering::Relaxed);
                }
            }
        }
    }
}

// ---- bench-internals-only increment helpers (all Relaxed; every atomic site
// ---- of this module is inventoried under P388/carve-first-flag) ----

#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
#[inline]
pub fn note_attempt() {
    CARVE_FIRST_ATTEMPTS.fetch_add(1, Ordering::Relaxed);
}

#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
#[inline]
pub fn note_issue(blocks: usize) {
    CARVE_FIRST_ISSUES.fetch_add(1, Ordering::Relaxed);
    if blocks != 0 {
        CARVE_FIRST_BLOCKS_BEFORE_FIRST_DISCOVERY.fetch_add(blocks as u64, Ordering::Relaxed);
    }
}

#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
#[inline]
pub fn note_rescue_fallback() {
    CARVE_FIRST_RESCUE_FALLBACKS.fetch_add(1, Ordering::Relaxed);
}

#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
#[inline]
pub fn note_rollback() {
    CARVE_FIRST_ROLLBACKS.fetch_add(1, Ordering::Relaxed);
}

// ---- no-op stubs: without `bench-internals` the increment helpers vanish so
// ---- the call sites compile identically to a counter-free build (the
// ---- diagnostics are bench-only by design; there are no non-bench statics).
#[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
#[doc(hidden)]
#[inline]
pub fn note_attempt() {}

#[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
#[doc(hidden)]
#[inline]
pub fn note_issue(_blocks: usize) {}

#[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
#[doc(hidden)]
#[inline]
pub fn note_rescue_fallback() {}

#[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
#[doc(hidden)]
#[inline]
pub fn note_rollback() {}

/// Passive counter snapshot for the judge/tests: `(attempts, issues,
/// blocks_before_first_discovery, rescue_fallbacks, rollbacks,
/// config_conflicts)`. All Relaxed wrapping diagnostics. The loads live
/// HERE (inside the P388 scope's file) so every atomic site of the
/// carve-first diagnostics stays claimed by exactly one scope.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
#[must_use]
pub fn dbg_counter_snapshot() -> (u64, u64, u64, u64, u64, u64) {
    (
        CARVE_FIRST_ATTEMPTS.load(Ordering::Relaxed),
        CARVE_FIRST_ISSUES.load(Ordering::Relaxed),
        CARVE_FIRST_BLOCKS_BEFORE_FIRST_DISCOVERY.load(Ordering::Relaxed),
        CARVE_FIRST_RESCUE_FALLBACKS.load(Ordering::Relaxed),
        CARVE_FIRST_ROLLBACKS.load(Ordering::Relaxed),
        CARVE_FIRST_CONFIG_CONFLICTS.load(Ordering::Relaxed),
    )
}

// ---- S0 (P621): conditional-carve observation counters (CARVE_COND_*) ----
//
// Same discipline as the CARVE_FIRST_* diagnostics above: bench-internals
// only at the increment sites, Relaxed wrapping counts, `#[doc(hidden)]`
// statics. These count the OBSERVE-ONLY conditional path (eligible refill
// misses in every mode; all-carve vs reuse classification of an observed
// ordinary refill; predictor streak resets; would-accept/would-reject
// verdicts). They never gate allocator behavior.
//
// `CARVE_COND_WOULD_ACCEPT`/`CARVE_COND_WOULD_REJECT` are written ONLY by
// [`carve_cond_predictor::note_would_verdict`], from the read-only predictor verdict
// (streak >= the provisional L0 = 4, `CARVE_COND_STREAK_L0` in the
// predictor module — S0b, P621). Both are written exactly once per eligible
// cold MAG refill miss in Conditional mode (a `None` verdict — fallback
// heap / bad class — counts as a conservative reject), so accepted +
// rejected closes against `CARVE_COND_ELIGIBLE_MISSES`.

/// Bench/diagnostic (S0, P621): refill misses that entered the cold
/// MAG-refill route and were therefore ELIGIBLE for conditional
/// examination. Counted in ALL modes (Off / Unconditional / Conditional and
/// pre-publication unset) at the entry of both refill-miss siblings.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
pub static CARVE_COND_ELIGIBLE_MISSES: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic (S0, P621): observed ordinary refills whose every
/// reusable source (current-segment freelist, class cursor, discovery —
/// including the forced rescue scan) yielded NOTHING, i.e. the whole output
/// came from the bump carve.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
pub static CARVE_COND_ALL_CARVE_REFILLS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic (S0, P621): observed ordinary refills where at least one
/// reusable source produced a block (a mixed or pure-reuse prefix).
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
pub static CARVE_COND_REUSE_REFILLS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic (S0, P621): predictor streaks actually cleared by a
/// reuse observation or an explicit reset cause (depot reload / depot tick /
/// owner change). A reset that finds nothing nonzero still records its cause
/// but does not increment this.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
pub static CARVE_COND_STREAK_RESETS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic (S0, P621): read-only would-accept verdicts (streak >=
/// the provisional L0 = 4, published in S0b). Written once per eligible
/// miss in Conditional mode.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
pub static CARVE_COND_WOULD_ACCEPT: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic (S0, P621): read-only would-reject verdicts (streak
/// below the provisional L0 = 4, or a conservative reject for a fallback
/// heap id / out-of-range class). Written once per eligible miss in
/// Conditional mode.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
pub static CARVE_COND_WOULD_REJECT: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
#[inline]
pub fn note_cond_eligible_miss() {
    CARVE_COND_ELIGIBLE_MISSES.fetch_add(1, Ordering::Relaxed);
}

#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
#[inline]
pub fn note_cond_all_carve_refill() {
    CARVE_COND_ALL_CARVE_REFILLS.fetch_add(1, Ordering::Relaxed);
}

#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
#[inline]
pub fn note_cond_reuse_refill() {
    CARVE_COND_REUSE_REFILLS.fetch_add(1, Ordering::Relaxed);
}

#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
#[inline]
pub fn note_cond_streak_reset() {
    CARVE_COND_STREAK_RESETS.fetch_add(1, Ordering::Relaxed);
}

#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
#[inline]
pub fn note_cond_would_accept() {
    CARVE_COND_WOULD_ACCEPT.fetch_add(1, Ordering::Relaxed);
}

#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
#[inline]
pub fn note_cond_would_reject() {
    CARVE_COND_WOULD_REJECT.fetch_add(1, Ordering::Relaxed);
}

// No-op stubs (bench-internals off): the observe-path call sites compile
// identically to a counter-free build.
#[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
#[doc(hidden)]
#[inline]
pub fn note_cond_eligible_miss() {}

#[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
#[doc(hidden)]
#[inline]
pub fn note_cond_all_carve_refill() {}

#[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
#[doc(hidden)]
#[inline]
pub fn note_cond_reuse_refill() {}

#[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
#[doc(hidden)]
#[inline]
pub fn note_cond_streak_reset() {}

#[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
#[doc(hidden)]
#[inline]
pub fn note_cond_would_accept() {}

#[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
#[doc(hidden)]
#[inline]
pub fn note_cond_would_reject() {}

/// Passive snapshot of the S0 conditional-carve counters, next to
/// [`dbg_counter_snapshot`]: `(eligible_misses, all_carve_refills,
/// reuse_refills, streak_resets, would_accept, would_reject)`. All Relaxed
/// wrapping diagnostics; loads stay inside this scope's file.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
#[must_use]
#[allow(clippy::type_complexity)]
pub fn dbg_carve_cond_counter_snapshot() -> (u64, u64, u64, u64, u64, u64) {
    (
        CARVE_COND_ELIGIBLE_MISSES.load(Ordering::Relaxed),
        CARVE_COND_ALL_CARVE_REFILLS.load(Ordering::Relaxed),
        CARVE_COND_REUSE_REFILLS.load(Ordering::Relaxed),
        CARVE_COND_STREAK_RESETS.load(Ordering::Relaxed),
        CARVE_COND_WOULD_ACCEPT.load(Ordering::Relaxed),
        CARVE_COND_WOULD_REJECT.load(Ordering::Relaxed),
    )
}

// ---- S0b (P621): conditional-mode 3x66 streak histogram (CARVE_COND_*) ----
//
// Same inventory discipline as the counters above: a `CARVE_COND_*`
// receiver prefix, Relaxed atomic sites only, `#[doc(hidden)]` statics.
// Rows: 0 = REUSE (any reused block, incl. a mixed prefix), 1 = ALL_CARVE,
// 2 = UNCLASSIFIED (OOM / fallback heap). Columns: the PRE-refill streak
// (capped at 65; 66 columns).

/// S0b (P621): histogram row count (REUSE / ALL_CARVE / UNCLASSIFIED).
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
pub const CARVE_COND_STREAK_HIST_ROWS: usize = 3;

/// S0b (P621): histogram column count (pre-refill streak 0..=65).
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
pub const CARVE_COND_STREAK_HIST_COLS: usize = 66;

// Array-repeat init needs a `const`; the interior mutability is the point —
// same targeted allow as the predictor module's zeroed cells.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[allow(clippy::declare_interior_mutable_const)]
const EMPTY_COND_HIST_CELL: core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);

#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[allow(clippy::declare_interior_mutable_const)]
const EMPTY_COND_HIST_ROW: [core::sync::atomic::AtomicU64; CARVE_COND_STREAK_HIST_COLS] =
    [EMPTY_COND_HIST_CELL; CARVE_COND_STREAK_HIST_COLS];

/// S0b (P621) bench/diagnostic: 3x66 streak histogram of eligible cold MAG
/// refill misses in Conditional mode (one cell per miss, pre-refill streak
/// column). Relaxed wrapping counts; never gates allocator behavior.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
pub static CARVE_COND_STREAK_HIST: [[core::sync::atomic::AtomicU64; CARVE_COND_STREAK_HIST_COLS];
    CARVE_COND_STREAK_HIST_ROWS] = [EMPTY_COND_HIST_ROW; CARVE_COND_STREAK_HIST_ROWS];

/// S0b (P621): record one histogram cell (`row`, `col`); out-of-range
/// indices are silently dropped (the callers pre-clamp the column and
/// override fallback heaps to the UNCLASSIFIED row).
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
#[inline]
pub fn note_cond_streak_hist(row: u8, col: u8) {
    let r = usize::from(row);
    let c = usize::from(col);
    if r < CARVE_COND_STREAK_HIST_ROWS && c < CARVE_COND_STREAK_HIST_COLS {
        CARVE_COND_STREAK_HIST[r][c].fetch_add(1, Ordering::Relaxed);
    }
}

/// No-op stub (bench-internals off): the histogram call sites compile
/// identically to a counter-free build.
#[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
#[doc(hidden)]
#[inline]
pub fn note_cond_streak_hist(_row: u8, _col: u8) {}

/// S0b (P621) TEST-ONLY: row-major snapshot of the 3x66 streak histogram
/// (row 0 first). All Relaxed cell loads, kept inside this scope's file.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
#[must_use]
pub fn dbg_carve_cond_hist_snapshot(
) -> [u64; CARVE_COND_STREAK_HIST_ROWS * CARVE_COND_STREAK_HIST_COLS] {
    let mut out = [0u64; CARVE_COND_STREAK_HIST_ROWS * CARVE_COND_STREAK_HIST_COLS];
    let mut i = 0;
    let mut r = 0usize;
    while r < CARVE_COND_STREAK_HIST_ROWS {
        let mut c = 0usize;
        while c < CARVE_COND_STREAK_HIST_COLS {
            out[i] = CARVE_COND_STREAK_HIST[r][c].load(Ordering::Relaxed);
            i += 1;
            c += 1;
        }
        r += 1;
    }
    out
}
