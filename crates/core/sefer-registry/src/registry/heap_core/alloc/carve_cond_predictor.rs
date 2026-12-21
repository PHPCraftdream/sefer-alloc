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
//!
//! # S0b (P621) — provisional threshold and streak histogram
//!
//! The provisional threshold L0 = 4 ([`CARVE_COND_STREAK_L0`]) is now
//! published: [`would_verdict`] returns a real verdict in Conditional mode
//! and BOTH would-counters are written once per eligible cold MAG refill
//! miss there. The fallback heap (invalid slot) still never enters the
//! `ALL_CARVE`/reuse streak or reuse populations; its would-verdict is a
//! conservative reject and its histogram row is overridden to
//! UNCLASSIFIED. The 3x66 streak histogram (row 0 REUSE / row 1 ALL_CARVE /
//! row 2 UNCLASSIFIED) records each eligible miss's pre-refill streak
//! column in Conditional mode, closing accepted + rejected against the
//! eligible-miss denominator.

use core::sync::atomic::{AtomicU8, Ordering};

use crate::alloc_core::size_classes::SMALL_CLASS_COUNT;
use crate::registry::bootstrap::MAX_HEAPS;

/// Provisional conditional-carve threshold L0: [`would_verdict`] accepts
/// when a class's all-carve streak reaches this value.
///
/// Provisional, chosen by design, no data; the owner signs the value at S0 acceptance (P622 §3.1-b); the final L is derived from D0 data.
/// This is the single place to change the value.
const CARVE_COND_STREAK_L0: u32 = 4;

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

/// Read-only would-verdict for class `class`: `Some(streak >=
/// CARVE_COND_STREAK_L0)` against the provisional threshold; `None` for an
/// invalid slot id or out-of-range class (the caller treats that as a
/// conservative reject). Never mutates state; the caller writes the
/// would-accept/would-reject diagnostics from the verdict.
#[cold]
#[inline(never)]
pub(crate) fn would_verdict(heap_id: u32, class: usize) -> Option<bool> {
    let idx = slot_index(heap_id)?;
    if class >= SMALL_CLASS_COUNT {
        return None;
    }
    let streak = u32::from(PREDICTOR[idx].all_carve_streak[class].load(Ordering::Relaxed));
    Some(streak >= CARVE_COND_STREAK_L0)
}

/// Streak histogram rows (S0b, P621): row 0 counts misses whose refill
/// actually reused (any reused block, incl. a mixed prefix), row 1 actual
/// all-carve refills, row 2 UNCLASSIFIED (OOM / fallback heap).
pub(crate) const CARVE_COND_HIST_ROW_REUSE: u8 = 0;
pub(crate) const CARVE_COND_HIST_ROW_ALL_CARVE: u8 = 1;
pub(crate) const CARVE_COND_HIST_ROW_UNCLASSIFIED: u8 = 2;
/// Histogram column cap: the pre-refill streak is capped at 65 (66 columns).
const CARVE_COND_HIST_COL_CAP: u32 = 65;

/// Observe-path would-verdict writer: computes the read-only verdict and
/// writes exactly one of the would-accept / would-reject diagnostics.
/// Conservative reject: `None` (fallback heap id / out-of-range class) and
/// `Some(false)` both count as rejected, so accepted + rejected closes
/// against the eligible-miss denominator.
#[cold]
#[inline(never)]
pub(crate) fn note_would_verdict(heap_id: u32, class: usize) {
    match would_verdict(heap_id, class) {
        Some(true) => crate::registry::carve_first_flag::note_cond_would_accept(),
        Some(false) | None => crate::registry::carve_first_flag::note_cond_would_reject(),
    }
}

/// S0b (P621): entry of every cold MAG refill miss. Counts one eligible
/// miss in ALL modes FIRST (the D0 denominator), then — Conditional mode
/// only — records exactly one would-verdict and returns the PRE-refill
/// streak column (capped at [`CARVE_COND_HIST_COL_CAP`]; 0 for an invalid
/// slot/class) for the later [`record_miss_outcome`] histogram cell. The
/// verdict is recorded BEFORE any refill/observe update can mutate the
/// streak. `#[cold]`: only ever reached on a magazine miss.
#[cold]
#[inline(never)]
pub(crate) fn cond_miss_begin(heap_id: u32, class: usize) -> u8 {
    crate::registry::carve_first_flag::note_cond_eligible_miss();
    if crate::registry::carve_first_flag::carve_first_mode()
        != crate::registry::carve_first_flag::CarveFirstMode::Conditional
    {
        return 0;
    }
    note_would_verdict(heap_id, class);
    let Some(idx) = slot_index(heap_id) else {
        return 0;
    };
    if class >= SMALL_CLASS_COUNT {
        return 0;
    }
    let streak = u32::from(PREDICTOR[idx].all_carve_streak[class].load(Ordering::Relaxed))
        .min(CARVE_COND_HIST_COL_CAP);
    u8::try_from(streak).unwrap_or(65)
}

/// S0b (P621): the histogram half of a conditional-mode cold miss — records
/// exactly one cell (row `row`, pre-refill streak column `streak_col`) in
/// Conditional mode. An invalid slot id (fallback heap) is overridden to
/// [`CARVE_COND_HIST_ROW_UNCLASSIFIED`]. `#[cold]`: only on the miss path.
#[cold]
#[inline(never)]
pub(crate) fn record_miss_outcome(heap_id: u32, streak_col: u8, row: u8) {
    if crate::registry::carve_first_flag::carve_first_mode()
        != crate::registry::carve_first_flag::CarveFirstMode::Conditional
    {
        return;
    }
    let effective_row = if slot_index(heap_id).is_none() {
        CARVE_COND_HIST_ROW_UNCLASSIFIED
    } else {
        row
    };
    crate::registry::carve_first_flag::note_cond_streak_hist(effective_row, streak_col);
}

/// S0b (P621): records the REUSE histogram row for a conditional-mode
/// refill that reused at least one block (pre-refill streak column
/// `streak_col`). `#[cold]`: only on the miss path.
#[cold]
#[inline(never)]
pub(crate) fn record_miss_reuse(heap_id: u32, streak_col: u8) {
    record_miss_outcome(heap_id, streak_col, CARVE_COND_HIST_ROW_REUSE);
}

/// S0b (P621): closes out a served conditional-mode refill — observes its
/// reuse classification (streak update/counters) and records the matching
/// histogram row (`REUSE` if `saw_reuse`, else `ALL_CARVE`).
#[cold]
#[inline(never)]
pub(crate) fn observe_served_refill(heap_id: u32, class: usize, saw_reuse: bool, streak_col: u8) {
    observe_refill_result(heap_id, class, saw_reuse);
    record_miss_outcome(
        heap_id,
        streak_col,
        if saw_reuse {
            CARVE_COND_HIST_ROW_REUSE
        } else {
            CARVE_COND_HIST_ROW_ALL_CARVE
        },
    );
}

/// S0b (P621): records the UNCLASSIFIED histogram row for a conditional-mode
/// OOM miss (streak unchanged).
#[cold]
#[inline(never)]
pub(crate) fn record_miss_unclassified(heap_id: u32, streak_col: u8) {
    record_miss_outcome(heap_id, streak_col, CARVE_COND_HIST_ROW_UNCLASSIFIED);
}

/// S0b (P621): Conditional-mode-gated [`note_reset`] wrapper for the hot.rs
/// refill paths — Off/Unconditional perform ZERO predictor writes. The
/// registry claim owner-change path keeps calling [`note_reset`]
/// (via [`clear_heap`]) directly, ungated (an existing test relies on it).
#[cold]
#[inline(never)]
pub(crate) fn note_reset_if_conditional(heap_id: u32, cause: CarveCondResetCause) {
    if crate::registry::carve_first_flag::carve_first_mode()
        != crate::registry::carve_first_flag::CarveFirstMode::Conditional
    {
        return;
    }
    note_reset(heap_id, cause);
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

/// TEST-ONLY: the provisional conditional-carve threshold L0.
#[doc(hidden)]
#[cfg(feature = "bench-internals")]
#[must_use]
pub fn dbg_carve_cond_streak_l0() -> u32 {
    CARVE_COND_STREAK_L0
}
