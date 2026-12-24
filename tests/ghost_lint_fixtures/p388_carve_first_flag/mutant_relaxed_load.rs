// expect: not in the catalog table
// excerpt of carve_first_flag (registry/carve_first_flag.rs) for the ghost lint fixture
// (task #388): the full ordered-op inventory of publish_carve_first.
// MUTANT: the settlement fast-path load weakened Relaxed -> Acquire.
static CARVE_FIRST_FLAG: core::sync::atomic::AtomicU8 = core::sync::atomic::AtomicU8::new(0);
static CARVE_FIRST_CONFIG_CONFLICTS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

fn publish_carve_first(value: bool) {
    let new_state = if value { 2u8 } else { 1u8 };
    if CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Acquire) != 0 {
        let settled = CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Relaxed);
        let settled_true = settled == 2u8;
        if settled_true != value {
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
            let settled_true = settled == 2u8;
            if settled_true != value {
                CARVE_FIRST_CONFIG_CONFLICTS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            }
        }
    }
}
