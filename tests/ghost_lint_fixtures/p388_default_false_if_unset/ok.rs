// Ghost-lint ordered-op excerpt of carve_first_flag (registry/carve_first_flag.rs) for the ghost lint fixture
// (task #388): publish_carve_first_if_unset — the DEFAULT-chain publish.
// This fixture (with mutant_relaxed_settle) is the only coverage for the default-if-unset
// helper; no integration test executes it.
static CARVE_FIRST_FLAG: core::sync::atomic::AtomicU8 = core::sync::atomic::AtomicU8::new(0);

fn publish_carve_first_if_unset(value: bool) {
    let new_state = if value { 2u8 } else { 1u8 };
    // I5: Relaxed fast-path read; after ANY settle this is a no-op that
    // counts NOTHING.
    if CARVE_FIRST_FLAG.load(core::sync::atomic::Ordering::Relaxed) != 0 {
        return;
    }
    // Same settle as publish_carve_first: AcqRel success, Relaxed failure.
    let _ = CARVE_FIRST_FLAG.compare_exchange(
        0,
        new_state,
        core::sync::atomic::Ordering::AcqRel,
        core::sync::atomic::Ordering::Relaxed,
    );
}
