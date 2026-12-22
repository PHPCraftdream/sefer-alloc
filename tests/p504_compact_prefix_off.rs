//! P504 (task #444): the CONTROL arm of the compact small-segment prefix.
//!
//! This file pins the default/fallback geometry when the effective layout is
//! full StateByte, and also compiles when a direct transitive dependency feature
//! independently selects the compact geometry while this crate-level feature
//! remains off. It accepts only the two supported public payload geometries
//! (8 KiB compact or 264 KiB default) and checks state-byte diagnostics against
//! the geometry actually built.
//!
//! The actual compact target lives in `p504_compact_prefix_on.rs` (feature AND
//! no incompatible configuration; release profile in CI).
#![cfg(all(
    any(
        not(feature = "compact-segment-prefix"),
        feature = "misuse-checks",
        feature = "hardened",
        debug_assertions,
        miri,
        kani
    ),
    feature = "alloc-core",
    feature = "bench-internals",
    feature = "internals"
))]

use core::alloc::Layout;

use sefer_alloc::{AllocCore, SegmentLayout};

#[path = "support/p504_compact_capacity.rs"]
mod compact_capacity;

const SEGMENT: usize = 4 * 1024 * 1024;
/// `align_up(4096 + 1024 + 2 * 196 + 4 MiB / 16, 4096)`.
const DEFAULT_PAYLOAD_START: usize = 264 * 1024;
/// Compact public payload geometry (page/header/table minimum).
const COMPACT_PAYLOAD_START: usize = 8 * 1024;

// Public geometry pins: the segment crate's own compile-time assertion ties
// the zero FOOTPRINT to 8 KiB and full FOOTPRINT to 264 KiB. Do not infer the
// dependency's direct feature activation from this root crate's feature cfg.
const _: () = assert!(
    SegmentLayout::SMALL_META_END == DEFAULT_PAYLOAD_START
        || SegmentLayout::SMALL_META_END == COMPACT_PAYLOAD_START
);
const _: () = assert!(DEFAULT_PAYLOAD_START == 264 * 1024);
const _: () = assert!(COMPACT_PAYLOAD_START == 8 * 1024);

#[test]
fn payload_start_matches_the_public_geometry() {
    let expected = SegmentLayout::SMALL_META_END;
    assert!(
        expected == DEFAULT_PAYLOAD_START || expected == COMPACT_PAYLOAD_START,
        "supported geometry must be 8 KiB compact or 264 KiB default; got {expected}"
    );
    assert_eq!(
        AllocCore::dbg_small_payload_start(),
        expected,
        "the existing AllocCore hook must report the public geometry"
    );
    // The ordinary feature-absent invocation pins the default 264 KiB layout.
    // A direct dependency feature may independently select 8 KiB instead.
    if expected == DEFAULT_PAYLOAD_START {
        assert_eq!(expected, 264 * 1024);
    } else {
        assert_eq!(expected, 8 * 1024);
    }
}

#[test]
fn issued_blocks_start_at_or_after_the_selected_payload() {
    let expected_start = SegmentLayout::SMALL_META_END;
    let mut ac =
        AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial reservation");
    let layout = Layout::from_size_align(64, 16).unwrap();
    let mut ps = Vec::new();
    for _ in 0..4096 {
        let p = ac.alloc(layout);
        assert!(!p.is_null());
        let off = p as usize - (p as usize & !(SEGMENT - 1));
        assert!(
            off >= expected_start,
            "block offset {off:#x} below selected payload start {expected_start:#x}"
        );
        ps.push(p);
    }
    for p in ps {
        // SAFETY: `p` is a live 64 B block issued by `ac`.
        unsafe { ac.dealloc(p, layout) };
    }
}

#[test]
fn state_byte_diagnostics_still_see_a_record() {
    let mut ac =
        AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial reservation");
    let layout = Layout::from_size_align(64, 16).unwrap();
    let p = ac.alloc(layout);
    assert!(!p.is_null());
    if SegmentLayout::SMALL_META_END == DEFAULT_PAYLOAD_START {
        assert!(
            ac.dbg_state_byte_state_for(p).is_some(),
            "the 264 KiB default geometry keeps the StateByte record"
        );
    } else {
        assert_eq!(
            SegmentLayout::SMALL_META_END,
            COMPACT_PAYLOAD_START,
            "only the supported 8 KiB compact geometry may omit StateByte"
        );
        assert_eq!(
            ac.dbg_state_byte_state_for(p),
            None,
            "the compact geometry has no StateByte record"
        );
    }
    // SAFETY: `p` is a live 64 B block issued by `ac`.
    unsafe { ac.dealloc(p, layout) };
}

/// Capacity control: ordinary segments hold exactly
/// `(SEGMENT - selected_payload_start) / class_size` blocks with the same
/// final-block proof. The usual feature-absent invocation pins 264 KiB; a
/// directly enabled segment dependency may validly select 8 KiB instead.
#[test]
fn ordinary_segments_fill_to_the_exact_selected_capacity() {
    let expected_start = SegmentLayout::SMALL_META_END;
    for &size in &[64usize, 1024, 2048] {
        let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .expect("primordial reservation");
        let fill = compact_capacity::fill_two_ordinary(&mut ac, size, expected_start);
        assert_eq!(
            fill.payload_start, expected_start,
            "ordinary {size} B segments must use selected payload geometry"
        );
        assert_eq!(fill.class_size, size, "class table drift for {size} B");
        assert_eq!(
            fill.capacity,
            (SEGMENT - expected_start) / size,
            "selected geometry capacity formula drift for {size} B"
        );
        assert_ne!(fill.bases[0], fill.bases[1], "two distinct ordinary bases");
        assert_ne!(fill.third_base, fill.bases[0]);
        assert_ne!(fill.third_base, fill.bases[1]);
        for i in 0..2 {
            assert_eq!(
                fill.count[i], fill.capacity,
                "{size} B ordinary segment {i}: full-segment capacity mismatch"
            );
            let base = fill.bases[i];
            let last_end = base + fill.max_offset[i] + fill.class_size;
            assert!(
                last_end <= base + SEGMENT,
                "{size} B ordinary segment {i}: last block ends past SEGMENT"
            );
            assert_eq!(
                last_end,
                base + SEGMENT,
                "{size} B ordinary segment {i}: last block must end at SEGMENT"
            );
            assert!(
                last_end + fill.class_size > base + SEGMENT,
                "{size} B ordinary segment {i}: the next block would overrun SEGMENT"
            );
        }
    }
}
