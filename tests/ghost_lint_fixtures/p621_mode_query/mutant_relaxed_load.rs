// expect: not in the catalog table
// MUTANT: the mode query load weakened Acquire -> Relaxed.
static CARVE_FIRST_FLAG: core::sync::atomic::AtomicU8 = core::sync::atomic::AtomicU8::new(0);

fn carve_first_mode() -> u8 {
    match CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Relaxed) {
        1 => 0,
        2 => 1,
        3 => 2,
        _ => 0,
    }
}
