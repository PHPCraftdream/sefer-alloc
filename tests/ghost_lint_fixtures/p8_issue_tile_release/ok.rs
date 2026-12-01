// Fixture for class-leaves/issue-tile-release: exactly one Release
// tile-record store in `ClassLeaves::issue_tile`.
use core::sync::atomic::{AtomicU16, Ordering};

const TILES: usize = 4096;

pub(crate) struct ClassLeaves {
    tiles: [AtomicU16; TILES],
}

impl ClassLeaves {
    pub(crate) fn issue_tile(&self, granule: usize, class: u8) {
        let record = (((granule % 64) << 6) as u16) | (u16::from(class) + 1);
        self.tiles[granule / 64].store(record, Ordering::Release);
    }
}
