//! `small-lane-batch`: write-prefetch of the block the next magazine pop of a
//! class returns.

use crate::alloc_core::prefetch_for_write;
use crate::alloc_core::size_classes::SIZE_CLASS_TABLE;
use crate::registry::heap_core::state::tcache::TCACHE_CAP;
use crate::registry::heap_core::HeapCore;

impl HeapCore {
    /// Prefetch the first and last line of the block below the one just issued
    /// from class `c`, whose magazine now holds `new_cnt` blocks.
    ///
    /// No branch: an empty magazine prefetches a stale or null slot, which a
    /// hint tolerates.
    #[inline(always)]
    pub(super) fn prefetch_next_issue(&self, c: usize, new_cnt: usize) {
        let size = SIZE_CLASS_TABLE[c];
        let next = self.tcache.classes[c].slots[new_cnt.wrapping_sub(1) & (TCACHE_CAP - 1)];
        prefetch_for_write(next);
        prefetch_for_write(next.wrapping_add(size - 1));
    }
}
