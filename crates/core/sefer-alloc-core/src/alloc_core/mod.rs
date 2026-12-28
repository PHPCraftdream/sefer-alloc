//! Phase 8 — the segment substrate + self-hosted metadata (the Membrane
//! Inversion), behind the `alloc-core` feature.
//!
//! Re-exports only — no logic lives here (per the one-export-per-file rule).
//! Tier-1 `#![allow(unsafe_code)]` seams in this tree (oxx R2-07) are
//! `platform::{os,node,sidecar}`, `large::large_cache_extended`,
//! `segment::segment_table::route_slots`, and
//! `segment::remote_bitmap::sidecar_bitmap::leaf_classes`.
//! Otherwise-safe files carry documented tier-2 `#[allow(unsafe_code)]`
//! items, including owner-side sidecar dereference. Do not
//! hand-count these — per `CLAUDE.md`'s "Active rules" unsafe-inventory
//! convention, the self-verifying, comment-proof command
//! `grep -rnE '^\s*#!?\[allow\(unsafe_code\)\]' src/alloc_core crates/core/sefer-alloc-core/src/alloc_core`
//! enumerates every tier-1 (`#!...`) and tier-2 (`#...`) site under this tree
//! AND under the root crate's `src/alloc_core` facade (the facade is
//! re-exports only, so any hit there is itself a finding); that command's
//! output, not a number quoted here, is the source of truth.
//! (`numa` was a third tier-1 seam until task #1306 removed its test-only
//! `bind_segment` unsafe fn — it is now pure safe delegation to `numa-shim`.)
//!
//! P2.2 (crates/core/sefer-alloc-core): this module moved wholesale from the
//! root crate. Every name and `#[cfg]` gate below is preserved. The subset
//! the root crate's registry/global/kani consumers reach cross-crate through
//! the `sefer_alloc::alloc_core` conduit is widened from `pub(crate)` to
//! `#[doc(hidden)] pub` at the new crate boundary; it is NOT stable public
//! API and the consuming call sites are retargeted to their canonical
//! `sefer_*` imports in the P2.2 visibility pass.

// The file `alloc_core.rs` carries the same name as this module per the
// crate's one-export-per-file convention; silence clippy's module_inception.
// `pub` + doc(hidden): root consumers reach `alloc_core::alloc_core::counters`
// through the cross-crate conduit.
#[allow(clippy::module_inception)]
#[doc(hidden)]
pub mod alloc_core;
/// Group module: the public const-buildable configuration types (Profile, LargeCacheConfig, LargeCacheMode, SmallSegmentPoolConfig).
/// `pub` + doc(hidden): root consumers reach `alloc_core::config::…` cross-crate.
#[doc(hidden)]
pub mod config;
/// Group module: the large/huge allocation path — `alloc_large` + slow path + reclaim, the per-shard large-cache decay/eviction cluster, the experimental `large-cache-extended` sidecar, and the per-reservation Large phase-transition state.
/// `pub` + doc(hidden): root consumers reach `alloc_core::large::…` cross-crate.
#[doc(hidden)]
pub mod large;
/// Group module: OS & platform shims (os, numa, size_classes) plus the confined raw-memory unsafe seams (node, sidecar).
/// `pub` + doc(hidden): root consumers reach `alloc_core::platform::{os,node,sidecar,numa}` cross-crate.
#[doc(hidden)]
pub mod platform;
// P660 (task #660): bench-only bounded-trim + per-heap release counters.
// Private: every item it holds is consumed as an `impl AllocCore` method or
// the `AllocCore::p660` field type; fully compiled out without the gate.
#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-decommit"
))]
mod p660_diag;
// P2.1: canonical segment/route definitions live in `sefer-segment`.
// Keep crate-internal compatibility paths as reexports only; do not compile
// the former implementation tree alongside the new crate. Production
// foreign-free ingress uses the registry's pinned `segment_route` sidecars.
pub(crate) mod segment {
    // P504: the decommit-reset state-byte clear derives its gate from
    // `StateByte::FOOTPRINT`, not from a local crate feature cfg; this
    // re-export stays available whenever decommit can compile.
    #[cfg(feature = "alloc-decommit")]
    pub(crate) use sefer_segment::segment::bitmap;
}
#[doc(hidden)]
pub use sefer_segment::segment::bitmap::state_byte;
#[cfg(all(feature = "alloc-global", feature = "bench-internals"))]
#[doc(hidden)]
pub(crate) use sefer_segment::segment::remote_bitmap;
#[cfg(feature = "alloc-segment-directory")]
pub(crate) use sefer_segment::segment::segment_directory;
#[doc(hidden)]
pub use sefer_segment::segment::segment_header;
#[cfg(feature = "alloc-core")]
pub(crate) use sefer_segment::segment::segment_layout;
#[cfg(feature = "alloc-global")]
#[doc(hidden)]
pub use sefer_segment::segment::segment_route;
pub(crate) use sefer_segment::segment::segment_table;
#[cfg(feature = "alloc-core")]
#[cfg(all(feature = "alloc-global", feature = "internals"))]
#[doc(hidden)]
pub use sefer_segment::support::reservation_state_impl::LargeReservationState;
// Task #664: safe bench hooks for the Linux slab pools (leaf_slab reserve
// counts, sidecar SpanPool reserve counter). NOT stable API.
#[cfg(all(
    feature = "alloc-global",
    feature = "bench-internals",
    feature = "internals",
    target_os = "linux"
))]
#[doc(hidden)]
pub use sefer_segment::segment_route::pool_hooks;
/// Group module: the small/medium allocation path — the small
/// alloc/dealloc/carve hot cluster, directory-accelerated segment lookup,
/// small-segment reserve, the magazine (tcache) batch ops, cross-thread
/// reclaim, small-path diagnostics, the `alloc-decommit` empty-segment pool
/// + decommit machinery, and the measurement-only `ReservedSmallSegment`
/// handle.
mod small;
// R6-T20: crate-wide single source of truth for the medium-promotion
// reachability predicate (`alloc_core/config/medium_promotion.rs`). The
// positive `#[cfg]` generator is invoked in this file below and across both
// the `alloc_core` and `registry` trees, so it is ungated; the negated
// generator and the `cfg!` const have only `alloc-global`(-`internals`)
// consumers, and an ungated `pub(crate) use` of those would be an
// unused-import error under `-D warnings` in `alloc-core`-only builds —
// hence their gates. (`pub` + doc(hidden): the root registry tree invokes
// the generator macros cross-crate through the conduit.)
#[cfg(feature = "dense-large-huge")]
#[doc(hidden)]
pub use config::dense_large_gate;
#[cfg(feature = "dense-large-huge")]
#[doc(hidden)]
pub use config::dense_large_gate_stats;
#[cfg(feature = "large-region")]
#[doc(hidden)]
pub use config::dense_large_route;
#[doc(hidden)]
pub use config::medium_promotion::medium_promotion_reachable;
#[cfg(feature = "alloc-global")]
#[doc(hidden)]
pub use config::medium_promotion::medium_promotion_unreachable;
#[cfg(all(feature = "alloc-global", feature = "internals"))]
#[doc(hidden)]
pub use config::medium_promotion::MEDIUM_PROMOTION_REACHABLE;
#[doc(hidden)]
pub use config::virgin_mask::VirginMask;
#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
#[doc(hidden)]
pub use small::prefetch_for_write::prefetch_for_write;
// The ten former flat child modules now live in two group modules — the
// `platform/` shims+seams and `config/` configuration types — and are
// re-exported here (at their original visibility/cfg/doc-hidden parity) so
// every one stays reachable at its existing `alloc_core::<name>` module path.
/// The one sanctioned process terminator (`fatal(msg)`), reachable crate-wide (R6-T15).
#[doc(hidden)]
pub use platform::fatal;
#[doc(hidden)]
pub use platform::node;
#[cfg(feature = "numa-aware")]
#[doc(hidden)]
pub use platform::numa;
#[doc(hidden)]
pub use platform::os;
/// R2-12: process-wide owner-sidecar reservation/release accounting — the
/// sidecar-leak-fix acceptance oracle (`platform::sidecar_stats`). Test-only
/// surface in the same `#[doc(hidden)]` spirit as the rest of this module's
/// internal reexports: NOT stable public API.
#[cfg(feature = "internals")]
pub use platform::sidecar_stats::{dbg_sidecar_reservation_stats, SidecarReservationStats};
// `allow(unused_imports)`: a `pub(crate) mod` declaration (this file's
// pre-reorg form) is exempt from the unused-imports lint, but the equivalent
// module re-export is not — and sidecar's only consumers
// (`os.rs`'s directory-sidecar reservation, `large_cache_extended.rs`) are
// both feature-gated, so under plain `alloc-core` the name would otherwise
// warn. Same allow-with-explanation discipline as the `internals`-off
// `mod alloc_core` declaration in `lib.rs`.
#[allow(unused_imports)]
pub(crate) use platform::sidecar;
#[doc(hidden)]
pub use platform::size_classes;
#[cfg(feature = "alloc-global")]
#[doc(hidden)]
pub use sefer_platform::record_exit_lock_giveup::record_exit_lock_giveup;
// The former flat small-path child modules now live in the `small/` group
// module and are re-exported here (at their original visibility/cfg parity)
// so every one stays reachable at its existing `alloc_core::<name>` module
// path. `allow(unused_imports)` on the private ones: a `mod` declaration
// (their pre-reorg form) is exempt from the unused-imports lint, but the
// equivalent module re-export is not — these siblings' ITEMS are consumed as
// `impl AllocCore` methods (or, for `alloc_core_small`, only under the
// lazy-commit features; for `alloc_core_small_pool`, via the
// `bench-internals`-gated snapshot-type re-export below), never via these
// module names, so the names would otherwise warn in several feature
// configs. Same allow-with-explanation discipline as `platform::sidecar`.
#[allow(unused_imports)]
use small::alloc_core_small;
#[allow(unused_imports)]
use small::alloc_core_small_diag;
#[allow(unused_imports)]
use small::alloc_core_small_magazine;
#[cfg(feature = "alloc-decommit")]
#[allow(unused_imports)]
use small::alloc_core_small_pool;
#[allow(unused_imports)]
use small::alloc_core_small_reclaim;
#[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
pub use small::reserved_small_segment;
// The four former flat large-path child modules now live in the `large/`
// group module and are re-exported here (at their original visibility/cfg/
// doc-hidden parity) so every one stays reachable at its existing
// `alloc_core::<name>` module path.
// `allow(unused_imports)`: a `mod` declaration (this file's pre-reorg form)
// is exempt from the unused-imports lint, but the equivalent module
// re-export is not — nothing in-crate references the module by name (its
// items are consumed as `impl AllocCore` methods), so under `internals`
// (where this module is not part of the crate's public surface) the name
// would otherwise warn. Same allow-with-explanation discipline as
// `small::alloc_core_small`.
// P623 (task #544): mandatory explicit cached-payload decommit choice
// (ungated; required by `AllocCore::new` / `new_with_owner` without
// `alloc-decommit` as well).
pub use config::cached_payload_decommit;
#[cfg(feature = "alloc-decommit")]
pub use config::large_cache_config;
#[cfg(feature = "alloc-decommit")]
pub use config::large_cache_mode;
// `alloc-core` (NOT `alloc-decommit`): `alloc_large` exists whenever
// `alloc-core` does, and its ungated Large arms (`mem_impl.rs`,
// `alloc_core_large.rs`, the registry's `HeapCore::alloc_zeroed`) thread a
// `ReservationOrigin` through the `alloc_core::policy::large_thp_runtime`
// path — so that path must stay reachable under plain `alloc-core`
// (including `alloc-global` WITHOUT `alloc-decommit`).
#[cfg(feature = "alloc-core")]
pub use config::policy;
#[cfg(feature = "alloc-decommit")]
pub use config::small_segment_pool_config;
#[allow(unused_imports)]
use large::alloc_core_large;
#[cfg(feature = "alloc-decommit")]
#[allow(unused_imports)]
use large::alloc_core_large_cache;
#[cfg(feature = "large-cache-extended")]
pub(crate) use large::large_cache_extended;

pub use alloc_core::AllocCore;
// R6-T16: consumed by the fastbin-gated own-free/realloc paths (`fastbin`
// implies `alloc-global`) and by the medium promotion path in `realloc.rs`,
// which `medium-classes` compiles without `fastbin`.
#[cfg(all(
    feature = "alloc-global",
    any(feature = "fastbin", feature = "medium-classes")
))]
#[cfg_attr(not(feature = "fastbin"), allow(unused_imports))]
#[doc(hidden)]
pub use alloc_core::OwnedBlock;
/// The dropped-free counter, re-exported crate-wide so
/// `HeapCore::publish_foreign` can bump it (like
/// [`crate::alloc_core::alloc_core::counters::LARGE_ZERO_PASS_CALLS`]). Not public API; read via
/// `AllocCore::foreign_or_unroutable_frees`.
#[cfg(any(feature = "alloc-global", feature = "alloc-stats"))]
#[doc(hidden)]
pub use alloc_core::FOREIGN_OR_UNROUTABLE_FREES;
#[cfg(feature = "alloc-global")]
#[doc(hidden)]
pub use alloc_core::LARGE_REMOTE_RETIREMENTS;
/// R9-1 test seam (task #221 follow-up): the process-wide Large-path explicit
/// zero-pass counter, re-exported crate-wide so `HeapCore::alloc_zeroed`
/// (registry) can bump the SAME counter `AllocCore::alloc_zeroed` bumps. Read
/// via `AllocCore::dbg_large_zero_pass_count`. Not public API. Gated on
/// `alloc-stats`: the only consumer is the registry-side increment site, which
/// is itself `alloc-stats`-gated; the static itself stays always-compiled (the
/// `AllocCore::dbg_large_zero_pass_count` accessor reads it via the direct
/// module path and must remain available regardless of feature set).
#[cfg(feature = "alloc-stats")]
#[doc(hidden)]
pub use alloc_core::LARGE_ZERO_PASS_CALLS;
/// R6-T55: the local-reject counter, re-exported crate-wide so the
/// `dealloc_large_at_base` reject branch and the `small_free_guard` consumers
/// can bump it (same pattern as `FOREIGN_OR_UNROUTABLE_FREES` above). Read via
/// `AllocCore::dbg_local_reject_frees`. Not public API; the increment sites
/// are `internals`/`bench-internals`-gated, so the re-export carries the same
/// predicate.
#[cfg(any(feature = "internals", feature = "bench-internals"))]
#[doc(hidden)]
pub use alloc_core::LOCAL_REJECT_FREES;
/// R12-10 (task #261, `virgin-zero-skip`) test seam: the process-wide
/// Small-path explicit zero-pass counter, re-exported crate-wide so
/// `HeapCore::alloc_zeroed` (registry) can bump the SAME counter
/// `AllocCore::alloc_zeroed` bumps. Read via
/// `AllocCore::dbg_small_zero_pass_count`. Not public API. Mirrors
/// [`LARGE_ZERO_PASS_CALLS`]'s identical re-export discipline, gated on
/// BOTH `alloc-stats` AND `virgin-zero-skip` — unlike the Large counter, the
/// only consumer (the registry-side increment site in
/// `HeapCore::alloc_zeroed`) is nested inside a `virgin-zero-skip`-gated
/// block first and `alloc-stats`-gated second, so `alloc-stats` alone
/// (without `virgin-zero-skip`) has no consumer of this re-export — gating
/// on both avoids an "unused import" warning in that combination. The
/// static itself stays always-compiled.
#[cfg(all(feature = "alloc-stats", feature = "virgin-zero-skip"))]
#[doc(hidden)]
pub use alloc_core::SMALL_ZERO_PASS_CALLS;
/// B4-M (P1-2): X-null tail-guard counter, re-exported crate-wide for its
/// increment site in `registry` (the S1 counters stay internal to
/// `alloc_core`, reached via `alloc_core::alloc_core::`).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use alloc_core::XNULL_NULL_TAIL_GUARD;
/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): slow-path observer
/// counters, re-exported crate-wide for their increment sites and
/// `SeferAlloc::dbg_b4_collapse_counters`.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use alloc_core::{
    B4_CURSOR_HITS, B4_CURSOR_MISSES, B4_DIRECTORY_LOOKUPS, B4_FIND_SEGMENT_CALLS,
    B4_FOREIGN_PUBLISH_OK, B4_SCAN_CALLS, B4_SCAN_WORDS, B4_SHARD_LOCK_SPINS, B4_SHARD_LOCK_YIELDS,
    B4_U31_DEFERRED_SCANS, B4_U31_DISCOVERY_SCANS, B4_U31_SCAN_HOLDERS_BASE,
    B4_U31_SCAN_NO_PENDING, B4_U31_SCAN_SEGMENTS,
};
/// P371 slow-path diagnostic event counters (P395 §5.1), re-exported for
/// their increment sites and `SeferAlloc::dbg_slow_path_counters`.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use alloc_core::{
    P371_CURSOR_HIT_ALLOC_COMPLETED, P371_CURSOR_HIT_FOLLOWED_BY_DISCOVERY,
    P371_CURSOR_HIT_REFILL_COMPLETED, P371_CURSOR_MISS_SCALAR_ERROR_PROPAGATED,
    P371_CURSOR_MISS_SHORT_REFILL, P371_CURSOR_MISS_THEN_DISCOVERY_MAGAZINE,
    P371_CURSOR_MISS_THEN_DISCOVERY_SCALAR, P371_FIND_IMPL_FORCED_RESCUE_CALLS,
    P371_NO_CURSOR_THEN_DISCOVERY_MAGAZINE, P371_NO_CURSOR_THEN_DISCOVERY_SCALAR,
};
medium_promotion_reachable! {
    /// R29-5 (task #436) re-export seam: the medium→Large promotion-frequency /
    /// copied-byte-distribution diagnostic statics, re-exported crate-wide so
    /// `HeapCore::try_promote_to_large` (registry, `free/realloc.rs`) can bump
    /// the SAME counters `AllocCore::dbg_promotion_*` reads — mirrors
    /// [`crate::alloc_core::alloc_core::counters::LARGE_ZERO_PASS_CALLS`]'s identical re-export discipline. Not public
    /// API. Gated on `bench-internals` **AND** `try_promote_to_large`'s own
    /// reachability predicate (R6-T20: generated by the
    /// `medium_promotion_reachable!` macro; the extra `bench-internals` term
    /// rides as an ordinary `#[cfg]` attribute inside the invocation — multiple
    /// cfg attributes AND): the only consumer of this re-export is the
    /// registry-side increment site inside that function, so under
    /// `--all-features` (where `exact-span-large` + `large-reserved-capacity` +
    /// `numa-aware` are simultaneously on and the predicate's `any(...)` term
    /// evaluates false, excluding `try_promote_to_large` entirely) a
    /// `bench-internals`-only gate left this re-export genuinely unused —
    /// caught by `cargo clippy --all-features -- -D warnings`, a real CI matrix
    /// row (R29-13/task #444 zero-trust review). The statics themselves stay
    /// always-compiled in `counters.rs` so the always-available
    /// `dbg_promotion_*` accessors have a stable definition regardless of
    /// feature set; only this re-export (and `promotion_byte_bucket`'s
    /// definition, gated identically) need the fuller predicate.
    #[cfg(feature = "bench-internals")]
    #[doc(hidden)]
    pub use alloc_core::{
        promotion_byte_bucket, PROMOTION_BYTES_HIST, PROMOTION_BYTES_MAX, PROMOTION_BYTES_MIN,
        PROMOTION_BYTES_SUM, PROMOTION_COUNT,
    };
}
/// P664 adaptive-scan observer/reset; measurement producer only.
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "small-pool-adaptive"
))]
#[doc(hidden)]
pub use alloc_core::counters::{dbg_p664_adaptive_scan_observations, dbg_p664_adaptive_scan_reset};
/// M-C oracle (Ph4c, receipt open question M-C) numeric observers of the
/// strict trim-path sidecar ingress drain — see
/// `alloc_core/sidecar_drain.rs` and `SeferAlloc::dbg_sidecar_ingress_stats`.
/// Not public API; never read by production logic.
#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "bench-internals"
))]
/// P2.2: root registry consumers bump these counters cross-crate through the
/// `sefer_alloc::alloc_core` conduit; not stable public API.
#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "bench-internals"
))]
#[doc(hidden)]
pub use alloc_core::{
    BACKGROUND_INGRESS_STEP_CALLS, INGRESS_SLOTS_PROCESSED, INGRESS_SWEEP_HITS,
    SIDECAR_INGRESS_DRAIN_CALLS, SIDECAR_INGRESS_RECORDS_CONSUMED,
};
/// R29-4 (task #435) MEASUREMENT-ONLY: the segment-state reconciliation
/// snapshot types returned by `AllocCore::dbg_segment_state_reconciliation`.
/// Re-exported from the private `alloc_core_small_pool` submodule so
/// `examples/` and `tests/` can name the return type. Not stable public API.
#[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
pub use alloc_core_small_pool::{SegmentStateAccount, SegmentStateReconciliation};
pub use cached_payload_decommit::CachedPayloadDecommit;
#[cfg(feature = "large-region")]
pub use large::region::LargeRegionStats;
#[cfg(feature = "large-region")]
pub use large_cache_config::large_region::{
    LargeRegionConfig, LargeRegionMode, ResolvedLargeRegion,
};
#[cfg(feature = "alloc-decommit")]
pub use large_cache_config::LargeCacheConfig;
#[cfg(feature = "alloc-decommit")]
pub use large_cache_mode::LargeCacheMode;
#[cfg(feature = "alloc-decommit")]
pub use policy::large_thp::{
    LargeThpCurve, LargeThpEstimator, LargeThpGradient, LargeThpMode, LargeThpRequestGroup,
    LargeThpShare,
};
/// Doc-hidden internal cross-crate origin tag (task #332 stage A): no
/// user-facing reexport. Gated `alloc-core` (NOT `alloc-decommit`-only):
/// `alloc_large` — which takes an explicit origin parameter — exists
/// whenever `alloc-core` does, including `alloc-global` WITHOUT
/// `alloc-decommit` (the registry's ungated `HeapCore::alloc_zeroed` Large
/// branch and `mem_impl.rs`'s Large arms reference it there). The type
/// itself is ungated in `sefer-policy`, so this reexport is safe under any
/// `alloc-core` superset. `ThpExtent`/`ThpOrigins` stay `alloc-decommit`-
/// gated below. The user-visible facade re-export
/// (`src::alloc_core::ReservationOrigin`) does NOT exist — the type is
/// internal (task #332 stage A review correction).
#[doc(hidden)]
#[cfg(feature = "alloc-core")]
pub use policy::large_thp_runtime::ReservationOrigin;
/// Task #343 Stage B v1: the process-wide runtime huge-page policy value
/// types. Under `numa-aware` the mechanism is absent and the setter returns
/// `Unsupported`. The `SeferAlloc` methods additionally gate on `alloc-global`.
#[cfg(feature = "alloc-decommit")]
pub use policy::large_thp_runtime::{HugePagePolicy, HugePagePolicyError, HugePagePolicySnapshot};
#[cfg(feature = "alloc-decommit")]
pub use policy::large_thp_runtime::{ThpExtent, ThpOrigins};
#[cfg(feature = "alloc-decommit")]
pub use policy::{LargeCachePolicy, Profile, SmallPoolPolicy};
/// R31-4 (task #467) MEASUREMENT-ONLY: re-exported so `examples/`/`tests/`
/// can name the handle type returned by
/// `AllocCore::dbg_decomp_reserve_and_keep` / consumed by
/// `AllocCore::dbg_decomp_release`. Not stable public API.
#[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
pub use reserved_small_segment::ReservedSmallSegment;
pub use segment_layout::SegmentLayout;
/// R4-8/N3 test-only harness for direct exercise of `SegmentTable`'s
/// open-addressing hash (backward-shift deletion). `pub` (not `pub(crate)`)
/// only because `alloc_core` itself is `#[doc(hidden)]`: the public surface is
/// test-only (the `#[doc(hidden)]` property test in `tests/`), reachable by
/// `sefer_alloc::alloc_core::SegmentHashHarness`. Nothing here is stable
/// public API.
#[cfg(feature = "internals")]
#[doc(hidden)]
pub use segment_table::SegmentHashHarness;
#[cfg(feature = "alloc-decommit")]
pub use small_segment_pool_config::SmallSegmentPoolConfig;

/// Task #366: realloc observability statics + increment helpers, re-exported
/// crate-wide so `HeapCore::realloc`'s move legs (registry,
/// `free/realloc.rs`), the in-place success arms (`mem/realloc_fastpath.rs`)
/// and the realloc entry points (`HeapCore::realloc`, `AllocCore::realloc`)
/// bump the SAME counters the
/// `SeferAlloc::dbg_realloc_counters` accessor reads — mirrors the
/// `PROMOTION_*` re-export discipline above. Not public API.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use alloc_core::{
    note_realloc_call, note_realloc_inplace_ok, note_realloc_move, note_realloc_move_classified,
    REALLOC_CALLS, REALLOC_INPLACE_OK, REALLOC_MOVE_BYTES, REALLOC_MOVE_DEST_LARGE_ALLOC,
    REALLOC_MOVE_DEST_LARGE_REALLOC_MOVE, REALLOC_MOVE_DEST_SMALL, REALLOC_MOVE_ORIGIN_ALLOC,
    REALLOC_MOVE_ORIGIN_REALLOC_MOVE,
};
