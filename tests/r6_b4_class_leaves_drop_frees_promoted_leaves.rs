//! B4-R6: ClassLeaves::Drop frees exactly the leaves whose presence bits the
//! owner's promotion set — verified through the quiescent System-totals
//! oracle (requested alloc/zeroed/free bytes and call counts; a promoted leaf
//! is one logical 256-byte request, leaves share System chunks) and the actual
//! chunk-request counters.
// Off with `class-run-records`: its preparations take run descriptors, not leaves.
#![cfg(not(feature = "class-run-records"))]
#![cfg(all(
    feature = "alloc-global",
    feature = "internals",
    feature = "bench-internals"
))]

use std::sync::Mutex;

use sefer_alloc::registry::segment_route::{RouteDirectory, RouteKind, SmallSidecar};

const SEGMENT: usize = 4 * 1024 * 1024;
const LEAF: usize = 4096;

// The System totals are process-global; serialize the test binary.
static TEST_LOCK: Mutex<()> = Mutex::new(());

#[test]
fn drop_frees_exactly_the_promoted_leaves() {
    let _guard = TEST_LOCK.lock().unwrap();
    let before = SmallSidecar::system_totals_for_test();
    let directory = RouteDirectory::new();
    let reservation = aligned_vmem::reserve_aligned(SEGMENT, SEGMENT).unwrap();
    let root = reservation.as_ptr();
    let route = unsafe { directory.register(root, SEGMENT, root, 21, RouteKind::Small) }.unwrap();
    let sidecar = route.small_sidecar().unwrap();
    // Leaves spanning three presence words (0/1/63 -> word 0, 64 -> word 1,
    // 1023 -> word 15 bit 63).
    let promoted = [0usize, 1, 63, 64, 1023];
    for &leaf in &promoted {
        assert!(route.prepare_small((leaf * LEAF) as u32, 1), "leaf {leaf}");
    }
    assert_eq!(sidecar.mixed_leaves_for_test(), promoted.len());
    // Task #223: the sidecar backing is the OS-zeroed VM span, so the
    // System totals carry ONLY the promoted-leaf requests.
    let leaf_bytes = promoted.len() * 256;
    let live = SmallSidecar::system_totals_for_test();
    assert_eq!(live.0 - before.0, leaf_bytes);
    // Nothing is zeroed: the heap fallback constructs the sidecar in place
    // over System.alloc, and leaf spills are unzeroed.
    assert_eq!(live.1 - before.1, 0);
    assert_eq!(live.2 - before.2, 0);
    assert_eq!(live.3 - before.3, promoted.len());
    assert_eq!(live.4 - before.4, 0);

    // Unlink the route while a pin still holds the sidecar: nothing freed.
    let pin = directory.lookup(root).unwrap();
    drop(route);
    let held = SmallSidecar::system_totals_for_test();
    assert_eq!(held.2 - before.2, 0);

    // Last pin dropped: the Drop frees exactly the promoted leaves (the
    // OS-zeroed span backing is released by its own reservation Drop).
    drop(pin);
    let after = SmallSidecar::system_totals_for_test();
    assert_eq!(after.2 - before.2, leaf_bytes);
    assert_eq!(after.3 - before.3, promoted.len());
    assert_eq!(after.4 - before.4, promoted.len());
    assert_eq!(after.0 - before.0, after.2 - before.2);
    assert_eq!(after.1 - before.1, 0);
    drop(reservation);
}

/// Leaves are carved from chunks of 16; the first four chunks of a table come from System. Promoting
/// `promotions` leaves (in an order unrelated to their indices) takes `promotions.div_ceil(16)` chunk
/// requests, and the last pin's Drop returns all of them.
fn check_chunks_returned(promotions: usize) {
    let chunks = promotions.div_ceil(16);
    let _guard = TEST_LOCK.lock().unwrap();
    let (chunk_allocs0, chunk_frees0) = SmallSidecar::chunk_totals_for_test();
    let directory = RouteDirectory::new();
    let reservation = aligned_vmem::reserve_aligned(SEGMENT, SEGMENT).unwrap();
    let root = reservation.as_ptr();
    let route = unsafe { directory.register(root, SEGMENT, root, 21, RouteKind::Small) }.unwrap();
    let sidecar = route.small_sidecar().unwrap();
    // 7 is coprime with 1024, so `i * 7 % 1024` visits `promotions` distinct leaves.
    for i in 0..promotions {
        let leaf = i * 7 % 1024;
        assert!(route.prepare_small((leaf * LEAF) as u32, 1), "leaf {leaf}");
        let (allocs, frees) = SmallSidecar::chunk_totals_for_test();
        assert_eq!(allocs - chunk_allocs0, i / 16 + 1, "after {} leaves", i + 1);
        assert_eq!(frees - chunk_frees0, 0);
    }
    assert_eq!(sidecar.mixed_leaves_for_test(), promotions);
    // Unlink while a pin holds the sidecar: no chunk is freed yet.
    let pin = directory.lookup(root).unwrap();
    drop(route);
    let (allocs, frees) = SmallSidecar::chunk_totals_for_test();
    assert_eq!(allocs - chunk_allocs0, chunks);
    assert_eq!(frees - chunk_frees0, 0);
    // Last pin dropped: Drop returns every chunk.
    drop(pin);
    let (allocs, frees) = SmallSidecar::chunk_totals_for_test();
    assert_eq!(allocs - chunk_allocs0, chunks);
    assert_eq!(frees - chunk_frees0, chunks);
    drop(reservation);
}

#[test]
fn leaves_share_system_chunks_and_drop_frees_every_chunk() {
    check_chunks_returned(33);
}

/// 49 promotions fill chunks 0 to 3, the four chunks that always come from System (the leaf pool serves
/// chunk 4 and up on Linux).
#[test]
fn drop_frees_all_four_system_chunks() {
    check_chunks_returned(49);
}
