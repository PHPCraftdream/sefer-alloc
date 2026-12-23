//! The small/medium allocation path — the `alloc_small`/`dealloc_small`/
//! carve hot cluster ([`alloc_core_small`]), the directory-accelerated
//! segment lookup that serves it, the small-segment reserve, the magazine
//! (tcache) batch ops ([`alloc_core_small_magazine`]), cross-thread reclaim
//! ([`alloc_core_small_reclaim`]), small-path diagnostics
//! ([`alloc_core_small_diag`]), the `alloc-decommit` empty-segment pool +
//! decommit machinery (`alloc-decommit`-gated: `alloc_core_small_pool`),
//! and the measurement-only
//! `ReservedSmallSegment` handle ([`reserved_small_segment`]).
//!
//! All children are re-exported by `alloc_core` (at their original
//! visibility/cfg parity) so every one stays reachable at its existing
//! `alloc_core::<name>` module path.

/// The small-object alloc/dealloc/carve hot cluster of
/// [`AllocCore`](crate::alloc_core::alloc_core::AllocCore) — the
/// former flat `alloc_core_small.rs`, mechanically split into `mod.rs` +
/// `find_segment/` + `dealloc.rs` + `reserve.rs` + `directory.rs`.
pub(super) mod alloc_core_small;
/// Small-path diagnostic accessors (`dbg_*`) over the segment substrate.
pub(super) mod alloc_core_small_diag;
/// The magazine (tcache) batch fill/flush ops of the small path.
pub(super) mod alloc_core_small_magazine;
/// Mechanism-2 empty-small-segment pool + M6 decommit cluster. The
/// declaration keeps the original root `mod`'s `alloc-decommit` gate (not
/// only the root re-export): the file's `use` block is not feature-gated and
/// every item in it is, so compiling it under `alloc-decommit`-off configs
/// would only produce unused-import warnings — an intrinsic gate, same
/// discipline as `platform::numa`.
#[cfg(feature = "alloc-decommit")]
pub(super) mod alloc_core_small_pool;
/// Owner-only retirement of terminal Small sidecar records.
pub(super) mod alloc_core_small_reclaim;
// Task #388 (P336): mechanical-split home of the refill loop
// (`refill_class_bump_impl`, moved verbatim from
// `alloc_core_small_magazine.rs`) plus the cfg(carve-first) tagged refill
// wrappers. Feature-independent content: no cfg on the declaration.
// Post-#420 structure-limit cleanup: the FILE now lives here in `small/`
// (the parent `alloc_core/` directory was over the 7-entries-per-src-directory
// limit); the `#[path]` keeps the module path
// `alloc_core::small::alloc_core_small_refill_impl` (and thus
// every item path / codegen) exactly as before the move. A second
// structure-limit pass (the merge with the idle-release feature made `small/`
// 8 entries) moved this file and `reserved_small_segment.rs` into the
// `alloc_core_small_aux/` subdirectory, again through `#[path]`.
#[path = "alloc_core_small_aux/alloc_core_small_refill_impl.rs"]
pub(super) mod alloc_core_small_refill_impl;
/// `small-lane-batch`: grouped free-list links.
#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
#[path = "alloc_core_small_aux/free_group.rs"]
pub(super) mod free_group;
/// `hardened`: the free-list node checks of the pop and drain paths.
#[cfg(feature = "hardened")]
#[path = "alloc_core_small_aux/free_list_checks.rs"]
mod free_list_checks;
/// The small-pool half of `peak-retention`, and the reclaim of retained memory
/// when the OS refuses a reservation.
#[cfg(feature = "alloc-decommit")]
#[path = "alloc_core_small_aux/peak_pool.rs"]
mod peak_pool;
/// `small-lane-batch`: the write-prefetch hint.
#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
#[path = "alloc_core_small_aux/prefetch_for_write.rs"]
pub(super) mod prefetch_for_write;
/// RAD-5 (plan Phase 5-E4), verdict GO — the typed, non-forgeable,
/// move-consumed handle for the `dbg_decomp_reserve_and_keep`/
/// `dbg_decomp_release` measurement hook pair.
///
/// `pub` (not `pub(crate)`) for the root's `pub use` (E0365); the module's
/// own items keep their gates, and the root re-export carries the original
/// `all(alloc-decommit, bench-internals)` cfg.
#[path = "alloc_core_small_aux/reserved_small_segment.rs"]
pub mod reserved_small_segment;
