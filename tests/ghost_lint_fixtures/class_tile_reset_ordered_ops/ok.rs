// Fixture for class-leaves/reset-clear-ordered-ops: `ClassLeaves::reset_class_codes`
// performs EXACTLY two owner-only Relaxed loads (presence inventory, mixed
// leaf pointer) and one per-slot Release clear store per atomic site class
// (all 256 per-leaf slots of every promoted leaf FIRST, all 4,096 tile slots
// SECOND — §4.7 step 2 before step 3, pinned cross-loop by
// class-leaves/reset-leaf-before-tile-clear). Leaf allocation/presence/chunk
// accounting is left intact. No whole-array bulk clear: every store is an
// individually inventoried Release site.
use core::sync::atomic::{AtomicPtr, AtomicU64, AtomicU16, Ordering};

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
        // §4.7 step 2: promoted leaf slots first.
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
        // §4.7 step 3: tile records second.
        for i in 0..TILES {
            self.tiles[i].store(0, Ordering::Release);
        }
    }
}
