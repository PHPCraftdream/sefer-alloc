//! `large-region`: the configuration of the shared Large huge-page regions
//! (design: `docs/perf/P654_LARGE_REGION_PRODUCT_DESIGN.md`).

mod builder;
mod large_region_config;
mod large_region_mode;
mod resolved_large_region;

pub use large_region_config::LargeRegionConfig;
pub use large_region_mode::LargeRegionMode;
pub use resolved_large_region::ResolvedLargeRegion;
