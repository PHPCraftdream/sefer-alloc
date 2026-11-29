// expect: rule requires ["Relaxed", "Relaxed"]
impl ThpBudgetLedger {
    pub fn give_back(&self, bytes: usize) {
        if bytes == 0 {
            return;
        }
        let bytes = bytes as u64;
        let mut cur = self.used.load(Ordering::Relaxed);
        loop {
            if bytes > cur {
                return;
            }
            let next = cur - bytes;
            match self
                .used
                .compare_exchange_weak(cur, next, Ordering::Acquire, Ordering::Relaxed)
            {
                Ok(_) => return,
                Err(actual) => cur = actual,
            }
        }
    }
}
