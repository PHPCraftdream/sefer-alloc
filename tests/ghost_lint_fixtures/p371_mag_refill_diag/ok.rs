// P371 discovery tallies fire for MAG-issue_state refills only
// (issue_state == StateByte::MAG); the LIVE batch-API arm never creates a
// P371 magazine event. Shape below mirrors the MAG arm.
struct AllocCore;
impl AllocCore {
    fn refill_class_bump_impl(
        &mut self,
        class_idx: usize,
        out: &mut [*mut u8],
        issue_state: u8,
        window: &mut u8,
    ) -> usize {
        crate::alloc_core::alloc_core::S1_REFILL_EVENTS.fetch_add(1, Ordering::Relaxed);
        #[allow(unused_variables)]
        let found_seg = {
            // P371: the two cohorts are INDEPENDENT event populations counted
            // per OCCURRENCE — the fetch_add carries the ACCUMULATED pending
            // per-cohort event count (a refill can be BOTH, with several
            // cursor hits/misses before one discovery tally).
            if window & 1 != 0 {
                crate::alloc_core::P371_CURSOR_HIT_FOLLOWED_BY_DISCOVERY.fetch_add(u64::from(window & 1), Ordering::Relaxed);
            }
            if window & 2 != 0 {
                crate::alloc_core::P371_CURSOR_MISS_THEN_DISCOVERY_MAGAZINE.fetch_add(u64::from(window & 2), Ordering::Relaxed);
            }
            window = 0;
            self.find_segment_with_free(class_idx)
        };
        #[cfg(feature = "alloc-stats")]
        directory_stats::directory_rescue_oom_avoided()
            .fetch_add(1, Ordering::Relaxed);
        0
    }
}
