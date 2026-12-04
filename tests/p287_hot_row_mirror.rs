//! #287 S1 (design 279 stage B, task #287) — hot-row mirror activation
//! oracle and counterfactual mismatch tests, driven on the REAL grow64-
//! shaped free lane.
//!
//! The mirror is the primordial-resident, write-once per-segment
//! `{kind, slot}` cell table that the hot own-free lane and the discovery
//! candidate checks consult INSTEAD of the header's hot 0..41 cache line;
//! the header kind byte stays authoritative and every mirror miss falls
//! back to it. These tests prove:
//!
//! 1. **Normal-state agreement** — for every inspected table slot of the
//!    live heap, the mirror cell's lane kind equals the authoritative
//!    header kind (empty slots agree on `None` on both sides).
//! 2. **Activation on the grow64-shaped lane** — a 64-byte alloc/free
//!    churn (the campaign op the design study,
//!    `docs/research/279_hot_segment_state_design.md` §0.1, attributes the
//!    memo-lane + discovery header-line misses to) actually takes the
//!    mirror path: `HOT_ROW_LANE_MIRROR_HITS` moves and the fallback
//!    counter does not.
//! 3. **Counterfactual mismatch detection** — deliberately mutating ONE
//!    side of the mirror/header pair (the mirror cell, via the test-only
//!    raw-cell hooks; the header stays untouched and authoritative) makes
//!    the very next lane free DETECT the divergence: the free still
//!    succeeds (header-authoritative fallback preserved — semantics
//!    unchanged) and `HOT_ROW_LANE_MIRROR_FALLBACKS` moves. Both the
//!    invalidated-cell and the valid-identity wrong-kind corruptions are
//!    exercised; the second is the dangerous one, because a slot-identity
//!    check alone would accept it.
//! 4. **Slot lifecycle** — after `unregister` (Large free), the slot's
//!    mirror cell reads invalidated on both sides, so no stale kind can be
//!    resolved through the mirror after a segment leaves the table (and
//!    slot reuse overwrites the cell on the next `register`).
//!
//! Gating: the free lane needs `production` (which implies `alloc-global`
//! and `fastbin`, and excludes `hardened`) and the observability hooks need
//! `bench-internals`. Tests are NOT executed in the implementing session
//! (run policy); they run in CI only.
//!
//! Encoding note: the raw wrong-kind cell below uses the PINNED header
//! discriminants (`#[repr(u8)] SegmentKind`, layout-pinned per
//! `layout_asserts.rs`) and the 12-bit slot field of `HotRow`
//! (`HOT_ROW_SLOT_BITS = 12`, compile-time asserted in `table_constants.rs`
//! against `MAX_SEGMENTS`). The positive-encoding probe in
//! `counterfactual_wrong_kind_cell_is_detected_by_fallback` guards the
//! bit math: a mis-derived shift would fail the slot-identity check and
//! the probe's `Some(_)` assertion would go red.

#![cfg(all(
    feature = "production",
    feature = "bench-internals",
    not(feature = "hardened")
))]

use std::alloc::{GlobalAlloc, Layout};
use std::sync::Mutex;

use sefer_alloc::SeferAlloc;

// Each file in `tests/` is its own binary, so installing the global
// allocator here is isolated from the rest of the suite.
#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::new();

// The lane counters are process-wide statics; serialize the oracle tests
// so their deltas are exact (the established convention of the
// internals-observing tests, e.g. `tests/b4_micro_n9_memo_fill_policy.rs`).
static TEST_LOCK: Mutex<()> = Mutex::new(());

/// grow64 shape: 64-byte allocations, alignment 8 — the shape user/design
/// §0/§2 define grow64 by (G1 harness `grow_fixed(..., 64, ...)`).
const GROW64_LAYOUT: Layout = match Layout::from_size_align(64, 8) {
    Ok(l) => l,
    Err(_) => panic!("64/8 layout"),
};

/// 131072 64-byte blocks = 8 MiB: comfortably more than one 4 MiB segment,
/// so the churn spans multiple segments and exercises grow64's cross-
/// segment discovery (the memo/own_cache/bank churn), not just a single
/// segment's lane.
const BLOCKS: usize = 128 * 1024;

/// Slot window inspected by the agreement walk: slot 0 (primordial) plus
/// every live/recycled slot up to this bound (heaps in the judge scenarios
/// stay far below; slots past the high-water mark read `None` on BOTH
/// sides — zeroed cells can only identity-match slot 0 — so the walk is
/// exact, not just bounded).
const AGREEMENT_SLOTS: usize = 64;

/// Pinned `SegmentKind` discriminants (`#[repr(u8)]`, layout-pinned) and
/// the 12-bit slot field of a `HotRow` cell (`HOT_ROW_SLOT_BITS`).
const KIND_SMALL: u32 = 1;
const KIND_LARGE: u32 = 2;
const HOT_ROW_SLOT_BITS: u32 = 12;

#[test]
fn grow64_lane_reads_mirror_and_mirror_agrees_with_header() {
    let _guard = TEST_LOCK.lock().unwrap();
    let hits_before = SeferAlloc::dbg_hot_row_lane_mirror_hits();
    let fallbacks_before = SeferAlloc::dbg_hot_row_lane_fallbacks();

    // grow64-shaped churn: allocate the whole span, then free it all. The
    // frees land on the tier-1 memo lane (same segment re-freed) and the
    // second/bank chances (segment switches) — exactly the paths whose
    // kind read #287 S1 redirected to the mirror.
    let mut blocks = Vec::with_capacity(BLOCKS);
    for _ in 0..BLOCKS {
        // SAFETY (test): GlobalAlloc face.
        let p = unsafe { GLOBAL.alloc(GROW64_LAYOUT) };
        assert!(!p.is_null(), "grow64 churn alloc failed");
        blocks.push(p);
    }
    for p in blocks.drain(..) {
        // SAFETY (test): each block was allocated above with GROW64_LAYOUT
        // and freed exactly once.
        unsafe { GLOBAL.dealloc(p, GROW64_LAYOUT) };
    }

    let hits_after = SeferAlloc::dbg_hot_row_lane_mirror_hits();
    let fallbacks_after = SeferAlloc::dbg_hot_row_lane_fallbacks();
    assert!(
        hits_after > hits_before,
        "the grow64-shaped lane made no mirror-served kind reads \
         (hits {hits_before} -> {hits_after}) — the memo/lane path is not \
         reading the hot-row mirror"
    );
    assert_eq!(
        fallbacks_after, fallbacks_before,
        "the lane fell back to the header kind byte while the mirror was \
         valid and in sync (fallbacks {fallbacks_before} -> {fallbacks_after}) — \
         mirror activation or its slot-identity validation regressed"
    );

    // Normal-state agreement across the inspected slot window (mirror vs
    // authoritative header) of the SAME heap whose lane just ran.
    for slot in 0..AGREEMENT_SLOTS {
        let mirror = SeferAlloc::dbg_hot_row_lane_kind_for_current_thread(slot);
        let header = SeferAlloc::dbg_hot_row_header_kind_for_current_thread(slot);
        assert_eq!(
            mirror, header,
            "slot {slot}: mirror lane kind {mirror:?} != authoritative header kind {header:?}"
        );
    }
    // Slot 0 is the primordial: the authoritative side must name it and
    // the agreement walk already proved the mirror matches.
    assert!(
        SeferAlloc::dbg_hot_row_header_kind_for_current_thread(0).is_some(),
        "slot 0 must be the live primordial on the authoritative side"
    );
}

#[test]
fn counterfactual_invalidated_cell_is_detected_by_fallback() {
    let _guard = TEST_LOCK.lock().unwrap();
    let layout = Layout::from_size_align(16, 8).unwrap();
    // SAFETY (test): GlobalAlloc face.
    let p = unsafe { GLOBAL.alloc(layout) };
    assert!(!p.is_null());
    let slot = SeferAlloc::dbg_hot_row_slot_of_for_current_thread(p)
        .expect("the test thread's heap must be bound")
        .expect("an own allocation must resolve to a table slot");

    // Baseline: mirror and header AGREE on this slot in the normal state.
    let mirror_before = SeferAlloc::dbg_hot_row_lane_kind_for_current_thread(slot);
    let header_before = SeferAlloc::dbg_hot_row_header_kind_for_current_thread(slot);
    assert_eq!(
        mirror_before, header_before,
        "pre-corruption state must agree (mirror {mirror_before:?} vs header {header_before:?})"
    );

    let fallbacks_before = SeferAlloc::dbg_hot_row_lane_fallbacks();

    // Prime the lane first: free (arms the memo via the bank/own_cache
    // chances) and re-allocate the same block, so the NEXT free below is a
    // memo-HIT lane free whose kind read goes through the corrupted cell.
    // SAFETY (test): allocated above, freed exactly once.
    unsafe { GLOBAL.dealloc(p, layout) };
    // SAFETY (test): GlobalAlloc face.
    let p = unsafe { GLOBAL.alloc(layout) };
    assert!(!p.is_null());

    // Deliberately mutate ONE side of the pair: corrupt the mirror cell to
    // the INVALIDATED pattern (the header stays untouched — it remains
    // authoritative).
    SeferAlloc::dbg_hot_row_invalidate_for_current_thread(slot);
    assert_ne!(
        SeferAlloc::dbg_hot_row_lane_kind_for_current_thread(slot),
        SeferAlloc::dbg_hot_row_header_kind_for_current_thread(slot),
        "the corruption must actually diverge the mirror from the header"
    );

    // Free THROUGH THE REAL LANE (the memo-hit lane primed above): the
    // free must still succeed (the header-authoritative fallback preserves
    // the pre-#287 semantics) and the divergence must be DETECTED — the
    // fallback counter moves.
    // SAFETY (test): `p` was allocated above and is freed exactly once.
    unsafe { GLOBAL.dealloc(p, layout) };
    assert!(
        SeferAlloc::dbg_hot_row_lane_fallbacks() > fallbacks_before,
        "the diverged mirror was not detected: the fallback counter did not \
         move — the lane either trusted the corrupted cell or stopped \
         reading the mirror"
    );
}

#[test]
fn counterfactual_wrong_kind_cell_is_detected_by_fallback() {
    let _guard = TEST_LOCK.lock().unwrap();
    let layout = Layout::from_size_align(16, 8).unwrap();
    // SAFETY (test): GlobalAlloc face.
    let p = unsafe { GLOBAL.alloc(layout) };
    assert!(!p.is_null());
    let slot = SeferAlloc::dbg_hot_row_slot_of_for_current_thread(p)
        .expect("the test thread's heap must be bound")
        .expect("an own allocation must resolve to a table slot");

    // Positive-encoding probe FIRST: a valid-identity Small-kind cell must
    // read back as Some(Small) — this proves the bit math below really
    // produces a cell whose slot identity MATCHES (a wrong shift would
    // fail the identity check and this assertion goes red).
    let small_cell = (KIND_SMALL << HOT_ROW_SLOT_BITS) | slot as u32;
    SeferAlloc::dbg_hot_row_write_cell_for_current_thread(slot, small_cell);
    assert_eq!(
        SeferAlloc::dbg_hot_row_lane_kind_for_current_thread(slot),
        SeferAlloc::dbg_hot_row_header_kind_for_current_thread(slot),
        "the valid-identity Small-kind cell must agree with the header — \
         the HotRow bit encoding probe failed"
    );

    // The dangerous counterfactual: a VALID-identity cell whose kind says
    // Large. A slot-identity check alone would accept it; the lane must
    // not: non-lane kinds decode to None and the header fallback decides.
    let wrong_kind_cell = (KIND_LARGE << HOT_ROW_SLOT_BITS) | slot as u32;
    SeferAlloc::dbg_hot_row_write_cell_for_current_thread(slot, wrong_kind_cell);
    assert_ne!(
        SeferAlloc::dbg_hot_row_lane_kind_for_current_thread(slot),
        SeferAlloc::dbg_hot_row_header_kind_for_current_thread(slot),
        "the wrong-kind corruption must diverge the pair"
    );

    let fallbacks_before = SeferAlloc::dbg_hot_row_lane_fallbacks();
    // Prime the lane exactly as in the invalidated-cell test so the next
    // free is a memo-hit lane free reading the corrupted cell.
    // SAFETY (test): allocated above, freed exactly once.
    unsafe { GLOBAL.dealloc(p, layout) };
    // SAFETY (test): GlobalAlloc face.
    let p = unsafe { GLOBAL.alloc(layout) };
    assert!(!p.is_null());
    // SAFETY (test): `p` was re-allocated above and is freed exactly once.
    unsafe { GLOBAL.dealloc(p, layout) };
    assert!(
        SeferAlloc::dbg_hot_row_lane_fallbacks() > fallbacks_before,
        "a valid-identity wrong-kind cell must still be detected and fall \
         back to the authoritative header"
    );
}

#[test]
fn mirror_cell_is_invalidated_when_slot_leaves_the_table() {
    let _guard = TEST_LOCK.lock().unwrap();
    // A Large allocation registers a fresh segment slot; freeing it
    // unregisters (slot NULLed + free-listed, un-gated per `unregister`'s
    // contract). 2 MiB classifies Large under every feature set: under
    // `--all-features` the `medium-classes-wide` classes raise SMALL_MAX to
    // 1.75 MiB, so the previous 1 MiB request was actually a Medium there and
    // the lifecycle oracle below never exercised `unregister`.
    let layout = Layout::from_size_align(2 * 1024 * 1024, 16).unwrap();
    // SAFETY (test): GlobalAlloc face.
    let p = unsafe { GLOBAL.alloc(layout) };
    assert!(!p.is_null());
    let slot = SeferAlloc::dbg_hot_row_slot_of_for_current_thread(p)
        .expect("the test thread's heap must be bound")
        .expect("a registered Large segment must resolve to a slot");
    assert_eq!(
        SeferAlloc::dbg_hot_row_lane_kind_for_current_thread(slot),
        SeferAlloc::dbg_hot_row_header_kind_for_current_thread(slot),
        "a freshly registered slot must agree"
    );
    // SAFETY (test): `p` was allocated above and is freed exactly once.
    unsafe { GLOBAL.dealloc(p, layout) };
    // After unregister the slot is empty: BOTH sides must read None — the
    // mirror cell was invalidated in the same owner step that NULLed the
    // slot, BEFORE the segment could be reused, and the next `register`
    // overwrites the cell (slot reuse is safe by construction).
    assert_eq!(
        SeferAlloc::dbg_hot_row_header_kind_for_current_thread(slot),
        None,
        "the slot must be empty after unregister"
    );
    assert_eq!(
        SeferAlloc::dbg_hot_row_lane_kind_for_current_thread(slot),
        None,
        "the mirror cell must be invalidated in the same owner step as the \
         unregister"
    );
}
