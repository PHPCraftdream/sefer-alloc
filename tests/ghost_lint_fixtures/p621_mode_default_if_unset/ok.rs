// Ghost-lint ordered-op excerpt of carve_first_flag (registry/carve_first_flag.rs)
// (task #548, P621): publish_carve_first_mode_if_unset — the default-chain if-unset publish.
static CARVE_FIRST_FLAG: core::sync::atomic::AtomicU8 = core::sync::atomic::AtomicU8::new(0);

fn publish_carve_first_mode_if_unset(new_state: u8) {
    if CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Relaxed) != 0 {
        return;
    }
    let _ = CARVE_FIRST_FLAG.compare_exchange(
        0,
        new_state,
        core::sync::atomic::Ordering::AcqRel,
        core::sync::atomic::Ordering::Relaxed,
    );
}
