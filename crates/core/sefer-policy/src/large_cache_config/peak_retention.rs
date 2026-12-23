//! `peak-retention`: the one setting of the retention above the `production`
//! limits, and whether a config gets it at all.

use super::LargeCacheConfig;
#[cfg(feature = "peak-retention")]
use super::{CachedPayloadDecommit, DEFAULT_HEADROOM_BYTES};
#[cfg(feature = "peak-retention")]
use crate::policy::large_thp_runtime::PeakRetentionBudget;

impl LargeCacheConfig {
    /// Set how many bytes the process may keep above the `production` limits
    /// (see [`peak_retention_bytes`](field@Self::peak_retention_bytes)).
    ///
    /// Default: 768 MiB. Applied when a heap is first created.
    #[must_use]
    #[inline]
    pub const fn peak_retention_bytes(mut self, bytes: usize) -> Self {
        self.peak_retention_bytes = Some(bytes);
        self
    }

    /// The limit of a heap under this config in bytes, `0` when the retention
    /// is off: an explicit user setting wins over it.
    #[cfg(feature = "peak-retention")]
    #[doc(hidden)]
    #[must_use]
    pub const fn resolved_peak_retention_bytes(&self) -> usize {
        let on = matches!(self.decommit_cached_payload, CachedPayloadDecommit::Keep)
            && self.budget_bytes.is_none()
            && self.pool.pool_segments.is_none()
            && self.pool.pool_byte_cap.is_none()
            && self.pool.adaptive_pool_segments.is_none()
            && self.pool.adaptive_pool_byte_cap.is_none()
            && self.resolved_headroom_bytes() >= DEFAULT_HEADROOM_BYTES;
        if !on {
            return 0;
        }
        let bytes = match self.peak_retention_bytes {
            Some(bytes) => bytes,
            None => PeakRetentionBudget::BYTES,
        };
        // A heap stores the limit as a `u8` count of steps.
        // Saturates on 32-bit targets.
        let max = (u8::MAX as usize).saturating_mul(PeakRetentionBudget::STEP);
        let bytes = if bytes > max { max } else { bytes };
        bytes - bytes % PeakRetentionBudget::STEP
    }
}
