//! P617 **mimalloc** arm: its own process binary installing
//! `mimalloc::MiMalloc` as the real `#[global_allocator]`, rebuilt for the
//! P617 same-shape v2 diagnostic record (schema
//! `p617-global-allocator-record`, `schema_version: 2`; P617 design
//! `docs/perf/P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_DESIGN.md`
//! sections 1.5, 2.1, 5). Used by BOTH jobs (W and R): `mi` has no budget knob.
//!
//! Build/run (Linux slot; manual only):
//! `cargo build --release --example p617_global_allocator_mimalloc --features "production internals bench-internals"`
//! `p617_global_allocator_mimalloc <scenario> mi <seed> [scale]`
//!
//! The shared modules are compiled under the `alloc-global` feature;
//! otherwise `main` fails closed with exit 2 before any workload.

#[cfg(feature = "alloc-global")]
#[allow(dead_code)]
#[path = "../p454_global_allocator_shared/workload.rs"]
mod workload;

#[cfg(feature = "alloc-global")]
#[path = "../p617_global_allocator_shared/proc_stats.rs"]
mod proc_stats;

#[cfg(feature = "alloc-global")]
#[path = "../p617_global_allocator_shared/mimalloc_judge.rs"]
mod mimalloc_judge;

#[cfg(feature = "alloc-global")]
#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

#[cfg(feature = "alloc-global")]
fn main() {
    mimalloc_judge::run_main();
}

#[cfg(not(feature = "alloc-global"))]
fn main() {
    eprintln!("p617_global_allocator_mimalloc requires the alloc-global feature");
    std::process::exit(2);
}
