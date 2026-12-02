// expect: anchor (after) not found
// Mutant for class-leaves/reset-leaf-before-tile-clear: the tile-record
// Release clears were removed entirely, so the rule's `after` anchor is
// gone and the R3 rule must go red.
use core::sync::atomic::{AtomicPtr, AtomicU64, Ordering};

const LEAVES: usize = 1024;
const LEAF_GRANULES: usize = 256;
const PRESENT_WORDS: usize = 16;

pub(crate) struct ClassLeaves {
    mixed: [AtomicPtr<AtomicU8>; LEAVES],
    present: [AtomicU64; PRESENT_WORDS],
}

impl ClassLeaves {
    pub(crate) fn reset_class_codes(&self) {
        for (word, bits) in self.present.iter().enumerate() {
            let mut bits = bits.load(Ordering::Relaxed);
            while bits != 0 {
                let leaf = word * 64 + bits.trailing_zeros() as usize;
                bits &= bits - 1;
                let ptr = self.mixed[leaf].load(Ordering::Relaxed);
                debug_assert!(!ptr.is_null());
                for slot in 0..LEAF_GRANULES {
                    // SAFETY: presence-set leaf pointers stay valid like Drop's walk.
                    unsafe { (*ptr.add(slot)).store(0, Ordering::Release) };
                }
            }
        }
    }
}
