//! R31-2 (task #465) — multi-threaded pool-cap THRESHOLD sweep, arm
//! **cap8** (`pool_segments=8, pool_byte_cap=32 MiB` — `Profile::Throughput`'s
//! current small-pool value).
//!
//! Sibling of `r31_2_pool_cap_threshold_ab_cap4.rs` — see that file's module
//! doc for the full rationale and workload description. The ONLY difference
//! between the four sibling binaries (`cap4`/`cap8`/`cap16`/`cap32`) is the
//! `(pool_segments, pool_byte_cap)` pair baked into the `static`; the
//! workload body (`include!`d from the same shared file) is byte-identical.
//!
//! ## Run
//!
//! ```text
//! cargo build --release --example r31_2_pool_cap_threshold_ab_cap4 --example r31_2_pool_cap_threshold_ab_cap8 --example r31_2_pool_cap_threshold_ab_cap16 --example r31_2_pool_cap_threshold_ab_cap32 --features "production alloc-stats"
//! node scripts/paired-ab-runner.mjs --config docs/perf/r31_2_pool_cap_threshold_run.json --arms cap4,cap8
//! ```

#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "alloc-decommit"
))]
#![allow(clippy::cast_precision_loss, clippy::cast_possible_truncation)]

use sefer_alloc::{LargeCacheConfig, SmallSegmentPoolConfig};

const POOL_SEGMENTS: usize = 8;
const POOL_BYTE_CAP: usize = 32 * 1024 * 1024;

// Fixed-cap sweep arm: explicit adaptive values equal to the resolved
// baseline cap keep the adaptive ceiling from re-capping it now that
// `production` enables `small-pool-adaptive` (both knobs set, not zero).
const CONFIG: LargeCacheConfig = {
    let pool = SmallSegmentPoolConfig::new()
        .pool_segments(POOL_SEGMENTS)
        .pool_byte_cap(POOL_BYTE_CAP);
    #[cfg(feature = "small-pool-adaptive")]
    let pool = pool
        .adaptive_pool_segments(POOL_SEGMENTS)
        .adaptive_pool_byte_cap(POOL_BYTE_CAP);
    LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(pool)
};

include!("_shared/r31_2_pool_cap_threshold_workload.rs");

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONFIG);

fn main() {
    run_arm("cap8", &GLOBAL, POOL_SEGMENTS as u64, POOL_BYTE_CAP as u64);
}
