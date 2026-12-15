//! P454 **mimalloc** arm: its own process binary installing
//! `mimalloc::MiMalloc` as the real `#[global_allocator]`.
//!
//! Build/run (Linux slot; manual only):
//! `cargo build --release --example p454_global_allocator_mimalloc --features "production internals bench-internals"`
//! `p454_global_allocator_mimalloc <scenario> mi <seed> [scale]`
//!
//! A `#[global_allocator]` static is process-wide and compile-time/link-time
//! fixed, so mimalloc cannot share a process with the Sefer arms; this
//! separate binary is process-isolated and runs the same shared workload
//! through the same `std::alloc` entry-point shape.

#[path = "../p454_global_allocator_shared/workload.rs"]
mod workload;

#[path = "../p454_global_allocator_shared/mimalloc_judge.rs"]
mod mimalloc_judge;

#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

fn main() {
    mimalloc_judge::run_main();
}
