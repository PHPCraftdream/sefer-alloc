// expect: clear_tile_if_this_start in ClassLeaves::issue_local
use std::sync::atomic::{AtomicUsize, Ordering};

struct LeafCursor {
    leaf: &'static AtomicUsize,
}

struct ClassLeaves;

impl ClassLeaves {
    fn clear_tile_if_this_start(&self, cursor: &LeafCursor, local: usize) {
        let _ = (cursor, local);
    }

    fn issue_local(&self, cursor: &LeafCursor, granule_in_leaf: usize, class: usize) {
        let _ = granule_in_leaf;
        self.clear_tile_if_this_start(cursor, granule_in_leaf);
        cursor.leaf.store(class + 1, Ordering::Release);
    }
}
