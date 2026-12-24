//! Task #406 carve-first PRE-OP state observer helpers (`b4_obs`), split out
//! of `tests/p419_carve_outer_rescue_retry.rs` via a `#[path]`-included
//! module so the parent integration test target stays under the 1000-line
//! structure cap (same pattern as `p419_carve_sidecar_prepare_retry`). The
//! gating cfg that used to sit on the nested `mod b4_obs` now sits on the
//! parent's `#[path]` module declaration; items are moved VERBATIM (pure
//! move, no `unsafe`, no behavior change).
//!
//! OBSERVER PREMISE (task #406 blocker 4): `SeferAlloc::
//! dbg_current_carve_first_state_for_test` serves the thread-local PRE-OP
//! snapshot that `HeapCore` records from its owned `&mut self` immediately
//! at Stage-0 entry of the carve-first candidate refill (safe protocol: no
//! heap-pointer dereference, no `unsafe`): reading it AFTER an allocation
//! call returns `Some(((bump, live, head, frontier), magazine_count,
//! depot_len))` — the state of EXACTLY that call's candidate refill before
//! it mutated anything (a class-matching read consumes the snapshot);
//! unwrapped here to the `(bump, frontier, magazine, depot)` shape the
//! precondition asserts need.

/// Small-segment capacity (`os::SEGMENT`).
pub(super) const SEGMENT_BYTES: usize = 1 << 22;
/// One full refill `want` of the 1024 B class (FREE_PARK_CAP = 16).
pub(super) const WANT_BYTES: usize = 16 * super::CLASS_SIZE;
pub(super) fn carve_state(class_idx: usize) -> (usize, usize, usize, usize) {
    let ((bump, _live, _head, frontier), magazine, depot) =
        sefer_alloc::SeferAlloc::dbg_current_carve_first_state_for_test(class_idx)
            .expect("candidate-refill pre-op snapshot: carve-first state observer");
    (bump, frontier, magazine as usize, depot)
}
/// Direct preconditions of a FAULTABLE candidate allocation: empty MAG
/// and depot; want crosses the frontier but fits the segment.
pub(super) fn assert_faultable_preconditions(
    (bump, frontier, magazine, depot): (usize, usize, usize, usize),
    ctx: &str,
) {
    assert!(
        magazine == 0 && depot == 0,
        "{ctx}: MAG magazine AND per-class depot must be EMPTY before a faultable candidate allocation (got magazine {magazine}, depot {depot}; a nonempty magazine would pop without any refill)"
    );
    assert!(
        bump + WANT_BYTES > frontier,
        "{ctx}: bump {bump} + want {WANT_BYTES} must EXCEED the committed frontier {frontier} (the refill must have to cross it)"
    );
    assert!(
        bump + WANT_BYTES <= SEGMENT_BYTES,
        "{ctx}: bump {bump} + want {WANT_BYTES} must still fit the segment capacity {SEGMENT_BYTES}"
    );
}
/// One block of the observed class (1024 B).
pub(super) const BLOCK_BYTES: usize = super::CLASS_SIZE;
/// Direct preconditions of a NATURAL Stage-0 CapacityMiss at
/// segment end: empty MAG and depot; the block-ALIGNED bump plus ONE
/// block of the class EXCEEDS the segment capacity, so even a
/// minimal refill cannot fit and the carve misses on capacity —
/// with NO commit fault injected (a faultable crossing would be a
/// different event class). Unlike `assert_faultable_preconditions`
/// this arm deliberately does NOT require bump+want <= segment:
/// at segment end that inequality is exactly what fails.
pub(super) fn assert_natural_capacity_miss_preconditions(
    (bump, _frontier, magazine, depot): (usize, usize, usize, usize),
    ctx: &str,
) {
    assert!(
        magazine == 0 && depot == 0,
        "{ctx}: MAG magazine AND per-class depot must be EMPTY before a natural capacity-miss candidate allocation (got magazine {magazine}, depot {depot}; a nonempty magazine would pop without any refill)"
    );
    assert_eq!(
        bump % BLOCK_BYTES,
        0,
        "{ctx}: bump {bump} must be block-aligned to the {BLOCK_BYTES} B class block (carves advance in whole blocks)"
    );
    assert!(
        bump + BLOCK_BYTES > SEGMENT_BYTES,
        "{ctx}: aligned bump {bump} + one {BLOCK_BYTES} B block must EXCEED the segment capacity {SEGMENT_BYTES} (the miss is natural, at segment end)"
    );
}
