//! `class-run-records`: every single run of every sub-1 KiB class, at every
//! page residue and length, answers exactly its block starts on all 256
//! granules of its page. Red if `RunWord` drops the divisibility check, is off
//! by one at `hi` or ignores `lo`.
//!
//! `RunCut`, the per-cut decode of the same word, equals `RunWord::code` on
//! every granule of every quarter page. Red if it drops the phase, ignores `hi`
//! or the second descriptor, or steps off by one.
#![cfg(all(feature = "alloc-core", feature = "class-run-records", not(miri)))]

mod alloc_core {
    pub mod size_classes {
        pub const MIN_BLOCK: usize = sefer_alloc::SegmentLayout::MIN_BLOCK;
        pub const SMALL_CLASS_COUNT: usize = sefer_alloc::SegmentLayout::SIZE_CLASS_TABLE.len();
        pub struct SizeClasses;
        impl SizeClasses {
            pub const fn block_size(idx: usize) -> usize {
                sefer_alloc::SegmentLayout::SIZE_CLASS_TABLE[idx]
            }
            pub const fn divides(idx: usize, off: usize) -> bool {
                off.is_multiple_of(sefer_alloc::SegmentLayout::SIZE_CLASS_TABLE[idx])
            }
        }
    }
}

#[path = "../crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/run_cut.rs"]
mod run_cut;
#[path = "../crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/run_word.rs"]
mod run_word;

use alloc_core::size_classes::MIN_BLOCK;
use run_cut::RunCut;
use run_word::RunWord;
use sefer_alloc::SegmentLayout;

#[test]
fn every_single_run_answers_exactly_its_starts() {
    let mut classes = 0;
    for (class, &block) in SegmentLayout::SIZE_CLASS_TABLE.iter().enumerate() {
        if block >= 1024 {
            continue;
        }
        classes += 1;
        let stride = block / MIN_BLOCK;
        // Pages `0..stride` cover every residue of a page base modulo the stride.
        for page in 0..stride {
            let first = (stride - page * 256 % stride) % stride;
            for lo in (first..256).step_by(stride) {
                for hi in (lo..256).step_by(stride) {
                    let word = RunWord(0)
                        .with_run(page, lo, hi, stride, class as u8)
                        .expect("an aligned run takes the free slot");
                    assert_eq!(word, RunWord::single(lo, hi, class as u8));
                    for local in 0..256 {
                        let start = lo <= local && local <= hi && (local - lo) % stride == 0;
                        let want = if start { class as u8 + 1 } else { 0 };
                        assert_eq!(
                            word.code(page * 256 + local),
                            want,
                            "block {block} page {page} run {lo}..={hi} granule {local}"
                        );
                    }
                }
            }
        }
    }
    assert!(classes >= 8, "sub-1 KiB classes: {classes}");
}

/// Every granule of the four pending words of `page`; returns the coded count.
fn assert_cut_matches(word: RunWord, page: usize) -> usize {
    let mut coded = 0;
    for quarter in 0..4 {
        let cut = RunCut::new(word, page * 4 + quarter);
        for bit in 0..64 {
            let granule = page * 256 + quarter * 64 + bit;
            let want = word.code(granule);
            assert_eq!(cut.code(bit), want, "word {:#x} granule {granule}", word.0);
            coded += usize::from(want != 0);
        }
    }
    coded
}

/// `(class, stride)` of every class below 1 KiB.
fn run_classes() -> Vec<(u8, usize)> {
    SegmentLayout::SIZE_CLASS_TABLE
        .iter()
        .enumerate()
        .filter(|(_, &block)| block < 1024)
        .map(|(class, &block)| (class as u8, block / MIN_BLOCK))
        .collect()
}

#[test]
fn cut_masks_equal_the_word_for_every_single_run() {
    for (class, stride) in run_classes() {
        // Every residue of the page base, low and at the top of the segment.
        for page in (0..stride).chain(1024 - stride..1024) {
            let first = (stride - page * 256 % stride) % stride;
            for lo in (first..256).step_by(stride) {
                for hi in (lo..256).step_by(stride) {
                    assert_cut_matches(RunWord::single(lo, hi, class), page);
                }
            }
        }
    }
}

#[test]
fn cut_masks_equal_the_word_with_two_runs() {
    let classes = run_classes();
    let mut second_runs = 0;
    for &(a, stride_a) in &classes {
        for &(b, stride_b) in &classes {
            for page in [1, 1023] {
                let base = page * 256;
                let start =
                    |from: usize, stride: usize| (base + from).div_ceil(stride) * stride - base;
                let lo0 = start(0, stride_a);
                for hi0 in (lo0..256).step_by(stride_a) {
                    let one = RunWord(0)
                        .with_run(page, lo0, hi0, stride_a, a)
                        .expect("first run");
                    let lo1 = start(hi0 + 1, stride_b);
                    if lo1 >= 256 {
                        continue;
                    }
                    let last = lo1 + (255 - lo1) / stride_b * stride_b;
                    let mid = lo1 + (last - lo1) / stride_b / 2 * stride_b;
                    for hi1 in [lo1, mid, last] {
                        // `None`: a same-class continuation extends run 0.
                        let two = one
                            .with_run(page, lo1, hi1, stride_b, b)
                            .expect("second run");
                        second_runs += usize::from(two.0 >> 24 != 0);
                        assert!(assert_cut_matches(two, page) > 0);
                    }
                }
            }
        }
    }
    assert!(second_runs > 0);
}
