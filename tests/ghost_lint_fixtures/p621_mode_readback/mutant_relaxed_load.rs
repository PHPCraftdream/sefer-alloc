// expect: not in the catalog table
// MUTANT: the passive mode readback load weakened Acquire -> Relaxed.
static CARVE_FIRST_FLAG: core::sync::atomic::AtomicU8 = core::sync::atomic::AtomicU8::new(0);

fn carve_first_mode_readback() -> Option<u8> {
    let state = CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Relaxed);
    match state {
        1 => Some(0),
        2 => Some(1),
        3 => Some(2),
        _ => None,
    }
}
