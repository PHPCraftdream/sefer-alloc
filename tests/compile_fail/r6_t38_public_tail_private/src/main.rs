// R6-T38 compile-fail bait: in a build without `internals` the root
// `AllocCore` is the thin type, so the engine's methods do not exist on it
// (E0599), even with `production`. `RouteDirectory::register` needs no probe
// here: without `internals` the whole `registry` module is crate-private.
// Compiled ONLY by tests/regression_r6_t38_public_tail_private.rs as a child
// process, like the sibling fixtures under tests/compile_fail/ (own detached
// [workspace] table, never part of the root target set).

fn probe_segment_bases(core: &sefer_alloc::AllocCore) {
    let _ = core.segment_bases().count();
}

fn probe_evict_all(core: &mut sefer_alloc::AllocCore) {
    core.evict_all();
}

fn probe_canonical_block_of(core: &sefer_alloc::AllocCore) {
    let _ = core.canonical_block_of(core::ptr::null_mut());
}

fn main() {
    let _ = (
        probe_segment_bases,
        probe_evict_all,
        probe_canonical_block_of,
    );
}
