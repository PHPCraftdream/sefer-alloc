//! `HeapCore` allocation submodules (decls only): the scalar alloc/zeroed
//! hot path (`hot`) and the `alloc_batch` family (`batch`).

mod batch;
mod hot;
#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
mod issue_prefetch;
