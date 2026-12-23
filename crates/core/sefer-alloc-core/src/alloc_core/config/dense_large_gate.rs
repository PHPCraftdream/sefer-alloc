//! `DenseLargeGate` — the per-heap density gate of `dense-large-huge`: it opens
//! when fresh Large blocks turn out to be written densely, and while open the
//! heap's fresh Large mappings get huge-page advice.
//!
//! A block is judged at the owner's next Large call by its own resident base
//! pages. The state machine is pure; the two system reads are in
//! [`settle`](DenseLargeGate::settle) and the eligibility decision.

use super::dense_large_gate_stats::DenseLargeGateStats;

/// Dense blocks that open the gate.
const OPEN_AFTER: u8 = 2;
/// While open, the first check is due after this many Large allocations; each
/// check doubles the period, a sparse sample resets it.
const CHECK_PERIOD: u16 = 64;
const CHECK_PERIOD_MAX: u16 = 1024;
/// While closed, a sparse sample leaves 1, 3, 7, 15, then 31 blocks unwatched
/// before the next one: `mincore` on every fresh block cost up to 2.7 % of the
/// `large` scenario.
const SKIP_MAX: u8 = 31;
/// More than half of the last eight check samples sparse closes the gate.
const CLOSE_ABOVE_SPARSE: u32 = 4;

/// One heap's gate. Owner-only plain fields.
#[derive(Clone, Copy, Debug)]
pub struct DenseLargeGate {
    /// Payload address of the block waiting to be judged, 0 = none.
    pending_addr: usize,
    pending_len: u32,
    calls: u16,
    period: u16,
    dense: u8,
    sparse_bits: u8,
    skip: u8,
    skip_left: u8,
    check_due: bool,
    /// `Some(false)` = off for this heap; `None` = not decided yet.
    eligible: Option<bool>,
    stats: DenseLargeGateStats,
}

impl Default for DenseLargeGate {
    fn default() -> Self {
        Self::new()
    }
}

impl DenseLargeGate {
    #[must_use]
    pub const fn new() -> Self {
        Self {
            pending_addr: 0,
            pending_len: 0,
            calls: 0,
            period: CHECK_PERIOD,
            dense: 0,
            sparse_bits: 0,
            skip: 0,
            skip_left: 0,
            check_due: false,
            eligible: None,
            stats: DenseLargeGateStats {
                eligible: false,
                open: false,
                checks: 0,
                samples: 0,
                dense_samples: 0,
                opened: 0,
                closed: 0,
                advised_bytes: 0,
            },
        }
    }

    #[must_use]
    pub fn stats(&self) -> DenseLargeGateStats {
        self.stats
    }

    /// Current check period, in Large allocations.
    #[must_use]
    pub fn period(&self) -> u16 {
        self.period
    }

    /// Fix whether this heap may use the gate (an explicit huge-page setting
    /// switches it off).
    pub fn set_eligible(&mut self, eligible: bool) {
        self.eligible = Some(eligible);
        self.stats.eligible = eligible;
    }

    fn eligible(&mut self) -> bool {
        if self.eligible.is_none() {
            let supported = cfg!(all(target_os = "linux", not(miri)))
                && aligned_vmem::try_page_size().is_ok_and(|page| page == 4096)
                && aligned_vmem::thp_madvise_mode();
            self.set_eligible(supported);
        }
        self.eligible == Some(true)
    }

    /// Count one Large allocation of the owner.
    pub fn note_large_alloc(&mut self) {
        if self.stats.open && !self.check_due {
            self.calls += 1;
            self.check_due = self.calls >= self.period;
        }
    }

    /// One fresh Large mapping: whether the gate advises it. `false` while
    /// closed, ineligible, under a non-default policy, and for a due check.
    /// `judgeable`: the block is below today's advice minimum; a due check
    /// waits for such a one.
    pub fn fresh_mapping(&mut self, default_policy: bool, judgeable: bool) -> bool {
        if !default_policy || !self.eligible() || !self.stats.open {
            return false;
        }
        if self.check_due && judgeable {
            self.check_due = false;
            self.calls = 0;
            self.period = (self.period * 2).min(CHECK_PERIOD_MAX);
            self.stats.checks += 1;
            return false;
        }
        true
    }

    /// Remember an unadvised fresh block to be judged at the next Large call.
    /// `len` is below the default advice minimum (8 MiB).
    pub fn watch(&mut self, addr: usize, len: usize) {
        if self.eligible == Some(true) {
            if !self.stats.open && self.skip_left > 0 {
                self.skip_left -= 1;
                return;
            }
            if let Ok(len) = u32::try_from(len) {
                (self.pending_addr, self.pending_len) = (addr, len);
            }
        }
    }

    /// Whether a block waits to be judged.
    #[must_use]
    pub fn watching(&self) -> bool {
        self.pending_addr != 0
    }

    /// Forget the watched block (its mapping never reached the program).
    pub fn forget(&mut self) {
        self.pending_addr = 0;
    }

    /// Bytes the kernel accepted because of the gate.
    pub fn note_advised(&mut self, bytes: usize) {
        self.stats.advised_bytes += bytes as u64;
    }

    /// First thing of every owner Large call, while the watched block is still
    /// mapped: judge it.
    #[inline]
    pub fn settle(&mut self) {
        if self.pending_addr == 0 {
            return;
        }
        let addr = core::mem::take(&mut self.pending_addr);
        if let Some((resident, pages)) =
            aligned_vmem::resident_pages(addr, self.pending_len as usize)
        {
            // Dense: at least half resident, so a huge page under such a block
            // commits at most twice what the program touched.
            self.sample(resident * 2 >= pages);
        }
    }

    /// One judged block.
    pub fn sample(&mut self, dense: bool) {
        self.stats.samples += 1;
        self.stats.dense_samples += u32::from(dense);
        if !self.stats.open {
            self.dense += u8::from(dense);
            self.skip = if dense {
                0
            } else {
                (self.skip * 2 + 1).min(SKIP_MAX)
            };
            self.skip_left = self.skip;
            if self.dense >= OPEN_AFTER {
                self.stats.open = true;
                self.stats.opened += 1;
                (self.calls, self.period) = (0, CHECK_PERIOD);
                (self.sparse_bits, self.check_due) = (0, false);
            }
            return;
        }
        if !dense {
            self.period = CHECK_PERIOD;
        }
        self.sparse_bits = (self.sparse_bits << 1) | u8::from(!dense);
        if self.sparse_bits.count_ones() > CLOSE_ABOVE_SPARSE {
            self.stats.open = false;
            self.stats.closed += 1;
            self.dense = 0;
        }
    }

    /// The heap passes to another thread: start closed. Counters stay.
    pub fn reset(&mut self) {
        *self = Self {
            eligible: self.eligible,
            stats: DenseLargeGateStats {
                open: false,
                ..self.stats
            },
            ..Self::new()
        };
    }
}
