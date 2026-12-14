//! GlobalAlloc-face entry points of [`AllocCore`](crate::alloc_core::alloc_core::AllocCore) (mechanical split of the
//! former flat `alloc_core.rs`).
//!
//! Holds two sibling implementation files: `mem_impl.rs` (the `impl AllocCore { .. }` block
//! for `alloc`, `alloc_zeroed`, `dealloc`, `realloc`) and
//! `realloc_fastpath.rs` (the in-place realloc fast-path family). The Large
//! mapping's advice orchestrator and terminal-release funnel sit beside them.

#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
mod advise_fresh_large;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
mod large_control;
mod mem_impl;
#[cfg(feature = "alloc-global")]
mod owned_block;
mod realloc_fastpath;
mod release_large_mapping;

#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub(crate) use advise_fresh_large::advise_fresh_large;
// Task #427 (P481, Handle A): the opt-in fresh-Large prefault seam
// (`advise_fresh_large::prefault_fresh_large`) is called only inside the
// `advise_fresh_large` module (after the normal THP advice), so unlike
// `advise_fresh_large` above it needs NO re-export here — a `pub(crate) use`
// with no external consumer is an `unused_imports` lint under
// `large-dense-levers`.
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub(crate) use large_control::observe_large_control;
#[cfg(feature = "alloc-global")]
// P2.2: `#[doc(hidden)] pub` — the outer `alloc_core::OwnedBlock` conduit
// re-export is `pub` for the root fastbin/medium-classes call sites.
#[doc(hidden)]
pub use owned_block::OwnedBlock;
pub(crate) use release_large_mapping::release_large_mapping;
