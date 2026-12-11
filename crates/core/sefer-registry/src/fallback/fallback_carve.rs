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
    carve_first: bool,
    f: F,
) -> Option<R>
where
    F: FnOnce(&mut HeapCore) -> R,
{
    let heap = heap_ptr_impl(FallbackInitContext {
        config: Some(config),
        carve_candidate: Some(carve_first),
    });
    if heap.is_null() {
        return None;
    }
    // Successful fallback resolution (fresh materialisation was settled by
    // the winning initializer; this covers the ALREADY-READY fast path).
    // Same-value republication is an idempotent no-op; a conflicting settled
    // value is absorbed and counted, never reconfigured.
    crate::registry::carve_first_flag::publish_carve_first(carve_first);
    let _guard = LockGuard::acquire()?;
    // SAFETY: READY published the process-lifetime heap and the fallback
    // lock grants exclusive access for both policy comparison and `f`.
    let heap = unsafe { &mut *heap };
    if !heap.live_config_matches(&config) {
        CONFIG_CONFLICTS.fetch_add(1, Ordering::Relaxed);
    }
    Some(f(heap))
}
