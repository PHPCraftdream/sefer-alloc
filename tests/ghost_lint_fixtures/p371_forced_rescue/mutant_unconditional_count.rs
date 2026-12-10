// expect: not in the catalog table
#[cfg(feature = "bench-internals")]
fn note_p371_forced_rescue() {
    P371_FIND_IMPL_FORCED_RESCUE_CALLS.fetch_add(1, Ordering::Relaxed);
    P371_FIND_IMPL_FORCED_RESCUE_CALLS.fetch_add(1, Ordering::Relaxed);
}
