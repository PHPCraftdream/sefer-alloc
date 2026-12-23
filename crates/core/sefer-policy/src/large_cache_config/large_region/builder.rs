//! The `large-region` part of [`LargeCacheConfig`]: setter and resolution.

use super::{LargeRegionConfig, LargeRegionMode, ResolvedLargeRegion};
use crate::cached_payload_decommit::CachedPayloadDecommit;
use crate::large_cache_config::LargeCacheConfig;
use crate::policy::large_thp::LargeThpMode;

const MIN_REGION_BYTES: usize = 64 << 20;
const MAX_REGION_BYTES: usize = 1 << 30;
const MIN_MAX_BLOCK_BYTES: usize = 1 << 20;
const DEFAULT_MAX_BYTES: u64 = 4 << 30;
const MAX_REGIONS: usize = 64;

impl LargeCacheConfig {
    /// Set the shared-region knobs. In progress: no effect yet.
    #[must_use]
    pub const fn large_region(mut self, region: LargeRegionConfig) -> Self {
        self.large_region = region;
        self
    }

    /// The values the shared-region knobs and the rest of this config resolve
    /// to. Platform and build conditions are not part of this answer.
    ///
    /// A huge-page `Off` mode or byte budget switches regions off. `Auto` is
    /// also off under any other explicit huge-page knob and wherever
    /// `peak-retention` is (`Release`, `budget_bytes`, a pool knob, headroom
    /// below 256 MiB, `peak_retention_bytes(0)`); `Always` then runs without
    /// a share.
    #[must_use]
    pub const fn resolved_large_region(&self) -> ResolvedLargeRegion {
        let knobs = self.large_region;
        let mode = match knobs.mode {
            Some(mode) => mode,
            None => LargeRegionMode::Off,
        };

        let region = match knobs.region_bytes {
            Some(bytes) => bytes,
            None => LargeRegionConfig::DEFAULT_REGION_BYTES,
        };
        let region = if region < MIN_REGION_BYTES {
            MIN_REGION_BYTES
        } else if region > MAX_REGION_BYTES {
            MAX_REGION_BYTES
        } else {
            1 << region.ilog2()
        };

        let regions = match knobs.max_bytes {
            None => (DEFAULT_MAX_BYTES / region as u64) as usize,
            Some(0) => 0,
            Some(bytes) if bytes < region => 1,
            Some(bytes) => bytes / region,
        };
        let regions = if regions > MAX_REGIONS {
            MAX_REGIONS
        } else {
            regions
        };

        let peak = self.resolved_peak_retention_bytes();
        let thp_forbids = matches!(self.huge_page_mode, Some(LargeThpMode::Off))
            || matches!(self.huge_page_budget_bytes, Some(1..));
        let auto_forbids =
            matches!(mode, LargeRegionMode::Auto) && (self.has_explicit_thp_knob() || peak == 0);
        if matches!(mode, LargeRegionMode::Off) || regions == 0 || thp_forbids || auto_forbids {
            return ResolvedLargeRegion::OFF;
        }

        let block = match knobs.max_block_bytes {
            Some(bytes) => bytes,
            None => LargeRegionConfig::DEFAULT_MAX_BLOCK_BYTES,
        };
        let block = if block < MIN_MAX_BLOCK_BYTES {
            MIN_MAX_BLOCK_BYTES
        } else if block > region / 2 {
            region / 2
        } else {
            block
        };

        let idle = match knobs.idle_bytes {
            Some(bytes) => bytes,
            None => self.resolved_headroom_bytes(),
        };
        let idle = match self.budget_bytes {
            Some(budget) if budget < idle => budget,
            _ => idle,
        };
        let idle = match self.decommit_cached_payload {
            CachedPayloadDecommit::Keep => idle / ResolvedLargeRegion::CHUNK,
            CachedPayloadDecommit::Release => 0,
        };
        let idle = if idle > u16::MAX as usize {
            u16::MAX
        } else {
            idle as u16
        };

        ResolvedLargeRegion::new(
            mode,
            region.ilog2() as u8,
            regions as u8,
            knobs.idle_bytes.is_none() && peak != 0,
            (block / ResolvedLargeRegion::SLOT) as u16,
            idle,
        )
    }
}
