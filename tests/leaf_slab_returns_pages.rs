//! The process-wide pool of class-table chunks gives the pages of empty slabs
//! back to the OS and uses their addresses again (audit 2026-12-24, F5).
#![cfg(all(
    target_os = "linux",
    not(miri),
    feature = "internals",
    feature = "alloc-global"
))]
#![allow(unsafe_code)]

use sefer_segment::support::leaf_slab_impl::{counts, give, take};
use std::collections::HashSet;

const CHUNK: usize = 4096;
/// The first chunk of a slab is its header.
const PER_SLAB: usize = (2 << 20) / CHUNK - 1;
const SLABS: usize = 7;
const KEPT: usize = 4;

/// Whether a page given back reads zero afterwards: qemu user mode answers
/// success without discarding anything.
fn discard_is_real() -> bool {
    let page = aligned_vmem::page_size();
    let probe = aligned_vmem::reserve_aligned(page, page).expect("probe page");
    // SAFETY: the page is ours, mapped and written before it is read.
    unsafe {
        probe.as_ptr().write_volatile(0xAB);
        aligned_vmem::try_decommit(probe.as_ptr(), 0, page).expect("discard");
        probe.as_ptr().read_volatile() == 0
    }
}

fn take_all() -> Vec<*mut u8> {
    let v: Vec<_> = (0..SLABS * PER_SLAB).map(|_| take(CHUNK)).collect();
    assert!(v.iter().all(|p| !p.is_null()));
    assert_eq!(v.iter().collect::<HashSet<_>>().len(), v.len());
    v
}

#[test]
fn empty_slabs_return_their_pages_and_are_used_again() {
    // This process allocates through the system allocator: the pool is ours.
    assert_eq!(counts(), (0, 0));
    let first = take_all();
    assert_eq!(counts(), (SLABS, 0));
    for &p in &first {
        // SAFETY: a chunk of `CHUNK` bytes in our hands.
        unsafe { p.write_bytes(0xAB, CHUNK) };
    }
    // Every second chunk: no slab is empty yet.
    for &p in first.iter().step_by(2) {
        // SAFETY: taken above, given once.
        unsafe { give(p) };
    }
    assert_eq!(counts(), (SLABS, 0));
    for &p in first.iter().skip(1).step_by(2) {
        // SAFETY: as above.
        unsafe { give(p) };
    }
    assert_eq!(counts(), (SLABS, SLABS - KEPT));

    let second = take_all();
    assert_eq!(counts(), (SLABS, 0), "returned slabs are used again");
    let expected = if discard_is_real() {
        (SLABS - KEPT) * PER_SLAB
    } else {
        eprintln!("no discard here: only the bookkeeping is checked");
        0
    };
    // The last byte: `give` writes only the first word of a chunk.
    let zero = second
        .iter()
        // SAFETY: inside the chunk.
        .filter(|p| unsafe { p.add(CHUNK - 1).read() } == 0)
        .count();
    assert_eq!(zero, expected, "the pages were given back");
    for p in second {
        // SAFETY: taken above, given once.
        unsafe { give(p) };
    }
}
