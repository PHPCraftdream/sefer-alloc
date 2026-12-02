//! Task #256 design §6b item 3 — Miri publication oracle for the class-code
//! TILE MAP. Unlike the synthetic-rooted sidecar Loom harness, this file
//! runs under Miri with GENUINE pointer provenance end to end: the segment
//! root is a real `aligned_vmem::reserve_aligned` `Reservation` (whose miri
//! backend is `System`-backed, so the sidecar construction here is the
//! System/atomic path with the explicit fill oracle), the route is a real
//! `RouteDirectory` registration, the producer free travels through an
//! actual looked-up `RoutePin` (never `without_provenance`), and the owner
//! drain resolves the published record through the production tile-first
//! `encoded` reader. Owner operations go through the owner capability
//! `RouteRegistration::small_sidecar()`; the producer keeps its looked-up
//! pin — the two roles overlap in lifetime (the pin is held alive across
//! the owner scan/cut) but are never conflated (design §11).
//!
//! Counterfactuals: a tile issue that skips the record store (or writes it
//! without Release ordering) leaves `class_at_for_test` `None` / makes the
//! publish gate or the cut resolution drop or mislabel the record; an
//! unconditional same-tile clear zeroes the coexisting large record when
//! the leaf reissue lands in the same tile; a harness provenance cheat
//! (`without_provenance*`) is what this file exists to make unnecessary.
#![cfg(all(
    miri,
    feature = "production",
    feature = "internals",
    feature = "bench-internals"
))]

use sefer_alloc::registry::segment_route::{
    RouteDirectory, RouteKind, RouteRegistration, SmallSidecar,
};
use sefer_alloc::SegmentLayout;

const SEGMENT: usize = 4 * 1024 * 1024;
const MIN_BLOCK: usize = 16;

/// Check-checked `u32 -> usize` for segment offsets: every offset used in
/// this harness is within the 4 MiB segment, so the conversion must fit
/// `usize` on any supported target; the expect documents that invariant.
fn offset_to_usize(offset: u32) -> usize {
    usize::try_from(offset).expect("segment offset fits usize")
}

/// Check-checked `usize -> u32` for the 16-byte minimum block size.
fn min_block_u32() -> u32 {
    u32::try_from(MIN_BLOCK).expect("MIN_BLOCK fits u32")
}

/// The class whose block size is EXACTLY 1024 bytes, pinned against the
/// real class table (not assumed from the table layout). 1024 >= the
/// tile-mode cutoff (`SizeClasses::block_size(class) >= 1024`), so issues
/// of this class store tile records and never promote leaves.
fn exact_tile_class() -> u8 {
    let c = SegmentLayout::class_for(1024, 16).expect("1 KiB tile class") as u8;
    assert_eq!(
        SegmentLayout::SIZE_CLASS_TABLE[usize::from(c)],
        1024,
        "the class must be the EXACT 1 KiB class, not the next larger one"
    );
    c
}

/// A sub-tile leaf class (16-byte blocks), the disjoint control surface.
fn exact_leaf_class() -> u8 {
    let c = SegmentLayout::class_for(MIN_BLOCK, 16).expect("16 B leaf class") as u8;
    assert_eq!(
        SegmentLayout::SIZE_CLASS_TABLE[usize::from(c)],
        MIN_BLOCK,
        "the class must be the EXACT 16 B class"
    );
    c
}

fn register_small<'a>(directory: &'a RouteDirectory, root: *mut u8) -> RouteRegistration<'a> {
    // SAFETY: root is a live, SEGMENT-aligned reservation and the route
    // pointer is inside it, matching `register`'s contract.
    #[allow(unsafe_code)]
    unsafe { directory.register(root, SEGMENT, root, 9, RouteKind::Small) }.unwrap()
}

/// System/atomic-backed sidecar construction, then the FULL tile-map
/// publication round trip on genuinely provenanced pointers: owner tile
/// issue at the exact 1 KiB class (offset 1024 = granule 64 = tile 1,
/// tile-local granule 0), exact-local readback with interior /
/// cross-tile-start rejection, producer publication through an actual
/// `RoutePin` looked up by the issued block address, owner scan/cut
/// resolving the record class, drained-empty re-check, and unlink after
/// the last owner reference drops. The producer pin is deliberately kept
/// ALIVE across the whole owner drain (publish via the borrowing variant)
/// to exercise the owner/producer overlap without conflating the roles.
#[test]
fn miri_system_backed_sidecar_tile_issue_publish_cut_resolves_record_class() {
    let fill_before = SmallSidecar::explicit_sidecar_fill_words_for_test();
    let directory = RouteDirectory::new();
    let reservation = aligned_vmem::reserve_aligned(SEGMENT, SEGMENT).unwrap();
    let root = reservation.as_ptr();
    let route = register_small(&directory, root);
    // Miri's aligned-vmem backend is System-backed: the registration MUST
    // have taken the explicit full-span fill path (delta > 0) — the
    // System/atomic construction oracle for this harness.
    assert!(
        SmallSidecar::explicit_sidecar_fill_words_for_test() > fill_before,
        "miri: the System-backed sidecar construction must fill explicitly"
    );

    let tile_class = exact_tile_class();
    // Offset 1024 → granule 64 → tile 1, tile-local granule 0.
    const TILE_OFFSET: u32 = 1024;
    let sidecar = route.small_sidecar().unwrap();
    assert!(route.prepare_small(TILE_OFFSET, tile_class), "tile prepare");
    assert!(route.issue_small(TILE_OFFSET, tile_class), "tile issue");
    assert_eq!(
        sidecar.class_at_for_test(TILE_OFFSET),
        Some(tile_class),
        "tile record live at the exact start"
    );
    // Interior granule of the same tile (granule 65, local 1) rejects via
    // the exact-local guard + never-promoted leaf fallback.
    assert_eq!(
        sidecar.class_at_for_test(TILE_OFFSET + min_block_u32()),
        None,
        "interior granule must not inherit the tile record"
    );
    // The NEXT tile's start (granule 128, tile 2 local 0) was never issued.
    assert_eq!(
        sidecar.class_at_for_test(2 * TILE_OFFSET),
        None,
        "a neighbouring tile's start must not inherit the record"
    );

    // PRODUCER role: a real directory lookup of the issued block address
    // yields the RoutePin with genuine provenance; publication uses the
    // borrowing variant so the pin stays alive across the owner drain.
    let producer = directory
        .lookup(root.with_addr(root.addr() + offset_to_usize(TILE_OFFSET)))
        .expect("issued block must route to its segment");
    // SAFETY: TILE_OFFSET was issued exactly once above and is transferred
    // exactly once here.
    #[allow(unsafe_code)]
    let published = unsafe { producer.publish_small_borrowed(TILE_OFFSET) };
    assert!(published, "producer publish of the tile start");

    // OWNER role (registration capability, design §11): scan/cut while the
    // producer pin is still alive — the roles overlap in lifetime, never in
    // capability. The cut reader is the tile-first `encoded` production
    // path, so the popped record proves the tile record was published.
    let mut scan = sidecar
        .scan((offset_to_usize(TILE_OFFSET) + MIN_BLOCK).next_power_of_two())
        .unwrap();
    let mut records = Vec::new();
    while let Some(mut cut) = scan.next_cut() {
        while let Some(record) = cut.pop() {
            records.push((record.offset, record.class));
        }
    }
    assert_eq!(
        records,
        vec![(TILE_OFFSET, tile_class)],
        "owner cut resolves the tile record"
    );
    drop(scan);
    drop(producer);
    let mut second = sidecar
        .scan((offset_to_usize(TILE_OFFSET) + MIN_BLOCK).next_power_of_two())
        .unwrap();
    // The scan takes one cut per word, empty words included: every cut must be empty.
    while let Some(cut) = second.next_cut() {
        assert!(cut.is_empty(), "second drain must be empty");
    }
    drop(second);

    drop(route);
    assert!(
        directory.lookup(root).is_none(),
        "route removed after the last owner reference"
    );
}

/// Coexistence on ONE tile through the real route: the leaf-class reissue
/// of a granule that shares the tile with a live tile record must NOT clear
/// the record (`clear_tile_if_this_start` clears only on an exact
/// tile-local match), both answers stay readable, and both publications
/// drain exactly once through the pin → cut chain with genuine provenance.
#[test]
fn miri_tile_and_leaf_same_tile_coexistence_roundtrips_both_classes() {
    let directory = RouteDirectory::new();
    let reservation = aligned_vmem::reserve_aligned(SEGMENT, SEGMENT).unwrap();
    let root = reservation.as_ptr();
    let route = register_small(&directory, root);
    let sidecar = route.small_sidecar().unwrap();
    let tile_class = exact_tile_class();
    let leaf_class = exact_leaf_class();
    assert_ne!(
        tile_class, leaf_class,
        "the two surfaces must be disjoint classes"
    );

    // Tile 1, local 0 vs tile 1, local 1 — SAME tile, disjoint granules.
    const TILE_OFFSET: u32 = 1024; // granule 64 → tile 1, local 0
    const LEAF_OFFSET: u32 = 1024 + 16; // granule 65 → tile 1, local 1
    assert!(route.prepare_small(TILE_OFFSET, tile_class), "tile prepare");
    assert!(route.issue_small(TILE_OFFSET, tile_class), "tile issue");
    assert!(route.prepare_small(LEAF_OFFSET, leaf_class), "leaf prepare");
    assert!(route.issue_small(LEAF_OFFSET, leaf_class), "leaf issue");
    assert_eq!(sidecar.class_at_for_test(TILE_OFFSET), Some(tile_class));
    assert_eq!(sidecar.class_at_for_test(LEAF_OFFSET), Some(leaf_class));

    // Producer pins for both published frees (real lookups, real
    // provenance), borrowed publication, both alive across the drain.
    let producers: Vec<_> = [TILE_OFFSET, LEAF_OFFSET]
        .map(|offset| {
            directory
                .lookup(root.with_addr(root.addr() + offset_to_usize(offset)))
                .expect("issued block must route to its segment")
        })
        .into_iter()
        .collect();
    // SAFETY: each offset was issued exactly once and is transferred
    // exactly once here.
    #[allow(unsafe_code)]
    {
        for (pin, offset) in producers.iter().zip([TILE_OFFSET, LEAF_OFFSET]) {
            assert!(
                unsafe { pin.publish_small_borrowed(offset) },
                "publish {offset}"
            );
        }
    }

    let mut scan = sidecar
        .scan((offset_to_usize(LEAF_OFFSET) + MIN_BLOCK).next_power_of_two())
        .unwrap();
    let mut records = Vec::new();
    while let Some(mut cut) = scan.next_cut() {
        while let Some(record) = cut.pop() {
            records.push((record.offset, record.class));
        }
    }
    records.sort_unstable();
    assert_eq!(
        records,
        vec![(TILE_OFFSET, tile_class), (LEAF_OFFSET, leaf_class)],
        "both frees drain exactly once, each with its own class"
    );
    drop(scan);
    drop(producers);
    drop(route);
    assert!(
        directory.lookup(root).is_none(),
        "route removed after the last owner reference"
    );
}
