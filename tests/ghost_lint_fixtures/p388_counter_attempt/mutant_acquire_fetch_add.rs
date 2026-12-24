// expect: not in the catalog table
// excerpt of carve_first_flag (registry/carve_first_flag.rs) for the ghost lint fixture
// (task #388): note_attempt.
// MUTANT: the attempt counter RMW weakened Relaxed -> Acquire.
#[cfg(feature = "carve-first")]
mod carve_first_flag {
    use core::sync::atomic::{AtomicU64, Ordering};

    static CARVE_FIRST_ATTEMPTS: AtomicU64 = AtomicU64::new(0);

    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    fn note_attempt() {
        CARVE_FIRST_ATTEMPTS.fetch_add(1, Ordering::Acquire);
    }
}
