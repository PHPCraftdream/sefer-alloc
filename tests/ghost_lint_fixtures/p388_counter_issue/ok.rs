// excerpt of carve_first_flag (registry/carve_first_flag.rs) for the ghost lint fixture
// (task #388): note_issue — the bench-internals twin (the cfg attributes
// reproduce the real cfg context the catalog rule's cfg selector matches).
#[cfg(feature = "carve-first")]
mod carve_first_flag {
    use core::sync::atomic::{AtomicU64, Ordering};

    static CARVE_FIRST_ISSUES: AtomicU64 = AtomicU64::new(0);
    static CARVE_FIRST_BLOCKS_BEFORE_FIRST_DISCOVERY: AtomicU64 = AtomicU64::new(0);

    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    fn note_issue(blocks: usize) {
        // I4: the ISSUES event plus its BLOCKS_BEFORE_FIRST_DISCOVERY payload.
        CARVE_FIRST_ISSUES.fetch_add(1, Ordering::Relaxed);
        if blocks != 0 {
            CARVE_FIRST_BLOCKS_BEFORE_FIRST_DISCOVERY
                .fetch_add(blocks as u64, Ordering::Relaxed);
        }
    }
}
