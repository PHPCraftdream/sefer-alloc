//! [`CachedPayloadDecommit`] — the mandatory explicit choice for the
//! `decommit_cached_payload` large-cache knob (P623).
//!
//! The file lives in the `large_cache_config/` directory for the source
//! structure entry limit, but is mounted at the crate root
//! (`crate::cached_payload_decommit`) so the type is available in every
//! `alloc-core` build, including builds without `alloc-decommit` where
//! `AllocCore::new` / `SeferAlloc::new` still require the caller to name a
//! choice explicitly.

/// Explicit choice for `LargeCacheConfig::decommit_cached_payload`.
///
/// Deliberately has **no `Default`** implementation and no fallback value:
/// every constructor that creates a `LargeCacheConfig` (directly, through
/// `Profile`, or through `SeferAlloc::new` / `AllocCore::new`) requires the
/// caller to pass this choice explicitly (owner decision 2026-12-21, task
/// #544 / P623).
///
/// - `CachedPayloadDecommit::Keep` keeps the cached payload pages committed
///   — the measured baseline behaviour (the former `false` value).
/// - `CachedPayloadDecommit::Release` decommits the cached payload at deposit
///   while keeping the cache slot — the former `true` value.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[non_exhaustive]
pub enum CachedPayloadDecommit {
    /// Keep the cached Large payload committed (former `false`; measured
    /// baseline branch).
    Keep,
    /// Decommit the cached Large payload at deposit while keeping the cache
    /// slot (former `true`).
    Release,
}
