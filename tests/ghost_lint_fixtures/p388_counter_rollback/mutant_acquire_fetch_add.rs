// expect: not in the catalog table
// excerpt of carve_first_flag (registry/carve_first_flag.rs) for the ghost lint fixture
// (task #388): note_rollback.
// MUTANT: the rollback RMW weakened Relaxed -> Acquire.
#[cfg(feature = "carve-first")]
mod carve_first_flag {
    use core::sync::atomic::{AtomicU64, Ordering};

    static CARVE_FIRST_ROLLBACKS: AtomicU64 = AtomicU64::new(0);

    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    fn note_rollback() {
        CARVE_FIRST_ROLLBACKS.fetch_add(1, Ordering::Acquire);
    }
}
