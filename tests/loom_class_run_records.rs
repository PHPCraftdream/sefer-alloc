//! `class-run-records` actual-source Loom model: a producer publishes blocks
//! of a page while the owner extends that page's run, adds a second one and
//! sends a third to the leaf. The publish gate (`misuse-checks`) must accept
//! every issued block in every schedule. Red if the owner writes a run word in
//! two steps (clear, then set). A second model publishes during the copy into
//! leaf bytes: red if the copy clears a run word before writing the leaf byte.
#![cfg(all(
    loom,
    feature = "class-run-records",
    any(feature = "misuse-checks", debug_assertions)
))]
// The harness uses a part of the included production surface.
#![allow(dead_code, unused_imports)]

mod alloc_core {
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
    // The leaf pool needs the OS layer; the harness allocates chunks directly.
    include!("leaf_slab_stub/stub.rs");
    pub mod os {
        /// 3 pending words at `MIN_BLOCK = 16`.
        pub const SEGMENT: usize = 3 * 64 * 16;
    }
    pub mod size_classes {
        pub const MIN_BLOCK: usize = 16;
        pub const SMALL_CLASS_COUNT: usize = 8;
        /// Loom-model mirror of the production `SizeClasses::block_size`: a tiny
        /// all-sub-1KiB table, so the `leaf_classes.rs` tile-mode predicate
        /// (`block_size(class) >= 1024`) is false for every model class and the
        /// model keeps exercising the leaf paths only.
        pub struct SizeClasses;
        impl SizeClasses {
            pub const fn block_size(idx: usize) -> usize {
                16 * (idx + 1)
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

// The included production files resolve `super` at this root module.
pub(crate) use loom::sync::atomic::{AtomicPtr, AtomicU16, AtomicU64, AtomicU8, Ordering};

// Ghost checks in the included production files (docs/GHOST_CHECKS_PLAN.md):
// ghost builds (loom, miri, --cfg sefer_ghost) compile them.
#[path = "../crates/core/sefer-segment/src/segment/remote_bitmap/bitmap_cut.rs"]
mod bitmap_cut;
#[path = "../crates/core/sefer-segment/src/segment/remote_bitmap/bitmap_record.rs"]
mod bitmap_record;
#[path = "../crates/core/sefer-segment/src/segment/remote_bitmap/bitmap_scan.rs"]
mod bitmap_scan;
#[path = "../crates/primitives/sefer-ghost/src/ghost/mod.rs"]
mod ghost;
#[path = "../crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap.rs"]
mod sidecar_bitmap;

mod remote_bitmap {
    pub(crate) use super::bitmap_cut::BitmapCut;
    pub(crate) use super::bitmap_record::BitmapRecord;
    pub(crate) use super::bitmap_scan::BitmapScan;
    pub(crate) use super::sidecar_bitmap::ClassLeaves;
    pub(crate) use super::sidecar_bitmap::SidecarBitmap;
}

use loom::sync::Arc;
use loom::thread;
// The included files name these through `super`.
use remote_bitmap::{BitmapCut, BitmapRecord, BitmapScan, ClassLeaves, SidecarBitmap};
use std::mem::MaybeUninit;

struct Backing {
    words: Vec<AtomicU64>,
    leaves: Box<ClassLeaves>,
}

impl Backing {
    fn new() -> Self {
        let mut raw = Box::new(MaybeUninit::<ClassLeaves>::uninit());
        // SAFETY: raw owns a private, aligned, writable ClassLeaves slot.
        unsafe { ClassLeaves::initialize_at(raw.as_mut_ptr()) };
        Self {
            words: (0..SidecarBitmap::WORDS)
                .map(|_| AtomicU64::new(0))
                .collect(),
            // SAFETY: initialize_at initialized every field.
            leaves: unsafe { raw.assume_init() },
        }
    }

    fn bitmap(&self) -> SidecarBitmap<'_> {
        SidecarBitmap::from_leaves(&self.words, &self.leaves).unwrap()
    }
}

/// The owner's carve: plan, then issue the planned word.
fn issue_run(leaves: &ClassLeaves, start: usize, stride: usize, count: usize, class: u8) {
    let word = leaves.plan_run(start, stride, count, class).expect("plan");
    leaves.issue_run(word, start, stride, count, class);
}

/// Model classes: 0 = 16 B (stride 1), 1 = 32 B (stride 2), 3 = 64 B (stride 4).
#[test]
fn loom_publish_survives_run_word_updates_of_its_page() {
    loom::model(|| {
        let backing = Arc::new(Backing::new());
        issue_run(&backing.leaves, 0, 1, 2, 0);
        // Spawning is the block handoff to the producer.
        let shared = Arc::clone(&backing);
        let producer = thread::spawn(move || {
            assert!(shared.bitmap().publish(0), "issued block 0 rejected");
            assert!(shared.bitmap().publish(16), "issued block 1 rejected");
        });
        // Continue the run, add a second run, send a third to the leaf.
        issue_run(&backing.leaves, 2, 1, 2, 0);
        issue_run(&backing.leaves, 4, 2, 2, 1);
        assert!(backing.leaves.prepare(8, 3));
        assert!(backing.leaves.issue(8, 3));
        producer.join().unwrap();
        for (granule, code) in [(0, 1), (3, 1), (4, 2), (6, 2), (8, 4), (9, 0)] {
            assert_eq!(backing.leaves.encoded(granule), code, "granule {granule}");
        }
    });
}

#[test]
fn loom_publish_survives_the_copy_into_leaf_bytes() {
    loom::model(|| {
        let backing = Arc::new(Backing::new());
        issue_run(&backing.leaves, 0, 1, 2, 0);
        issue_run(&backing.leaves, 4, 2, 2, 1);
        let shared = Arc::clone(&backing);
        let producer = thread::spawn(move || {
            assert!(shared.bitmap().publish(0), "issued 16 B block rejected");
            assert!(shared.bitmap().publish(64), "issued 32 B block rejected");
            // Granule 5 lies inside the first 32 B block.
            assert!(!shared.bitmap().publish(80), "interior address accepted");
        });
        // Bump: granule 8. The eighth call copies.
        for _ in 0..8 {
            backing.leaves.note_foreign_drain(128);
        }
        producer.join().unwrap();
        assert_eq!(backing.leaves.leaf_coded_to(), 128);
        for (granule, code) in [(0, 1), (1, 1), (4, 2), (5, 0), (6, 2)] {
            assert_eq!(backing.leaves.leaf_code(granule), code, "granule {granule}");
        }
    });
}
