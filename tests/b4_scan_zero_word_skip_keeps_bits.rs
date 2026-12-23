//! B4 (docs/perf/B4_MT_COLLAPSE_DIAGNOSIS): the guarded swap in
//! `BitmapScan::next_cut` (load-then-conditional-swap) must NOT over-skip — a
//! NONZERO word still yields its full bit pattern through `BitmapCut::pop`.
//! Green with the fix AND without it (the unconditional swap also finds the
//! bits); the counterfactual for the fix itself (the RMW-storm removal) is the
//! measurement series, not this test.
//! Conventions/geometry mirror `tests/r6_sidecar_bitmap.rs`.
#![cfg(feature = "alloc-core")]

// Compile the actual primitive in this integration crate. These aliases are
// pinned to the production geometry, not independent test constants.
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
    // Mirrors `sefer_platform::fatal` (`crates/platform/sefer-platform/src/fatal.rs`).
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

// Included scanner siblings unused by this test (same pattern as
// `tests/class_leaves_publication_miri.rs`).
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/remote_bitmap/mod.rs"]
mod remote_bitmap;

// Ghost checks in the included production files (docs/GHOST_CHECKS_PLAN.md):
// ghost builds (miri, --cfg sefer_ghost) compile them.
#[allow(dead_code, unused_imports)]
#[path = "../crates/primitives/sefer-ghost/src/ghost/mod.rs"]
mod ghost;

mod tests {
    use super::remote_bitmap::{BitmapRecord, SidecarBitmap};

    /// Word 0 of the pending bank is zero; word 1 carries bits. One scan from
    /// word 0 must: return an empty cut for word 0 (the B4 skip path), return
    /// the full pattern for word 1 (the guard must not over-skip), and pop the
    /// record out of the word-1 cut.
    #[test]
    fn b4_zero_word_is_skipped_but_nonzero_word_yields_its_bits() {
        let words: Vec<std::sync::atomic::AtomicU64> = (0..SidecarBitmap::WORDS)
            .map(|_| std::sync::atomic::AtomicU64::new(0))
            .collect();
        let classes: Vec<std::sync::atomic::AtomicU8> = (0..SidecarBitmap::GRANULES)
            .map(|_| std::sync::atomic::AtomicU8::new(0))
            .collect();
        let map = SidecarBitmap::from_initialized(&words, &classes).unwrap();

        // Offset 1024 lives in pending word 1 (1024 bytes per bit at
        // MIN_BLOCK=16 × 64 bits/word), class 7 is an arbitrary payload.
        assert!(map.issue(1024, 7));
        assert!(map.publish(1024));

        let mut scan = map.scan_from(2048, 0).unwrap();

        // Word 0: pending == 0 → empty cut, no records.
        let mut cut0 = scan.next_cut().unwrap();
        assert!(cut0.is_empty(), "zero word must produce an empty cut");
        assert!(cut0.pop().is_none(), "zero word must not pop a record");

        // Word 1: nonzero → the FULL published pattern must survive the guard.
        let mut cut1 = scan.next_cut().unwrap();
        assert!(!cut1.is_empty(), "nonzero word must not be over-skipped");
        assert_eq!(
            cut1.pop(),
            Some(BitmapRecord {
                offset: 1024,
                class: 7
            }),
            "word-1 cut must yield the published record"
        );
        assert!(cut1.pop().is_none(), "record must not be duplicated");

        // Scan is one-pass over the two-word window.
        assert!(scan.next_cut().is_none());

        // The swap consumed the bits: a second scan sees nothing pending.
        let mut rescan = map.scan_from(2048, 0).unwrap();
        assert!(rescan.next_cut().unwrap().is_empty());
        assert!(rescan.next_cut().unwrap().is_empty());
        assert!(rescan.next_cut().is_none());
    }
}
