//! G1 wild judge (measurement only): GiB-scale heaps and seeded random mixed
//! workloads, one allocator arm per process.
//!
//! Usage: g1_wild_judge <scenario> <sefer|sefer_pool|mi|sys> <seed> [scale]
//! Prints one JSON line: scenario, arm, seed, scale, ops, ns_per_op,
//! peak_rss, end_rss, checksum, anon_huge_peak, anon_huge_end (Linux THP bytes), user_ms, kernel_ms, faults (process CPU split and page faults at the end).
//!
//! `sefer_pool` is a diagnostic ceiling, not a product setting: the same allocator
//! with the empty-small-segment pool raised to 1024 segments / 4 GiB, so no
//! segment is released to the OS inside `free` (WG-M0).
//!
//! The allocator under test is a static reached through `#[inline(never)]`
//! shims (the `__rust_alloc` boundary); the process global allocator stays
//! `System`, so the harness's own slot vectors never touch the arm. Sizes and
//! ops come from a xorshift64* stream seeded by `seed`, so every arm runs the
//! same op sequence. `scale` (default 1.0) multiplies byte targets and op
//! counts. Every block gets its first and last byte written (the memory is
//! touched, so RSS reflects what the arm commits).
//!
//! `WJ_SPLIT=1` times every alloc/free call (stderr). `WJ_PROF=1` (WILD-1) adds
//! `wall_ns` and a `prof` object to the JSON line: the burst phases of `wild`/`phase`
//! timed as units, blocks above 256 KiB timed per call (alloc includes the first/last
//! byte write), realloc split by large/small with a moved count, and the `free_all`
//! teardown; `rest` = `wall_ns` minus those buckets (computed by the report script).
//!
//! Scenarios:
//! - `grow64`, `grow1k`: fixed-size blocks until 1 GiB live, free in order.
//! - `growmix`: 16 B..4 KiB log-uniform until 1 GiB live, free shuffled.
//! - `regrow`: `growmix` to 512 MiB, free every second block, grow back to
//!   512 MiB, free all (reuse of a holed heap).
//! - `large`: 64 KiB..32 MiB log-uniform until 1 GiB live, 5 000 random
//!   replacements, free all.
//! - `wild`: 50 000 slots, 1 000 000 ops: replace / alloc / free / realloc /
//!   LIFO bursts, heavy-tailed sizes (8 B..4 MiB).
//! - `burst` (WILD-1): only the LIFO bursts of `wild` (1..1000 blocks of 8..128 B,
//!   freed in reverse), 6 000 of them at scale 1, on a clean heap.
//! - `phase`: `wild` whose size distribution switches every 100 000 ops
//!   between tiny, medium and big.
//!
//! Bounds at scale 1: at most 1 GiB live (GiB scenarios) or 256 MiB live
//! (`wild`, `phase`: over the cap every op frees); a run takes about a second.
//! The machine is shared: `scale` is capped at 2 and a run whose peak RSS
//! exceeds [`RSS_LIMIT`] (4 GiB) exits with status 2.
#[cfg(feature = "production")]
#[path = "g1_wild_judge/enabled.rs"]
mod enabled;
#[cfg(feature = "production")]
fn main() {
    enabled::run_main();
}

#[cfg(not(feature = "production"))]
fn main() {
    eprintln!("g1_wild_judge requires feature: production");
    std::process::exit(2);
}
