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
/// The first config published `carve_first == false`.
const CARVE_FIRST_SET_FALSE: u8 = 1;
/// The first config published `carve_first == true`.
const CARVE_FIRST_SET_TRUE: u8 = 2;

/// The process-level first-config-wins `carve_first` cell. Three states so
/// `false` is distinguishable from "never published" (readback returns
/// `Option<bool>`).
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
        #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
        {
            let settled = CARVE_FIRST_FLAG.load(Ordering::Relaxed);
            let settled_true = settled == CARVE_FIRST_SET_TRUE;
            if settled_true != value {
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
            #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
            {
                let settled_true = settled == CARVE_FIRST_SET_TRUE;
                if settled_true != value {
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
pub fn carve_first_readback() -> Option<bool> {
    match CARVE_FIRST_FLAG.load(Ordering::Acquire) {
        CARVE_FIRST_SET_FALSE => Some(false),
        CARVE_FIRST_SET_TRUE => Some(true),
        _ => None,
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
