// Mutant for class-leaves/clear-tile-inventory: the clear store lost its
// Release ordering (Relaxed), so the stale-record clear is no longer ordered
// before the leaf-byte store. The R2 catalog-table check must go red.
use core::sync::atomic::{AtomicU16, Ordering};

const TILES: usize = 4096;

pub(crate) struct ClassLeaves {
    tiles: [AtomicU16; TILES],
}

impl ClassLeaves {
    fn clear_tile_if_this_start(&self, granule: usize) {
        let record = self.tiles[granule / 64].load(Ordering::Acquire);
        if record != 0 && usize::from(record >> 6) == granule % 64 {
            self.tiles[granule / 64].store(0, Ordering::Relaxed);
        }
    }
}
