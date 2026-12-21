// expect: not in the catalog table
// MUTANT: a second compare_exchange settle after the first match.
static CARVE_FIRST_FLAG: core::sync::atomic::AtomicU8 = core::sync::atomic::AtomicU8::new(0);
static CARVE_FIRST_CONFIG_CONFLICTS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

fn publish_mode_impl(new_state: u8) {
    if CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Relaxed) != 0 {
        let settled = CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Relaxed);
        if settled != new_state {
            CARVE_FIRST_CONFIG_CONFLICTS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
        }
        return;
    }
    match CARVE_FIRST_FLAG.compare_exchange(
        0,
        new_state,
        core::sync::atomic::Ordering::AcqRel,
        core::sync::atomic::Ordering::Relaxed,
    ) {
        Ok(_) => {}
        Err(settled) => {
            if settled != new_state {
                CARVE_FIRST_CONFIG_CONFLICTS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            }
        }
    }
    let _ = CARVE_FIRST_FLAG.compare_exchange(
        0,
        new_state,
        core::sync::atomic::Ordering::AcqRel,
        core::sync::atomic::Ordering::Relaxed,
    );
}
