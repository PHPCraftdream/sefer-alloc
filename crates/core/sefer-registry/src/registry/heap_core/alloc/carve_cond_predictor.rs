//! S0 (P621) — owner-only side-table for the conditional carve-first
//! predictor, keyed by `HeapCore::id`. Compiled ONLY under
//! `feature = "carve-first"`.
//!
//! # Why this home is safe
//!
//! - The state lives OUTSIDE [`HeapCore`] (whose 9472-byte size is pinned) —
//!   the pinned layout gains no field; the predictor is a process-static
//!   table sized `MAX_HEAPS` and indexed by the slot id (`HeapCore::id`,
//!   `u32`; `u32::MAX` is the pre-bind sentinel and out-of-range ids are
//!   ignored).
//! - Single-writer: every write happens from the owning thread's cold
//!   refill-miss route under `&mut HeapCore`, or from the registry claim
//!   path's owner-change point (exclusive FREE→LIVE winner, before the new
//!   owner is published). No reader gates allocator behavior on the values:
//!   S0 is observe-only — [`would_verdict`] feeds diagnostics counters only.
//! - The shared fallback heap (OWNER_ID_FALLBACK, `0x7FFF_FFFE`) DOES route
//!   through the same refill dispatch: its cold refills call
//!   [`note_reset`] and [`observe_refill_result`] like any other heap's.
//!   Safety comes from [`slot_index`]'s range check (the `u32::MAX`
//!   pre-bind sentinel and any id `>= MAX_HEAPS` are ignored), NOT from the
//!   fallback being excluded. The bounded effect: fallback refills are
//!   counted in `CARVE_COND_ELIGIBLE_MISSES` (the D0 denominator) but
//!   never in the `ALL_CARVE`/reuse populations, and no owner-change reset
//!   ever runs for the fallback — it is never claimed, so the claim path
//!   never reaches [`clear_heap`] with the fallback id.
//! - All counters live in `registry::carve_first_flag` as Relaxed
//!   bench-internals diagnostics; this module itself is plain
//!   `AtomicU8`-cell state (benign under a torn-free single-byte model;
//!   owner-only writers make races impossible in practice).
//!
//! # Clear discipline
//!
//! Streaks clear on the same events the bounded upstream policies mutate:
//! an observed reuse in the refill, a depot reload, a depot decay tick, and
//! owner changes (fresh claim AND recycle-reclaim, via the claim path).
//!
//! # D0 denominator caveat
//!
//! `CARVE_COND_ELIGIBLE_MISSES` is the population every D0 ratio would
//! divide by, and it INCLUDES fallback-heap refills (see above) — while
//! `ALL_CARVE`/reuse never contain fallback samples. A D0 denominator
//! computed from `CARVE_COND_ELIGIBLE_MISSES` is therefore a superset of
//! the owner-heap population; the D0 diagnostic must either filter by heap
//! id or state the skew explicitly when freezing the streak hint.

use core::sync::atomic::{AtomicU8, Ordering};

use crate::alloc_core::size_classes::SMALL_CLASS_COUNT;
use crate::registry::bootstrap::MAX_HEAPS;

/// Predictor streak hint: a read-only would-verdict accepts when a class's
/// all-carve streak reaches this value. PLACEHOLDER `0` — `0` means "do not
/// predict": [`would_verdict`] returns `None` and BOTH would-counters stay
/// at 0. The real value is frozen by the D0 diagnostic before the
/// confirmation slot, never in S0.
const CARVE_COND_STREAK_HINT: u32 = 0;

/// Why a heap's streak state was cleared (recorded per heap, `as u8`).
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub(crate) enum CarveCondResetCause {
    /// An observed reuse in an ordinary refill (the observe path itself).
    Reuse = 1,
    /// A parked-magazine / overflow reload answered the refill miss.
    DepotReload = 2,
    /// The depot overflow decay tick fired on the cold refill.
    DepotTick = 3,
    /// Registry claim: fresh materialisation or recycle-reclaim bound a new
    /// owner to the slot id.
    OwnerChange = 4,
}

/// Per-heap predictor state: per-class all-carve streak (u8-saturated; the
/// hint granularity never needs more) plus the last clear cause for
/// diagnostics.
struct CarveCondHeapState {
    all_carve_streak: [AtomicU8; SMALL_CLASS_COUNT],
    last_clear_cause: AtomicU8,
}

// S0: array-repeat init needs a `const`; the interior mutability is the point
// (each static cell must start zeroed) — hence the targeted allow.
#[allow(clippy::declare_interior_mutable_const)]
const EMPTY_STREAK: AtomicU8 = AtomicU8::new(0);
#[allow(clippy::declare_interior_mutable_const)]
const EMPTY_STATE: CarveCondHeapState = CarveCondHeapState {
    all_carve_streak: [EMPTY_STREAK; SMALL_CLASS_COUNT],
    last_clear_cause: AtomicU8::new(0),
};

static PREDICTOR: [CarveCondHeapState; MAX_HEAPS] = [EMPTY_STATE; MAX_HEAPS];

/// Valid slot index, or `None` for the pre-bind sentinel / out-of-range id.
#[inline]
fn slot_index(heap_id: u32) -> Option<usize> {
    let idx = heap_id as usize;
    (heap_id != u32::MAX && idx < MAX_HEAPS).then_some(idx)
}

/// Observe the result of one ORDINARY (Off-order) refill on the cold miss
/// path, called only by the owning thread under `&mut HeapCore`, and only
/// when the refill actually served blocks (a null OOM refill observes
/// nothing). `saw_reuse == true` (any reusable source produced a block)
/// clears the class's streak and records the reuse cause; `false` (the whole
/// output came from the bump carve) increments the streak (saturating) and
/// the all-carve population.
#[cold]
#[inline(never)]
pub(crate) fn observe_refill_result(heap_id: u32, class: usize, saw_reuse: bool) {
    let Some(idx) = slot_index(heap_id) else {
        return;
    };
    if class >= SMALL_CLASS_COUNT {
        return;
    }
    let heap = &PREDICTOR[idx];
    if saw_reuse {
        heap.all_carve_streak[class].store(0, Ordering::Relaxed);
        heap.last_clear_cause
            .store(CarveCondResetCause::Reuse as u8, Ordering::Relaxed);
        crate::registry::carve_first_flag::note_cond_reuse_refill();
    } else {
        // Saturating bump — the hint domain is small by construction.
        let prev = heap.all_carve_streak[class].load(Ordering::Relaxed);
        let next = prev.saturating_add(1);
        heap.all_carve_streak[class].store(next, Ordering::Relaxed);
        crate::registry::carve_first_flag::note_cond_all_carve_refill();
    }
}

/// Reset a heap's streak state for an explicit cause (depot reload, depot
/// tick, owner change). Records the cause always; increments the reset
/// diagnostic only when something nonzero was actually cleared. Called on
/// the cold refill path (all modes — the predictor decides) and from the
/// claim path's owner-change point.
#[cold]
#[inline(never)]
pub(crate) fn note_reset(heap_id: u32, cause: CarveCondResetCause) {
    let Some(idx) = slot_index(heap_id) else {
        return;
    };
    let heap = &PREDICTOR[idx];
    heap.last_clear_cause.store(cause as u8, Ordering::Relaxed);
    let mut cleared = false;
    for streak in &heap.all_carve_streak {
        if streak.load(Ordering::Relaxed) != 0 {
            streak.store(0, Ordering::Relaxed);
            cleared = true;
        }
    }
    if cleared {
        crate::registry::carve_first_flag::note_cond_streak_reset();
    }
}

/// Full reset of one heap's predictor state at an OWNER CHANGE (registry
/// claim: both fresh materialisation and recycle-reclaim — the FREE→LIVE CAS
/// winner, sole writer, before the new owner is published).
#[cold]
#[inline(never)]
pub(crate) fn clear_heap(heap_id: u32) {
    note_reset(heap_id, CarveCondResetCause::OwnerChange);
}

/// Read-only would-verdict for class `class`: `Some(streak >= hint)` once a
/// nonzero hint is frozen (D0); `None` while the placeholder `0` hint means
/// "do not predict". Never mutates state; the caller writes the
/// would-accept/would-reject diagnostics from the verdict.
#[cold]
#[inline(never)]
pub(crate) fn would_verdict(heap_id: u32, class: usize) -> Option<bool> {
    if CARVE_COND_STREAK_HINT == 0 {
        return None;
    }
    let idx = slot_index(heap_id)?;
    if class >= SMALL_CLASS_COUNT {
        return None;
    }
    let streak = u32::from(PREDICTOR[idx].all_carve_streak[class].load(Ordering::Relaxed));
    // With a nonzero hint (D0) this is the real predicate; the placeholder 0
    // is excluded by the early return above, so the always-true shape only
    // exists textually — hence the targeted allow.
    #[allow(clippy::absurd_extreme_comparisons)]
    Some(streak >= CARVE_COND_STREAK_HINT)
}

/// Observe-path would-verdict writer: computes the read-only verdict and
/// writes exactly one of the would-accept / would-reject diagnostics (with
/// the placeholder hint, neither).
#[cold]
#[inline(never)]
pub(crate) fn note_would_verdict(heap_id: u32, class: usize) {
    match would_verdict(heap_id, class) {
        Some(true) => crate::registry::carve_first_flag::note_cond_would_accept(),
        Some(false) => crate::registry::carve_first_flag::note_cond_would_reject(),
        None => {}
    }
}

// S0 (P621) doc-hidden bench-internals test forwarders: read and seed a
// heap's per-class streak cell directly. Both are plain Relaxed atomic cell
// access on the process-static table — no raw pointers, no allocator
// metadata, so the CLAUDE.md `dbg_*` rules are met by the default
// `bench-internals` gate alone (point 2: hooks with no production caller
// gate on `bench-internals`, not a production-composition feature).

/// TEST-ONLY: the per-class all-carve streak of heap `heap_id` (0 for an
/// out-of-range id or class — the same shape [`slot_index`] guards).
#[doc(hidden)]
#[cfg(feature = "bench-internals")]
#[must_use]
pub fn dbg_carve_cond_streak(heap_id: u32, class: usize) -> u32 {
    let Some(idx) = slot_index(heap_id) else {
        return 0;
    };
    if class >= SMALL_CLASS_COUNT {
        return 0;
    }
    u32::from(PREDICTOR[idx].all_carve_streak[class].load(Ordering::Relaxed))
}

/// TEST-ONLY: seed heap `heap_id`'s per-class streak cell with `streak`
/// (no-op for an out-of-range id or class). Lets the owner-change test plant
/// a nonzero streak WITHOUT a refill sequence and observe the claim-path
/// reset through [`dbg_carve_cond_streak`].
#[doc(hidden)]
#[cfg(feature = "bench-internals")]
pub fn dbg_carve_cond_set_streak(heap_id: u32, class: usize, streak: u8) {
    let Some(idx) = slot_index(heap_id) else {
        return;
    };
    if class >= SMALL_CLASS_COUNT {
        return;
    }
    PREDICTOR[idx].all_carve_streak[class].store(streak, Ordering::Relaxed);
}
