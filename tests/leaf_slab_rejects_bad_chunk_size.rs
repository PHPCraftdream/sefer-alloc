//! `take` is a safe fn: a chunk size it cannot carve is refused in every
//! build, not only by a debug assertion (audit 2026-12-24, task #621).
#![cfg(all(feature = "internals", feature = "alloc-global"))]
#![allow(unsafe_code)]

use sefer_segment::support::leaf_slab_impl::{give, take};

const CHUNK: usize = 4096;

#[test]
fn a_bad_chunk_size_is_refused_and_carves_nothing() {
    // This process allocates through the system allocator: the pool is ours.
    let first = take(CHUNK);
    assert!(!first.is_null());
    // `give` finds the header by masking, so the slab must start at an aligned
    // address even when the OS places the mapping elsewhere (old kernels, qemu).
    assert_eq!(first.addr() % (2 << 20), CHUNK);
    // Not a power of two, smaller than the header, a whole slab, and a size
    // other than the slab's: its carve would run past the slab.
    for bad in [0, 3 * CHUNK, 16, 2 << 20, 2 * CHUNK] {
        assert!(take(bad).is_null(), "{bad}");
    }
    let second = take(CHUNK);
    assert_eq!(second.addr(), first.addr() + CHUNK);
    // SAFETY: both taken above, given once.
    unsafe {
        give(first);
        give(second);
    }
}
