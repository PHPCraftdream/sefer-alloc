//! Re-exports only (per repo convention): the public/`pub(crate)` surface of
//! the `heap_core` subtree, kept name-compatible with the pre-reorg flat
//! files (`heap_core.rs`, `heap_core_alloc.rs`, `heap_core_ownership.rs`,
//! `heap_core_tcache.rs`, `tcache.rs`). Decls + re-exports; no logic.

mod alloc;
mod core;
pub(crate) mod diag;
// Plain `mod` (reorg step 3): the flat `heap_core_diag.rs` sibling whose
// `HARDENED_LARGE_NOOP_COUNT` load needed this widened has itself moved into
// this tree (`diag/`), so nothing outside the subtree paths through `free`
// any more.
mod free;
#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
mod init_in_place;
mod state;
#[cfg(all(feature = "alloc-global", feature = "fastbin"))]
pub(crate) use self::state::depot::Depot;

pub use self::core::HeapCore;
#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "fastbin"
))]
#[doc(hidden)]
pub use self::diag::dbg_magazine_exchanges;
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use self::diag::dbg_r1_01_cap_route_frees;

// P461 flush-ablation diagnostic: hidden facade re-export of the gated
// ``diag::flush_ablate`` module so the global facade and the integration tests
// can arm/replay/read back the per-thread window. Nothing here widens any
// production item (the module and
// ``HeapCore::dbg_flush_ablation_end_and_replay`` only, both bench-internals +
// fastbin gated).
#[cfg(all(feature = "bench-internals", feature = "fastbin"))]
#[doc(hidden)]
pub use self::diag::flush_ablate;

// 0.3.x (task C1 → #133 → W3): the per-heap magazine-hit counter type,
// cfg'd exactly like its definition in `core` (consumed by
// `state::tcache_flush`).
#[cfg(all(feature = "alloc-global", feature = "fastbin"))]
pub(crate) use self::core::TcacheHitCounter;
