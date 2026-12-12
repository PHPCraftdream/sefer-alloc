// excerpt of carve_first_flag (registry/carve_first_flag.rs) for the ghost lint fixture
// (task #388): carve_first_readback — the passive judge/test readback.
static CARVE_FIRST_FLAG: core::sync::atomic::AtomicU8 = core::sync::atomic::AtomicU8::new(0);

fn carve_first_readback() -> Option<bool> {
    match CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Acquire) {
        1 => Some(false),
        2 => Some(true),
        _ => None,
    }
}
