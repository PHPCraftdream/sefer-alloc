use core::sync::atomic::{AtomicU64, Ordering};

const FREE_LIST_NULL: usize = 0;

pub(crate) static INGRESS_SWEEP_HITS: AtomicU64 = AtomicU64::new(0);

struct BinTable {
    head: [usize; 8],
}

impl BinTable {
    fn head(&self, class_idx: usize) -> usize {
        self.head[class_idx]
    }
}

struct SegmentMeta {
    bins: BinTable,
}

impl SegmentMeta {
    fn bin_table(&self) -> &BinTable {
        &self.bins
    }
}

struct AllocCore;

impl AllocCore {
    fn sweep_slot_slice(&mut self, meta: &SegmentMeta, class_idx: usize) {
        let head = meta.bin_table().head(class_idx);
        let hit = (head != FREE_LIST_NULL).then_some(head);
        if hit.is_some() {
            crate::alloc_core::INGRESS_SWEEP_HITS.fetch_add(1, Ordering::Relaxed);
        }
        let _ = hit;
    }
}
