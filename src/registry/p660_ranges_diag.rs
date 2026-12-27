//! P660 (task #660, `docs/perf/P660_IDLE_RETENTION.md`) bounded-trim and
//! stats facade — the minimal safe public route for the diagnostic judge to
//! the `bench-internals`-only bounded owner trim and cumulative counters.
//!
//! PURE OBSERVER (stats) plus a bounded release action (`dbg_p660_bounded`):
//! no cache fill, no warming, no atomics, no TLS writes, no allocation. The
//! pointer `current_for_trim` returns is used transiently for one accessor
//! call and is never stored, bound to a name, or handed out — the same
//! no-binding contract as the sibling `dbg_current_*` observers and
//! `dbg_p496_route_observe`.
//!
//! Gate: `bench-internals` + `internals` plus the availability of the
//! own-heap lane it reads (`alloc-global` + `fastbin`); `alloc-decommit`
//! additionally gates the release-performing hooks. The extra clauses are
//! the lane's own compile-time availability, not additional diagnostic
//! opt-ins.

#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
use crate::global::tls_heap::current_for_trim;

#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
use crate::global::SeferAlloc;

#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
impl SeferAlloc {
    /// P660 (task #660): bounded owner release on the calling thread's own
    /// heap — flushes the thread's local batches, then releases whole free
    /// units (Large cache → idle region runs → empty small pool) up to the
    /// preregistered 64 MiB byte budget, returning the bytes released per
    /// bucket `[large, region, pool]`. No live own heap bound on this
    /// thread returns `[0; 3]`. `bench-internals` + `internals` +
    /// `alloc-decommit` only; `#[doc(hidden)]` — not public API.
    #[doc(hidden)]
    pub fn dbg_p660_bounded() -> [usize; 3] {
        let Some(heap) = current_for_trim() else {
            return [0; 3];
        };
        // SAFETY: `heap` is non-null and points to a live `HeapCore` in a
        // registry slot owned by THIS thread — `current_for_trim` only
        // returns `Some` for an already-bound own-thread slot (the same
        // single-writer invariant `alloc`/`dealloc` and `trim_current_thread`
        // rely on), and we are ON that thread, so the exclusive `&mut`
        // accessor is the slot's sole writer. The pointer is used
        // transiently for this one call and is not stored, bound or handed
        // out.
        #[allow(unsafe_code)]
        unsafe {
            (*heap).dbg_p660_bounded_trim()
        }
    }

    /// P660 (task #660): nine cumulative, nondecreasing counters for the
    /// calling thread's own heap — release bytes per bucket `[0..3]`,
    /// full-release bytes `[3]`, current grant bytes per bucket `[4..7]`,
    /// decay hits `[7]`, pool refills `[8]` (slot layout asserted by
    /// `tests/p660_idle.rs`). No live own heap bound on this thread returns
    /// `[0; 9]`. `bench-internals` + `internals` + `alloc-decommit` only;
    /// `#[doc(hidden)]` — not public API.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_p660_stats() -> [usize; 9] {
        let Some(heap) = current_for_trim() else {
            return [0; 9];
        };
        // SAFETY: same live own-thread slot invariant as `dbg_p660_bounded`
        // above; the accessor is a read-only `&self` diagnostic probe and
        // the pointer is used transiently for this one call.
        #[allow(unsafe_code)]
        unsafe {
            (*heap).dbg_p660_stats()
        }
    }
}
