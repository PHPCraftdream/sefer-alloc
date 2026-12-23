//! The large/huge allocation path — `alloc_large` and its slow/reclaim path
//! (`alloc_core_large`), the per-shard large-cache decay/eviction cluster
//! (`alloc_core_large_cache`), the experimental `large-cache-extended`
//! sidecar (`large_cache_extended`), and the per-reservation Large
//! phase-transition word wrapper (`reservation_state`).
//!
//! All children are re-exported by `alloc_core` (at their original
//! visibility/cfg parity) so every one stays reachable at its existing
//! `alloc_core::<name>` module path. `pub(super)` on the two private ones:
//! that is exactly the visibility domain the original flat root `mod`s had
//! (the whole `crate::alloc_core` subtree), and a bare private `mod` here
//! would not be nameable by the parent's parity re-exports.

pub(super) mod alloc_core_large;
#[cfg(feature = "alloc-decommit")]
pub(super) mod alloc_core_large_cache;
#[cfg(feature = "alloc-decommit")]
mod alloc_core_large_cache_eviction;
/// P422/task #391: the opt-in `LargeCacheMode::IdleRelease` runtime (one
/// FIFO-oldest whole-span release per qualifying owner event after a full
/// quiet interval). Compiled only when the idle feature is on AND neither
/// `large-cache-adaptive` nor `numa-aware` is — the same predicate as the
/// `IdleRelease` variant itself; with the feature off this module (and the
/// dispatch into it) does not exist at all, keeping the `Lazy` machine code
/// unchanged. Private like its sibling eviction module: reachable only
/// through the `impl AllocCore` method it contributes.
#[cfg(all(
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
#[path = "../alloc_core/mem/large_control/alloc_core_large_idle.rs"]
mod alloc_core_large_idle;
/// J14: the learned Large-cache retention policy (`large-cache-adaptive`);
/// empty inline hooks without the feature.
#[cfg(feature = "alloc-decommit")]
pub(crate) mod large_cache_adaptive;
/// R13-7 (task #277, EXPERIMENTAL `large-cache-extended`): the lazily-
/// materialised sidecar that widens the large-segment free-cache beyond the
/// fixed 8 base slots. See the module doc for the full design. A named
/// `unsafe` seam (single documented reason: dereferencing the
/// `leak_zeroed_pages`-published sidecar pointer, owner-only, no
/// `OncePtrCell` needed).
#[cfg(feature = "large-cache-extended")]
pub(crate) mod large_cache_extended;
#[cfg(feature = "alloc-xthread")]
#[path = "../alloc_core/lifecycle_parts/reclaim_large.rs"]
mod reclaim_large;
/// `large-region`: the shared huge-page regions (in progress).
#[cfg(feature = "large-region")]
pub mod region;
#[path = "../config/reservation_hooks.rs"]
pub mod reservation_state;
// `reservation_state` takes its atomics from here (a loom model binds loom ones).
