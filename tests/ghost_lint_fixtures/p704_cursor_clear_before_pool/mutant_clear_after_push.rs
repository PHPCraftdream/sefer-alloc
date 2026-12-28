// expect: is not preceded
struct IngressSweepCursor {
    slot: usize,
    next_word: usize,
}
struct Table;
impl Table {
    fn count(&self) -> usize {
        4
    }
    fn base_at(&self, slot: usize) -> *mut u8 {
        slot as *mut u8
    }
}
struct AllocCore {
    ingress_sweep_resume: Option<IngressSweepCursor>,
    table: Table,
    pool_head: *mut u8,
    pool_tail: *mut u8,
    pooled_count: u32,
    pool_cap: u32,
}
impl AllocCore {
    fn pool_push_front(_: &mut *mut u8, _: &mut *mut u8, _: &mut u32, _: *mut u8) {}
    #[cfg(all(feature = "bounded-ingress-sweep", not(feature = "numa-aware")))]
    fn clear_ingress_cursor_for_base(&mut self, base: *mut u8) {
        if let Some(cursor) = self.ingress_sweep_resume {
            let slot = cursor.slot;
            let count = self.table.count();
            if cursor.next_word != 0 && slot < count && self.table.base_at(slot) == base {
                self.ingress_sweep_resume = Some(IngressSweepCursor {
                    slot: (slot + 1) % count,
                    next_word: 0,
                });
            }
        }
    }
    pub(crate) fn release_or_pool_empty_segment(&mut self, base: *mut u8) -> bool {
        if self.pooled_count < self.pool_cap {
            Self::pool_push_front(
                &mut self.pool_head,
                &mut self.pool_tail,
                &mut self.pooled_count,
                base,
            );
            self.clear_ingress_cursor_for_base(base);
            return true;
        }
        self.clear_ingress_cursor_for_base(base);
        false
    }
}
