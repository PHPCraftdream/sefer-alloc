//! P648: the own-thread free lane refuses an address inside the metadata of its
//! segment, with the limit of that segment's kind. The first (Primordial)
//! segment has a longer metadata area than an ordinary Small one, and on
//! x86-64 Windows the lane holds the two limits as separate immediates.
//!
//! The state byte of a metadata granule is zero, so with `misuse-checks` it
//! would refuse the same address and hide a wrong limit. Each case therefore
//! writes the byte of a live block there first: only the payload-start check is
//! left to refuse the free. Red if the lane drops the check or uses the Small
//! limit for the first segment (the refinement assertion of the lane fires in
//! debug builds; in release the address is served by the next allocation).
//!
//! `hardened` compiles the lane out; `exact-object-proto` aborts on the
//! deliberately invalid frees below.

#![cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "internals",
    feature = "bench-internals",
    feature = "misuse-checks",
    not(feature = "hardened"),
    not(feature = "exact-object-proto")
))]

use std::alloc::Layout;

use sefer_alloc::alloc_core::segment_header::Layout as SegLayout;
use sefer_alloc::registry::{bootstrap, HeapCore, HeapRegistry};
use sefer_alloc::{CachedPayloadDecommit, SegmentLayout};

const SEGMENT: usize = 4 * 1024 * 1024;
const GRANULE: usize = 16;
const SIZE: usize = 64;
/// Fills the first segment within about a thousand allocations.
const FILL: usize = 4096;

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 8).unwrap()
}

/// The state byte of the granule at `off` in the segment of `p`.
fn state_byte_at(p: *mut u8, off: usize) -> *mut u8 {
    let base = p.wrapping_sub(p.addr() & (SEGMENT - 1));
    base.wrapping_add(SegLayout::state_byte_off() + off / GRANULE)
}

/// Two frees in the segment of `keep` make it the lane's next hit.
fn arm(heap: &mut HeapCore, blocks: [*mut u8; 2], size: usize, keep: *mut u8) {
    for p in blocks {
        assert_eq!(p.addr() & !(SEGMENT - 1), keep.addr() & !(SEGMENT - 1));
        // SAFETY: live, freed once with its layout.
        unsafe { heap.dealloc(p, layout(size)) };
    }
    let (memo, _, bank) = heap.dbg_p496_route_probe(keep.addr());
    assert!(memo || bank, "the lane does not find the segment");
}

/// Free the metadata address `off` of `keep`'s segment as a live-looking block.
fn assert_refused(heap: &mut HeapCore, keep: *mut u8, off: usize, live: u8) {
    let state = state_byte_at(keep, off);
    let bogus = keep
        .wrapping_sub(keep.addr() & (SEGMENT - 1))
        .wrapping_add(off);
    // SAFETY: a mapped metadata byte of a segment this thread's heap owns; no
    // block covers this granule, and the old value is put back below.
    let old = unsafe { state.replace(live) };
    assert_eq!(old, 0, "offset {off:#x} is not a metadata granule");
    // SAFETY: deliberately invalid free; the allocator must ignore it.
    unsafe { heap.dealloc(bogus, layout(SIZE)) };
    let next = heap.alloc(layout(SIZE));
    // SAFETY: as above.
    let after = unsafe { state.replace(old) };
    assert_ne!(
        next, bogus,
        "metadata offset {off:#x} was served as a block"
    );
    assert_eq!(after, live, "the refused free changed the state byte");
    // SAFETY: just allocated with this layout.
    unsafe { heap.dealloc(next, layout(SIZE)) };
}

#[test]
fn lane_refuses_metadata_addresses_of_both_segment_kinds() {
    const SMALL_END: usize = SegmentLayout::SMALL_META_END;
    const FIRST_END: usize = SegmentLayout::PRIMORDIAL_META_END;
    const { assert!(SMALL_END + GRANULE < FIRST_END) };

    let _ = bootstrap::ensure();
    let mut lease = HeapRegistry::dbg_claim_lease(CachedPayloadDecommit::Keep).expect("claim heap");
    let heap = lease.core();

    let small = [(); 3].map(|()| heap.alloc(layout(SIZE)));
    assert!(small.iter().all(|p| !p.is_null()));
    let first = small[0];
    assert_eq!(heap.dbg_kind_at_tag(first), 0, "must exercise Primordial");
    // SAFETY: the state byte of a live block of this heap.
    let live = unsafe { state_byte_at(first, first.addr() & (SEGMENT - 1)).read() };
    assert_ne!(live, 0);

    arm(heap, [small[1], small[2]], SIZE, first);
    // The range between the two limits is metadata in the first segment only.
    for off in [SMALL_END - GRANULE, SMALL_END, FIRST_END - GRANULE] {
        assert_refused(heap, first, off, live);
    }

    let mut held = Vec::new();
    let mut second = Vec::new();
    while second.len() < 3 {
        let p = heap.alloc(layout(FILL));
        assert!(!p.is_null() && held.len() < 4096, "no ordinary segment");
        let same = second
            .first()
            .is_none_or(|q: &*mut u8| q.addr() & !(SEGMENT - 1) == p.addr() & !(SEGMENT - 1));
        if heap.dbg_kind_at_tag(p) == 1 && same {
            second.push(p);
        } else {
            held.push(p);
        }
    }
    arm(heap, [second[1], second[2]], FILL, second[0]);
    assert_refused(heap, second[0], SMALL_END - GRANULE, live);

    held.push(second[0]);
    for p in held {
        // SAFETY: live, freed once with its layout.
        unsafe { heap.dealloc(p, layout(FILL)) };
    }
    // SAFETY: live, freed once with its layout.
    unsafe { heap.dealloc(first, layout(SIZE)) };
}
