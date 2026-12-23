//! [`LargeRegionStats`].

use crate::alloc_core::dense_large_gate_stats::DenseLargeGateStats;
use crate::alloc_core::large_cache_config::large_region::ResolvedLargeRegion;

/// The values in force and the counters of one heap's shared regions.
#[non_exhaustive]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct LargeRegionStats {
    /// What the heap runs with, platform and build conditions applied.
    pub in_force: ResolvedLargeRegion,
    /// Mapped regions now.
    pub regions: usize,
    /// Regions mapped so far.
    pub regions_created: u64,
    /// Regions unmapped by trim or an OS refusal.
    pub regions_unmapped: u64,
    /// Runs allocated so far.
    pub runs_carved: u64,
    /// Runs freed so far.
    pub runs_freed: u64,
    /// Bytes in live runs.
    pub live_bytes: usize,
    /// Free memory that may be resident, in whole 2 MiB pages.
    pub idle_bytes: usize,
    /// Bytes charged to the `peak-retention` budget.
    pub share_bytes: usize,
    /// Bytes returned to the system by purges.
    pub purged_bytes: u64,
    /// Purges the system refused.
    pub purge_refused: u64,
    /// Region mappings the system refused.
    pub map_refused: u64,
    /// Share requests the budget refused.
    pub share_refused: u64,
    /// `Auto`: new blocks take today's path until the next decay step, because
    /// the budget refused a share.
    pub share_blocked: bool,
    /// The density gate that routes `Auto`.
    pub gate: DenseLargeGateStats,
    /// The huge-page advice was refused: regions are off for this heap.
    pub advice_refused: bool,
}
