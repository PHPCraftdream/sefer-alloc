// expect: not in the catalog table
// excerpt of carve_first_flag (registry/carve_first_flag.rs) for the ghost lint fixture
// (task #388): note_issue.
// MUTANT: the ISSUES RMW weakened Relaxed -> Acquire.
#[cfg(feature = "carve-first")]
mod carve_first_flag {
    use core::sync::atomic::{AtomicU64, Ordering};

    static CARVE_FIRST_ISSUES: AtomicU64 = AtomicU64::new(0);
    static CARVE_FIRST_BLOCKS_BEFORE_FIRST_DISCOVERY: AtomicU64 = AtomicU64::new(0);

    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    fn note_issue(blocks: usize) {
        CARVE_FIRST_ISSUES.fetch_add(1, Ordering::Acquire);
        if blocks != 0 {
            CARVE_FIRST_BLOCKS_BEFORE_FIRST_DISCOVERY
                .fetch_add(blocks as u64, Ordering::Relaxed);
        }
    }
}
