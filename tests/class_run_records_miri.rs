//! `class-run-records`, real `ClassLeaves`: in-place construction initialises
//! every run word, a reader on another thread sees only 0 or the issued code,
//! and the leaves drop. Under Miri a skipped run-word initialisation is an
//! uninitialised read.
#![cfg(all(feature = "alloc-core", feature = "class-run-records"))]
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

use remote_bitmap::ClassLeaves;
use std::mem::MaybeUninit;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;

fn leaves() -> Arc<ClassLeaves> {
    let mut raw = Box::new(MaybeUninit::<ClassLeaves>::uninit());
    // SAFETY: raw owns a private, aligned, writable ClassLeaves-sized slot;
    // no reference to ClassLeaves or Drop accesses it before initialization.
    #[allow(unsafe_code)]
    unsafe {
        ClassLeaves::initialize_at(raw.as_mut_ptr());
    }
    // SAFETY: initialize_at initialized every field; the Box keeps ownership.
    #[allow(unsafe_code)]
    let initialized = unsafe { raw.assume_init() };
    Arc::from(initialized)
}

#[test]
fn run_words_are_initialised_published_and_dropped() {
    let leaves = leaves();
    for page in [0usize, 1, 511, 1023] {
        assert_eq!(leaves.encoded(page * 256), 0, "page {page}");
    }
    let done = Arc::new(AtomicBool::new(false));
    let (reader_leaves, reader_done) = (Arc::clone(&leaves), Arc::clone(&done));
    let reader = std::thread::spawn(move || {
        while !reader_done.load(Ordering::Relaxed) {
            for granule in [0usize, 254, 256, 258] {
                let code = reader_leaves.encoded(granule);
                assert!(code == 0 || code == 1, "unexpected class code {code}");
            }
            std::thread::yield_now();
        }
    });
    // Class 0 (16 B), stride 1: two pages, no leaf.
    let prepared = leaves.prepare_run(250, 1, 12, 0);
    leaves.issue_run(250, 1, 12, 0);
    done.store(true, Ordering::Relaxed);
    reader.join().expect("reader completed");
    assert!(prepared);
    assert_eq!(leaves.encoded(249), 0);
    assert_eq!(leaves.encoded(250), 1);
    assert_eq!(leaves.encoded(261), 1);
    assert_eq!(leaves.encoded(262), 0);
    // A third run of page 0 goes to a leaf, which Drop returns.
    let third = leaves_with_two_runs();
    assert!(third.prepare(8, 0));
    assert!(third.issue(8, 0));
    assert_eq!(third.encoded(8), 1);
    drop(third);
    drop(leaves);
}

fn leaves_with_two_runs() -> Arc<ClassLeaves> {
    let leaves = leaves();
    for (granule, class) in [(0usize, 0u8), (2, 1)] {
        assert!(leaves.prepare(granule, class));
        assert!(leaves.issue(granule, class));
    }
    leaves
}
