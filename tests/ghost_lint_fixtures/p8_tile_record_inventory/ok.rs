// Fixture for class-leaves/tile-record-inventory: exactly one Acquire load
// in the `ClassLeaves::tile_record` reader helper.
use core::sync::atomic::{AtomicU16, Ordering};

const TILES: usize = 4096;

pub(crate) struct ClassLeaves {
    tiles: [AtomicU16; TILES],
}

impl ClassLeaves {
    fn tile_record(&self, granule: usize) -> u16 {
        self.tiles[granule / 64].load(Ordering::Acquire)
    }
}
