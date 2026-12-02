// Mutant for class-leaves/clear-tile-inventory: the conditional Release
// clear store was removed entirely. The R2 catalog-site check must go red
// (catalog store site not found).
use core::sync::atomic::{AtomicU16, Ordering};

const TILES: usize = 4096;

pub(crate) struct ClassLeaves {
    tiles: [AtomicU16; TILES],
}

impl ClassLeaves {
    fn clear_tile_if_this_start(&self, granule: usize) {
        let record = self.tiles[granule / 64].load(Ordering::Acquire);
        let _ = record;
    }
}
