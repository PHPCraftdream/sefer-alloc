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

// S0 (P621): the claim path (heap_registry/claim.rs) must clear the
// conditional-carve predictor on an owner change; the `alloc` module itself
// stays private, so only this one `pub(crate)` re-export crosses the seam.
#[cfg(feature = "carve-first")]
pub(crate) use self::alloc::carve_cond_predictor::clear_heap as carve_cond_clear_heap;

// S0 (P621): doc-hidden bench-internals test forwarders for the conditional-
// carve predictor (read/seed a heap's streak cell). No raw pointers, no
// allocator metadata — the default `bench-internals` gate per the CLAUDE.md
// `dbg_*` rules (point 2) is the only gate beyond the module's own
// `carve-first`.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
#[doc(hidden)]
pub use self::alloc::carve_cond_predictor::{
    dbg_carve_cond_set_streak, dbg_carve_cond_streak, dbg_carve_cond_streak_l0,
};

pub use self::core::HeapCore;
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
