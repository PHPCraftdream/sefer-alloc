//! `small-lane-batch`: write-prefetch of the block the next magazine pop of a
//! class returns.

use crate::alloc_core::prefetch_for_write;
use crate::registry::heap_core::state::tcache::TCACHE_CAP;
use crate::registry::heap_core::HeapCore;

impl HeapCore {
    /// Prefetch the first line of the block below the one just issued from
    /// class `c`, whose magazine now holds `new_cnt` blocks. The last line is
    /// not worth its size lookup (P631).
    ///
    /// No branch: an empty magazine prefetches a stale or null slot, which a
    /// hint tolerates.
    #[inline(always)]
    pub(super) fn prefetch_next_issue(&self, c: usize, new_cnt: usize) {
        let next = self.tcache.classes[c].slots[new_cnt.wrapping_sub(1) & (TCACHE_CAP - 1)];
        prefetch_for_write(next);
    }
}
