//! `peak-retention`: the small pool above its ceiling, on a share of the
//! process budget; and the reclaim of retained memory on an OS refusal.

use crate::alloc_core::alloc_core::AllocCore;
#[cfg(feature = "peak-retention")]
use crate::alloc_core::config::policy::large_thp_runtime::PeakRetentionBudget;
#[cfg(feature = "peak-retention")]
use crate::alloc_core::os::SEGMENT;
#[cfg(feature = "peak-retention")]
use crate::alloc_core::segment_table::MAX_SEGMENTS;
#[cfg(feature = "peak-retention")]
use crate::alloc_core::small::alloc_core_small_pool::small_pool_clock_nanos;
/// Segments of one budget step, and of the most one decay step returns.
#[cfg(feature = "peak-retention")]
const SHARE_STEP: u16 = (PeakRetentionBudget::STEP / SEGMENT) as u16;
#[cfg(feature = "peak-retention")]
const RETURN_SEGMENTS: u32 = ((128 << 20) / SEGMENT) as u32;
/// Segments one call returns (P669); the step takes `RETURN_SLICES` calls.
#[cfg(feature = "peak-retention")]
const SLICE_SEGMENTS: u32 = 4;
#[cfg(feature = "peak-retention")]
const RETURN_SLICES: u64 = (RETURN_SEGMENTS / SLICE_SEGMENTS) as u64;

impl AllocCore {
    /// Whether an OS refusal has anything of ours to reclaim.
    #[inline]
    pub(in crate::alloc_core) fn has_reclaimable_retention(&self) -> bool {
        #[cfg(feature = "large-region")]
        if self.region_has_reclaimable() {
            return true;
        }
        #[cfg(feature = "peak-retention")]
        if self.holds_peak_large() {
            return true;
        }
        self.pooled_count > 0 || self.large_cache_used_bytes > 0
    }

    /// Give the pool, the whole Large cache and the idle region memory back.
    #[cold]
    pub(in crate::alloc_core) fn reclaim_retention(&mut self) {
        self.drain_small_pool();
        while self.evict_one_oldest() {}
        #[cfg(feature = "peak-retention")]
        self.release_peak_large();
        #[cfg(feature = "large-region")]
        self.region_trim();
    }

    /// [`Self::reclaim_retention`] for the heap layer, after its full drain on
    /// a refusal: the drain may have pooled or cached what it emptied.
    #[doc(hidden)]
    #[cold]
    pub fn release_retention_after_drain(&mut self) {
        self.reclaim_retention();
    }

    /// Where the adaptive pool target stops: the ceiling, under
    /// `peak-retention` plus the segments of the heap's limit.
    #[cfg(feature = "small-pool-adaptive")]
    #[inline]
    pub(in crate::alloc_core) fn adaptive_pool_limit(&self) -> u16 {
        #[cfg(feature = "peak-retention")]
        if self.peak_retention_on() && self.adaptive_pool_ceiling != 0 {
            let ceiling = usize::from(self.adaptive_pool_ceiling);
            // The ceiling is already at most `MAX_SEGMENTS - 1`.
            let extra = (self.decay_config.peak_retention_bytes() / SEGMENT)
                .min(MAX_SEGMENTS - 1 - ceiling);
            return (ceiling + extra) as u16;
        }
        self.adaptive_pool_ceiling
    }

    #[cfg(feature = "small-pool-adaptive")]
    #[inline]
    pub(in crate::alloc_core) fn holds_peak_pool(&self) -> bool {
        #[cfg(feature = "peak-retention")]
        return self.pool_grant != 0;
        #[cfg(not(feature = "peak-retention"))]
        false
    }
}

#[cfg(feature = "peak-retention")]
impl AllocCore {
    /// The admission cap: `cap` (the `production` one), raised above the
    /// ceiling by the share, taking one more step when the target asks for it.
    pub(in crate::alloc_core) fn peak_pool_admission_cap(&mut self, cap: u32) -> u32 {
        let ceiling = u32::from(self.adaptive_pool_ceiling);
        if !self.peak_retention_on() || self.pooled_count < ceiling {
            return cap;
        }
        let target = u32::from(self.adaptive_pool_target.min(self.adaptive_pool_limit()));
        if self.pooled_count < target
            && self.pooled_count >= ceiling + u32::from(self.pool_grant)
            && PeakRetentionBudget::try_take(
                PeakRetentionBudget::STEP,
                self.decay_config.peak_retention_bytes(),
            )
        {
            self.pool_grant += SHARE_STEP;
        }
        target.min(ceiling + u32::from(self.pool_grant))
    }

    /// One decay step above the ceiling, its first slice. `true` if it
    /// released any segment.
    pub(in crate::alloc_core) fn return_peak_pool_step(&mut self) -> bool {
        self.pool_grant != 0 && self.return_peak_pool_slice(RETURN_SLICES - 1)
    }

    /// The next slice of a started step. The timer field holds the number of
    /// slices left as `u64::MAX - n`, a time no clock reaches.
    pub(in crate::alloc_core) fn continue_peak_pool_step(&mut self) -> bool {
        let left = u64::MAX - self.last_pool_decay_tick;
        if !(1..RETURN_SLICES).contains(&left) {
            return false;
        }
        self.return_peak_pool_slice(left - 1);
        true
    }

    /// Release up to `SLICE_SEGMENTS` pooled segments above the ceiling, then
    /// return the share they no longer need; `after` slices may follow.
    fn return_peak_pool_slice(&mut self, after: u64) -> bool {
        let ceiling = u32::from(self.adaptive_pool_ceiling);
        let mut released = 0;
        while released < SLICE_SEGMENTS && self.pooled_count > ceiling {
            self.release_pool_tail();
            released += 1;
        }
        self.trim_peak_pool_share();
        self.last_pool_decay_tick = if after != 0 && self.pooled_count > ceiling {
            u64::MAX - after
        } else {
            small_pool_clock_nanos()
        };
        released != 0
    }

    /// Return the share above the pooled segments. Callers release first.
    fn trim_peak_pool_share(&mut self) {
        let ceiling = u32::from(self.adaptive_pool_ceiling);
        let above = self.pooled_count.saturating_sub(ceiling) as u16;
        let keep = above.next_multiple_of(SHARE_STEP);
        if self.pool_grant > keep {
            PeakRetentionBudget::give_back(usize::from(self.pool_grant - keep) * SEGMENT);
            self.pool_grant = keep;
        }
    }

    /// Return the whole pool share. Callers release the pool first.
    pub(in crate::alloc_core) fn return_peak_pool_share(&mut self) {
        PeakRetentionBudget::give_back(usize::from(self.pool_grant) * SEGMENT);
        self.pool_grant = 0;
    }
}

#[cfg(all(
    feature = "peak-retention",
    feature = "internals",
    feature = "bench-internals"
))]
impl AllocCore {
    /// `(on, pool limit in segments, pool share, Large share, Large held,
    /// configured limit)`, the last four in bytes.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_peak_retention(&self) -> (bool, usize, usize, usize, usize, usize) {
        (
            self.peak_retention_on(),
            usize::from(self.adaptive_pool_limit()),
            usize::from(self.pool_grant) * SEGMENT,
            self.peak_large_share(),
            self.large_cache_used_bytes - self.large_cache_policed_bytes(),
            self.decay_config.peak_retention_bytes(),
        )
    }
}
