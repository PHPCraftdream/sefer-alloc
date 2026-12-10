// expect: not in the catalog table
struct SeferAlloc;
impl SeferAlloc {
    fn dbg_slow_path_counters() -> [u64; 13] {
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
        P371_NO_CURSOR_THEN_DISCOVERY_MAGAZINE.load(Ordering::Relaxed),
        P371_FIND_IMPL_FORCED_RESCUE_CALLS.load(Ordering::Relaxed),
        ]
    }
}
