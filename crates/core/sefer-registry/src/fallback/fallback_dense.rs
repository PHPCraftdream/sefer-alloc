//! Task #427 (P481): the dense-handle sibling of [`with_heap_config`], moved
//! into its own structure-limit file exactly like `fallback_carve.rs` was for
//! `carve_first` (post-#420 cleanup shape). Identical cfg gate, visibility,
//! docs, and public path via the `#[doc(hidden)] pub use` re-export in
//! `fallback.rs`. Compiled under `feature = "large-dense-levers"` +
//! `alloc-decommit` (including the `carve-first` combination, where the
//! dense-carve sibling `with_heap_config_carve_dense` is the resolver arm
//! `SeferAlloc` actually calls — this plain sibling stays compiled but
//! unreferenced there).

#[cfg(all(feature = "alloc-decommit", feature = "large-dense-levers"))]
#[allow(unused_imports)] // doc-link scope for [`with_heap_config`] only
use super::with_heap_config;
#[cfg(all(feature = "alloc-decommit", feature = "large-dense-levers"))]
use super::{heap_ptr_with_config_dense, LockGuard, Ordering, CONFIG_CONFLICTS};
#[cfg(all(feature = "alloc-decommit", feature = "large-dense-levers"))]
use crate::registry::HeapCore;

/// Task #427 (P481): dense-handle sibling of [`with_heap_config`] — carries
/// the EXPLICIT `(prefault_fresh_large, prefer_used_large_prefix)` candidate
/// through the fallback chain: the winning cold initializer settles it after
/// a successful `HeapCore` materialization and before READY (so an explicit
/// candidate during initial construction is published by the winner itself),
/// and on an ALREADY-READY fallback this entry settles it here ONLY after a
/// non-null heap pointer (the first-config-wins publish helpers in
/// `sefer_alloc_core::alloc_core::large_dense_flags` — a conflicting settled
/// value is absorbed and counted, never reconfigured; the same value is an
/// idempotent no-op). The fallback materialisation itself, its policy
/// comparison and its conflict counter are untouched. The alloc/magazine-hit
/// fast path never touches the flags.
#[cfg(all(feature = "alloc-decommit", feature = "large-dense-levers"))]
#[doc(hidden)]
#[allow(unsafe_code)] // tier 2: one scoped `unsafe` deref of the READY fallback heap under the fallback lock (SAFETY below).
pub fn with_heap_config_dense<F, R>(
    config: crate::alloc_core::LargeCacheConfig,
    prefault_fresh_large: bool,
    prefer_used_large_prefix: bool,
    f: F,
) -> Option<R>
where
    F: FnOnce(&mut HeapCore) -> R,
{
    let heap = heap_ptr_with_config_dense(config, prefault_fresh_large, prefer_used_large_prefix);
    if heap.is_null() {
        return None;
    }
    // Successful fallback resolution (fresh materialisation was settled by
    // the winning initializer; this covers the ALREADY-READY fast path).
    // Same-value republication is an idempotent no-op; a conflicting settled
    // value is absorbed and counted, never reconfigured.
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
