use std::sync::atomic::{AtomicUsize, Ordering};

struct LeafCursor {
    leaf: &'static AtomicUsize,
}

struct ClassLeaves;

impl ClassLeaves {
    fn issue_local(&self, cursor: &LeafCursor, granule_in_leaf: usize, class: usize) {
        let _ = granule_in_leaf;
        cursor.leaf.store(class + 1, Ordering::Relaxed);
    }
}
