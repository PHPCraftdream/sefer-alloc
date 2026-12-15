//! P504 (task #444): shared capacity oracle for the compact-prefix tests.
//!
//! Fills ordinary Small segments with one class and returns the exact observed
//! capacity plus the boundary offsets, so both the compact-on and the default
//! control test can assert `(SEGMENT - payload_start) / class_size` without
//! hardcoding per-class counts.

use core::alloc::Layout;

use sefer_alloc::{AllocCore, SegmentLayout};

pub const SEGMENT: usize = 4 * 1024 * 1024;

/// Observed facts for two FULL ordinary Small segments of one class.
pub struct OrdinaryFill {
    pub payload_start: usize,
    pub class_size: usize,
    pub capacity: usize,
    pub count: [usize; 2],
    pub max_offset: [usize; 2],
    pub bases: [usize; 2],
    pub third_base: usize,
}

/// Allocate `size`-byte blocks until two ordinary (non-primordial) segments are
/// full and a third ordinary segment has appeared. Returns the exact counts.
pub fn fill_two_ordinary(ac: &mut AllocCore, size: usize, expected_start: usize) -> OrdinaryFill {
    let idx = SegmentLayout::SIZE_CLASS_TABLE
        .iter()
        .position(|&s| s == size)
        .unwrap_or_else(|| panic!("size {size} is not a small class"));
    let class_size = SegmentLayout::SIZE_CLASS_TABLE[idx];
    assert_eq!(class_size, size, "class table drift");
    let layout = Layout::from_size_align(class_size, 16).expect("layout");

    let mut bases: [usize; 3] = [0; 3];
    let mut seen = 0usize;
    let mut count = [0usize; 2];
    let mut max_offset = [0usize; 2];
    let mut payload_start = 0usize;
    // Hard bound: primordial + three ordinary segments of this class plus one
    // full segment of slack. Never hit on a correct allocator; prevents a
    // silent infinite loop if a future change stops filling segments.
    let cap = (SEGMENT - expected_start) / class_size;
    let limit = 4 * cap + SEGMENT / class_size + 1024;

    for _ in 0..limit {
        let p = ac.alloc(layout);
        assert!(
            !p.is_null(),
            "allocation failed while filling {size}-byte blocks"
        );
        let base = p as usize & !(SEGMENT - 1);
        // SAFETY: `p` is a live block issued by `ac`; the hook reads only the
        // segment kind byte at its derived base.
        let start = unsafe { ac.dbg_payload_start_for(p) };
        if start != expected_start {
            // Primordial (or a non-ordinary segment): excluded from the oracle.
            continue;
        }
        if payload_start == 0 {
            payload_start = start;
        }
        assert_eq!(payload_start, start, "ordinary payload start moved");
        let pos = if seen == 0 {
            None
        } else {
            bases[..seen].iter().position(|&b| b == base)
        };
        match pos {
            Some(i) if i < 2 => {
                count[i] += 1;
                max_offset[i] = max_offset[i].max((p as usize) - base);
            }
            Some(_) => {}
            None => {
                assert!(seen < 3, "more than three ordinary bases observed");
                bases[seen] = base;
                // The allocation that reveals a new base is itself the first
                // block of that segment; count it before later same-base hits.
                if seen < 2 {
                    count[seen] = 1;
                    max_offset[seen] = (p as usize) - base;
                }
                seen += 1;
                if seen == 3 {
                    assert_eq!(
                        payload_start % class_size,
                        0,
                        "class {class_size} does not divide payload start {payload_start}; \
                         the (SEGMENT - payload_start) / class_size formula would be wrong"
                    );
                    let capacity = (SEGMENT - payload_start) / class_size;
                    return OrdinaryFill {
                        payload_start,
                        class_size,
                        capacity,
                        count,
                        max_offset,
                        bases: [bases[0], bases[1]],
                        third_base: base,
                    };
                }
            }
        }
    }
    panic!("did not observe three ordinary segments for {size}-byte blocks");
}
