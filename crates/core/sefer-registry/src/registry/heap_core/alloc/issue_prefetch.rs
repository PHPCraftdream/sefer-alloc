//! `small-lane-batch`: write-prefetch of the block the next magazine pop of a
//! class returns.

use crate::alloc_core::prefetch_for_write;
use crate::registry::heap_core::HeapCore;

impl HeapCore {
    /// Prefetch the first line of `next`, the slot below the block just
    /// issued. The last line is not worth its size lookup (P631).
    ///
    /// No branch: an empty magazine gives a stale or null slot, which a hint
    /// tolerates.
    #[inline(always)]
    pub(super) fn prefetch_next_issue(&self, next: *mut u8) {
        prefetch_for_write(next);
    }
}
