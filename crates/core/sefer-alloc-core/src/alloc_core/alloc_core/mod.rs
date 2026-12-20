//! [`AllocCore`] — the single-threaded allocator over the self-hosted segment
//! substrate (Phase 8, `alloc-core` feature).
//!
//! This is the **Cartographer** of the segment substrate: all placement logic
//! (which size class, which page, free-list pop/push, large/huge routing) is
//! **pure safe integer arithmetic** over segment-relative offsets and
//! size-class indices. Every raw memory touch is delegated to the [`node`](crate::alloc_core::platform::node)
//! seam; every OS reservation to the [`os`](crate::alloc_core::platform::os) seam. `AllocCore` itself
//! contains NO `unsafe` and NO `Vec`/`Box`/`HashSet`/`std::alloc` — the alloc
//! path is therefore **reentrancy-free (M5)**: it cannot recurse into the
//! global allocator because it allocates no metadata through it.
//!
//! ## API
//!
//! - [`AllocCore::new`] — bootstrap the primordial segment (the ONLY place
//!   that hand-carves self-hosted metadata; see `bootstrap`).
//! - [`alloc`](AllocCore::alloc) / [`dealloc`](AllocCore::dealloc) /
//!   [`realloc`](AllocCore::realloc) / [`alloc_zeroed`](AllocCore::alloc_zeroed)
//!   — the single-threaded allocator entry points. `alloc`/`alloc_zeroed`
//!   are **safe** `pub fn`s; `dealloc`/`realloc` are **`unsafe fn`s** (R6-MS-1/2)
//!   carrying a `# Safety` contract that mirrors `GlobalAlloc`'s — a
//!   well-behaved caller passes a valid prior pointer/layout (see the current
//!   method's `# Safety` contract).
//!   The crate's former posture was a safe `pub fn` with a defensive **M2
//!   contract at runtime** (a foreign or already-freed pointer degraded to a
//!   no-op); that was reversed after the round5 `memory_safety_review` produced
//!   concrete safe-Rust counterexamples proving the defensive checks
//!   insufficient — see [`dealloc`](AllocCore::dealloc)'s `# Safety` section
//!   for the full rationale and exploit catalogue, and `CHANGELOG.md`
//!   (R6-MS-1/2) for the migration. The M2 defensive paths are RETAINED as
//!   defence-in-depth. None of the entry points panic or recurse.
//!
//! ## Single-threaded
//!
//! `AllocCore` is deliberately NEITHER `Send` NOR `Sync` (raw pointers, no
//! `unsafe impl` of either). In `production` the `AllocCore` inside a registry
//! slot stays in place, but ownership can transfer to a later claimant via the
//! slot's ordered lease protocol; soundness does not depend on `Send`.

mod alloc_core_core_diag;

#[path = "lifecycle_parts/bootstrap.rs"]
mod bootstrap;

/// Group module: the always-compiled bench/diagnostic statics
/// (`DECOMMIT_CALLS`, the decay/Tier-1 routing oracles, the zero-pass and
/// realloc/promotion counters, `FOREIGN_OR_UNROUTABLE_FREES`),
/// `promotion_byte_bucket`, and the `LargeCacheHitCounter` alias.
// P2.2: `#[doc(hidden)] pub` so the root registry bump sites reach the
// individual `pub static` counters cross-crate through the
// `sefer_alloc::alloc_core` conduit (not stable public API); the statics'
// definitions are unchanged.
#[doc(hidden)]
pub mod counters;

/// P422 structure-limit fix (pure move of `counters.rs` over the
/// `verify-structure-limits` 1000-line budget): the two task-#391 IdleRelease
/// diagnostic statics, mechanically split into their own module (under
/// `lifecycle_parts/`, matching the existing `bootstrap`/`lifecycle`
/// convention — the parent directory is at the 7-entry cap). Re-exported
/// at the pre-split path below so all consumers are unchanged.
#[cfg(all(
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
#[path = "lifecycle_parts/idle_release_counters.rs"]
mod idle_release_counters;

/// P619 structure-limit fix (pure move of the B4 block out of
/// `counters.rs`): the parent directory is at the 7-entry cap, so these
/// statics live under `lifecycle_parts/` and are re-exported through
/// `counters` at the pre-split path.
#[path = "lifecycle_parts/b4_counters.rs"]
mod b4_counters;
#[cfg(feature = "alloc-global")]
#[doc(hidden)]
pub use counters::LARGE_REMOTE_RETIREMENTS;
// P422/task #391: IdleRelease bench-internals path-activation/conflict
// counters, mirrored here at the pre-split path (same shape as
// `LARGE_REMOTE_RETIREMENTS` above) so the idle module (a sibling subtree)
// can import them; cfg-matched to the statics' own predicate.
// P422 structure-limit fix: the definitions now live in
// `idle_release_counters.rs` (pure move out of `counters.rs`).
#[cfg(all(
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub(in crate::alloc_core) use idle_release_counters::{
    LARGE_CACHE_IDLE_INTERVAL_ZERO_CONFLICTS, LARGE_CACHE_IDLE_RELEASES,
};

/// M-C oracle (Ph4c, receipt open question M-C) numeric observers of the
/// strict trim-path sidecar ingress drain — see `sidecar_drain.rs` and
/// `SeferAlloc::dbg_sidecar_ingress_stats`. Not public API; never read by
/// production logic.
#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "bench-internals"
))]
#[doc(hidden)]
pub use sidecar_drain::{
    BACKGROUND_INGRESS_STEP_CALLS, SIDECAR_INGRESS_DRAIN_CALLS, SIDECAR_INGRESS_RECORDS_CONSUMED,
};

/// Shared Small-drain finalization result and the discovery drain's U31
/// bench observer, re-exported for `alloc_core::small`'s discovery drain
/// (see `sidecar_drain.rs`; `DiscoverySummaryObserver` stays private to
/// `sidecar_drain` — its only external consumer, the discovery scan, now
/// uses the wrapping `U31NoPendingObserver`).
#[cfg(all(feature = "alloc-global", feature = "alloc-xthread"))]
pub(crate) use sidecar_drain::{DrainEnd, U31NoPendingObserver};

/// Group module: object lifecycle — construction config resolution, bootstrap
/// invocation, and teardown.
#[path = "lifecycle_parts/lifecycle.rs"]
mod lifecycle;

#[cfg(all(feature = "alloc-global", feature = "alloc-xthread"))]
mod sidecar_drain;

#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "internals",
    feature = "bench-internals"
))]
#[path = "lifecycle_parts/sidecar_test_hooks.rs"]
#[doc(hidden)]
mod sidecar_test_hooks;

/// Group module: the GlobalAlloc-face entry points (`alloc`, `alloc_zeroed`,
/// `dealloc`, `realloc`) and the in-place realloc fast-path family.
mod mem;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub(crate) use mem::advise_fresh_large;
// Task #427 (P481, Handle A, correction): the prefault seam lives in its own
// module under `mem::large_control` and is called from the fresh-reservation
// path AFTER `advise_fresh_large(...)`, while the `Segment` is alive.
#[cfg(feature = "alloc-decommit")]
pub(crate) use mem::decommit_cached_large_payload;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub(crate) use mem::observe_large_control;
#[cfg(all(
    feature = "alloc-decommit",
    not(feature = "numa-aware"),
    feature = "large-dense-levers"
))]
pub(crate) use mem::prefault_fresh_large;
pub(crate) use mem::release_large_mapping;
// R6-T16: consumed by the fastbin-gated own-free/realloc paths and the
// `medium-classes` promotion path via the `alloc_core::OwnedBlock` re-export.
#[cfg(all(
    feature = "alloc-global",
    any(feature = "fastbin", feature = "medium-classes")
))]
#[cfg_attr(not(feature = "fastbin"), allow(unused_imports))]
#[doc(hidden)]
pub use mem::OwnedBlock;

/// Group module: NUMA-node caching, the registry-walk/membership accessors
/// (`segment_bases`/`contains_base`/`small_cur`), and `(size, align)`
/// classification.
#[path = "lifecycle_parts/state.rs"]
mod state;

mod alloc_core_impl;
pub use alloc_core_impl::*;

// P2.1: header facade compatibility path for the bootstrap/header seams
