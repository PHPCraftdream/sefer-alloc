//! # sefer-policy — the sefer allocator's policy layer
//!
//! The const-buildable configuration types, the configuration-policy
//! builder types, the medium-promotion reachability predicate and the
//! Large-THP (transparent huge page) policy runtime of the
//! [`sefer-alloc`](https://crates.io/crates/sefer-alloc) allocator,
//! extracted verbatim from the root crate (`src/alloc_core/config`) as a
//! `#![forbid(unsafe_code)]`, `no_std` crate with a single dependency, `aligned-vmem`,
//! only for the `ThpAdvice::classify` error type.
//!
//! ## What lives here
//!
//! - [`large_cache_config`] — [`large_cache_config::LargeCacheConfig`], the builder type every
//!   allocator entry point that takes a configuration consumes
//!   (feature `alloc-decommit`).
//! - [`cached_payload_decommit`] — the mandatory explicit choice [`cached_payload_decommit::CachedPayloadDecommit`] (`Keep` / `Release`) for the cached Large payload decommit knob, ungated so every entry point can require it.
//! - [`large_cache_mode`] — [`LargeCacheMode`](large_cache_mode::LargeCacheMode),
//!   the Large-cache decommit mode enum (feature `alloc-decommit`).
//! - [`small_segment_pool_config`] —
//!   [`SmallSegmentPoolConfig`](small_segment_pool_config::SmallSegmentPoolConfig),
//!   the small-segment pool pair (feature `alloc-decommit`).
//! - [`policy`] — the three configuration-policy types
//!   [`Profile`](policy::Profile), [`SmallPoolPolicy`](policy::SmallPoolPolicy)
//!   and [`LargeCachePolicy`](policy::LargeCachePolicy): small measured
//!   builders composing named axes on top of the config types.
//! - [`medium_promotion`] — the single source of truth for the
//!   medium→Large promotion-reachability predicate (a `cfg!` const plus the
//!   two `#[cfg]`-generator macros).
//! - [`policy::large_thp`], [`policy::large_thp_observation`],
//!   [`policy::large_thp_runtime`] — the Large-THP policy runtime: the
//!   packed six-word [`ThpTuple`](policy::large_thp_runtime::ThpTuple)
//!   codec, share/gradient/curve estimators, the observation control
//!   selector and residency planner, and the publication cell, cadence and
//!   budget ledger of the adaptive Auto mechanism.
//!
//! The segment geometry is in `sefer-segment`, the OS aperture in
//! `sefer-platform`, the allocator in `sefer-alloc-core`; this crate is policy only — pure `core`
//! arithmetic, constants and `core::sync::atomic` state; its single
//! dependency is the already-published `aligned-vmem` aperture crate, used
//! only for the `ThpAdvice::classify` error type.
//!
//! ## Feature mesh
//!
//! The moved sources gate on the root crate's feature names
//! (`alloc-decommit`, `alloc-global`, `bench-internals`, `internals`,
//! `large-cache-extended`, `medium-classes`, `exact-span-large`,
//! `large-reserved-capacity`, `numa-aware`). sefer-policy mirrors each of
//! them 1:1 (all default-off, some enable others, see `Cargo.toml`); the root crate
//! forwards them so every `#[cfg]` evaluates exactly as before. Standalone
//! consumers enable the same names directly on this crate.
//!
//! ## Zero own unsafe
//!
//! `#![forbid(unsafe_code)]` at the top of this crate. No raw pointers, no
//! allocator invariants, no C/C++ libraries; the single dependency is `aligned-vmem` (error type only).

#![no_std]
#![forbid(unsafe_code)]
#![deny(unsafe_op_in_unsafe_fn)]
#![cfg_attr(docsrs, feature(doc_cfg))]

// The four config-bearing modules keep their `alloc-decommit` gate HERE
// (mirroring the root crate's former `alloc_core/config/mod.rs` gating)
// because the FILES themselves are not feature-independent: their principal
// types are `#[cfg(feature = "alloc-decommit")]`-gated inside the files, so
// ungated compilation breaks `alloc-decommit`-less builds (profile.rs's
// unconditional imports would not resolve). Gating the declarations keeps
// their compiled-file set identical to when they lived directly in the root
// crate's `alloc_core::config`.
// `medium_promotion` is deliberately UNGATED: the file holds only the `cfg!`
// const and the two `macro_rules!` definitions — no imports — and must exist
// in every configuration.
// P623 (task #544): mandatory explicit `decommit_cached_payload` choice.
// Ungated so `AllocCore::new` / `SeferAlloc::new` can require it in every
// `alloc-core` build (including without `alloc-decommit`). The file lives
// under `large_cache_config/` to keep this crate's `src` directory at the
// 7-entry structure limit.
#[path = "large_cache_config/cached_payload_decommit.rs"]
pub mod cached_payload_decommit;
#[cfg(feature = "alloc-decommit")]
pub mod large_cache_config;
#[cfg(feature = "alloc-decommit")]
pub mod large_cache_mode;
pub mod medium_promotion;
#[cfg(feature = "windows-64k-pages")]
#[path = "large_cache_config/knobs/windows_64k_pages.rs"]
pub mod windows_64k_pages;
// Task #332 stage A (review correction): the doc-hidden `ReservationOrigin`
// tag must exist in EVERY configuration, not only `alloc-decommit` ones: the
// ungated Large arms of `sefer-alloc-core` (`alloc_core_large.rs`,
// `mem_impl.rs`, `reservation_hooks.rs`) and the registry's ungated
// `HeapCore::alloc_zeroed` / realloc-move legs reference it under plain
// `alloc-core` / `alloc-global`. The `policy` tree itself stays
// `alloc-decommit`-gated (its `profile.rs` imports the `alloc-decommit`
// config types unconditionally), so the self-contained origin file is
// mounted AGAIN here, ungated, as a doc-hidden bridge leaf. Byte-identical
// type to the `alloc-decommit`-tree copy: same source file, and the two
// mounts are mutually exclusive by feature set. `ThpExtent`/`ThpOrigins`
// keep their existing `alloc-decommit` gating unchanged. The `#[path]` sits
// on a root-level declaration (resolved against this file's directory): a
// `#[path]` inside an inline module would resolve through a nonexistent
// `src/origin_bridge/` directory, which only Windows path normalization
// forgives.
#[cfg(not(feature = "alloc-decommit"))]
#[doc(hidden)]
#[path = "policy/large_thp_runtime/state/origin_config/reservation_origin.rs"]
pub mod origin_bridge;
#[cfg(feature = "alloc-decommit")]
pub mod policy;
// The span geometry check guards every Large free, with or without the cache.
#[cfg(not(feature = "alloc-decommit"))]
pub mod policy {
    pub mod large_thp_observation;
}
#[cfg(feature = "alloc-decommit")]
pub mod small_segment_pool_config;
