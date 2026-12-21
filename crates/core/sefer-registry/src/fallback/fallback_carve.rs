//! Task #388 (P336): the carve-first sibling of [`with_heap_config`], moved
//! verbatim out of `fallback.rs` (structure-limit split; post-#420 cleanup).
//! Identical cfg gate, visibility, docs, and public path via the
//! `#[doc(hidden)] pub use` re-export in `fallback.rs`.

#[cfg(all(feature = "alloc-decommit", feature = "carve-first"))]
#[allow(unused_imports)] // doc-link scope for [`with_heap_config`] only
use super::with_heap_config;
#[cfg(all(feature = "alloc-decommit", feature = "carve-first"))]
use super::{heap_ptr_impl, FallbackInitContext, LockGuard, Ordering, CONFIG_CONFLICTS};
#[cfg(all(feature = "alloc-decommit", feature = "carve-first"))]
use crate::registry::HeapCore;

/// Task #388 (P336): carve-first sibling of [`with_heap_config`] — carries
/// the EXPLICIT `carve_first` candidate (`carve_candidate: Some(explicit)`)
/// through the fallback chain: the winning cold initializer settles it after
/// a successful `HeapCore` materialization and before READY (so an explicit
/// candidate during initial construction is published by the winner itself,
/// and a default false can never race ahead of it), and on an ALREADY-READY
/// fallback this entry settles it here ONLY after a non-null heap pointer
/// (`publish_carve_first` — a conflicting settled value is absorbed and
/// counted, never reconfigured; the same value is an idempotent no-op). The
/// fallback materialisation itself, its policy comparison and its conflict
/// counter are untouched.
#[cfg(all(feature = "alloc-decommit", feature = "carve-first"))]
#[doc(hidden)]
#[allow(unsafe_code)] // tier 2: one scoped `unsafe` deref of the READY fallback heap under the fallback lock (SAFETY below).
pub fn with_heap_config_carve<F, R>(
    config: crate::alloc_core::LargeCacheConfig,
    carve_mode: crate::registry::carve_first_flag::CarveFirstMode,
    f: F,
) -> Option<R>
where
    F: FnOnce(&mut HeapCore) -> R,
{
    let heap = heap_ptr_impl(FallbackInitContext {
        config: Some(config),
        carve_candidate: Some(carve_mode),
        #[cfg(all(feature = "alloc-decommit", feature = "large-dense-levers"))]
        dense_candidate: None,
    });
    if heap.is_null() {
        return None;
    }
    // Successful fallback resolution (fresh materialisation was settled by
    // the winning initializer; this covers the ALREADY-READY fast path).
    // Same-value republication is an idempotent no-op; a conflicting settled
    // value is absorbed and counted, never reconfigured.
    crate::registry::carve_first_flag::publish_carve_first_mode(carve_mode);
    let _guard = LockGuard::acquire()?;
    // SAFETY: READY published the process-lifetime heap and the fallback
    // lock grants exclusive access for both policy comparison and `f`.
    let heap = unsafe { &mut *heap };
    if !heap.live_config_matches(&config) {
        CONFIG_CONFLICTS.fetch_add(1, Ordering::Relaxed);
    }
    Some(f(heap))
}

/// Task #427 (P481): dense-carve sibling of `with_heap_config_carve` —
/// carries BOTH explicit candidates (`carve_candidate: Some(explicit)` AND
/// `dense_candidate: Some((prefault_fresh_large, prefer_used_large_prefix))`)
/// through the fallback chain, so a `SeferDenseConfig` publishes its
/// dense-handle switches under `carve-first` too (the carve resolvers DO
/// thread the dense flags via this sibling; the combination is not a
/// silently inert config). Same settle discipline for both candidates: the
/// winning cold initializer settles them after a successful `HeapCore`
/// materialization and before READY, and on an ALREADY-READY fallback this
/// entry settles them here ONLY after a non-null heap pointer
/// (`publish_carve_first` + the first-config-wins dense publish helpers in
/// `sefer_alloc_core::alloc_core::large_dense_flags` — a conflicting settled
/// value is absorbed and counted, never reconfigured; the same value is an
/// idempotent no-op). The fallback materialisation itself, its policy
/// comparison and its conflict counter are untouched. The alloc/magazine-hit
/// fast path never touches the flags.
#[cfg(all(
    feature = "alloc-decommit",
    feature = "carve-first",
    feature = "large-dense-levers"
))]
#[doc(hidden)]
#[allow(unsafe_code)] // tier 2: one scoped `unsafe` deref of the READY fallback heap under the fallback lock (SAFETY below).
pub fn with_heap_config_carve_dense<F, R>(
    config: crate::alloc_core::LargeCacheConfig,
    carve_mode: crate::registry::carve_first_flag::CarveFirstMode,
    prefault_fresh_large: bool,
    prefer_used_large_prefix: bool,
    f: F,
) -> Option<R>
where
    F: FnOnce(&mut HeapCore) -> R,
{
    let heap = heap_ptr_impl(FallbackInitContext {
        config: Some(config),
        carve_candidate: Some(carve_mode),
        dense_candidate: Some((prefault_fresh_large, prefer_used_large_prefix)),
    });
    if heap.is_null() {
        return None;
    }
    // Successful fallback resolution (fresh materialisation was settled by
    // the winning initializer; this covers the ALREADY-READY fast path).
    // Same-value republication is an idempotent no-op; a conflicting settled
    // value is absorbed and counted, never reconfigured.
    crate::registry::carve_first_flag::publish_carve_first_mode(carve_mode);
    sefer_alloc_core::alloc_core::large_dense_flags::publish_prefault_fresh_large(
        prefault_fresh_large,
    );
    sefer_alloc_core::alloc_core::large_dense_flags::publish_prefer_used_large_prefix(
        prefer_used_large_prefix,
    );
    let _guard = LockGuard::acquire()?;
    // SAFETY: READY published the process-lifetime heap and the fallback
    // lock grants exclusive access for both policy comparison and `f`.
    let heap = unsafe { &mut *heap };
    if !heap.live_config_matches(&config) {
        CONFIG_CONFLICTS.fetch_add(1, Ordering::Relaxed);
    }
    Some(f(heap))
}
