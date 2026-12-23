//! `HeapCore` diagnostics / test-hook submodules (decls only): the inspection
//! + sidecar-inspection hooks (`queries`) and the promotion/hardened counters,
//!   `contains_base` family, `unsafe` delegation wrappers, and `dbg_decomp_*`
//!   family (`diag_probes`), and the free-path R1-01 oracle counter bank
//!   (`counters`). `counters` is the one re-exported item: its statics are
//!   incremented from sibling free-path modules, which cannot reach an
//!   inherent method.

#[cfg(feature = "bench-internals")]
mod counters;
mod diag_probes;
// Task #406 / P419 MAG oracle carve-first pre-op state snapshot helpers,
// pure-move split out of `queries.rs` to keep it under the 1000-line
// structure limit (all items inside are cfg-gated; nothing re-exported).
mod carve_first_state_oracle;
// P461 flush-ablation diagnostic: `bench-internals` + `fastbin` gated (the
// owner-magazine flush sites it instruments only compile under `fastbin`).
// Exposed as a hidden facade route so the global facade (`src/global`) and
// the integration tests can arm/replay/read back without widening anything.
#[cfg(all(feature = "bench-internals", feature = "fastbin"))]
#[doc(hidden)]
pub mod flush_ablate;
mod queries;

#[cfg(all(feature = "bench-internals", feature = "fastbin"))]
pub(crate) use counters::R1_01_CAP_ROUTE_FREES;

#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use counters::dbg_r1_01_cap_route_frees;

#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "fastbin"
))]
#[doc(hidden)]
pub use counters::dbg_magazine_exchanges;
#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "fastbin"
))]
pub(crate) use counters::{note_magazine_park, note_magazine_reload};

mod large_cache_config;
