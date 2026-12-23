//! The public const-buildable configuration types (`Profile`,
//! `LargeCacheConfig`, `LargeCacheMode`, `SmallSegmentPoolConfig`) and the
//! configuration-policy types now live in the `sefer-policy` crate
//! (`crates/core/sefer-policy`); this module re-exports them under their
//! historic paths so every `crate::alloc_core::config::…` reference in the
//! root crate (and the public API surface re-exported through
//! `alloc_core`/`lib.rs`) keeps resolving unchanged.
//
// The re-exports keep the `alloc-decommit` gate HERE (mirroring the root
// re-exports in `alloc_core/mod.rs`) and the per-module gate inside
// sefer-policy's own `lib.rs`, so the compiled-file set is identical to when
// the files lived directly in `alloc_core`.
//
// `continuation_bounds` is NOT policy — it is segment geometry for the
// owner-only free-list walk (it reads `segment_header`, `os::SEGMENT`,
// `fatal::fatal`, `size_classes::MIN_BLOCK`) — so it stays in the root crate
// at this exact path. (It moves to the `sefer-segment` crate in plan step
// P2.1.) `platform/node.rs` holds the only platform→config back-edge to it.
// `medium_promotion`'s macros expand `#[cfg]`s that reference root features
// at their use sites, and its `cfg!` const reads the same feature set; the
// file moved to sefer-policy, which mirrors those feature names 1:1 (the
// root manifest forwards them), and the module is re-exported here ungated
// exactly as before.

#[cfg(not(feature = "hardened"))]
#[doc(hidden)]
pub mod continuation_bounds;
/// `dense-large-huge`: the per-heap density gate and its counters.
#[cfg(feature = "dense-large-huge")]
pub mod dense_large_gate;
#[cfg(feature = "dense-large-huge")]
pub mod dense_large_gate_stats;
/// `large-region`: the gate's routing answer.
#[cfg(feature = "large-region")]
pub mod dense_large_route;

#[doc(hidden)]
pub mod virgin_mask;

#[cfg(feature = "alloc-decommit")]
pub use sefer_policy::{large_cache_config, large_cache_mode, policy, small_segment_pool_config};

// P623 (task #544): mandatory explicit cached-payload decommit choice.
// Ungated: `AllocCore::new` / `new_with_owner` require it in every
// `alloc-core` build, including builds without `alloc-decommit`.
pub use sefer_policy::cached_payload_decommit;

/// Task #332 stage A (review correction): doc-hidden `alloc_core::policy`
/// mirror for `alloc-core` builds WITHOUT `alloc-decommit`. The ungated Large
/// arms (`large/alloc_core_large.rs`, `alloc_core/mem/mem_impl.rs`,
/// `config/reservation_hooks.rs` (declared as `large::reservation_state`)) and the registry's ungated
/// `HeapCore::alloc_zeroed` / realloc-move legs name the exact path
/// `crate::alloc_core::policy::large_thp_runtime::ReservationOrigin` there,
/// but the real `policy` tree is `alloc-decommit`-gated (its `profile.rs`
/// imports `alloc-decommit` config types unconditionally). This shim exposes
/// ONLY the self-contained origin-tag leaf of sefer-policy's ungated
/// `reservation_origin` bridge under the same module path; it is mutually
/// exclusive with the `alloc-decommit` re-export above, and the type is
/// byte-identical (same source file). `ThpExtent`/`ThpOrigins`/`ThpRuntime`
/// stay `alloc-decommit`-gated. Not public API.
#[cfg(all(feature = "alloc-core", not(feature = "alloc-decommit")))]
#[doc(hidden)]
pub mod policy {
    #[doc(hidden)]
    pub use sefer_policy::origin_bridge as large_thp_runtime;
}

/// R6-T20: the medium-promotion reachability predicate's single source of
/// truth (`cfg!` const + the two `#[cfg]` generator macros). Ungated — the
/// file is feature-independent (only `cfg!` and `macro_rules!`, no imports)
/// and must exist in every configuration: its consumers span the whole
/// `alloc_core` tree (always) and the `registry` tree (`alloc-global`).
/// `pub` + doc(hidden): root consumers reach `alloc_core::config::medium_promotion`
/// cross-crate through the conduit.
#[doc(hidden)]
pub use sefer_policy::medium_promotion;
