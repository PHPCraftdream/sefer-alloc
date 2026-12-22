// expect: not in the catalog table
// MUTANT: an extra conflict-counter write in the default-chain helper.
static CARVE_FIRST_FLAG: core::sync::atomic::AtomicU8 = core::sync::atomic::AtomicU8::new(0);
static CARVE_FIRST_CONFIG_CONFLICTS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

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
    CARVE_FIRST_CONFIG_CONFLICTS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
}
