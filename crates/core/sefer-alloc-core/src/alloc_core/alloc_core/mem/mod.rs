//! GlobalAlloc-face entry points of [`AllocCore`](crate::alloc_core::alloc_core::AllocCore) (mechanical split of the
//! former flat `alloc_core.rs`).
//!
//! Holds two sibling implementation files: `mem_impl.rs` (the `impl AllocCore { .. }` block
//! for `alloc`, `alloc_zeroed`, `dealloc`, `realloc`) and
//! `realloc_fastpath.rs` (the in-place realloc fast-path family). The Large
//! mapping's advice orchestrator and terminal-release funnel sit beside them.

#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
mod advise_fresh_large;
#[path = "large_control/dealloc_large.rs"]
mod dealloc_large;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
mod large_control;
mod mem_impl;
#[cfg(feature = "alloc-global")]
mod owned_block;
#[cfg(feature = "alloc-decommit")]
#[path = "large_control/payload_decommit.rs"]
mod payload_decommit;
mod realloc_fastpath;
mod release_large_mapping;

#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub(crate) use advise_fresh_large::advise_fresh_large;
// Task #427 (P481, Handle A, correction): the opt-in fresh-Large prefault
// seam moved into its own `large_control::prefault_fresh_large` module
// (`advise_fresh_large.rs` is byte-for-byte `origin/main` again) and is
// invoked by the fresh-reservation caller (`alloc_core_large.rs`) AFTER
// `advise_fresh_large(...)` returns, while the `Segment` is still alive, so
// it IS re-exported here.
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub(crate) use large_control::observe_large_control;
#[cfg(all(
    feature = "alloc-decommit",
    not(feature = "numa-aware"),
    feature = "large-dense-levers"
))]
pub(crate) use large_control::prefault_fresh_large::prefault_fresh_large;
#[cfg(feature = "alloc-global")]
// P2.2: `#[doc(hidden)] pub` — the outer `alloc_core::OwnedBlock` conduit
// re-export is `pub` for the root fastbin/medium-classes call sites.
#[doc(hidden)]
pub use owned_block::OwnedBlock;
#[cfg(feature = "alloc-decommit")]
pub(crate) use payload_decommit::decommit_cached_large_payload;
pub(crate) use release_large_mapping::release_large_mapping;
