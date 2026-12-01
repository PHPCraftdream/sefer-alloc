// Fixture for class-leaves/reset-owner-inventory: `ClassLeaves::reset_class_codes`
// performs EXACTLY two owner-only Relaxed loads — the presence inventory
// word and the mixed leaf pointer — mirroring Drop's walk of the same
// inventory (promotion and reset both run on the exclusive owner thread, so
// the loads need no cross-thread ordering). The R1 rule pins the count (2)
// and the Relaxed ordering of both loads; it intentionally does not police
// the Release clear stores (those belong to reset-clear-ordered-ops and
// reset-leaf-before-tile-clear).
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
        for i in 0..TILES {
            self.tiles[i].store(0, Ordering::Release);
        }
    }
}
