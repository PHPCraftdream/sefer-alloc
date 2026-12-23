//! `large-region`: [`SegmentTable::register_run`].

use super::super::{ActiveKindIndex, SegmentTable, MAX_SEGMENTS};
use crate::alloc_core::node::Node;
use crate::alloc_core::segment_header::SegmentKind;

impl SegmentTable {
    /// Register one run of a shared region as a Large segment: a table slot and
    /// a route, but no hash entry, because all runs of one 4 MiB window would
    /// share a home bucket. `reach` is the distance from `root` to the end of
    /// the region. `None`, with no change, if the table or the route directory
    /// refuses. [`unregister`](Self::unregister) removes the run.
    ///
    /// # Safety
    ///
    /// `root` must be 64 KiB aligned, not 4 MiB aligned, inside an exclusively
    /// owned mapping that stays mapped for `reach` bytes until removal, and
    /// `payload` must be `root + 4096`. Table mutation is owner-exclusive.
    #[allow(unsafe_code)]
    pub unsafe fn register_run(
        &mut self,
        root: *mut u8,
        reach: usize,
        payload: *mut u8,
    ) -> Option<u32> {
        let has_free = Node::read_u32(self.free_top) != 0;
        if !has_free && self.count as usize >= MAX_SEGMENTS {
            return None;
        }
        #[cfg(not(feature = "alloc-global"))]
        let _ = (reach, payload);
        #[cfg(feature = "alloc-global")]
        let route = {
            let target = self.next_register_slot(has_free);
            let needed = self.count as usize + usize::from(!has_free);
            match &mut self.routes {
                Some(routes) => Some(routes.prepare(
                    needed,
                    root,
                    reach,
                    SegmentKind::Large,
                    payload,
                    target,
                )?),
                None => None,
            }
        };
        let index = match self.free_list_pop() {
            Some(index) => index,
            None => {
                if self.count as usize >= MAX_SEGMENTS {
                    return None;
                }
                self.count += 1;
                self.count - 1
            }
        };
        Node::write_struct::<*mut u8>(Self::slot_ptr(self.slots, index as usize), root);
        #[cfg(feature = "alloc-global")]
        if let Some(route) = route {
            if let Some(routes) = &mut self.routes {
                routes.put(index as usize, route);
            }
        }
        ActiveKindIndex::set(self.active_kind, index as usize, SegmentKind::Large);
        Some(index)
    }
}
