// expect: write_hot_row in SegmentTable::hot_row_lane_kind — only
//! mutant: a READER path writes the mirror cell — the write-once sole-path
//! rule must reject every write outside register_payload/unregister/recycle.
pub(crate) struct SegmentTable {
    slots: *mut *mut u8,
}

impl SegmentTable {
    pub(crate) fn register_payload(&mut self, base: *mut u8, kind: SegmentKind) -> Option<u32> {
        if let Some(i) = self.free_list_pop() {
            ActiveKindIndex::set(self.active_kind, i as usize, kind);
            self.write_hot_row(i as usize, HotRow::pack(kind, i));
            return Some(i);
        }
        let idx = self.count as usize;
        ActiveKindIndex::set(self.active_kind, idx, kind);
        self.write_hot_row(idx, HotRow::pack(kind, idx as u32));
        Some(idx as u32)
    }

    pub(crate) fn unregister(&mut self, base: *mut u8) {
        ActiveKindIndex::clear(self.active_kind, slot_id, header.kind);
        self.write_hot_row(slot_id, HotRow::invalidated());
    }

    pub(crate) fn recycle(&mut self, base: *mut u8) {
        ActiveKindIndex::clear(self.active_kind, slot_id, hdr.kind);
        self.write_hot_row(slot_id, HotRow::invalidated());
    }

    pub(crate) fn hot_row_lane_kind(&self, slot: usize) -> Option<SegmentKind> {
        let cell = self.read_cell(slot);
        match HotRow(cell).kind_if_slot(slot as u32) {
            k @ (Some(SegmentKind::Small) | Some(SegmentKind::Primordial)) => k,
            _ => None,
        }
    }

    pub(crate) fn refresh_cell(&mut self, slot: usize, kind: SegmentKind) {
        self.write_hot_row(slot, HotRow::pack(kind, slot as u32));
    }
}
