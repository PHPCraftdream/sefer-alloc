//! Task #366: passive realloc-observability accessors on [`SeferAlloc`].
//!
//! All storage and increments live in
//! `sefer_alloc_core::alloc_core::alloc_core::counters` behind
//! `bench-internals` (process-wide `AtomicU64`, Relaxed — diagnostic only,
//! never a synchronization primitive); this module adds ONLY the read side,
//! so a caller can snapshot counters without binding or materializing a heap
//! (the accessors touch no TLS, no registry slot and no allocator state).
//! Reads return 0 unless `bench-internals` is on.

#[cfg(feature = "bench-internals")]
use super::SeferAlloc;

#[cfg(feature = "bench-internals")]
impl SeferAlloc {
    /// Task #366: snapshot of the realloc observability counters. Order is
    /// positional and pinned by `tests/p392_realloc_counters.rs`; see the
    /// `REALLOC_*` statics in `alloc_core::alloc_core::counters`:
    ///
    /// - `[0]` `REALLOC_CALLS` — realloc API calls with a non-null `ptr`,
    ///   counted at the non-overlapping entry points (`HeapCore::realloc`,
    ///   `AllocCore::realloc`, and the `exact-object-proto` root bypass) so
    ///   each call counts exactly once (no double-count on the normal
    ///   `SeferAlloc` → `HeapCore` route);
    /// - `[1]` `REALLOC_INPLACE_OK` — successful in-place GROWTHS (strict
    ///   growth: `new_size > old_layout.size()`) via OPT-F same-class,
    ///   OPT-G grow-in-span, or reserved-capacity commit — same-size
    ///   in-place resizes and shrinks are NOT counted; never moves, never
    ///   byte contributors;
    /// - `[2]` `REALLOC_MOVE_DEST_SMALL` — successful moves whose fresh
    ///   destination is Small;
    /// - `[3]` `REALLOC_MOVE_DEST_LARGE_REALLOC_MOVE` — successful moves to a
    ///   Large destination carved with `ReservationOrigin::ReallocMove`
    ///   (move legs + the Small→Large promotion);
    /// - `[4]` `REALLOC_MOVE_DEST_LARGE_ALLOC` — successful moves to a Large
    ///   destination born of the ordinary `alloc` route
    ///   (`ReservationOrigin::Alloc`; `exact-object-proto` path only);
    /// - `[5]` `REALLOC_MOVE_BYTES` — cumulative bytes copied by all
    ///   successful moves (`min(old, new)` on the move legs, the promotion's
    ///   actual copied size);
    /// - `[6]` `REALLOC_MOVE_ORIGIN_REALLOC_MOVE` — origin total (task #392):
    ///   successful moves whose destination was carved through the
    ///   ReallocMove-origin move route, across BOTH destination classes
    ///   (Small/ReallocMove = `[6]` − `[3]`);
    /// - `[7]` `REALLOC_MOVE_ORIGIN_ALLOC` — origin total (task #392):
    ///   successful moves whose destination came from the ordinary `alloc`
    ///   route (`ReservationOrigin::Alloc`; `exact-object-proto` path only),
    ///   across BOTH destination classes (Small/Alloc = `[7]` − `[4]`).
    ///
    /// Diagnostic only (Relaxed); no heap binding or materialization.
    #[cfg(feature = "bench-internals")]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_realloc_counters() -> [u64; 8] {
        use crate::alloc_core::{
            REALLOC_CALLS, REALLOC_INPLACE_OK, REALLOC_MOVE_BYTES, REALLOC_MOVE_DEST_LARGE_ALLOC,
            REALLOC_MOVE_DEST_LARGE_REALLOC_MOVE, REALLOC_MOVE_DEST_SMALL,
            REALLOC_MOVE_ORIGIN_ALLOC, REALLOC_MOVE_ORIGIN_REALLOC_MOVE,
        };
        use core::sync::atomic::Ordering;
        [
            REALLOC_CALLS.load(Ordering::Relaxed),
            REALLOC_INPLACE_OK.load(Ordering::Relaxed),
            REALLOC_MOVE_DEST_SMALL.load(Ordering::Relaxed),
            REALLOC_MOVE_DEST_LARGE_REALLOC_MOVE.load(Ordering::Relaxed),
            REALLOC_MOVE_DEST_LARGE_ALLOC.load(Ordering::Relaxed),
            REALLOC_MOVE_BYTES.load(Ordering::Relaxed),
            REALLOC_MOVE_ORIGIN_REALLOC_MOVE.load(Ordering::Relaxed),
            REALLOC_MOVE_ORIGIN_ALLOC.load(Ordering::Relaxed),
        ]
    }
}
