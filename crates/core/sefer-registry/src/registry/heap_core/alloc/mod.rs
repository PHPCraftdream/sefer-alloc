//! `HeapCore` allocation submodules (decls only): the scalar alloc/zeroed
//! hot path (`hot`), the `alloc_batch` family (`batch`) and the feature-gated
//! carve-first magazine-refill prototype (`carve_first`, task #388).

mod batch;
#[cfg(feature = "carve-first")]
mod carve_first;
mod hot;

mod refill_slots;
