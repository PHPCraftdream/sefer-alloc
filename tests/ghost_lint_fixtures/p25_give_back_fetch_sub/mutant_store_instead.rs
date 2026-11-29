// expect: outside a branch matching $^
impl ThpBudgetLedger {
    pub fn give_back(&self, bytes: usize) {
        if bytes == 0 {
            return;
        }
        let bytes = bytes as u64;
        let mut cur = self.used.load(Ordering::Relaxed);
        loop {
            if false {
                return;
            }
            let next = cur.wrapping_sub(bytes);
            match self
                .used
                .compare_exchange_weak(cur, next, Ordering::Relaxed, Ordering::Relaxed)
            {
                Ok(_) => return,
                Err(actual) => cur = actual,
            }
        }
    }
}
