//! Internal compatibility imports for the registry implementation.

#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub(crate) use sefer_alloc_core::alloc_core::policy;
#[cfg(any(feature = "fastbin", feature = "medium-classes"))]
pub(crate) use sefer_alloc_core::alloc_core::OwnedBlock;
// P623 (task #544): mandatory explicit cached-payload decommit choice
// (`claim_lease` / `HeapCore::new` require it in every alloc-core build).
#[cfg(feature = "alloc-core")]
pub(crate) use sefer_alloc_core::alloc_core::CachedPayloadDecommit;
// `alloc-core` (NOT `alloc-decommit`): the ungated Large arms of
// `HeapCore::alloc_zeroed` (`alloc/hot.rs`) and `free/realloc.rs` reference
// this type whenever `heap_core` compiles, which is any `alloc-core`
// build (including `alloc-global` WITHOUT `alloc-decommit`). The type is
// internal and ungated in `sefer-policy`; no user-facing reexport.
#[cfg(all(
    feature = "dense-large-huge",
    feature = "bench-internals",
    feature = "internals"
))]
pub(crate) use sefer_alloc_core::alloc_core::dense_large_gate_stats;
#[cfg(all(feature = "alloc-decommit", feature = "fastbin"))]
pub(crate) use sefer_alloc_core::alloc_core::large_cache_config;
#[cfg(feature = "alloc-decommit")]
pub(crate) use sefer_alloc_core::alloc_core::LargeCacheConfig;
#[cfg(all(
    feature = "large-region",
    feature = "bench-internals",
    feature = "internals"
))]
pub(crate) use sefer_alloc_core::alloc_core::LargeRegionStats;
#[cfg(feature = "alloc-core")]
pub(crate) use sefer_alloc_core::alloc_core::ReservationOrigin;
#[cfg(feature = "alloc-stats")]
pub(crate) use sefer_alloc_core::alloc_core::LARGE_ZERO_PASS_CALLS;
#[cfg(all(
    feature = "fastbin",
    any(feature = "internals", feature = "bench-internals")
))]
pub(crate) use sefer_alloc_core::alloc_core::LOCAL_REJECT_FREES;
#[cfg(feature = "internals")]
pub(crate) use sefer_alloc_core::alloc_core::MEDIUM_PROMOTION_REACHABLE;
#[cfg(all(feature = "alloc-stats", feature = "virgin-zero-skip"))]
pub(crate) use sefer_alloc_core::alloc_core::SMALL_ZERO_PASS_CALLS;
pub(crate) use sefer_alloc_core::alloc_core::{
    fatal, segment_header, size_classes, AllocCore, FOREIGN_OR_UNROUTABLE_FREES,
};
pub(crate) use sefer_alloc_core::alloc_core::{
    medium_promotion_reachable, medium_promotion_unreachable,
};
// Task #388 (P336): carve-first Stage-0 outcome type, reachable only under
// the feature (pre-#388 builds do not compile this import).
#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
pub(crate) use sefer_alloc_core::alloc_core::prefetch_for_write;
#[cfg(feature = "carve-first")]
pub(crate) use sefer_alloc_core::alloc_core::CarveFirstOutcome;
#[cfg(any(
    all(
        feature = "fastbin",
        any(feature = "virgin-zero-skip", feature = "carve-first")
    ),
    all(feature = "small-lane-batch", not(feature = "hardened"))
))]
pub(crate) use sefer_alloc_core::alloc_core::VirginMask;
pub use sefer_alloc_core::alloc_core::{record_exit_lock_giveup, segment_route};
#[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
pub(crate) use sefer_alloc_core::alloc_core::{ReservedSmallSegment, SegmentStateReconciliation};
#[cfg(feature = "bench-internals")]
pub(crate) use sefer_alloc_core::alloc_core::{
    B4_FOREIGN_PUBLISH_OK, BACKGROUND_INGRESS_STEP_CALLS, XNULL_NULL_TAIL_GUARD,
};
pub(crate) use sefer_platform::os;
pub(crate) use sefer_segment::segment::bitmap::state_byte;
#[cfg(all(
    feature = "bench-internals",
    any(
        feature = "internals",
        r18_sidecar_scan_bench,
        r19_sidecar_summary_oracle
    )
))]
pub(crate) use sefer_segment::segment::remote_bitmap;
medium_promotion_reachable! {
    #[cfg(feature = "bench-internals")]
    pub(crate) use sefer_alloc_core::alloc_core::{
        promotion_byte_bucket, PROMOTION_BYTES_HIST, PROMOTION_BYTES_MAX, PROMOTION_BYTES_MIN,
        PROMOTION_BYTES_SUM, PROMOTION_COUNT,
    };
}

// Task #366: realloc observability increment helpers, for the entry-point,
// move-leg and promotion bump sites in `registry/heap_core/free/realloc.rs`;
// the statics themselves are read only through the root crate's accessor, so
// only the helpers are imported here (the entry-point helper counts the
// API-level attempt; the move-leg helper classifies dest Small/Large and
// accumulates copied bytes; the promotion site uses the same move-leg
// helper).
#[cfg(feature = "bench-internals")]
pub(crate) use sefer_alloc_core::alloc_core::{note_realloc_call, note_realloc_move};
