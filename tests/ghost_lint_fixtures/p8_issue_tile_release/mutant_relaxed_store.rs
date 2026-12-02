// Mutant for class-leaves/issue-tile-release: the tile-record store lost its
// Release ordering (Relaxed), so readers may observe the publication without
// the record store. The R1 ordering check must go red.
use core::sync::atomic::{AtomicU16, Ordering};

const TILES: usize = 4096;

pub(crate) struct ClassLeaves {
    tiles: [AtomicU16; TILES],
}

impl ClassLeaves {
    pub(crate) fn issue_tile(&self, granule: usize, class: u8) {
        let record = (((granule % 64) << 6) as u16) | (u16::from(class) + 1);
        self.tiles[granule / 64].store(record, Ordering::Relaxed);
    }
}
