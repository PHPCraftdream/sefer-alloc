//! P646 stage 0: the density gate. A state machine, and the source of its
//! samples: the resident pages of the block being judged (`mincore`).

/// One `mincore` byte per page; a sampled block is below 8 MiB.
const PAGE: usize = 4096;
pub const MAX_SAMPLE_PAGES: usize = (8 << 20) / PAGE;
/// Dense blocks that open the gate.
pub const OPEN_AFTER: u32 = 2;
/// While open, the first check takes the old path after this many Large
/// allocations; each check doubles the period, a sparse sample resets it.
pub const CHECK_PERIOD: u32 = 64;
pub const CHECK_PERIOD_MAX: u32 = 1024;
/// Check samples looked at; more than half of the window sparse closes the gate.
pub const CHECK_WINDOW: u32 = 8;

/// At least half of the pages are resident: huge pages under such a block
/// commit at most twice what the program touched.
pub fn is_dense(resident: usize, pages: usize) -> bool {
    resident * 2 >= pages
}

/// `(resident, all)` 4 KiB pages of the private anonymous range
/// `[ptr, ptr + len)`; `ptr` page aligned, `len` at most 8 MiB. A swapped-out
/// page counts as absent.
#[cfg(target_os = "linux")]
pub fn resident_pages(ptr: *const u8, len: usize) -> (usize, usize) {
    extern "C" {
        fn mincore(addr: *mut core::ffi::c_void, length: usize, vec: *mut u8) -> i32;
    }
    let pages = len.div_ceil(PAGE);
    assert!(ptr.addr().is_multiple_of(PAGE) && pages <= MAX_SAMPLE_PAGES);
    let mut vec = [0u8; MAX_SAMPLE_PAGES];
    // SAFETY: `mincore` reads no memory of the range and writes one byte per
    // page, at most `MAX_SAMPLE_PAGES`, into `vec`.
    let rc = unsafe { mincore(ptr.cast_mut().cast(), len, vec.as_mut_ptr()) };
    assert_eq!(rc, 0, "mincore failed");
    let resident = vec[..pages].iter().filter(|&&b| b & 1 != 0).count();
    (resident, pages)
}

#[cfg(not(target_os = "linux"))]
pub fn resident_pages(_ptr: *const u8, len: usize) -> (usize, usize) {
    let pages = len.div_ceil(PAGE);
    assert!(pages <= MAX_SAMPLE_PAGES);
    (0, pages)
}

pub struct Gate {
    open: bool,
    dense: u32,
    /// Large allocations since the last check, and the current period.
    calls: u32,
    period: u32,
    sparse_bits: u32,
    pub checks: u64,
    pub samples: u64,
    pub dense_samples: u64,
    pub opened: u64,
    pub closed: u64,
}

impl Default for Gate {
    fn default() -> Self {
        Self {
            open: false,
            dense: 0,
            calls: 0,
            period: CHECK_PERIOD,
            sparse_bits: 0,
            checks: 0,
            samples: 0,
            dense_samples: 0,
            opened: 0,
            closed: 0,
        }
    }
}

impl Gate {
    pub fn is_open(&self) -> bool {
        self.open
    }

    pub fn period(&self) -> u32 {
        self.period
    }

    /// For one Large allocation: whether the region serves it (else the old path).
    pub fn route_to_region(&mut self) -> bool {
        if !self.open {
            return false;
        }
        self.calls += 1;
        if self.calls < self.period {
            return true;
        }
        self.calls = 0;
        self.period = (self.period * 2).min(CHECK_PERIOD_MAX);
        self.checks += 1;
        false
    }

    /// One old-path block on fresh 4 KiB pages, judged at the thread's next
    /// Large call.
    pub fn sample(&mut self, dense: bool) {
        self.samples += 1;
        self.dense_samples += u64::from(dense);
        if !self.open {
            self.dense += u32::from(dense);
            if self.dense >= OPEN_AFTER {
                self.open = true;
                self.opened += 1;
                (self.calls, self.period, self.sparse_bits) = (0, CHECK_PERIOD, 0);
            }
            return;
        }
        if !dense {
            self.period = CHECK_PERIOD;
        }
        let mask = (1 << CHECK_WINDOW) - 1;
        self.sparse_bits = ((self.sparse_bits << 1) | u32::from(!dense)) & mask;
        if self.sparse_bits.count_ones() * 2 > CHECK_WINDOW {
            self.open = false;
            self.closed += 1;
            self.dense = 0;
        }
    }
}
