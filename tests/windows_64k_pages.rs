//! `windows-64k-pages`: only ordinary small segments take the 64 KiB path (not
//! the primordial one, not Large spans), and a pooled segment is reused without
//! a new reservation. Threshold `1` (from the first ordinary segment). One
//! test per binary: the counter is process-global.
#![cfg(all(
    feature = "alloc-decommit",
    feature = "windows-64k-pages",
    windows,
    target_pointer_width = "64",
    not(miri),
    not(feature = "numa-aware"),
    not(feature = "small-segment-lazy-commit")
))]

use std::alloc::Layout;
use std::collections::BTreeSet;

use aligned_vmem::windows_64k_page_reservations;
use sefer_alloc::{AllocCore, CachedPayloadDecommit, LargeCacheConfig, SegmentLayout};

const BLOCK: usize = 4096;

/// Allocate `count` zeroed blocks; returns them with their segment bases.
fn fill(core: &mut AllocCore, layout: Layout, count: usize) -> (Vec<*mut u8>, BTreeSet<usize>) {
    let mut blocks = Vec::with_capacity(count);
    let mut bases = BTreeSet::new();
    for i in 0..count {
        let p = core.alloc_zeroed(layout);
        assert!(!p.is_null(), "block {i}");
        // SAFETY: a live block of `BLOCK` bytes.
        unsafe {
            assert_eq!(p.read(), 0, "block {i} first byte");
            assert_eq!(p.add(BLOCK - 1).read(), 0, "block {i} last byte");
            p.write_bytes(0xA5, BLOCK);
        }
        bases.insert(p.addr() & !(SegmentLayout::SEGMENT - 1));
        blocks.push(p);
    }
    (blocks, bases)
}

#[test]
fn only_ordinary_small_segments_use_sixty_four_k_pages() {
    let start = windows_64k_page_reservations();
    // Mutant: `1` read as "after the first" leaves the first ordinary segment
    // on 4 KiB pages.
    let config =
        LargeCacheConfig::new(CachedPayloadDecommit::Keep).windows_64k_pages_after_segments(1);
    let mut core = AllocCore::new_with_config(config).expect("core");
    let layout = Layout::from_size_align(BLOCK, 16).expect("layout");

    let first = core.alloc(layout);
    assert!(!first.is_null());
    let large = Layout::from_size_align(8 << 20, 16).expect("layout");
    let big = core.alloc(large);
    assert!(!big.is_null());
    assert_eq!(
        windows_64k_page_reservations(),
        start,
        "primordial or Large counted"
    );
    let primordial = first.addr() & !(SegmentLayout::SEGMENT - 1);

    // Three segments' worth of blocks: the primordial and ordinary ones.
    let count = 3 * SegmentLayout::SEGMENT / BLOCK;
    let (blocks, mut bases) = fill(&mut core, layout, count);
    bases.insert(primordial);
    let reserved = windows_64k_page_reservations() - start;
    assert!(reserved >= 2, "activation: {reserved}");
    assert_eq!(reserved, bases.len() as u64 - 1, "one per ordinary segment");

    for p in blocks {
        // SAFETY: allocated by `core` with `layout`, freed once.
        unsafe { core.dealloc(p, layout) };
    }
    let (again, reused) = fill(&mut core, layout, count);
    assert!(reused.is_subset(&bases), "reuse from the pool");
    assert_eq!(windows_64k_page_reservations() - start, reserved);

    for p in again {
        // SAFETY: allocated by `core` with `layout`, freed once.
        unsafe { core.dealloc(p, layout) };
    }
    // SAFETY: each allocated by `core` with its layout, freed once.
    unsafe {
        core.dealloc(first, layout);
        core.dealloc(big, large);
    }
}
