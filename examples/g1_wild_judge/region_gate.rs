//! P646 stage 0: the density gate of plan stage 3 (pure state machine; the
//! caller reads the fault counter).

/// Dense: the thread faulted more than `bytes / DENSE_BYTES_PER_FAULT + DENSE_SLACK` times.
pub const DENSE_BYTES_PER_FAULT: usize = 256 << 10;
pub const DENSE_SLACK: u64 = 8;
/// Dense blocks that open the gate.
pub const OPEN_AFTER: u32 = 2;
/// While open, one Large allocation in this many takes the old path.
pub const CHECK_PERIOD: u32 = 64;
/// Check samples looked at; more than half sparse closes the gate.
pub const CHECK_WINDOW: u32 = 8;

pub fn is_dense(bytes: usize, faults: u64) -> bool {
    faults > (bytes / DENSE_BYTES_PER_FAULT) as u64 + DENSE_SLACK
}

#[derive(Default)]
pub struct Gate {
    open: bool,
    dense: u32,
    calls_open: u32,
    checks: u32,
    sparse_bits: u32,
    pub samples: u64,
    pub dense_samples: u64,
    pub opened: u64,
    pub closed: u64,
}

impl Gate {
    pub fn is_open(&self) -> bool {
        self.open
    }

    /// For one Large allocation: whether the region serves it (else the old path).
    pub fn route_to_region(&mut self) -> bool {
        if !self.open {
            return false;
        }
        self.calls_open += 1;
        !self.calls_open.is_multiple_of(CHECK_PERIOD)
    }

    /// One old-path block on fresh 4 KiB pages: its size and the faults taken
    /// from its allocation to the thread's next Large call.
    pub fn sample(&mut self, bytes: usize, faults: u64) {
        let dense = is_dense(bytes, faults);
        self.samples += 1;
        self.dense_samples += u64::from(dense);
        if !self.open {
            self.dense += u32::from(dense);
            if self.dense >= OPEN_AFTER {
                self.open = true;
                self.opened += 1;
                (self.calls_open, self.checks, self.sparse_bits) = (0, 0, 0);
            }
            return;
        }
        self.checks += 1;
        let mask = (1 << CHECK_WINDOW) - 1;
        self.sparse_bits = ((self.sparse_bits << 1) | u32::from(!dense)) & mask;
        if self.checks >= CHECK_WINDOW && self.sparse_bits.count_ones() * 2 > CHECK_WINDOW {
            self.open = false;
            self.closed += 1;
            self.dense = 0;
        }
    }
}
