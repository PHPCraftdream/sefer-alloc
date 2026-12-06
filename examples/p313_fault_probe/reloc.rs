//! Extracted (line-budget) realloc path-activation + explicit-zero oracle
//! (`internals` tier) for the P313 fault probe. Behavior is identical to the
//! previous in-file module; no production code lives here. Kept separate
//! from `counters.rs` so the snapshot works under `internals` alone
//! (`AllocCore::dbg_*` accessors are internals-gated, not alloc-stats-gated).

use sefer_alloc::AllocCore;

/// (inplace_large, inplace_small, fastpath_decline, large_zero_pass_calls).
/// Valid under `internals` alone (the accessor is always compiled).
pub fn reloc_snapshot() -> (u64, u64, u64, u64) {
    (
        AllocCore::dbg_reloc_inplace_large_count(),
        AllocCore::dbg_reloc_inplace_small_count(),
        AllocCore::dbg_reloc_fastpath_decline_count(),
        AllocCore::dbg_large_zero_pass_count(),
    )
}
