//! P496 (task #436) route-outcome observer — the minimal safe public route
//! for the judge to the `bench-internals`-only, read-only own-heap probe.
//!
//! The probe answers three questions about the CALLING thread's already-bound
//! own heap for one numeric address (never dereferenced): was the tier-1
//! `memo` key equal, was the exact-base `own_cache` slot a hit
//! (`cached key == key && cached root address == key`), and was the exact
//! bank slot a hit (`stored == !key && stored root address == key`). The four
//! memo-miss outcomes of the P496 diagnostic are derived by the CALLER from
//! these three booleans; this module never classifies them.
//!
//! PURE OBSERVER: no cache fill, no memo arming, no warming, no counters, no
//! atomics and no writes. The pointer `current_for_trim` returns is used
//! transiently for one `&self` read-only accessor call and is never stored,
//! bound to a name, or handed out — the same no-binding contract as the
//! sibling `dbg_current_*` observers in `src/global/sefer_alloc/diag.rs`.
//!
//! Gate: `bench-internals` (the diagnostic feature this observer exists for)
//! plus the availability of the own-free lane it reads
//! (`alloc-global` + `fastbin` + `not(hardened)`); the extra clauses are the
//! lane's own compile-time availability, not additional diagnostic opt-ins.

#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    not(feature = "hardened")
))]
use crate::global::tls_heap::current_for_trim;

#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    not(feature = "hardened")
))]
use crate::global::SeferAlloc;

#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    not(feature = "hardened")
))]
impl SeferAlloc {
    /// P496 (task #436): passive route-outcome observation of the calling
    /// thread's own heap for one numeric address. `None` = no live own heap
    /// has been bound on this thread (the caller must encode absence, never a
    /// fabricated zero). `Some((memo_hit, own_cache_hit, bank_hit))`:
    /// - `memo_hit` — the tier-1 memo `last_key == key`;
    /// - `own_cache_hit` — the exact-base `own_cache` slot holds
    ///   `cached_key == key` AND `cached_root.addr() == key`;
    /// - `bank_hit` — the exact bank slot holds `stored == !key` AND
    ///   `root.addr() == key`, where `key == addr & !(SEGMENT - 1)`. Under
    ///   `free-lane-own-bank` the slot holds the root alone.
    ///
    /// Read-only: no cache/memo write, no warming, no counter bump, no
    /// atomic. `bench-internals` only; `#[doc(hidden)]` — not public API.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_p496_route_observe(addr: usize) -> Option<(bool, bool, bool)> {
        let heap = current_for_trim()?;
        // SAFETY: `heap` is non-null and points to a live `HeapCore` in a
        // registry slot owned by THIS thread — `current_for_trim` only
        // returns `Some` for an already-bound own-thread slot (the same
        // single-writer invariant `alloc`/`dealloc` and `trim_current_thread`
        // rely on), and we are ON that thread. The called accessor is a
        // read-only `&self` diagnostic probe; the pointer is used
        // transiently for this one call and is not stored, bound or handed
        // out, and no allocator state is mutated.
        #[allow(unsafe_code)]
        let observed = unsafe { (*heap).dbg_p496_route_probe(addr) };
        Some(observed)
    }
}
