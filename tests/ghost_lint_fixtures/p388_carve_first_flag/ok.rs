// excerpt of carve_first_flag (registry/carve_first_flag.rs) for the ghost lint fixture
// (task #388): the full ordered-op inventory of publish_carve_first.
static CARVE_FIRST_FLAG: core::sync::atomic::AtomicU8 = core::sync::atomic::AtomicU8::new(0);
static CARVE_FIRST_CONFIG_CONFLICTS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

fn publish_carve_first(value: bool) {
    let new_state = if value { 2u8 } else { 1u8 };
    // I2: settlement fast path reads Relaxed — publishers only need to know
    // that SOME value settled.
    if CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Relaxed) != 0 {
        // Conflict accounting: only when the settled value differs.
        let settled = CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Relaxed);
        let settled_true = settled == 2u8;
        if settled_true != value {
            CARVE_FIRST_CONFIG_CONFLICTS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
        }
        return;
    }
    // I1: first-config-wins — exactly one compare_exchange settles; AcqRel
    // success publishes the choice (and joins any prior winner's
    // publication), a Relaxed failure ordering is valid because the losing
    // CAS only re-enters the settled fast path.
    match CARVE_FIRST_FLAG.compare_exchange(
        0,
        new_state,
        core::sync::atomic::Ordering::AcqRel,
        core::sync::atomic::Ordering::Relaxed,
    ) {
        Ok(_) => {}
        Err(settled) => {
            // Losing-CAS conflict accounting.
            let settled_true = settled == 2u8;
            if settled_true != value {
                CARVE_FIRST_CONFIG_CONFLICTS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            }
        }
    }
}
