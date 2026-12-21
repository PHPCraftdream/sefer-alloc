//! P609 SeferAlloc **sefer_rmmin1** arm: the real installed `#[global_allocator]`
//! entry point configured ONLY with the existing P410 knob `LargeCacheConfig::huge_page_realloc_min_bytes(1 << 20)` (all other settings stay at their
//! shipped defaults). P609 design arm 2 of 4
//! (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md`).
//!
//! The Sefer judge is the p609 shared copy (records use the
//! `p609-global-allocator-record` schema); the workload module is the FROZEN
//! `examples/p454_global_allocator_shared/workload.rs`, reused unchanged via
//! `#[path]`, never copied.
//!
//! Build/run (Linux slot; manual only):
//! `cargo build --release --example p609_global_allocator_sefer_rmmin1 --features "production internals bench-internals"`
//! `p609_global_allocator_sefer_rmmin1 <scenario> sefer_rmmin1 <seed> [scale]`
//!
//! The config is fixed at static initialization, before the process's first
//! allocator allocation. The shared modules are compiled only under the THP
//! observer conjunction; under any other feature row (including
//! `--all-features`, which enables `numa-aware`) `main` fails closed with
//! exit 2 before any workload.

#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]
use sefer_alloc::{LargeCacheConfig, SeferAlloc};

#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]
const CONFIG: LargeCacheConfig = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
    .huge_page_realloc_min_bytes(1 << 20);

#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]
#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONFIG);

#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]
#[path = "../p454_global_allocator_shared/workload.rs"]
mod workload;

#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]
#[path = "../p609_global_allocator_shared/sefer_judge.rs"]
mod sefer_judge;

#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]
fn main() {
    sefer_judge::run_main(
        "sefer_rmmin1",
        "p609_global_allocator_sefer_rmmin1",
        CONFIG,
        sefer_judge::requested_tuple(8 * 1024 * 1024, Some(1 << 20)),
    );
}

#[cfg(not(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
)))]
fn main() {
    eprintln!(
        "p609_global_allocator_sefer_rmmin1 requires features alloc-global + alloc-decommit + internals + bench-internals and not numa-aware"
    );
    std::process::exit(2);
}
