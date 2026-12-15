//! P590: `SizeClasses::div_block` (the carve hot path's `div`-free
//! `n / block_size`, one widening multiply by `ceil(2^64 / d)`) equals the
//! hardware quotient for every small class: dense near zero, at every
//! multiple of the class (and its neighbours) up to `SEGMENT` — the carve's
//! whole domain (`bump`, `SEGMENT - aligned_start`) — and at the top of the
//! `u32` domain the exactness claim covers.

#![cfg(all(feature = "alloc-core", feature = "internals"))]

use sefer_alloc::SegmentLayout;

fn check(idx: usize, d: usize, n: u32) {
    assert_eq!(
        SegmentLayout::dbg_size_class_div_block(idx, n),
        n as usize / d,
        "class={idx} divisor={d} n={n}"
    );
}

#[test]
fn div_block_matches_hardware_quotient_for_every_class() {
    let segment = u32::try_from(SegmentLayout::SEGMENT).expect("SEGMENT fits u32");
    for (idx, &d) in SegmentLayout::SIZE_CLASS_TABLE.iter().enumerate() {
        let d32 = u32::try_from(d).expect("small class fits u32");
        for n in 0..=65_536u32 {
            check(idx, d, n);
        }
        let mut k = d32;
        while k <= segment {
            for n in [k - 1, k, k + 1] {
                check(idx, d, n);
            }
            k += d32;
        }
        for n in [segment - 1, segment, segment + 1] {
            check(idx, d, n);
        }
        // Top of the domain: the largest multiple and its neighbours, then the
        // last few values (the bound the widening-multiply proof needs).
        let top = (u32::MAX / d32) * d32;
        for n in [top - 1, top] {
            check(idx, d, n);
        }
        for n in (u32::MAX - 64)..=u32::MAX {
            check(idx, d, n);
        }
    }
}
