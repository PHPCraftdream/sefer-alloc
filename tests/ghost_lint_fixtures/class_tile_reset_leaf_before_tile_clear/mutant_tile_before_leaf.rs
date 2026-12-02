// expect: is not preceded by the required operation
// Mutant for class-leaves/reset-leaf-before-tile-clear: the loops are
// swapped — tile records cleared BEFORE the promoted-leaf walk, the exact
// tile-first body this rule forbids. The R3 rule must go red (the tile
// clear store is not preceded by the leaf-clear walk in a dominating
// position).
use core::sync::atomic::{AtomicPtr, AtomicU16, AtomicU64, Ordering};

const TILES: usize = 4096;
const LEAVES: usize = 1024;
const LEAF_GRANULES: usize = 256;
const PRESENT_WORDS: usize = 16;

pub(crate) struct ClassLeaves {
    mixed: [AtomicPtr<AtomicU8>; LEAVES],
    present: [AtomicU64; PRESENT_WORDS],
    tiles: [AtomicU16; TILES],
}

impl ClassLeaves {
    pub(crate) fn reset_class_codes(&self) {
        // VIOLATION: step 3 before step 2.
        for i in 0..TILES {
            self.tiles[i].store(0, Ordering::Release);
        }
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
