// Task #427 (P481, Handle A, correction): the fresh-Large prefault seam
// moved out of `advise_fresh_large.rs` (restored byte-for-byte to
// `origin/main`) into this own module; re-exported through `mem`.
mod observe_large_control;
#[cfg(all(feature = "alloc-decommit", feature = "large-dense-levers"))]
pub(crate) mod prefault_fresh_large;
mod sample_owned_large_residency;

pub(crate) use observe_large_control::observe_large_control;
