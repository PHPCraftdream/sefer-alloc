//! Extracted (line-budget) Sefer `AllocStats` snapshot helper for the P313
//! fault probe. Behavior is identical to the previous in-file module; no
//! production code lives here.

use sefer_alloc::SeferAlloc;

/// All `AllocStats` fields, snapshot form (delta = post - pre).
#[derive(Clone, Copy, Default)]
pub struct StatsSnap {
    pub large_cache_hits: u64,
    pub decommit_calls: u64,
    pub large_xthread_reclaimed: u64,
    pub tcache_hits: u64,
    pub segments_reserved_total: u64,
    pub segments_released_total: u64,
    pub heaps_claimed_high_water: u64,
    pub foreign_or_unroutable_frees: u64,
    pub config_conflicts: u64,
    pub thp_tuple_conflicts: u64,
}

impl StatsSnap {
    pub fn take(sefer: &SeferAlloc) -> Self {
        let s = sefer.stats();
        Self {
            large_cache_hits: s.large_cache_hits,
            decommit_calls: s.decommit_calls,
            large_xthread_reclaimed: s.large_xthread_reclaimed,
            tcache_hits: s.tcache_hits,
            segments_reserved_total: s.segments_reserved_total,
            segments_released_total: s.segments_released_total,
            heaps_claimed_high_water: s.heaps_claimed_high_water,
            foreign_or_unroutable_frees: s.foreign_or_unroutable_frees,
            config_conflicts: s.config_conflicts,
            thp_tuple_conflicts: s.thp_tuple_conflicts,
        }
    }

    pub fn delta(pre: Self, post: Self) -> Self {
        Self {
            large_cache_hits: post.large_cache_hits - pre.large_cache_hits,
            decommit_calls: post.decommit_calls - pre.decommit_calls,
            large_xthread_reclaimed: post.large_xthread_reclaimed - pre.large_xthread_reclaimed,
            tcache_hits: post.tcache_hits - pre.tcache_hits,
            segments_reserved_total: post.segments_reserved_total - pre.segments_reserved_total,
            segments_released_total: post.segments_released_total - pre.segments_released_total,
            heaps_claimed_high_water: post.heaps_claimed_high_water - pre.heaps_claimed_high_water,
            foreign_or_unroutable_frees: post.foreign_or_unroutable_frees
                - pre.foreign_or_unroutable_frees,
            config_conflicts: post.config_conflicts - pre.config_conflicts,
            thp_tuple_conflicts: post.thp_tuple_conflicts - pre.thp_tuple_conflicts,
        }
    }
}
