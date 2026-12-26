//! Exclusive cold trim for [`HeapCore`].

use crate::registry::heap_core::HeapCore;

impl HeapCore {
    #[doc(hidden)]
    pub const BACKGROUND_INGRESS_BUDGET: usize = 64;

    /// Production teardown trim (task #95 / N1): flush every tcache class,
    /// drain the small-segment pool, and evict the entire large cache.
    ///
    /// Called by the TLS `LeaseReleaseGuard::drop` on thread exit, BEFORE the
    /// `HeapLease::drop` CAS flips the slot `LIVE → FREE`. At that
    /// point this thread is still the slot's sole owner/writer (same
    /// single-writer window every other mutation relies on), so no
    /// cross-thread quiescence is needed.
    ///
    /// **Why:** without this trim, a wave of short-lived threads leaves
    /// tcache-buffered blocks, pooled small segments (up to 16 MiB each),
    /// and cached large spans pinned on each recycled slot — RSS/commit
    /// stays proportional to the peak thread count, not the current load.
    /// Draining here returns retained memory to the OS on the cold thread-
    /// exit path (never on the alloc/dealloc hot path).
    ///
    /// Each sub-operation carries its own feature gate; in a build without
    /// the relevant feature the corresponding step compiles to nothing.
    #[doc(hidden)]
    pub fn trim_for_recycle(&mut self) {
        // P660 (task #660): bench-only full-trim release accounting — the
        // byte delta of the three per-bucket release counters across this
        // trim is charged once to the cumulative full-release slot (stats
        // slot 3). Plain owner-private fields (single-writer, no atomics);
        // compiled out without the gate.
        #[cfg(all(
            feature = "bench-internals",
            feature = "internals",
            feature = "alloc-decommit"
        ))]
        let p660_before = self.core.dbg_p660_stats();
        // Terminal sidecars require a full, bounded sweep independent of dirty
        // hints. Retire detached records before flushing magazines or releasing
        // reservations; a pre-publication producer keeps its outstanding credit.
        let _ = self.drain_sidecar_ingress();
        self.trim_cold_retention();
        #[cfg(all(
            feature = "bench-internals",
            feature = "internals",
            feature = "alloc-decommit"
        ))]
        {
            let p660_after = self.core.dbg_p660_stats();
            let p660_full = p660_after[0]
                .saturating_sub(p660_before[0])
                .saturating_add(p660_after[1].saturating_sub(p660_before[1]))
                .saturating_add(p660_after[2].saturating_sub(p660_before[2]));
            self.core.dbg_p660_note_full_release(p660_full);
        }
    }

    /// `dense-large-huge`: a new claimant of this slot starts with a closed
    /// gate. Called at the re-claim only: a trim keeps the gate.
    #[cfg(feature = "dense-large-huge")]
    pub(crate) fn close_dense_large_gate(&mut self) {
        self.core.reset_dense_large_gate();
    }

    /// A worker visit cuts only a bounded ingress prefix, retaining the
    /// independent cold cache/pool policy of the strict trim.
    #[doc(hidden)]
    pub fn background_maintenance_step(&mut self, budget: usize) -> (usize, usize) {
        let result = self.background_ingress_step(budget);
        self.trim_cold_retention();
        result
    }

    /// Ingress-only worker step for the shared fallback heap (R6-T27 /
    /// R6-CC-7): the fallback heap is shared and can be actively serving
    /// allocations while the worker runs, so the cold-retention trim
    /// (tcache flush, pool drain, evict, munmap) is decided by the caller's
    /// idle policy in `global::maintenance_service` instead of running on
    /// every visit.
    #[doc(hidden)]
    pub fn background_fallback_step(&mut self, budget: usize) -> (usize, usize) {
        self.background_ingress_step(budget)
    }

    fn background_ingress_step(&mut self, budget: usize) -> (usize, usize) {
        let result = self
            .core
            .drain_sidecar_ingress_bounded(&mut self.background_cursor, budget);
        // Ph4c mutant catcher #12: count every bounded step so a mutant that
        // runs `with_core` (hence this step) twice per maintained slot in
        // `maintenance_pass` becomes observable (measurement-only, Relaxed).
        #[cfg(feature = "bench-internals")]
        crate::alloc_core::BACKGROUND_INGRESS_STEP_CALLS
            .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
        result
    }

    fn trim_cold_retention(&mut self) {
        // Flush every tcache class → blocks return to segments → segments
        // may empty → decommit/release or pool.
        #[cfg(feature = "fastbin")]
        self.flush_all_tcache();
        // Drain the small-segment hysteresis pool → release every pooled
        // segment to the OS. Evict the entire large cache → release every
        // cached span.
        #[cfg(feature = "alloc-decommit")]
        {
            self.core.drain_small_pool();
            self.core.release_empty_current_small_for_trim();
            self.core.evict_all();
        }
        #[cfg(feature = "alloc-segment-directory")]
        self.core.release_directory_for_cold_trim();
    }
}
