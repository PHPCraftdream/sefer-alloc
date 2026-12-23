//! `large-region`: the shared huge-page regions for Large blocks
//! (design: `docs/perf/P654_LARGE_REGION_PRODUCT_DESIGN.md`).

mod large_region;
mod large_region_set;
mod large_region_stats;
mod region_block;
mod region_retention;
mod run_map;

pub(in crate::alloc_core) use large_region_set::LargeRegionHandle;
pub use large_region_stats::LargeRegionStats;
pub use run_map::RunMap;
