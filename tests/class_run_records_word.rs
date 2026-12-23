//! `class-run-records`: every single run of every sub-1 KiB class, at every
//! page residue and length, answers exactly its block starts on all 256
//! granules of its page. Red if `RunWord` drops the divisibility check, is off
//! by one at `hi` or ignores `lo`.
#![cfg(all(feature = "alloc-core", feature = "class-run-records", not(miri)))]

mod alloc_core {
    pub mod size_classes {
        pub const MIN_BLOCK: usize = sefer_alloc::SegmentLayout::MIN_BLOCK;
        pub struct SizeClasses;
        impl SizeClasses {
            pub const fn divides(idx: usize, off: usize) -> bool {
                off.is_multiple_of(sefer_alloc::SegmentLayout::SIZE_CLASS_TABLE[idx])
            }
        }
    }
}

#[path = "../crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/run_word.rs"]
mod run_word;

use alloc_core::size_classes::MIN_BLOCK;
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

/// Red if the copy would skip a page's second run.
#[test]
fn runs_lists_every_recorded_run() {
    assert_eq!(RunWord(0).runs().count(), 0);
    let word = RunWord(0)
        .with_run(0, 0, 2, 1, 0)
        .and_then(|w| w.with_run(0, 4, 6, 2, 1))
        .expect("two runs of a page");
    assert_eq!(word.runs().collect::<Vec<_>>(), [(0, 2, 0), (4, 6, 1)]);
}
