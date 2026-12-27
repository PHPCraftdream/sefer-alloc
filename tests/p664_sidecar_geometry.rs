//! Task #664 behavioral geometry regression for the Linux sidecar slab
//! pool bench hook: the hook's `sidecar_pool_take()` must drive the pool
//! at the REAL `SmallSidecar` geometry (`core::mem::size_of::<SmallSidecar>()`,
//! page-rounded by the pool), not any hard-coded span size. Prepopulation
//! uses the real registration path of
//! `tests/p223_small_sidecar_zero_free_backing.rs` (dense-heap registrations
//! carve sidecar spans out of a 2 MiB slab); a hook span taken between
//! real registrations must come from the SAME pool free list, must not
//! bump the fresh-reserve counter, and the following real registration
//! must still observe the documented all-zero sidecar state. The pool's
//! span geometry is FIXED at the first carve (`take_slab_span` pins
//! `pool.span` and returns `None` on any later mismatched rounded span),
//! so a hook built on a wrong (e.g. historical 32 KiB) span size is
//! REJECTED — the `sidecar_pool_take()` call refuses and the test goes
//! red on that explicit rejection, not on speculative corruption of the
//! next real carve. Linux only; no mocks.
#![cfg(all(
    feature = "production",
    feature = "internals",
    feature = "bench-internals",
    not(miri),
    target_os = "linux"
))]

use std::sync::Mutex;

use sefer_alloc::alloc_core::pool_hooks::{sidecar_pool_reserve_counts, sidecar_pool_take};
use sefer_alloc::registry::segment_route::{
    RouteDirectory, RouteKind, RouteRegistration, SmallSidecar,
};

const SEGMENT: usize = 4 * 1024 * 1024;
/// `SidecarBitmap::WORDS`: one u64 per 64 granules (the `p223` shape).
const WORDS: usize = 4096;
/// `SLAB_FROM_SIDECAR` of `small_sidecar_backing.rs`: from this many live
/// VM-backed sidecars on, new spans are carved from the 2 MiB slab pool.
const SLAB_THRESHOLD: usize = 4;
const N: usize = 8;

/// Same serialization discipline as `p223`: the process-lifetime counters
/// (`sidecar_backing_counts_for_test`, the pool's fresh-reserve counter)
/// are shared with the rest of the test binary and libtest runs tests in
/// parallel — hold the lock across every snapshot/delta pair.
static TEST_LOCK: Mutex<()> = Mutex::new(());

fn seg_reservation() -> aligned_vmem::Reservation {
    aligned_vmem::reserve_aligned(SEGMENT, SEGMENT).unwrap()
}

// SAFETY: root is a live, SEGMENT-aligned reservation, matching
// `register`'s contract (the `p223` registration pattern, unchanged).
fn register_small<'a>(directory: &'a RouteDirectory, root: *mut u8) -> RouteRegistration<'a> {
    unsafe { directory.register(root, SEGMENT, root, 9, RouteKind::Small) }.unwrap()
}

#[test]
fn slab_pool_hook_take_matches_real_smallsidecar_geometry() {
    let _guard = TEST_LOCK.lock().unwrap();
    let counts_before = SmallSidecar::sidecar_backing_counts_for_test();
    let slab_before = SmallSidecar::slab_backed_sidecars_for_test();
    let reserves_before = sidecar_pool_reserve_counts();
    let directory = RouteDirectory::new();
    let mut reservations = Vec::new();
    let mut routes = Vec::new();
    for _ in 0..N {
        let reservation = seg_reservation();
        let root = reservation.as_ptr();
        routes.push(register_small(&directory, root));
        reservations.push(reservation);
    }
    // REAL slab backing FIRST (the p223 path-activation oracle): past the
    // threshold every new sidecar is slab-carved.
    let live_before = counts_before.0.saturating_sub(counts_before.1);
    let expected_slab = (0..N).filter(|i| live_before + i >= SLAB_THRESHOLD).count();
    assert!(expected_slab >= 1, "the run must cross the slab threshold");
    assert_eq!(
        SmallSidecar::slab_backed_sidecars_for_test() - slab_before,
        expected_slab,
        "registrations past the threshold take slab spans, earlier ones private spans"
    );
    // One fresh 2 MiB slab serves all the carves: exactly one
    // fresh-reserve activation for the whole prepopulation.
    let reserves_dense = sidecar_pool_reserve_counts();
    assert_eq!(
        reserves_dense - reserves_before,
        1,
        "prepopulation must activate exactly one fresh slab"
    );

    // The hook take: same pool, real geometry. It must succeed (the slab
    // has room) WITHOUT a fresh reserve — a free-list/bump carve only.
    let hook_guard =
        sidecar_pool_take().expect("sidecar slab pool must serve one real SmallSidecar-sized span");
    assert_eq!(
        sidecar_pool_reserve_counts(),
        reserves_dense,
        "hook take must NOT bump the fresh-reserve counter"
    );

    // Drop the hook span (the pool give path), then a REAL registration
    // must still carve a correct, all-zero sidecar. Rejection is the
    // failure mode, not corruption: the pool pins its rounded span at the
    // first carve (`pool.span`), and `take_slab_span` at a mismatched
    // rounded span (a hook compiled at a wrong span size) returns `None`
    // — the hook take above would have already refused. A matching take
    // that then produced non-all-zero state is caught by the assertions
    // below.
    drop(hook_guard);
    let reservation = seg_reservation();
    let root = reservation.as_ptr();
    let extra = register_small(&directory, root);
    let sidecar = extra.small_sidecar().expect("registration is VM-backed");
    assert_eq!(
        SmallSidecar::slab_backed_sidecars_for_test() - slab_before,
        expected_slab + 1,
        "the post-hook registration is slab-carved too"
    );
    assert_eq!(sidecar.mixed_leaves_for_test(), 0, "all-zero mixed slots");
    for word in 0..WORDS {
        assert_eq!(
            sidecar.pending_word_for_test(word),
            0,
            "pending word {word}"
        );
    }
    for granule in 0..262_144 {
        let offset = (granule * 16) as u32;
        assert_eq!(sidecar.class_at_for_test(offset), None, "class {granule}");
    }
    reservations.push(reservation);
    drop(extra);
}
