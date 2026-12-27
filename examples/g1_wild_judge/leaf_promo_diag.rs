//! Task #668: minimal portable untimed leaf-promotion diagnostic.
//!
//! Adds one JSON field, `"leaf_promotions"`, to the judge's record line for
//! EXACTLY the `grow64` scenario on the `sefer_default` arm, and ONLY under
//! `all(feature = "internals", feature = "bench-internals")` — every other
//! build/scenario/arm row takes no extra work at all (clean builds: no call,
//! no allocation, byte-identical output).
//!
//! Source: `sefer_alloc::registry::segment_route::SmallSidecar::
//! system_totals_for_test().3` — the process-lifetime logical class-leaf
//! promotion counter, bumped by `ClassLeaves::record_alloc` (one logical
//! leaf per promotion even though leaves share `System` chunks; the same
//! counter `tests/leaf_pool_chunks.rs` reads as `leaves_before`/
//! `leaves_after`). Task #668 FINDING 1: the alloc-call counter also
//! counts the full-struct zero-fill `System` allocation of every
//! heap-fallback sidecar, so the heap-sidecar allocation delta
//! (`sidecar_backing_counts_for_test().2`, the HEAP registrations pair of
//! the task-#223 oracle) is subtracted with checked arithmetic — the
//! residual is the logical class-leaf promotions alone (VMEM-backed and
//! slab-backed registrations never touch the byte total). The baseline
//! snapshot (both counters) is taken BEFORE the first allocator call of
//! the run, the read-back strictly after the timer stopped; the field is
//! the checked monotone DELTA of observed operations — nothing is
//! hard-coded (P647 observed 262144 on a different build pair; that exact
//! count is NOT assumed here).
//!
//! Untimed by construction: both reads are Relaxed loads at quiescent
//! checkpoints outside the timed window. Portable: no platform API, no
//! syscall, no allocation of its own. Purely an observation (no exit-2
//! oracle): expect a positive delta for this row; the field lands in raw
//! diag.jsonl like every other record key.

#[cfg(all(feature = "internals", feature = "bench-internals"))]
use super::arm::Arm;

/// Baseline of the logical class-leaf promotion counter and the heap-sidecar
/// allocation counter (whose registrations also bump the leaf counter),
/// before the first allocator call of the targeted row; `None` when the
/// diagnostic does not apply.
#[cfg(all(feature = "internals", feature = "bench-internals"))]
pub(super) fn begin(scenario: &str, arm: Arm) -> Option<(usize, usize)> {
    if scenario == "grow64" && matches!(arm, Arm::SeferDefault) {
        let sidecar =
            sefer_alloc::registry::segment_route::SmallSidecar::sidecar_backing_counts_for_test();
        Some((
            sefer_alloc::registry::segment_route::SmallSidecar::system_totals_for_test().3,
            sidecar.2,
        ))
    } else {
        None
    }
}

/// Read-back strictly after the timer stopped; empty string on every
/// non-targeted row.
#[cfg(all(feature = "internals", feature = "bench-internals"))]
pub(super) fn finish(pre: Option<(usize, usize)>) -> String {
    if let Some((leaves_before, heap_before)) = pre {
        let after = sefer_alloc::registry::segment_route::SmallSidecar::system_totals_for_test().3;
        let heap_after =
            sefer_alloc::registry::segment_route::SmallSidecar::sidecar_backing_counts_for_test().2;
        // FINDING 1: the raw leaf delta includes one alloc call per
        // heap-fallback sidecar (the full-struct zero-fill `System`
        // allocation); subtract the heap-sidecar allocation delta so the
        // reported value counts logical class-leaf promotions only.
        let raw = after
            .checked_sub(leaves_before)
            .expect("logical class-leaf promotions are process-lifetime monotone");
        let heap_delta = heap_after
            .checked_sub(heap_before)
            .expect("heap-sidecar registrations are process-lifetime monotone");
        let delta = raw
            .checked_sub(heap_delta)
            .expect("heap-sidecar allocations are counted inside the leaf alloc calls");
        return format!(",\"leaf_promotions\":{delta}");
    }
    String::new()
}
