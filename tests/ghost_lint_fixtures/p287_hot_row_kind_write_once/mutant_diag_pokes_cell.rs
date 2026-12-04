// expect: write_hot_row in SegmentTable::dbg_helpers_write — only
//! mutant: a diagnostic helper (not a table-mutation path) rewrites the
//! mirror cell — must be rejected like any other out-of-path writer.
pub(crate) struct SegmentTable {
    slots: *mut *mut u8,
}

impl SegmentTable {
    pub(crate) fn register_payload(&mut self, base: *mut u8, kind: SegmentKind) -> Option<u32> {
        if let Some(i) = self.free_list_pop() {
            self.write_hot_row(i as usize, HotRow::pack(kind, i));
            return Some(i);
        }
        self.write_hot_row(0, HotRow::pack(kind, 0));
        Some(0)
    }

    pub(crate) fn unregister(&mut self, base: *mut u8) {
        self.write_hot_row(slot_id, HotRow::invalidated());
    }

    pub(crate) fn recycle(&mut self, base: *mut u8) {
        self.write_hot_row(slot_id, HotRow::invalidated());
    }

    pub(crate) fn dbg_helpers_write(&mut self, slot: usize, kind: SegmentKind) {
        self.write_hot_row(slot, HotRow::pack(kind, slot as u32));
    }
}
