// Mutant for class-leaves/clear-tile-inventory: the clear's load lost its
// Acquire ordering (Relaxed). The R2 catalog-table check must go red.
use core::sync::atomic::{AtomicU16, Ordering};

const TILES: usize = 4096;

pub(crate) struct ClassLeaves {
    tiles: [AtomicU16; TILES],
}

impl ClassLeaves {
    fn clear_tile_if_this_start(&self, granule: usize) {
        let record = self.tiles[granule / 64].load(Ordering::Relaxed);
        if record != 0 && usize::from(record >> 6) == granule % 64 {
            self.tiles[granule / 64].store(0, Ordering::Release);
        }
    }
}
