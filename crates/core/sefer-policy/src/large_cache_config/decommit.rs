//! P619: the resolved accessor of `decommit_cached_payload`.
//!
//! Split out of `large_cache_config.rs` (the same child-module pattern as
//! `thp.rs`) to keep that file under the 1000-line code-file guard. Inherent
//! `impl` blocks may live in any module of the defining crate, so every
//! public path is unchanged.

use super::LargeCacheConfig;
use crate::cached_payload_decommit::CachedPayloadDecommit;

impl LargeCacheConfig {
    #[doc = include_str!("docs/p619_decommit_cached_payload.md")]
    #[must_use]
    #[inline]
    pub const fn resolved_decommit_cached_payload(&self) -> bool {
        match self.decommit_cached_payload {
            CachedPayloadDecommit::Keep => false,
            CachedPayloadDecommit::Release => true,
        }
    }
}
