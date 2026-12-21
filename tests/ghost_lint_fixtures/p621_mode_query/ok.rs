// Ghost-lint ordered-op excerpt of carve_first_flag (registry/carve_first_flag.rs)
// (task #548, P621): carve_first_mode — the Acquire mode query.
static CARVE_FIRST_FLAG: core::sync::atomic::AtomicU8 = core::sync::atomic::AtomicU8::new(0);

fn carve_first_mode() -> u8 {
    match CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Acquire) {
        1 => 0,
        2 => 1,
        3 => 2,
        _ => 0,
    }
}
