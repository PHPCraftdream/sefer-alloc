//! Model backing shared by the NL3/B4 loom targets' two feature runs. Without
//! `class-run-records` the owner issue delegates to the production dense-map
//! path; with the feature the sidecar is mounted on production `ClassLeaves`
//! (`from_leaves`) and the owner issue is an exact run-word record via
//! `plan_run` + `issue_run`. Model bodies stay identical in both runs; only
//! the backing swaps.

#[cfg(feature = "class-run-records")]
use crate::alloc_core::size_classes::{SizeClasses, MIN_BLOCK, SMALL_CLASS_COUNT};
#[cfg(feature = "class-run-records")]
use crate::remote_bitmap::ClassLeaves;
use crate::remote_bitmap::SidecarBitmap;
use crate::AtomicU64;
#[cfg(not(feature = "class-run-records"))]
use crate::AtomicU8;
#[cfg(feature = "class-run-records")]
use std::mem::MaybeUninit;

pub(crate) struct Backing {
    words: Vec<AtomicU64>,
    // Persistent dense class bytes: cut pops read the code through later
    // `map()`s, so the baseline backing must own them.
    #[cfg(not(feature = "class-run-records"))]
    classes: Vec<AtomicU8>,
    #[cfg(feature = "class-run-records")]
    leaves: Box<ClassLeaves>,
}

impl Backing {
    pub(crate) fn new() -> Self {
        Self {
            words: (0..SidecarBitmap::WORDS)
                .map(|_| AtomicU64::new(0))
                .collect(),
            #[cfg(not(feature = "class-run-records"))]
            classes: (0..SidecarBitmap::GRANULES)
                .map(|_| AtomicU8::new(0))
                .collect(),
            #[cfg(feature = "class-run-records")]
            leaves: {
                let mut raw = Box::new(MaybeUninit::<ClassLeaves>::uninit());
                // SAFETY: raw owns a private, aligned, writable ClassLeaves slot.
                unsafe { ClassLeaves::initialize_at(raw.as_mut_ptr()) };
                // SAFETY: initialize_at initialized every field.
                unsafe { raw.assume_init() }
            },
        }
    }

    pub(crate) fn map(&self) -> SidecarBitmap<'_> {
        #[cfg(not(feature = "class-run-records"))]
        {
            SidecarBitmap::from_initialized(&self.words, &self.classes).unwrap()
        }
        #[cfg(feature = "class-run-records")]
        {
            SidecarBitmap::from_leaves(&self.words, &self.leaves).unwrap()
        }
    }

    /// Owner issue before a producer handoff.
    pub(crate) fn issue(&self, offset: u32, class: u8) -> bool {
        #[cfg(not(feature = "class-run-records"))]
        {
            // Baseline: the production dense-map issue path, checks included.
            self.map().issue(offset, class)
        }
        #[cfg(feature = "class-run-records")]
        {
            self.issue_run_word(offset, class)
        }
    }

    #[cfg(feature = "class-run-records")]
    fn issue_run_word(&self, offset: u32, class: u8) -> bool {
        let off = offset as usize;
        if off >= SidecarBitmap::GRANULES * MIN_BLOCK || off % MIN_BLOCK != 0 {
            return false;
        }
        if usize::from(class) >= SMALL_CLASS_COUNT {
            return false;
        }
        let granule = off / MIN_BLOCK;
        // A recorded start keeps its class (the product keep-class rule).
        if self.leaves.encoded(granule) != 0 {
            return self.leaves.issue(granule, class);
        }
        let stride = SizeClasses::block_size(usize::from(class)) / MIN_BLOCK;
        assert!(
            stride != 0 && (granule * MIN_BLOCK) % SizeClasses::block_size(usize::from(class)) == 0,
            "run-word issue needs a nonzero stride and a class-aligned offset"
        );
        let word = self
            .leaves
            .plan_run(granule, stride, 1, class)
            .expect("plan_run");
        assert_ne!(
            word, 0,
            "run-word issue must record a descriptor, not spill to a leaf"
        );
        self.leaves.issue_run(word, granule, stride, 1, class);
        assert_eq!(
            self.leaves.encoded(granule),
            class + 1,
            "run-word issue must code the start"
        );
        true
    }
}
