// Mutant for class-leaves/issue-tile-release: the tile-record store was
// removed entirely, so a tile-mode start is never recorded. The R1 count
// check (expected 1 matching site) must go red.
use core::sync::atomic::{AtomicU16, Ordering};

const TILES: usize = 4096;

pub(crate) struct ClassLeaves {
    tiles: [AtomicU16; TILES],
}

impl ClassLeaves {
    pub(crate) fn issue_tile(&self, granule: usize, class: u8) {
        let _ = granule;
        let _ = class;
    }
}
