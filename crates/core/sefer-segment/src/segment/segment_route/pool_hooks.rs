//! Bench-internals safe hooks for the two Linux slab pools (task #664):
//! the `leaf_slab` huge-page leaf-chunk pool
//! (`support/facade/leaf_slab.rs`) and the `small_sidecar_backing`
//! sidecar-span slab pool
//! (`segment_route/route_state/small_sidecar_backing.rs`).
//!
//! Linux only: both pools are Linux-only policy (module gate below and on
//! every re-export). The hooks hand out OPAQUE RAII GUARD types with
//! private fields whose `Drop` runs the pool's own give path — no raw
//! pointer ever appears in a public signature, and no guard is `Send`
//! (the private raw pointer keeps it `!Send`), so a chunk/span can never
//! be recycled on another thread or twice.
//!
//! Geometry is fixed and always valid for the pools: leaf chunks are
//! 4 KiB (a power of two, >= the slab header, well under a 2 MiB slab);
//! sidecar spans are exactly one `SmallSidecar` in size (the value the
//! production `allocate` path requests; page-rounded by the pool, well
//! under a 2 MiB slab) under a
//! dense-heap live threshold, so the pool policy itself decides.
//!
//! Counters: the leaf pool is read through its existing `counts()` hook
//! (`slabs_ever_reserved`, `slabs_pages_back_to_os`); the sidecar pool
//! counts ONLY successful fresh `reserve_aligned` slab activations (the
//! `pool.left = SLAB_BYTES` path) via the plain non-atomic
//! `SpanPool.reserves`, bumped under the pool lock — free-list takes
//! never bump it. Everything here is `#[doc(hidden)]`, gated on BOTH
//! `bench-internals` and `internals`, and NOT stable API.

use core::marker::PhantomData;

use crate::segment::remote_bitmap::CHUNK_BYTES_FOR_POOL_HOOK;
use crate::segment::segment_route::SmallSidecar;

/// Leaf-chunk pool: `(slabs_ever_reserved, slabs_pages_back_to_os)` — the
/// delta of the first field measures slab reserve activations.
#[doc(hidden)]
pub fn leaf_pool_counts() -> (usize, usize) {
    crate::support::leaf_slab_impl::counts()
}

/// Sidecar-span slab pool: successful fresh slab reserve activations since
/// process start (NOT free-list takes). Non-atomic; read under the pool lock.
#[doc(hidden)]
pub fn sidecar_pool_reserve_counts() -> usize {
    crate::segment::segment_route::small_sidecar_backing::SmallSidecarBacking::slab_pool_reserve_counts_for_test()
}

/// Fixed valid leaf-chunk geometry for [`leaf_pool_take`]: the owning
/// module's real chunk geometry (`leaf_classes::CHUNK_BYTES`, 16 leaves
/// x 256 granules = 4 KiB), so the bench take cannot drift from the
/// production stride.
const LEAF_CHUNK_BYTES: usize = CHUNK_BYTES_FOR_POOL_HOOK;

/// Opaque handle to one leaf-pool chunk; `Drop` returns it through the
/// pool's own `give` path exactly once. Private fields: the chunk pointer
/// is unreachable, and it keeps the guard `!Send`.
#[doc(hidden)]
pub struct LeafPoolGuard {
    /// Never `null` (the constructor `expect`s the pool's refusal).
    chunk: *mut u8,
    /// `!Send` marker.
    _thread_local: PhantomData<*mut u8>,
}

impl Drop for LeafPoolGuard {
    #[allow(unsafe_code)]
    fn drop(&mut self) {
        // SAFETY: `chunk` came from one `take` of this pool, is referenced
        // by nothing else (the guard owns it; `!Send`), and is given back
        // exactly once here — the documented `give` contract, unchanged.
        unsafe { crate::support::leaf_slab_impl::give(self.chunk) };
    }
}

/// Direct safe driver: one leaf-pool `take` at the fixed 4 KiB geometry.
/// A null chunk (the pool's documented refusal) returns `None` WITHOUT
/// constructing a guard: the closure is evaluated lazily by `then`, so no
/// guard ever exists for a null chunk and its `Drop` can never run on one.
#[doc(hidden)]
#[must_use = "dropping the guard immediately gives the chunk back"]
pub fn leaf_pool_take() -> Option<LeafPoolGuard> {
    let chunk = crate::support::leaf_slab_impl::take(LEAF_CHUNK_BYTES);
    (!chunk.is_null()).then(|| LeafPoolGuard {
        chunk,
        _thread_local: PhantomData,
    })
}

/// Fixed sidecar-span geometry for [`sidecar_pool_take`]: the owning
/// type's actual size — the same `core::mem::size_of::<SmallSidecar>()`
/// request `SmallSidecar::allocate` makes (page-rounded inside one
/// 2 MiB slab by the pool itself), so bench geometry cannot drift from
/// production geometry.
const SIDECAR_SPAN_BYTES: usize = core::mem::size_of::<SmallSidecar>();
/// Far above the pool's `SLAB_FROM_SIDECAR` threshold, so the pool policy
/// applies; the pool itself keeps every other gate.
const SIDECAR_DENSE_LIVE: usize = 1 << 20;

/// Opaque handle to one sidecar-span slab-pool span; `Drop` returns it
/// through the pool's own `give_slab_span` path exactly once. Private
/// fields; the raw span pointer keeps the guard `!Send`.
#[doc(hidden)]
pub struct SidecarPoolGuard {
    raw: *mut u8,
    span: usize,
    /// `!Send` marker.
    _thread_local: PhantomData<*mut u8>,
}

impl Drop for SidecarPoolGuard {
    #[allow(unsafe_code)]
    fn drop(&mut self) {
        // SAFETY: `raw`/`span` came from one `take_slab_span` call, the
        // span is referenced by nothing else (the guard owns it; `!Send`),
        // and it is given back exactly once here — the documented
        // `give_slab_span` contract, unchanged.
        unsafe {
            crate::segment::segment_route::small_sidecar_backing::SmallSidecarBacking::give_slab_span(
                self.raw, self.span,
            )
        };
    }
}

/// Direct safe driver: one sidecar-span slab-pool `take` at the real
/// `size_of::<SmallSidecar>()` / dense-heap geometry. `None` means the pool does not apply
/// (threshold, capability, or policy refusal) — a caller measures nothing.
#[doc(hidden)]
#[must_use = "dropping the guard immediately gives the span back"]
pub fn sidecar_pool_take() -> Option<SidecarPoolGuard> {
    crate::segment::segment_route::small_sidecar_backing::SmallSidecarBacking::take_slab_span(
        SIDECAR_SPAN_BYTES,
        SIDECAR_DENSE_LIVE,
    )
    .map(|(raw, span)| SidecarPoolGuard {
        raw,
        span,
        _thread_local: PhantomData,
    })
}

// ---------------------------------------------------------------------------
// Task #664 reserve-stage hooks (doc-hidden test-only forwarders; NOT stable
// API). Each pool owns a crate-visible free `set_reserve_hook_for_test`
// staged on a thread-local fn pointer and a `pool_is_unlocked_for_test`
// `try_lock` oracle; the owning modules run the hook OUTSIDE the pool lock:
// `None` is passed immediately before the real reserve (`false` injects a
// deterministic refusal), `Some(aligned base)` after a successful real
// mmap before publication (the `bool` return is ignored). The forwarders
// keep the owners' own feature gates (both pools: `bench-internals` +
// `internals`, Linux), so a test compiled
// without them sees no hook surface at all.
// ---------------------------------------------------------------------------

/// Stage the leaf pool's reserve hook; `None` clears it.
#[cfg(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals"
))]
#[doc(hidden)]
pub fn set_leaf_reserve_hook_for_test(hook: Option<fn(Option<usize>) -> bool>) {
    crate::support::leaf_slab_impl::set_reserve_hook_for_test(hook);
}

/// Leaf-pool negative-control oracle: the pool lock can be taken right now
/// without blocking. A hook calls this first; a regression that runs the
/// hook under the lock makes the assert fail promptly instead of hanging.
#[cfg(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals"
))]
#[doc(hidden)]
pub fn leaf_pool_is_unlocked_for_test() -> bool {
    crate::support::leaf_slab_impl::pool_is_unlocked_for_test()
}

/// Stage the sidecar-span slab pool's reserve hook; `None` clears it.
#[cfg(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals"
))]
#[doc(hidden)]
pub fn set_sidecar_reserve_hook_for_test(hook: Option<fn(Option<usize>) -> bool>) {
    crate::segment::segment_route::small_sidecar_backing::set_reserve_hook_for_test(hook);
}

/// Sidecar-pool negative-control oracle: see [`leaf_pool_is_unlocked_for_test`].
#[cfg(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals"
))]
#[doc(hidden)]
pub fn sidecar_pool_is_unlocked_for_test() -> bool {
    crate::segment::segment_route::small_sidecar_backing::pool_is_unlocked_for_test()
}

impl LeafPoolGuard {
    /// Inert integer view of the served chunk's address (opaque `usize`,
    /// never a raw pointer in a signature) so a test can prove two takes
    /// returned distinct storage inside one slab without touching memory.
    #[doc(hidden)]
    #[must_use]
    pub fn storage_address_for_test(&self) -> usize {
        self.chunk.addr()
    }
}

impl SidecarPoolGuard {
    /// Inert integer view of the served span's address; see
    /// [`LeafPoolGuard::storage_address_for_test`].
    #[doc(hidden)]
    #[must_use]
    pub fn storage_address_for_test(&self) -> usize {
        self.raw.addr()
    }
}
