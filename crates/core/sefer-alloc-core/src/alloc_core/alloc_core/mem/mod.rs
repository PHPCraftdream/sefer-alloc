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
#[path = "large_control/large_header_geometry.rs"]
mod large_header_geometry;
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
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub(crate) use large_control::observe_large_control;
pub(crate) use large_header_geometry::{large_header_geometry_ok, large_payload_offset};
#[cfg(feature = "alloc-global")]
// P2.2: `#[doc(hidden)] pub` — the outer `alloc_core::OwnedBlock` conduit
// re-export is `pub` for the root fastbin/medium-classes call sites.
#[doc(hidden)]
pub use owned_block::OwnedBlock;
#[cfg(feature = "alloc-decommit")]
pub(crate) use payload_decommit::decommit_cached_large_payload;
pub(crate) use release_large_mapping::release_large_mapping;
