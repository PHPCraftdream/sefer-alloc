// expect: not in the catalog table
// excerpt of carve_first_flag (registry/carve_first_flag.rs) for the ghost lint fixture
// (task #388): carve_first_enabled.
// MUTANT: the miss-path query load weakened Acquire -> Relaxed.
static CARVE_FIRST_FLAG: core::sync::atomic::AtomicU8 = core::sync::atomic::AtomicU8::new(0);

fn carve_first_enabled() -> bool {
    CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Relaxed) == 2
}
