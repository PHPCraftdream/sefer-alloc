//! Single-bank pending bits and owner-issued classes, outside the reservation.
//!
//! The future directory supplies stable, disjoint atomic backing for the
//! entire reservation lifetime. It prepares that backing on an allocation
//! path, before the segment can be published. No method allocates. A masked
//! user pointer is only an integer lookup key; this primitive never receives
//! or dereferences one. The directory must pin the backing through all
//! unpublished producers, published bits, and detached cuts.

use super::{AtomicPtr, AtomicU16, AtomicU64, AtomicU8, BitmapScan, Ordering};

#[path = "sidecar_bitmap/leaf_classes.rs"]
#[cfg_attr(test, allow(dead_code))]
mod leaf_classes;
pub(crate) use leaf_classes::ClassLeaves;
// Batch-issue seam re-export (B4-R3); consumed by route_slots, so it is
// unused in source-include test units that compile this file alone.
#[allow(unused_imports)]
pub(crate) use leaf_classes::LeafCursor;
#[cfg(all(
    feature = "alloc-global",
    feature = "internals",
    feature = "bench-internals",
    target_os = "linux"
))]
// Task #664 bench-hook input: real leaf-chunk geometry for
// `segment_route::pool_hooks`; NOT stable API.
pub(crate) use leaf_classes::CHUNK_BYTES_FOR_POOL_HOOK;
#[cfg(feature = "class-run-records")]
#[path = "sidecar_bitmap/run_word.rs"]
mod run_word;

use crate::alloc_core::os::SEGMENT;
use crate::alloc_core::segment_layout::SIDECAR_WORD_BYTES;
use crate::alloc_core::size_classes::{MIN_BLOCK, SMALL_CLASS_COUNT};

const GRANULES: usize = SEGMENT / MIN_BLOCK;
const WORDS: usize = GRANULES / 64;

/// A live segment's external ingress storage. Construction borrows backing;
/// it does not allocate, initialize, or bind a reservation pointer.
pub(crate) struct SidecarBitmap<'a> {
    pub(super) pending: &'a [AtomicU64],
    pub(super) classes: ClassMap<'a>,
}

#[derive(Clone, Copy)]
#[cfg_attr(test, allow(dead_code))]
pub(super) enum ClassMap<'a> {
    // R6-T16: constructed only by `from_initialized`, whose consumers are
    // source-include harnesses (`--cfg loom` / `cfg(test)`), never the lib.
    #[cfg_attr(not(test), allow(dead_code))]
    // Absent from the library under `class-run-records`, so that `Runs` does
    // not widen the enum.
    #[cfg(any(not(feature = "class-run-records"), test, loom))]
    Dense(&'a [AtomicU8]),
    /// Tile records and leaf bytes hold every code.
    Leaves(&'a ClassLeaves),
    /// Some codes may be only in run words.
    #[cfg(feature = "class-run-records")]
    Runs(&'a ClassLeaves),
}

// Two words, as without the feature: `BitmapCut` must not grow.
#[cfg(all(feature = "class-run-records", not(any(test, loom))))]
const _: () = assert!(core::mem::size_of::<ClassMap>() == 2 * core::mem::size_of::<usize>());

impl ClassMap<'_> {
    #[cfg_attr(feature = "class-run-records", inline)]
    pub(super) fn encoded(self, granule: usize) -> u8 {
        match self {
            #[cfg(any(not(feature = "class-run-records"), test, loom))]
            Self::Dense(classes) => classes[granule].load(Ordering::Acquire),
            #[cfg(not(feature = "class-run-records"))]
            Self::Leaves(leaves) => leaves.encoded(granule),
            #[cfg(feature = "class-run-records")]
            Self::Leaves(leaves) => leaves.leaf_code(granule),
            #[cfg(feature = "class-run-records")]
            Self::Runs(leaves) => leaves.encoded_outlined(granule),
        }
    }

    /// Chosen once per scan: run words are not probed when the copy covers
    /// every start below `high_water`.
    #[cfg(feature = "class-run-records")]
    #[inline]
    fn for_scan(self, high_water: usize) -> Self {
        match self {
            Self::Runs(leaves) if high_water <= leaves.leaf_coded_to() => Self::Leaves(leaves),
            other => other,
        }
    }
}

impl<'a> SidecarBitmap<'a> {
    pub(crate) const WORDS: usize = WORDS;
    pub(crate) const GRANULES: usize = GRANULES;

    /// Backing must be separate from reservation bytes and zero-initialized
    /// before segment publication. Its lifetime must extend through all cuts.
    // R6-T16: loom-shim / source-include constructor (`--cfg loom`, `cfg(test)`);
    // production bitmaps start zeroed via the primordial path.
    #[cfg_attr(not(loom), allow(dead_code))]
    #[cfg(any(not(feature = "class-run-records"), test, loom))]
    pub(crate) fn from_initialized(
        pending: &'a [AtomicU64],
        classes: &'a [AtomicU8],
    ) -> Option<Self> {
        (pending.len() == WORDS && classes.len() == GRANULES).then_some(Self {
            pending,
            classes: ClassMap::Dense(classes),
        })
    }

    #[cfg_attr(test, allow(dead_code))]
    pub(crate) fn from_leaves(pending: &'a [AtomicU64], classes: &'a ClassLeaves) -> Option<Self> {
        (pending.len() == WORDS).then_some(Self {
            pending,
            #[cfg(not(feature = "class-run-records"))]
            classes: ClassMap::Leaves(classes),
            #[cfg(feature = "class-run-records")]
            classes: ClassMap::Runs(classes),
        })
    }

    /// Owner-only issue, before handing the allocation to another thread.
    /// The previous incarnation's bit must already be cut and reclaimed.
    /// A separate allocation handoff must carry this Release store to a
    /// producer; the bitmap does not itself establish that handoff.
    pub(crate) fn issue(&self, offset: u32, class: u8) -> bool {
        let Some(granule) = Self::granule(offset) else {
            return false;
        };
        if usize::from(class) >= SMALL_CLASS_COUNT {
            return false;
        }
        match self.classes {
            #[cfg(any(not(feature = "class-run-records"), test, loom))]
            ClassMap::Dense(classes) => {
                classes[granule].store(class + 1, Ordering::Release);
                true
            }
            ClassMap::Leaves(leaves) => leaves.issue(granule, class),
            #[cfg(feature = "class-run-records")]
            ClassMap::Runs(leaves) => leaves.issue(granule, class),
        }
    }

    /// Producer terminal SeqCst RMW. No header or reservation access; the
    /// class map is read (Acquire) before the pending RMW, under misuse checks
    /// or debug assertions, to reject unissued/interior pointers before they
    /// publish. In production, a zero class can reach the owner; its cut drops
    /// the bit and counts it diagnostically instead of aborting. The leaf map
    /// stores codes only at issued block starts. The pending RMW is the
    /// linearization point and
    /// last producer access to the reclaimable reservation and ledger. Afterwards
    /// only a discovery-summary bit in the SAME sidecar may be set, using an
    /// address obtained before this RMW while RoutePin is held, then the pin
    /// released. Strict trim and periodic maintenance ignore summary; this
    /// permission does not imply a runtime summary implementation.
    /// Exactly one producer publishes each valid allocation instance. An
    /// unpublished producer retains its segment credit; a published one
    /// retains it until reclaim.
    pub(crate) fn publish(&self, offset: u32) -> bool {
        let Some(granule) = Self::granule(offset) else {
            return false;
        };
        #[cfg(any(feature = "misuse-checks", debug_assertions))]
        if self.classes.encoded(granule) == 0 {
            crate::alloc_core::state_byte::StateByte::shadow_reject(
                b"sefer-alloc: misuse check rejected a foreign free of an unissued granule in safe mode\n",
            );
            return false;
        }
        self.pending[granule / 64].fetch_or(1 << (granule % 64), Ordering::SeqCst);
        // Ghost: one publication per word; the owner's cuts must consume exactly these.
        crate::ghost::ghost_event!(
            "sidecar/published",
            core::ptr::from_ref(&self.pending[granule / 64]).addr(),
            1
        );
        true
    }

    /// Owner fixes an exclusive upper bound in bytes. The caller's high water
    /// must include every issued block that can still publish. This scans
    /// exactly `ceil(high_water / SIDECAR_WORD_BYTES)` words, without dirty hints
    /// or waiting for paused producers. An in-flight producer after a word's
    /// cut belongs to a later scan.
    // R6-T16: reached only through the internals/oracle `SmallSidecar::scan`.
    // `SmallSidecar` lives in `registry`, which compiles only under
    // `alloc-global`; without it this scan has no in-tree caller either.
    #[cfg_attr(
        any(not(feature = "internals"), not(feature = "alloc-global")),
        allow(dead_code)
    )]
    pub(crate) fn scan(&self, high_water: usize) -> Option<BitmapScan<'a>> {
        self.scan_from(high_water, 0)
    }

    /// Owner resumes at a numeric word, never at a retained sidecar borrow.
    pub(crate) fn scan_from(&self, high_water: usize, start_word: usize) -> Option<BitmapScan<'a>> {
        if high_water > SEGMENT {
            return None;
        }
        let end_word = high_water.div_ceil(SIDECAR_WORD_BYTES);
        if start_word > end_word {
            return None;
        }
        Some(BitmapScan {
            pending: self.pending.get(start_word..)?.iter(),
            #[cfg(not(feature = "class-run-records"))]
            classes: self.classes,
            #[cfg(feature = "class-run-records")]
            classes: self.classes.for_scan(high_water),
            next_word: start_word,
            end_word,
        })
    }

    fn granule(offset: u32) -> Option<usize> {
        let offset = offset as usize;
        (offset < SEGMENT && offset.is_multiple_of(MIN_BLOCK)).then_some(offset / MIN_BLOCK)
    }
}
