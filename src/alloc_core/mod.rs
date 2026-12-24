//! Phase 8 — the segment substrate + self-hosted metadata (the Membrane
//! Inversion), behind the `alloc-core` feature.
//!
//! P2.2: the implementation moved wholesale to the `sefer-alloc-core` crate
//! (`crates/core/sefer-alloc-core/src/alloc_core`); module tree, file names
//! and `crate::alloc_core::…` paths inside that crate are unchanged. This
//! file is the root conduit: re-exports only, no logic (per the
//! one-export-per-file rule).
//!
//! Visibility parity is preserved exactly: the previously-`pub` names are
//! re-exported `pub` (with their original `#[doc(hidden)]`/`#[cfg]`
//! attributes), and every previously-`pub(crate)` name is re-exported
//! `pub(crate)` — never widened to the root's public surface. The raw-pointer
//! seams (`alloc_core::platform::{node,sidecar}` and `os`'s raw-pointer
//! wrappers) are deliberately NOT re-exported here: root call sites use the
// canonical `sefer-segment` `RootNode` and `sefer-platform` surfaces directly.
//! Cross-crate names the new crate still keeps private (e.g.
//! `alloc_core::alloc_core::counters`, `large::large_cache_extended`,
//! `node::Node`) resolve when the P2.2 visibility pass retargets those call
//! sites.

// ── previously-public surface (public paths preserved with `internals`) ──
#[cfg(feature = "alloc-core")]
#[cfg(all(feature = "alloc-decommit", feature = "internals"))]
pub use sefer_alloc_core::alloc_core::large_cache_config;
#[cfg(feature = "alloc-core")]
#[cfg(feature = "alloc-decommit")]
pub use sefer_alloc_core::alloc_core::large_cache_config::LargeCacheConfig;
#[cfg(feature = "alloc-core")]
#[cfg(all(feature = "alloc-decommit", feature = "internals"))]
pub use sefer_alloc_core::alloc_core::large_cache_mode;
#[cfg(feature = "alloc-core")]
#[cfg(feature = "alloc-decommit")]
pub use sefer_alloc_core::alloc_core::large_cache_mode::LargeCacheMode;
// P623 (task #544): mandatory explicit cached-payload decommit choice,
// ungated on `alloc-decommit` (the type exists in every configuration).
// The module re-export is unused inside the facade crate (only the `CachedPayloadDecommit` type re-export below is named); mirrors the `policy` re-export's narrow allow discipline.
#[cfg(feature = "alloc-core")]
#[allow(unused_imports)]
pub use sefer_alloc_core::alloc_core::cached_payload_decommit;
#[cfg(all(feature = "large-region", feature = "internals"))]
#[doc(hidden)]
pub use sefer_alloc_core::alloc_core::dense_large_route;
#[cfg(all(feature = "large-region", feature = "internals"))]
#[doc(hidden)]
pub use sefer_alloc_core::alloc_core::large::region::RunMap;
#[cfg(feature = "alloc-core")]
#[cfg(feature = "alloc-decommit")]
// The bare `policy` module re-export has no consumers under `numa-aware`: the
// only in-crate uses of the `alloc_core::policy::...` path are
// `global/sefer_alloc/diag.rs` (`thp_tuple_conflicts`, gated
// `alloc-decommit` + `not(numa-aware)`) and `global/sefer_alloc/core.rs`
// (`ThpPolicyRuntime::set`/`snapshot`, absent under `numa-aware` — the whole
// fresh-Large advice mechanism is excluded there, same predicate as the
// `HugePagePolicy` re-export below). Individual items keep the module used in
// every other configuration via their own re-exports; the only configuration
// where nothing resolves through this name is `large-cache-idle-release` +
// `numa-aware`, so in the `pub(crate)` (non-`internals`) module that exact
// build row trips `unused_imports` under `-D warnings` — suppressed with a
// narrow `cfg_attr` while the re-export itself keeps its original
// unconditional (`alloc-core` + `alloc-decommit`) gating.
#[cfg(feature = "alloc-core")]
#[cfg(feature = "alloc-decommit")]
#[allow(unused_imports)] // most of its users are optional
pub use sefer_alloc_core::alloc_core::policy;
#[cfg(feature = "alloc-core")]
#[cfg(feature = "alloc-decommit")]
pub use sefer_alloc_core::alloc_core::policy::large_thp::{
    LargeThpCurve, LargeThpGradient, LargeThpMode,
};
#[cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals"
))]
pub use sefer_alloc_core::alloc_core::policy::large_thp::{
    LargeThpEstimator, LargeThpRequestGroup, LargeThpShare,
};
#[cfg(feature = "alloc-core")]
#[cfg(feature = "alloc-decommit")]
pub use sefer_alloc_core::alloc_core::policy::large_thp_runtime::ThpTuple;
#[cfg(feature = "alloc-core")]
#[cfg(feature = "alloc-decommit")]
pub use sefer_alloc_core::alloc_core::policy::large_thp_runtime::{ThpExtent, ThpOrigins};
#[cfg(feature = "alloc-core")]
pub use sefer_alloc_core::alloc_core::CachedPayloadDecommit;
#[cfg(all(feature = "large-region", feature = "internals"))]
pub use sefer_alloc_core::alloc_core::LargeRegionStats;
#[cfg(all(feature = "dense-large-huge", feature = "internals"))]
#[doc(hidden)]
pub use sefer_alloc_core::alloc_core::{dense_large_gate, dense_large_gate_stats};
#[cfg(feature = "large-region")]
pub use sefer_alloc_core::alloc_core::{LargeRegionConfig, LargeRegionMode, ResolvedLargeRegion};
// Task #343 Stage B v1: runtime huge-page policy value types; the setter /
// getter on `SeferAlloc` additionally gate on `alloc-global`.
#[cfg(feature = "alloc-core")]
#[cfg(feature = "alloc-decommit")]
pub use sefer_alloc_core::alloc_core::policy::large_thp_runtime::{
    HugePagePolicy, HugePagePolicyError, HugePagePolicySnapshot,
};
#[cfg(feature = "alloc-core")]
#[cfg(feature = "alloc-decommit")]
pub use sefer_alloc_core::alloc_core::policy::{LargeCachePolicy, Profile, SmallPoolPolicy};
#[cfg(feature = "alloc-core")]
#[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
pub use sefer_alloc_core::alloc_core::reserved_small_segment::ReservedSmallSegment;
#[cfg(feature = "alloc-core")]
#[cfg(feature = "internals")]
#[doc(hidden)]
pub use sefer_alloc_core::alloc_core::segment_header;
#[cfg(feature = "alloc-core")]
#[cfg(feature = "alloc-global")]
#[doc(hidden)]
pub use sefer_alloc_core::alloc_core::segment_route;
#[cfg(feature = "alloc-core")]
#[cfg(all(feature = "alloc-decommit", feature = "internals"))]
pub use sefer_alloc_core::alloc_core::small_segment_pool_config;
#[cfg(feature = "alloc-core")]
#[cfg(feature = "alloc-decommit")]
pub use sefer_alloc_core::alloc_core::small_segment_pool_config::SmallSegmentPoolConfig;
// Without `internals` the root `AllocCore` is the thin type: the engine's
// other methods are workspace plumbing, not API.
#[cfg(all(feature = "alloc-core", not(feature = "internals")))]
mod public_alloc_core;
#[cfg(all(feature = "alloc-core", not(feature = "internals")))]
pub use public_alloc_core::AllocCore;
#[cfg(all(feature = "alloc-core", feature = "internals"))]
pub use sefer_alloc_core::alloc_core::AllocCore;
#[cfg(feature = "alloc-core")]
#[cfg(all(feature = "alloc-global", feature = "internals"))]
#[doc(hidden)]
pub use sefer_alloc_core::alloc_core::LargeReservationState;
#[cfg(feature = "alloc-core")]
pub use sefer_alloc_core::alloc_core::SegmentLayout;
#[cfg(feature = "alloc-core")]
#[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
pub use sefer_alloc_core::alloc_core::{SegmentStateAccount, SegmentStateReconciliation};
// P2.2: public module-path parity — the module itself was `pub` pre-move.
#[cfg(feature = "alloc-core")]
#[cfg(feature = "numa-aware")]
// Sole consumer of this `#[doc(hidden)]` facade re-export is the
// `internals`-gated `tests/numa_seam.rs`; a `numa-aware`-without-`internals`
// lib build never reads it. The public path is preserved unchanged; the
// scoped allow follows the R6-T16 per-element discipline.
#[cfg_attr(not(feature = "internals"), allow(unused_imports))]
#[doc(hidden)]
pub use sefer_alloc_core::alloc_core::numa;
#[cfg(feature = "alloc-core")]
#[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
pub use sefer_alloc_core::alloc_core::reserved_small_segment;
#[cfg(feature = "alloc-core")]
#[cfg(feature = "internals")]
#[doc(hidden)]
pub use sefer_alloc_core::alloc_core::SegmentHashHarness;
#[cfg(feature = "alloc-core")]
#[cfg(feature = "internals")]
pub use sefer_alloc_core::alloc_core::{dbg_sidecar_reservation_stats, SidecarReservationStats};

// ── restricted surface (unchanged `pub(crate)`, same cfg gates) ──
#[cfg(feature = "alloc-core")]
#[cfg(feature = "alloc-global")]
pub(crate) use sefer_alloc_core::alloc_core::fatal;
#[cfg(feature = "alloc-global")]
pub(crate) use sefer_alloc_core::alloc_core::LARGE_REMOTE_RETIREMENTS;
#[cfg(feature = "alloc-core")]
#[cfg(all(feature = "alloc-global", feature = "bench-internals"))]
pub(crate) use sefer_alloc_core::alloc_core::{
    B4_CURSOR_HITS, B4_CURSOR_MISSES, B4_DIRECTORY_LOOKUPS, B4_FIND_SEGMENT_CALLS,
    B4_FOREIGN_PUBLISH_OK, B4_SCAN_CALLS, B4_SCAN_WORDS, B4_SHARD_LOCK_SPINS, B4_SHARD_LOCK_YIELDS,
    B4_U31_DEFERRED_SCANS, B4_U31_DISCOVERY_SCANS, B4_U31_SCAN_HOLDERS_BASE,
    B4_U31_SCAN_NO_PENDING, B4_U31_SCAN_SEGMENTS,
};
// Task #371: P371 slow-path diagnostic event counters for
// `SeferAlloc::dbg_slow_path_counters`; not stable public API.
#[cfg(feature = "alloc-core")]
#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "bench-internals"
))]
pub(crate) use sefer_alloc_core::alloc_core::{
    BACKGROUND_INGRESS_STEP_CALLS, SIDECAR_INGRESS_DRAIN_CALLS, SIDECAR_INGRESS_RECORDS_CONSUMED,
};
#[cfg(feature = "alloc-core")]
#[cfg(all(feature = "alloc-global", feature = "bench-internals"))]
pub(crate) use sefer_alloc_core::alloc_core::{
    P371_CURSOR_HIT_ALLOC_COMPLETED, P371_CURSOR_HIT_FOLLOWED_BY_DISCOVERY,
    P371_CURSOR_HIT_REFILL_COMPLETED, P371_CURSOR_MISS_SCALAR_ERROR_PROPAGATED,
    P371_CURSOR_MISS_SHORT_REFILL, P371_CURSOR_MISS_THEN_DISCOVERY_MAGAZINE,
    P371_CURSOR_MISS_THEN_DISCOVERY_SCALAR, P371_FIND_IMPL_FORCED_RESCUE_CALLS,
    P371_NO_CURSOR_THEN_DISCOVERY_MAGAZINE, P371_NO_CURSOR_THEN_DISCOVERY_SCALAR,
};

// Task #366: realloc observability statics + increment helpers for the
// realloc entry points (`HeapCore::realloc`, `AllocCore::realloc`, the
// `exact-object-proto` root bypass) and its accessor
// (`sefer_alloc::SeferAlloc::dbg_realloc_counters`); not stable public API.
#[cfg(feature = "alloc-core")]
#[cfg(all(feature = "alloc-global", feature = "bench-internals"))]
pub(crate) use sefer_alloc_core::alloc_core::{
    REALLOC_CALLS, REALLOC_INPLACE_OK, REALLOC_MOVE_BYTES, REALLOC_MOVE_DEST_LARGE_ALLOC,
    REALLOC_MOVE_DEST_LARGE_REALLOC_MOVE, REALLOC_MOVE_DEST_SMALL, REALLOC_MOVE_ORIGIN_ALLOC,
    REALLOC_MOVE_ORIGIN_REALLOC_MOVE,
};
// The proto move's helper has exactly one caller — the `exact-object-proto`
// narrow realloc path in `global_alloc.rs` — so gate it on that feature to
// avoid an unused import under every other cfg combination. Task #392: the
// helper classifies the destination (Large under the allocator's normal
// size-class predicate ⇔ Alloc-origin slot, otherwise Small) instead of
// counting every proto move as Large unconditionally.
// Task #392: the `exact-object-proto` narrow-realloc bypass in
// `global_alloc.rs` reaches neither `HeapCore::realloc` nor
// `AllocCore::realloc` (which own the general `note_realloc_call` bumps), so
// it counts the attempt itself — gate the re-export on the same features as
// that call site to avoid an unused import under every other cfg combination.
#[cfg(all(feature = "exact-object-proto", feature = "bench-internals"))]
pub(crate) use sefer_alloc_core::alloc_core::note_realloc_call;
#[cfg(all(feature = "exact-object-proto", feature = "bench-internals"))]
pub(crate) use sefer_alloc_core::alloc_core::note_realloc_move_alloc_dest;
