// expect: not in the catalog table
// excerpt of carve_first_flag (registry/carve_first_flag.rs) for the ghost lint fixture
// (task #388): dbg_counter_snapshot.
// MUTANT: the config-conflicts snapshot load weakened Relaxed -> Acquire.
#[cfg(feature = "carve-first")]
mod carve_first_flag {
    use core::sync::atomic::{AtomicU64, Ordering};

    static CARVE_FIRST_ATTEMPTS: AtomicU64 = AtomicU64::new(0);
    static CARVE_FIRST_ISSUES: AtomicU64 = AtomicU64::new(0);
    static CARVE_FIRST_BLOCKS_BEFORE_FIRST_DISCOVERY: AtomicU64 = AtomicU64::new(0);
    static CARVE_FIRST_RESCUE_FALLBACKS: AtomicU64 = AtomicU64::new(0);
    static CARVE_FIRST_ROLLBACKS: AtomicU64 = AtomicU64::new(0);
    static CARVE_FIRST_CONFIG_CONFLICTS: AtomicU64 = AtomicU64::new(0);

    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    fn dbg_counter_snapshot() -> (u64, u64, u64, u64, u64, u64) {
        (
            CARVE_FIRST_ATTEMPTS.load(Ordering::Relaxed),
            CARVE_FIRST_ISSUES.load(Ordering::Relaxed),
            CARVE_FIRST_BLOCKS_BEFORE_FIRST_DISCOVERY.load(Ordering::Relaxed),
            CARVE_FIRST_RESCUE_FALLBACKS.load(Ordering::Relaxed),
            CARVE_FIRST_ROLLBACKS.load(Ordering::Relaxed),
            CARVE_FIRST_CONFIG_CONFLICTS.load(Ordering::Acquire),
        )
    }
}
