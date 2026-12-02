// Mutant for class-leaves/tile-record-inventory: the helper's load lost its
// Acquire ordering (Relaxed). The R2 catalog-table check must go red
// (Relaxed op not in the table AND the catalog Acquire site not found).
use core::sync::atomic::{AtomicU16, Ordering};

const TILES: usize = 4096;

pub(crate) struct ClassLeaves {
    tiles: [AtomicU16; TILES],
}

impl ClassLeaves {
    fn tile_record(&self, granule: usize) -> u16 {
        self.tiles[granule / 64].load(Ordering::Relaxed)
    }
}
