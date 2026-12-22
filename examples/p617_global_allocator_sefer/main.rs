//! P617 SeferAlloc installed-`#[global_allocator]` arm `p617_global_allocator_sefer`:
//! shipped `LargeCacheConfig` defaults (both THP knobs unset); accepts arm argument `sefer` or `sefer_control` (same plain-default config and static; record `arm` = the argument).
//!
//! P617 design `docs/perf/P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_DESIGN.md`
//! (sections 2.1/5). The judge is the p617 shared v2 judge
//! (`examples/p617_global_allocator_shared/sefer_judge.rs`; schema
//! `p617-global-allocator-record`, `schema_version: 2`), and the workload is
//! the FROZEN `examples/p454_global_allocator_shared/workload.rs`, reused
//! unchanged via `#[path]`, never copied.
//!
//! Build/run (Linux slot; manual only):
//! `cargo build --release --example p617_global_allocator_sefer --features "production internals bench-internals"`
//! `p617_global_allocator_sefer <scenario> <arm> <seed> [scale]`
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
const CONFIG: LargeCacheConfig = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep);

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
#[allow(dead_code)]
#[path = "../p454_global_allocator_shared/workload.rs"]
mod workload;

#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]
#[path = "../p617_global_allocator_shared/proc_stats.rs"]
mod proc_stats;

#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]
#[path = "../p617_global_allocator_shared/sefer_judge.rs"]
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
        "p617_global_allocator_sefer",
        &["sefer", "sefer_control"],
        CONFIG,
        sefer_judge::requested_tuple(8 * 1024 * 1024, None),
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
        "p617_global_allocator_sefer requires features alloc-global + alloc-decommit + internals + bench-internals and not numa-aware"
    );
    std::process::exit(2);
}
