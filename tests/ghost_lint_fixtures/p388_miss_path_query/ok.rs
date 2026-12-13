// excerpt of carve_first_flag (registry/carve_first_flag.rs) for the ghost lint fixture
// (task #388): carve_first_enabled — the refill-miss query.
static CARVE_FIRST_FLAG: core::sync::atomic::AtomicU8 = core::sync::atomic::AtomicU8::new(0);

fn carve_first_enabled() -> bool {
    // I2: Acquire so a concurrent first publication is observed coherently.
    CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Acquire) == 2
}
