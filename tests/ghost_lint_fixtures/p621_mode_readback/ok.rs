// Ghost-lint ordered-op excerpt of carve_first_flag (registry/carve_first_flag.rs)
// (task #548, P621): carve_first_mode_readback — the Acquire passive readback.
static CARVE_FIRST_FLAG: core::sync::atomic::AtomicU8 = core::sync::atomic::AtomicU8::new(0);

fn carve_first_mode_readback() -> Option<u8> {
    let state = CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Acquire);
    match state {
        1 => Some(0),
        2 => Some(1),
        3 => Some(2),
        _ => None,
    }
}
