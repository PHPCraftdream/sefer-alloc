// expect: is not preceded
struct Table;

impl Table {
    fn arm_if_fresh(&mut self, i: usize, base: *mut u8) {
        let _ = (i, base);
    }
}

struct AllocCore {
    table: Table,
}

impl AllocCore {
    fn scan_small_route_or_fatal(
        &mut self,
        i: usize,
        base: *mut u8,
        cap: usize,
        from: usize,
        msg: &[u8],
    ) -> usize {
        let _ = (i, base, cap, from, msg);
        0
    }
    fn sweep_slot_slice(&mut self, i: usize, base: *mut u8) {
        let changed = {
            let scan = self.scan_small_route_or_fatal(i, base, 4096, 0, b"slice\n");
            scan
        };
        self.arm_if_fresh(i, base);
        let _ = changed;
    }
}
