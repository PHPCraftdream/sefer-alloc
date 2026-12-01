// expect: expected 2 matching site(s)
// Mutant for class-leaves/reset-owner-inventory: the mixed leaf-pointer
// load was removed (the walk uses a placeholder pointer), so only ONE
// owner-only Relaxed load remains and the R1 count rule must go red.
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
                // VIOLATION: the owner-only mixed[leaf] load is gone; a
                // placeholder pointer stands in (lint fixture, never run).
                let ptr: *mut AtomicU8 = core::ptr::null_mut();
                for slot in 0..LEAF_GRANULES {
                    // SAFETY: fixture-only placeholder; never executed.
                    unsafe { (*ptr.add(slot)).store(0, Ordering::Release) };
                }
            }
        }
        for i in 0..TILES {
            self.tiles[i].store(0, Ordering::Release);
        }
    }
}
