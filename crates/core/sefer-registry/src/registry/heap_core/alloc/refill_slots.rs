use crate::registry::heap_core::HeapCore;

impl HeapCore {
    /// One MAG refill attempt of class `c` straight into its empty magazine:
    /// the body `refill_magazine_slow` used to pass to
    /// `refill_with_large_rescue` as a closure.
    #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
    #[inline(always)]
    pub(super) fn refill_magazine_slots(&mut self, c: usize, want: usize) -> usize {
        let cur = &mut self.tcache.classes[c];
        // SAFETY (P2.2): the MAG arm of
        // `refill_class_bump_state_internal`'s contract is upheld exactly:
        // `issue_state` is `StateByte::MAG`; every filled slot stays
        // parked in THIS heap's own tcache magazine (`cur.slots`),
        // `finish_magazine_refill` (called by the caller with the same `n`)
        // flips the single issued block MAG → LIVE before it reaches any
        // user, and no MAG block is ever handed out unsafely (reclaim
        // rejects MAG under deferred-clear). `c` is a valid class index from
        // the caller's class table and `cur.slots[0..want]` are fresh,
        // unwritten magazine slots (empty-magazine refill invariant).
        #[allow(unsafe_code)]
        unsafe {
            self.core.refill_class_bump_state_internal(
                c,
                &mut cur.slots[0..want],
                crate::alloc_core::state_byte::StateByte::MAG,
            )
        }
    }

    /// The retry half of `refill_with_large_rescue` for a MAG refill that
    /// yielded nothing: the full Large rescue drain, then one more attempt.
    /// Cold: reached only when a refill found no block at all.
    #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
    #[cold]
    #[inline(never)]
    pub(super) fn refill_magazine_slots_after_rescue(&mut self, c: usize, want: usize) -> usize {
        self.drain_large_sidecar_ingress_rescue();
        self.refill_magazine_slots(c, want)
    }

    // P590 follow-up: the plain MAG refill (`refill_magazine_slow`) no longer
    // goes through this closure wrapper (it calls `refill_magazine_slots` /
    // `refill_magazine_slots_after_rescue` directly); the remaining callers
    // are the virgin MAG refill, `alloc_batch` and the full-rescue model hook.
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        any(
            feature = "batch-api",
            feature = "virgin-zero-skip",
            all(feature = "internals", feature = "bench-internals")
        )
    ))]
    #[cold]
    pub(super) fn refill_with_large_rescue(
        &mut self,
        mut refill: impl FnMut(&mut Self) -> usize,
    ) -> usize {
        let n = refill(self);
        if n != 0 {
            return n;
        }
        self.drain_large_sidecar_ingress_rescue();
        refill(self)
    }

    /// Logical full-table model: a refill succeeds only after an active Large
    /// route retires. The sweep and retry are the production helper above.
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        feature = "internals",
        feature = "bench-internals"
    ))]
    #[doc(hidden)]
    pub fn dbg_large_rescue_refill_model(&mut self) -> (usize, usize) {
        let live_before = self.core.dbg_active_kind_census().1;
        let mut attempts = 0;
        let n = self.refill_with_large_rescue(|heap| {
            attempts += 1;
            usize::from(heap.core.dbg_active_kind_census().1 < live_before)
        });
        (n, attempts)
    }
}
