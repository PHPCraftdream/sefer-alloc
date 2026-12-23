//! `class-run-records`: `ClassLeaves::encoded` equals a dense model over random
//! bump-monotonic carves (scalar and batch, sub-1 KiB and tile classes) and
//! same-class reissues. Red if a run is continued without the contiguity test,
//! if a third run overwrites the second, or if a later page gets a wrong count.
//! With notified drains interleaved, the leaf view below the copy mark equals
//! the same model (red if the copy skips a page's second run, misses a run's
//! last start or does not copy a partly filled page again).
#![cfg(all(feature = "alloc-core", feature = "class-run-records", not(miri)))]
#![deny(unsafe_code)]

mod alloc_core {
    // The leaf pool needs the OS layer; the harness allocates chunks directly.
    include!("leaf_slab_stub/stub.rs");
    // Mirrors `alloc_core::state_byte::StateByte::shadow_reject` for the source-included
    // `SidecarBitmap::publish` (a debug-build abort for a rejected misuse; loom models do not take it).
    #[allow(dead_code)]
    pub mod state_byte {
        pub struct StateByte;
        impl StateByte {
            pub fn shadow_reject(_site: &'static [u8]) {}
        }
    }
    // Mirrors `sefer_platform::fatal` (`crates/platform/sefer-platform/src/fatal.rs`) for the
    // source-included primitives.
    pub mod fatal {
        pub fn fatal(msg: &'static [u8]) -> ! {
            use std::io::Write;
            let _ = std::io::stderr().write_all(msg);
            std::process::abort()
        }
    }
    pub mod os {
        pub const SEGMENT: usize = sefer_alloc::SegmentLayout::SEGMENT;
    }
    pub mod size_classes {
        pub const MIN_BLOCK: usize = sefer_alloc::SegmentLayout::MIN_BLOCK;
        pub const SMALL_CLASS_COUNT: usize = sefer_alloc::SegmentLayout::SIZE_CLASS_TABLE.len();
        /// Mirror of the production `SizeClasses::block_size`
        /// (crates/core/sefer-segment/src/support/size_classes.rs) for the
        /// source-included `leaf_classes.rs` tile-mode predicate.
        pub struct SizeClasses;
        impl SizeClasses {
            pub const fn block_size(idx: usize) -> usize {
                sefer_alloc::SegmentLayout::SIZE_CLASS_TABLE[idx]
            }
            #[cfg(feature = "class-run-records")]
            pub const fn divides(idx: usize, off: usize) -> bool {
                off.is_multiple_of(Self::block_size(idx))
            }
        }
    }
    pub mod segment_layout {
        pub const SIDECAR_WORD_BYTES: usize =
            crate::alloc_core::size_classes::MIN_BLOCK * u64::BITS as usize;
    }
}

// Only ClassLeaves is exercised; the included scanner/bitmap siblings are unused.
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/remote_bitmap/mod.rs"]
mod remote_bitmap;

// Ghost checks in the included production files (docs/GHOST_CHECKS_PLAN.md):
// ghost builds (miri, --cfg sefer_ghost) compile them.
#[allow(dead_code, unused_imports)]
#[path = "../crates/primitives/sefer-ghost/src/ghost/mod.rs"]
mod ghost;

use proptest::prelude::*;
use remote_bitmap::{ClassLeaves, SidecarBitmap};
use sefer_alloc::SegmentLayout;
use std::collections::HashMap;
use std::mem::MaybeUninit;

const MIN_BLOCK: usize = SegmentLayout::MIN_BLOCK;
/// Granules the carves may cover (40 pages).
const REGION: usize = 40 * 256;

fn leaves() -> Box<ClassLeaves> {
    let mut raw = Box::new(MaybeUninit::<ClassLeaves>::uninit());
    // SAFETY: raw owns a private, aligned, writable ClassLeaves-sized slot.
    #[allow(unsafe_code)]
    unsafe {
        ClassLeaves::initialize_at(raw.as_mut_ptr());
    }
    // SAFETY: initialize_at initialized every field.
    #[allow(unsafe_code)]
    unsafe {
        raw.assume_init()
    }
}

fn class_of(block: usize) -> u8 {
    SegmentLayout::class_for(block, 16).expect("small class") as u8
}

struct Model {
    leaves: Box<ClassLeaves>,
    codes: HashMap<usize, u8>,
    starts: Vec<(usize, u8)>,
    bump: usize,
}

impl Model {
    fn new() -> Self {
        Self {
            leaves: leaves(),
            codes: HashMap::new(),
            starts: Vec::new(),
            bump: 0,
        }
    }

    /// The owner's carve: align up, prepare, issue ascending.
    fn carve(&mut self, class: u8, count: usize, batch: bool) {
        let block = SegmentLayout::SIZE_CLASS_TABLE[usize::from(class)];
        let stride = block / MIN_BLOCK;
        let start = self.bump.div_ceil(stride) * stride;
        if start >= REGION {
            return;
        }
        let count = count.min((REGION - start) / stride);
        if count == 0 {
            return;
        }
        if block < 1024 && batch {
            let word = self.leaves.plan_run(start, stride, count, class);
            let word = word.expect("plan");
            self.leaves.issue_run(word, start, stride, count, class);
        } else {
            for i in 0..count {
                let granule = start + i * stride;
                assert!(self.leaves.prepare(granule, class));
                assert!(self.leaves.issue(granule, class), "granule {granule}");
            }
        }
        for i in 0..count {
            let granule = start + i * stride;
            self.codes.insert(granule, class + 1);
            self.starts.push((granule, class));
        }
        self.bump = start + count * stride;
    }

    fn reissue(&mut self, pick: usize) {
        if self.starts.is_empty() {
            return;
        }
        let (granule, class) = self.starts[pick % self.starts.len()];
        assert!(self.leaves.prepare(granule, class));
        assert!(self.leaves.issue(granule, class), "reissue {granule}");
    }

    fn check(&self) {
        let mark = self.leaves.leaf_coded_to() / MIN_BLOCK;
        for granule in 0..REGION + 256 {
            let want = self.codes.get(&granule).copied().unwrap_or(0);
            assert_eq!(self.leaves.encoded(granule), want, "granule {granule}");
            let leaf = self.leaves.leaf_code(granule);
            if granule < mark {
                assert_eq!(leaf, want, "leaf view of granule {granule}");
            } else {
                assert!(leaf == 0 || leaf == want, "leaf view of granule {granule}");
            }
        }
    }

    fn drain(&self) {
        self.leaves.note_foreign_drain(self.bump * MIN_BLOCK);
    }

    /// The notified drains that precede the first copy, and the copying one.
    fn arm(&self) {
        for _ in 0..8 {
            self.drain();
        }
    }

    /// Publish every start and drain them through a real scan.
    fn scan_all(&self) {
        let pending: Vec<std::sync::atomic::AtomicU64> = (0..SidecarBitmap::WORDS)
            .map(|_| std::sync::atomic::AtomicU64::new(0))
            .collect();
        let bitmap = SidecarBitmap::from_leaves(&pending, &self.leaves).expect("bitmap");
        for &granule in self.codes.keys() {
            assert!(bitmap.publish((granule * MIN_BLOCK) as u32));
        }
        let mut scan = bitmap.scan(self.bump * MIN_BLOCK).expect("scan");
        let mut seen = 0;
        while let Some(mut cut) = scan.next_cut() {
            while let Some(record) = cut.pop() {
                let granule = record.offset as usize / MIN_BLOCK;
                assert_eq!(self.codes.get(&granule), Some(&(record.class + 1)));
                seen += 1;
            }
        }
        assert_eq!(seen, self.codes.len());
    }
}

#[test]
fn the_first_seven_notified_drains_copy_nothing() {
    let mut model = Model::new();
    model.carve(class_of(64), 4, true);
    for _ in 0..7 {
        model.drain();
    }
    assert_eq!(model.leaves.leaf_coded_to(), 0);
    assert_eq!(model.leaves.leaf_code(0), 0);
    model.drain();
    assert_eq!(model.leaves.leaf_coded_to(), model.bump * MIN_BLOCK);
    model.check();
}

/// Both runs of a page, then the second one continued in the copied page; and
/// a scan above the mark still reads the run words (red if the scan ignores
/// its high water).
#[test]
fn a_continued_run_is_copied_again_and_new_runs_stay_readable() {
    let mut model = Model::new();
    model.carve(class_of(16), 3, true);
    model.carve(class_of(64), 2, true);
    model.arm();
    model.check();
    model.scan_all();
    model.carve(class_of(64), 2, true);
    model.check();
    model.scan_all();
    model.drain();
    assert_eq!(model.leaves.leaf_coded_to(), model.bump * MIN_BLOCK);
    model.check();
    model.scan_all();
}

/// Red if the mark moves although a leaf was refused.
#[cfg(all(feature = "internals", feature = "bench-internals"))]
#[test]
fn a_refused_leaf_leaves_the_mark_and_a_later_drain_copies() {
    let mut model = Model::new();
    // Two pages of 16 B starts and a second run in the second page.
    model.carve(class_of(16), 300, true);
    model.carve(class_of(64), 4, true);
    for _ in 0..7 {
        model.drain();
    }
    // The first page gets its leaf, the second is refused.
    ClassLeaves::fail_spill_after(2);
    model.drain();
    assert_eq!(model.leaves.leaf_coded_to(), 0);
    model.check();
    model.scan_all();
    model.drain();
    assert_eq!(model.leaves.leaf_coded_to(), model.bump * MIN_BLOCK);
    model.check();
}

/// Red if the retained reset keeps the mark or the drain counter.
#[test]
fn the_retained_reset_forgets_the_copy() {
    let mut model = Model::new();
    model.carve(class_of(64), 4, true);
    model.arm();
    model.leaves.reset_class_codes();
    model.codes.clear();
    model.starts.clear();
    model.bump = 0;
    assert_eq!(model.leaves.leaf_coded_to(), 0);
    model.carve(class_of(32), 4, true);
    model.drain();
    assert_eq!(model.leaves.leaf_coded_to(), 0, "the counter survived");
    model.check();
    model.scan_all();
}

/// A tile block between two runs of one class in one page: the second run must
/// not continue the first.
#[test]
fn a_gap_starts_a_new_run() {
    let mut model = Model::new();
    model.carve(class_of(64), 2, true);
    model.carve(class_of(1024), 1, false);
    model.carve(class_of(64), 2, true);
    model.check();
    model.carve(class_of(64), 1, false);
    model.check();
}

#[test]
fn third_run_of_a_page_keeps_the_first_two() {
    for batch in [false, true] {
        let mut model = Model::new();
        model.carve(class_of(16), 3, batch);
        model.carve(class_of(32), 3, batch);
        model.carve(class_of(64), 3, batch);
        model.carve(class_of(16), 3, batch);
        model.check();
        model.reissue(0);
        model.reissue(7);
        model.check();
        // A recorded start keeps its class.
        assert!(!model.leaves.issue(0, class_of(32)));
        model.check();
    }
}

#[test]
fn runs_crossing_pages_count_every_start() {
    for block in [16, 48, 80, 112, 640] {
        let mut model = Model::new();
        model.carve(class_of(16), 1, true);
        model.carve(class_of(block), 900, true);
        model.carve(class_of(32), 5, true);
        model.check();
    }
}

proptest! {
    #![proptest_config(ProptestConfig::with_cases(64))]

    #[test]
    fn encoded_matches_a_dense_model(
        ops in proptest::collection::vec(
            (
                prop_oneof![
                    Just(16usize), Just(32), Just(48), Just(64), Just(80), Just(256),
                    Just(640), Just(1024), Just(4096),
                ],
                prop_oneof![4 => 1usize..8, 1 => 40usize..400],
                any::<bool>(),
                prop_oneof![3 => Just(None), 1 => any::<usize>().prop_map(Some)],
                any::<bool>(),
            ),
            1..30,
        ),
        earlier_drains in 0usize..9,
    ) {
        let mut model = Model::new();
        for _ in 0..earlier_drains {
            model.drain();
        }
        for (block, count, batch, reissue, drain) in ops {
            match reissue {
                Some(pick) => model.reissue(pick),
                None => model.carve(class_of(block), count, batch),
            }
            if drain {
                model.drain();
            }
            model.check();
        }
        model.scan_all();
    }
}
