// Fixture for class-leaves/reset-leaf-before-tile-clear: §4.7 step 2 (the
// promoted-leaf clear walk, whose per-slot Release stores clear the leaf
// class bytes) must dominate §4.7 step 3 (the tile-record Release clears) —
// the presence-walk `iter` anchors the leaf clears and precedes the tile
// loop. Tile-first would let the tile-first `encoded` reader fall back to a
// stale overlaid leaf byte (wrong old small class) until the leaf clear.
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
