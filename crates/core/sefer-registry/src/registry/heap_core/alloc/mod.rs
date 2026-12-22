//! `HeapCore` allocation submodules (decls only): the scalar alloc/zeroed
//! hot path (`hot`), the `alloc_batch` family (`batch`) and the feature-gated
//! carve-first magazine-refill prototype (`carve_first`, task #388).

mod batch;
#[cfg(feature = "carve-first")]
mod carve_first;
// S0 (P621): owner-only conditional-carve predictor side-table (outside the
// pinned `HeapCore`); also reached from the registry claim path on owner
// change, hence `pub(crate)`.
#[cfg(feature = "carve-first")]
pub(crate) mod carve_cond_predictor;
mod hot;
#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
mod issue_prefetch;
