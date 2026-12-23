//! `peak-retention`: whether a config gets the retention above the
//! `production` limits.

use super::{CachedPayloadDecommit, LargeCacheConfig, DEFAULT_HEADROOM_BYTES};

impl LargeCacheConfig {
    /// True for `Keep` with no explicit pool or budget setting and a headroom
    /// not below the default: an explicit user setting wins.
    #[doc(hidden)]
    #[must_use]
    pub const fn resolved_peak_retention(&self) -> bool {
        matches!(self.decommit_cached_payload, CachedPayloadDecommit::Keep)
            && self.budget_bytes.is_none()
            && self.pool.pool_segments.is_none()
            && self.pool.pool_byte_cap.is_none()
            && self.pool.adaptive_pool_segments.is_none()
            && self.pool.adaptive_pool_byte_cap.is_none()
            && self.resolved_headroom_bytes() >= DEFAULT_HEADROOM_BYTES
    }
}
