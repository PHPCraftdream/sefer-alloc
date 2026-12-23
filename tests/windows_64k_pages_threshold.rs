//! `windows-64k-pages` threshold 3: ordinary segments 1 and 2 keep 4 KiB
//! pages, the third one and later ones use 64 KiB pages, and a later config
//! is ignored. One test per binary: counters and threshold are process-global.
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

fn core_with(after: usize) -> AllocCore {
    let config =
        LargeCacheConfig::new(CachedPayloadDecommit::Keep).windows_64k_pages_after_segments(after);
    AllocCore::new_with_config(config).expect("core")
}

/// Allocate until `ordinary` segments beyond the primordial one hold a block,
/// calling `check` with that number after every allocation.
fn grow(core: &mut AllocCore, ordinary: usize, mut check: impl FnMut(usize)) {
    let layout = Layout::from_size_align(BLOCK, 16).expect("layout");
    let mut bases = BTreeSet::new();
    while bases.len() < ordinary + 1 {
        let p = core.alloc(layout);
        assert!(!p.is_null());
        // SAFETY: a live block of `BLOCK` bytes.
        unsafe { p.write_bytes(0xA5, BLOCK) };
        bases.insert(p.addr() & !(SegmentLayout::SEGMENT - 1));
        check(bases.len() - 1);
        // The blocks are kept: dropping `core` releases its segments.
    }
}

/// Mutants: decision ignored or `>` for `>=` (the delta is off at segment 3 or
/// earlier); the last config wins (`1` makes segment 1 a 64 KiB one).
#[test]
fn pages_start_at_the_configured_reservation_and_first_config_wins() {
    let start = windows_64k_page_reservations();
    let mut first = core_with(3);
    let _later = core_with(1);
    grow(&mut first, 5, |ordinary| {
        assert_eq!(
            windows_64k_page_reservations() - start,
            ordinary.saturating_sub(2) as u64,
            "{ordinary} ordinary segments"
        );
    });
}
