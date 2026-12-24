// excerpt of carve_first_flag (registry/carve_first_flag.rs) for the ghost lint fixture
// (task #388): note_attempt — the bench-internals twin (the cfg attributes
// reproduce the real cfg context the catalog rule's cfg selector matches).
#[cfg(feature = "carve-first")]
mod carve_first_flag {
    use core::sync::atomic::{AtomicU64, Ordering};

    static CARVE_FIRST_ATTEMPTS: AtomicU64 = AtomicU64::new(0);

    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    fn note_attempt() {
        // I4: exactly one Relaxed fetch_add per carve attempt.
        CARVE_FIRST_ATTEMPTS.fetch_add(1, Ordering::Relaxed);
    }
}
