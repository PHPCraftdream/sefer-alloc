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

    /// Task #371: snapshot of the P371 small slow-path counters (P395 §5.1
    /// callsite matrix). Passive read of the process-global atomics ONLY —
    /// no TLS, no `current_for_alloc`, no heap binding or materialization.
    /// Order is positional and pinned by `tests/p371_slow_path_counters.rs`;
    /// see the `P371_*` statics in `alloc_core::alloc_core::counters`:
    ///
    /// - `[0]` `B4_FIND_SEGMENT_CALLS` — discovery wrapper entries (existing
    ///   cohort, unchanged);
    /// - `[1]` / `[2]` `B4_CURSOR_HITS` / `B4_CURSOR_MISSES` — coarse
    ///   cursor-present outcome tallies (existing cohorts, unchanged; the
    ///   no-cursor fast path increments neither);
    /// - `[3]` `P371_CURSOR_HIT_ALLOC_COMPLETED` — scalar: cursor hit serves
    ///   the alloc with NO discovery call;
    /// - `[4]` `P371_CURSOR_HIT_REFILL_COMPLETED` — magazine: hit and the
    ///   refill loop finished with no later discovery in the SAME refill;
    /// - `[5]` `P371_CURSOR_HIT_FOLLOWED_BY_DISCOVERY` — magazine: hit,
    ///   discovery still invoked later in the SAME refill (no scalar analog);
    /// - `[6]` `P371_CURSOR_MISS_THEN_DISCOVERY_SCALAR` — scalar `Ok(None)`
    ///   (probe miss or empty pop) falling into the wrapper find;
    /// - `[7]` `P371_CURSOR_MISS_THEN_DISCOVERY_MAGAZINE` — magazine empty
    ///   batch drain falling into discovery;
    /// - `[8]` `P371_CURSOR_MISS_SHORT_REFILL` — magazine `Err(())` short
    ///   refill (`return filled`, NO scan);
    /// - `[9]` `P371_CURSOR_MISS_SCALAR_ERROR_PROPAGATED` — scalar `Err(())`
    ///   propagated with NO discovery call;
    /// - `[10]` / `[11]` `P371_NO_CURSOR_THEN_DISCOVERY_{SCALAR,MAGAZINE}` —
    ///   the no-cursor fast path per path (counted by neither hits nor
    ///   misses);
    /// - `[12]` `P371_FIND_IMPL_FORCED_RESCUE_CALLS` — direct forced-rescue
    ///   calls at the production callsites, OUTSIDE the counted wrapper.
    ///
    /// Event populations, never fractions (P395 §5.1: no
    /// `hits/(hits+find_calls)` or `hits/(hits+misses)` identity exists).
    /// Diagnostic only (Relaxed).
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_slow_path_counters() -> [u64; 13] {
        use crate::alloc_core::{
            B4_CURSOR_HITS, B4_CURSOR_MISSES, B4_FIND_SEGMENT_CALLS,
            P371_CURSOR_HIT_ALLOC_COMPLETED, P371_CURSOR_HIT_FOLLOWED_BY_DISCOVERY,
            P371_CURSOR_HIT_REFILL_COMPLETED, P371_CURSOR_MISS_SCALAR_ERROR_PROPAGATED,
            P371_CURSOR_MISS_SHORT_REFILL, P371_CURSOR_MISS_THEN_DISCOVERY_MAGAZINE,
            P371_CURSOR_MISS_THEN_DISCOVERY_SCALAR, P371_FIND_IMPL_FORCED_RESCUE_CALLS,
            P371_NO_CURSOR_THEN_DISCOVERY_MAGAZINE, P371_NO_CURSOR_THEN_DISCOVERY_SCALAR,
        };
        use core::sync::atomic::Ordering;
        [
            B4_FIND_SEGMENT_CALLS.load(Ordering::Relaxed),
            B4_CURSOR_HITS.load(Ordering::Relaxed),
            B4_CURSOR_MISSES.load(Ordering::Relaxed),
            P371_CURSOR_HIT_ALLOC_COMPLETED.load(Ordering::Relaxed),
            P371_CURSOR_HIT_REFILL_COMPLETED.load(Ordering::Relaxed),
            P371_CURSOR_HIT_FOLLOWED_BY_DISCOVERY.load(Ordering::Relaxed),
            P371_CURSOR_MISS_THEN_DISCOVERY_SCALAR.load(Ordering::Relaxed),
            P371_CURSOR_MISS_THEN_DISCOVERY_MAGAZINE.load(Ordering::Relaxed),
            P371_CURSOR_MISS_SHORT_REFILL.load(Ordering::Relaxed),
            P371_CURSOR_MISS_SCALAR_ERROR_PROPAGATED.load(Ordering::Relaxed),
            P371_NO_CURSOR_THEN_DISCOVERY_SCALAR.load(Ordering::Relaxed),
            P371_NO_CURSOR_THEN_DISCOVERY_MAGAZINE.load(Ordering::Relaxed),
            P371_FIND_IMPL_FORCED_RESCUE_CALLS.load(Ordering::Relaxed),
        ]
    }
}
