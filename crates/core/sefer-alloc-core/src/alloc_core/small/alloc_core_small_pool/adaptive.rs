use crate::alloc_core::alloc_core::AllocCore;
use crate::alloc_core::segment_header::{SegmentHeader, SegmentKind, SegmentMeta};

impl AllocCore {
    #[cfg(feature = "small-pool-adaptive")]
    /// Sample the registered live Small working set only at an empty edge.
    #[allow(unsafe_code)]
    #[cfg(feature = "small-pool-adaptive")]
    pub(in crate::alloc_core) fn update_adaptive_small_pool_target(&mut self) {
        #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-decommit",
            feature = "small-pool-adaptive"
        ))]
        let p664_start = crate::alloc_core::alloc_core::counters::p664_scan_start();
        // The target cannot rise past the ceiling: skip the table scan once it is there.
        let limit = self.adaptive_pool_limit();
        if self.adaptive_pool_target >= limit {
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                feature = "small-pool-adaptive"
            ))]
            crate::alloc_core::alloc_core::counters::p664_scan_early(p664_start);
            return;
        }
        // `peak-retention` rarely reaches its limit: skip the scan when no
        // more segments than the target can be live.
        #[cfg(feature = "peak-retention")]
        if self.peak_retention_on()
            && usize::from(self.adaptive_pool_target) + self.pooled_count as usize + 1
                >= self.table.count() as usize
        {
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                feature = "small-pool-adaptive"
            ))]
            crate::alloc_core::alloc_core::counters::p664_scan_early(p664_start);
            return;
        }
        let mut live_small = 0u16;
        for index in 1..self.table.count() as usize {
            let base = self.table.base_at(index);
            if base.is_null() {
                continue;
            }
            // SAFETY: non-null table roots are live registered mappings, owner-exclusive here.
            let meta = unsafe { SegmentMeta::new(base) };
            // SAFETY: same live registered root.
            let kind = unsafe { SegmentHeader::kind_at(base) };
            if matches!(kind, SegmentKind::Small)
                && !meta.is_decommitted()
                && meta.live_count_of() != 0
            {
                live_small = live_small.saturating_add(1);
            }
        }
        self.adaptive_pool_target = self.adaptive_pool_target.max(live_small).min(limit);
        #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-decommit",
            feature = "small-pool-adaptive"
        ))]
        crate::alloc_core::alloc_core::counters::p664_scan_loop_done(p664_start);
    }

    /// Where the target starts and where decay stops lowering it: the
    /// baseline the caller set, one segment otherwise.
    #[inline]
    pub(in crate::alloc_core) fn adaptive_pool_floor(&self) -> u16 {
        let floor = if self.pool_cap & Self::POOL_FLOOR != 0 {
            self.pool_cap & !Self::POOL_FLOOR
        } else {
            1
        };
        u32::from(self.adaptive_pool_ceiling).min(floor) as u16
    }

    #[cfg(feature = "small-pool-adaptive")]
    pub(in crate::alloc_core) fn reset_adaptive_small_pool_after_decay(&mut self) {
        self.adaptive_pool_target = self.adaptive_pool_floor();
    }

    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "small-pool-adaptive"
    ))]
    #[doc(hidden)]
    pub fn dbg_adaptive_pool_ceiling(&self) -> usize {
        self.adaptive_pool_ceiling as usize
    }

    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "small-pool-adaptive"
    ))]
    #[doc(hidden)]
    pub fn dbg_adaptive_pool_target(&self) -> usize {
        self.adaptive_pool_target as usize
    }

    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "small-pool-adaptive"
    ))]
    #[doc(hidden)]
    pub fn dbg_set_adaptive_target(&mut self, target: usize) {
        let target = (target as u16).min(self.adaptive_pool_ceiling);
        self.adaptive_pool_target = target;
    }

    /// Set only the elapsed clock for the next production cold edge.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "small-pool-adaptive"
    ))]
    #[doc(hidden)]
    pub fn dbg_prime_pool_decay_clock(&mut self) {
        // `u64::MAX` forces the compact monotonic timer past the configured interval.
        self.last_pool_decay_tick = u64::MAX;
    }
}
