//! Task #427 (P481) — the process-level, **first-config-wins** switches for
//! the two default-off Large-cache dense-placement handles, plus their
//! bench-internals diagnostics. Compiled ONLY under
//! `feature = "large-dense-levers"` (which implies `alloc-decommit`); a
//! build without the feature has byte-identical allocator behavior — this
//! module does not exist and neither reader below is ever called.
//!
//! Mirrors `sefer-registry`'s `carve_first_flag` (task #388) in shape, but
//! the READERS live here (in `sefer-alloc-core`) because the consumption
//! sites are `AllocCore::alloc_large` (Handle B's best-fit tie-break) and
//! `advise_fresh_large::prefault_fresh_large` (Handle A's populate call) —
//! and `sefer-registry` depends on this crate, never the reverse.
//!
//! # First-config-wins / conflict semantics
//!
//! [`publish_prefault_fresh_large`] / [`publish_prefer_used_large_prefix`]
//! win for exactly the first caller that observes the unset state; every
//! later call with a DIFFERENT value leaves the settled value untouched and
//! counts one [`P481_DENSE_CONFIG_CONFLICTS`] event (bench-internals,
//! Relaxed, never gating allocator behavior). Later calls with the SAME
//! value are idempotent no-ops. The DEFAULT config chains (`new()`,
//! `with_config()`, `with_profile()`, and the `SeferConfig` default chain)
//! settle BOTH cells to `false` via the if-unset helpers after successful
//! default-chain materialization/bind — with no conflict counting, since the
//! settled value matches the default. Config-less probes publish nothing
//! (the unset sentinel already reads as `false`). Explicit dense configs
//! use the conflict-counting first-config-wins path above. Default-`false`
//! publication preserves the no-OS-call/no-selector behavior.
//!
//! # Atomic-site discipline (ghost-rules/inventory)
//!
//! Every atomic site in this file carries the `P481_` receiver prefix and is
//! claimed by exactly one scope (`P481/large-dense-flags` in
//! `docs/verification/ghost-rules.json`; the diagnostic counters are
//! excluded from the generic `counter/statics` scope for the same reason the
//! `CARVE_FIRST_*` sites are). The publish CAS is the only cross-thread
//! protocol site (AcqRel-success publish with Relaxed failure; readers use
//! Acquire so a winner's publication is observed coherently); the counters
//! are Relaxed wrapping diagnostics that never gate allocator behavior.

use core::sync::atomic::{AtomicU8, Ordering};

/// Unset sentinel: no config has published a choice yet.
const P481_UNSET: u8 = 0;
/// The first config published the handle as `false`.
const P481_SET_FALSE: u8 = 1;
/// The first config published the handle as `true`.
const P481_SET_TRUE: u8 = 2;

/// Handle A (`prefault_fresh_large`): three-state first-config-wins cell.
static P481_DENSE_PREFAULT_FLAG: AtomicU8 = AtomicU8::new(P481_UNSET);
/// Handle B (`prefer_used_large_prefix`): three-state first-config-wins cell.
static P481_DENSE_PREFIX_FLAG: AtomicU8 = AtomicU8::new(P481_UNSET);

/// Bench/diagnostic (bench-internals only): Handle A attempts — ELIGIBLE
/// non-empty `MADV_POPULATE_WRITE` prefault calls issued on the fresh
/// ordinary Large reservation path after the normal THP advice (requests
/// smaller than one base page are skipped BEFORE any OS call and are not
/// counted). Relaxed.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static P481_PREFAULT_ATTEMPTS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic: Handle A ACTIVATIONS — prefault attempts the kernel
/// ACCEPTED (the P429 oracle's `prefault_activation` count: on a supported
/// Linux kernel every eligible call activates, so successful == eligible
/// and refusals == 0). Relaxed.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static P481_PREFAULT_ACTIVATIONS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic: Handle A refusals — prefault attempts the OS layer
/// refused WITHOUT a success: unsupported platform/backend (non-Linux
/// native arm, miri, mock), a kernel `madvise` error (including `EINVAL`
/// on pre-5.14 kernels that do not know `MADV_POPULATE_WRITE`), and
/// range-validation failures. The allocation contract is NEVER altered by a
/// refusal; the path silently falls back to normal lazy touching. Relaxed.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static P481_PREFAULT_REFUSALS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic: Handle B independent cache-hit count — completed
/// Large-cache hits observed while the dense-prefix selector is ON (its own
/// population, independent of `alloc-stats`' `large_cache_hits` and of
/// P381's cache-hit counter, so the judge can compute the deviation rate
/// `P481_PREFIX_TIE_DEVIATIONS / P481_PREFIX_HITS` without depending on
/// optional features). Relaxed.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static P481_PREFIX_HITS: core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic: Handle B deviations — completed cache hits where the
/// ON selector chose a DIFFERENT slot than the historical first-slot
/// tie-break (`usable_size < best_usable` strict-inequality scan, lowest
/// index first) would have selected among the same candidates. Relaxed.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static P481_PREFIX_TIE_DEVIATIONS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Bench/diagnostic: first-config conflicts across BOTH handle cells —
/// publications attempted with a value different from the already-settled
/// one (first-config-wins: the settled value always stays). Relaxed.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static P481_DENSE_CONFIG_CONFLICTS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Publish `value` as the process-level choice for ONE handle cell
/// (first-config-wins). First-config-wins: only the FIRST publisher's value
/// settles; a later differing value is ignored and counted as a conflict
/// (bench-internals counter). Safe to call from any cold initialization
/// site, any number of times; never allocates, never panics.
///
/// Each cell gets its own textual copy of the settle so every atomic site's
/// receiver names its `P481_*` static directly — the ghost-inventory scope
/// `P481/large-dense-flags` claims sites by their receiver expression
/// (the `P388/carve-first-flag` shape).
fn publish_prefault_cell(value: bool) {
    let new_state = if value { P481_SET_TRUE } else { P481_SET_FALSE };
    // Fast path: already settled — publish is a no-op (optionally counting a
    // conflict). Relaxed is enough to observe SETTLEMENT because a
    // conflicting publisher only needs to know "some value settled"; the
    // Acquire readers join the winner's AcqRel-success publication.
    let settled = P481_DENSE_PREFAULT_FLAG.load(Ordering::Relaxed);
    if settled != P481_UNSET {
        #[cfg(feature = "bench-internals")]
        if (settled == P481_SET_TRUE) != value {
            P481_DENSE_CONFIG_CONFLICTS.fetch_add(1, Ordering::Relaxed);
        }
        return;
    }
    // Race to settle. AcqRel on success publishes the config choice AND
    // joins any prior winner's publication; Relaxed failure ordering is
    // valid because the loser only re-enters the settled fast path (its
    // next observation is a fresh load, not a data dependency on the failed
    // CAS) and the failure ordering is never stronger than the success
    // ordering, as `compare_exchange` requires.
    match P481_DENSE_PREFAULT_FLAG.compare_exchange(
        P481_UNSET,
        new_state,
        Ordering::AcqRel,
        Ordering::Relaxed,
    ) {
        Ok(_) => {}
        // The `settled` payload is consumed only by the bench-internals
        // conflict counter; without bench-internals the conflicting settle
        // is silently absorbed (task #95/N2 shape).
        #[cfg_attr(not(feature = "bench-internals"), allow(unused_variables))]
        Err(settled) =>
        {
            #[cfg(feature = "bench-internals")]
            if (settled == P481_SET_TRUE) != value {
                P481_DENSE_CONFIG_CONFLICTS.fetch_add(1, Ordering::Relaxed);
            }
        }
    }
}

/// Handle B's textual twin of [`publish_prefault_cell`] (same settle, same
/// conflict accounting, own cell).
fn publish_prefix_cell(value: bool) {
    let new_state = if value { P481_SET_TRUE } else { P481_SET_FALSE };
    // See the twin above for the ordering rationale of this fast-path read
    // and the settle CAS.
    let settled = P481_DENSE_PREFIX_FLAG.load(Ordering::Relaxed);
    if settled != P481_UNSET {
        #[cfg(feature = "bench-internals")]
        if (settled == P481_SET_TRUE) != value {
            P481_DENSE_CONFIG_CONFLICTS.fetch_add(1, Ordering::Relaxed);
        }
        return;
    }
    // See the twin above for the AcqRel-success / Relaxed-failure rationale.
    match P481_DENSE_PREFIX_FLAG.compare_exchange(
        P481_UNSET,
        new_state,
        Ordering::AcqRel,
        Ordering::Relaxed,
    ) {
        Ok(_) => {}
        // See the twin above for the consumed-payload note.
        #[cfg_attr(not(feature = "bench-internals"), allow(unused_variables))]
        Err(settled) =>
        {
            #[cfg(feature = "bench-internals")]
            if (settled == P481_SET_TRUE) != value {
                P481_DENSE_CONFIG_CONFLICTS.fetch_add(1, Ordering::Relaxed);
            }
        }
    }
}

/// Publish the Handle A (`prefault_fresh_large`) process choice. Called from
/// the cold TLS bind / fallback chains AFTER a successful materialization.
pub fn publish_prefault_fresh_large(value: bool) {
    publish_prefault_cell(value);
}

/// Publish the Handle B (`prefer_used_large_prefix`) process choice. Called
/// from the cold TLS bind / fallback chains AFTER a successful
/// materialization.
pub fn publish_prefer_used_large_prefix(value: bool) {
    publish_prefix_cell(value);
}

/// Publish `value` ONLY while the cell is still UNSET (readback `None`).
/// Used by the DEFAULT config chains (`SeferAlloc::new` / `with_config` /
/// `with_profile` — TLS cold bind, default fallback chain) so the FIRST
/// successfully materialized heap settles the process-wide `(false, false)`
/// default and a later explicit dense config conflicts against it instead
/// of silently winning. After ANY settle this is a Relaxed-load no-op that
/// NEVER counts a conflict (the carve default-chain shape). Each cell gets
/// its own textual copy (ghost-scope receiver discipline, like the publish
/// twins above); the early `return` in the twin bodies returns from that
/// twin (the default chains only ever carry `false`).
fn publish_prefault_cell_if_unset(value: bool) {
    let new_state = if value { P481_SET_TRUE } else { P481_SET_FALSE };
    if P481_DENSE_PREFAULT_FLAG.load(Ordering::Relaxed) != P481_UNSET {
        return;
    }
    // Same settle as the explicit twins: AcqRel success publishes and
    // joins any prior winner's publication; Relaxed failure is valid
    // because the loser only re-enters the settled fast path. A losing
    // DEFAULT publication counts nothing — the winner of the race
    // carries the process value, which is exactly first-config-wins.
    let _ = P481_DENSE_PREFAULT_FLAG.compare_exchange(
        P481_UNSET,
        new_state,
        Ordering::AcqRel,
        Ordering::Relaxed,
    );
}

/// Handle B's textual twin of [`publish_prefault_cell_if_unset`].
fn publish_prefix_cell_if_unset(value: bool) {
    let new_state = if value { P481_SET_TRUE } else { P481_SET_FALSE };
    if P481_DENSE_PREFIX_FLAG.load(Ordering::Relaxed) != P481_UNSET {
        return;
    }
    // See the twin above for the ordering rationale.
    let _ = P481_DENSE_PREFIX_FLAG.compare_exchange(
        P481_UNSET,
        new_state,
        Ordering::AcqRel,
        Ordering::Relaxed,
    );
}

/// Default-chain settle for Handle A (`prefault_fresh_large == false`).
pub fn publish_prefault_if_unset(value: bool) {
    publish_prefault_cell_if_unset(value);
}

/// Default-chain settle for Handle B (`prefer_used_large_prefix == false`).
pub fn publish_prefer_used_large_prefix_if_unset(value: bool) {
    publish_prefix_cell_if_unset(value);
}

/// Handle A reader: `true` only when the settled process-level choice is
/// `prefault_fresh_large == true`. Never published → `false` (the handle is
/// default-off). `Acquire` so a concurrent first publication is observed
/// coherently; the call site is the fresh ordinary Large reservation path
/// (once per fresh reservation, never on a cache hit or a realloc move).
#[inline]
pub fn prefault_fresh_large_enabled() -> bool {
    P481_DENSE_PREFAULT_FLAG.load(Ordering::Acquire) == P481_SET_TRUE
}

/// Handle B reader: `true` only when the settled process-level choice is
/// `prefer_used_large_prefix == true`. Never published → `false`. `Acquire`
/// so a concurrent first publication is observed coherently; the call site
/// is the Large-cache best-fit scan (once per large allocation, read once
/// before the slot loop).
#[inline]
pub fn prefer_used_large_prefix_enabled() -> bool {
    P481_DENSE_PREFIX_FLAG.load(Ordering::Acquire) == P481_SET_TRUE
}

/// Passive publication readback for the judge/tests: `(prefault,
/// prefer_prefix)`, each `Some(settled)` once a config (explicit OR the
/// if-unset default settle) has published that handle, `None` while the
/// process is still on the unset sentinel — this DISTINGUISHES
/// requested/unpublished from resolved. For the resolved values use
/// [`dense_resolved`]. Never allocates; passive.
pub fn dense_readback() -> (Option<bool>, Option<bool>) {
    // Each cell's Acquire read names its static directly (ghost-scope
    // receiver discipline, see the publish twins above).
    let prefault = match P481_DENSE_PREFAULT_FLAG.load(Ordering::Acquire) {
        P481_SET_FALSE => Some(false),
        P481_SET_TRUE => Some(true),
        _ => None,
    };
    let prefix = match P481_DENSE_PREFIX_FLAG.load(Ordering::Acquire) {
        P481_SET_FALSE => Some(false),
        P481_SET_TRUE => Some(true),
        _ => None,
    };
    (prefault, prefix)
}

/// Passive RESOLVED readback: the effective process-level handle choices,
/// with the unset sentinel reading as the `false` default. After ANY
/// materialization (default chains settle `(false, false)` via the if-unset
/// helpers) this always equals the settled values, so diagnostics are
/// readable as plain bools. Never allocates; passive.
pub fn dense_resolved() -> (bool, bool) {
    (
        prefault_fresh_large_enabled(),
        prefer_used_large_prefix_enabled(),
    )
}

/// Passive snapshot of the bench-internals diagnostics:
/// `(prefault_attempts, prefault_activations, prefault_refusals,
/// prefix_cache_hits, prefix_tie_deviations, dense_config_conflicts)`.
/// All Relaxed wrapping diagnostics; never gating allocator behavior.
#[cfg(feature = "bench-internals")]
#[must_use]
pub fn dbg_dense_counters() -> (u64, u64, u64, u64, u64, u64) {
    use core::sync::atomic::Ordering;
    let load = |cell: &core::sync::atomic::AtomicU64| cell.load(Ordering::Relaxed);
    (
        load(&P481_PREFAULT_ATTEMPTS),
        load(&P481_PREFAULT_ACTIVATIONS),
        load(&P481_PREFAULT_REFUSALS),
        load(&P481_PREFIX_HITS),
        load(&P481_PREFIX_TIE_DEVIATIONS),
        load(&P481_DENSE_CONFIG_CONFLICTS),
    )
}

// ---- bench-internals-only increment helpers (all Relaxed; every atomic
// ---- site of this module is inventoried under P481/large-dense-flags) ----

/// Handle A: one ELIGIBLE non-empty prefault call on a fresh ordinary Large
/// reservation. `accepted` distinguishes a kernel-accepted populate (an
/// activation — the P429 oracle wants successful == eligible and refusals
/// == 0 on a supported kernel) from a refusal (any `Err` from the vmem
/// wrapper, including the unsupported-backend sentinel and a kernel
/// `EINVAL`); refusals never alter the allocation contract.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
#[inline]
pub fn note_prefault_attempt(accepted: bool) {
    P481_PREFAULT_ATTEMPTS.fetch_add(1, Ordering::Relaxed);
    if accepted {
        P481_PREFAULT_ACTIVATIONS.fetch_add(1, Ordering::Relaxed);
    } else {
        P481_PREFAULT_REFUSALS.fetch_add(1, Ordering::Relaxed);
    }
}

/// Handle B: one completed Large-cache hit observed while the selector is
/// ON. `deviated` marks a hit where the dense-prefix selector chose a
/// different slot than the historical first-slot tie-break would have.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
#[inline]
pub fn note_prefix_hit(deviated: bool) {
    P481_PREFIX_HITS.fetch_add(1, Ordering::Relaxed);
    if deviated {
        P481_PREFIX_TIE_DEVIATIONS.fetch_add(1, Ordering::Relaxed);
    }
}
