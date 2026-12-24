//! `DenseLargeGate` — the per-heap density gate of `dense-large-huge`: it opens
//! when fresh Large blocks turn out to be written densely, and while open the
//! heap's fresh Large mappings get huge-page advice (Linux) or are reserved
//! with 64 KiB pages (`windows-large-64k-pages`).
//!
//! A block is judged at the owner's next Large call by its own resident base
//! pages. The state machine is pure; the two system reads are in
//! `DenseLargeGate::settle` and in the eligibility decision.

use super::dense_large_gate_stats::DenseLargeGateStats;
#[cfg(feature = "large-region")]
use super::dense_large_route::DenseLargeRoute;
#[cfg(all(
    windows,
    target_pointer_width = "64",
    feature = "windows-large-64k-pages",
    not(feature = "numa-aware")
))]
use crate::alloc_core::policy::large_thp_runtime::{
    HugePagePolicyLoad, ThpPolicyRuntime, ThpRuntime, ThpTuple,
};

/// `large-region`: a check takes a block of at most this size at once.
#[cfg(feature = "large-region")]
const CHECK_SMALL: usize = 1 << 20;
/// `large-region`: a larger block, below today's advice minimum, is taken only
/// after this many Large blocks passed a due check.
#[cfg(feature = "large-region")]
const CHECK_PATIENCE: u8 = 64;

/// `large-region`: transitions the region side has not consumed yet.
#[cfg(feature = "large-region")]
const OPENED: u8 = 1;
#[cfg(feature = "large-region")]
const CLOSED: u8 = 2;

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

/// `windows-large-64k-pages`: the gate's answer for one fresh reservation.
#[cfg(all(
    windows,
    target_pointer_width = "64",
    feature = "windows-large-64k-pages",
    not(feature = "numa-aware")
))]
#[derive(Clone, Copy, PartialEq, Eq)]
pub(in crate::alloc_core) enum Pages64k {
    /// 4 KiB pages.
    No,
    /// 4 KiB pages, and the block is judged later: its residency shows what
    /// the program wrote.
    Judge,
    Yes,
}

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
    /// Blocks routed past a due check.
    #[cfg(feature = "large-region")]
    due_wait: u8,
    /// `OPENED | CLOSED`. A byte, so that the gate keeps its size.
    #[cfg(feature = "large-region")]
    events: u8,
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
            #[cfg(feature = "large-region")]
            due_wait: 0,
            #[cfg(feature = "large-region")]
            events: 0,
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
            // The NUMA and reserved-capacity paths take no 64 KiB pages.
            #[cfg(all(
                windows,
                target_pointer_width = "64",
                feature = "windows-large-64k-pages"
            ))]
            let supported = !cfg!(any(
                miri,
                feature = "numa-aware",
                feature = "large-reserved-capacity"
            )) && aligned_vmem::try_page_size().is_ok_and(|page| page == 4096)
                && aligned_vmem::windows_64k_pages_available();
            #[cfg(not(all(
                windows,
                target_pointer_width = "64",
                feature = "windows-large-64k-pages"
            )))]
            let supported = cfg!(all(target_os = "linux", not(miri)))
                && aligned_vmem::try_page_size().is_ok_and(|page| page == 4096)
                && aligned_vmem::thp_madvise_mode();
            self.set_eligible(supported);
        }
        self.eligible == Some(true)
    }

    /// `windows-large-64k-pages`, asked before a fresh reservation.
    #[cfg(all(
        windows,
        target_pointer_width = "64",
        feature = "windows-large-64k-pages",
        not(feature = "numa-aware")
    ))]
    pub(in crate::alloc_core) fn ask_64k_pages(&mut self, size: usize) -> Pages64k {
        // A published huge-page policy wins, as on Linux.
        let default_policy = matches!(
            ThpPolicyRuntime::fresh_load(),
            HugePagePolicyLoad::Unpublished
        ) && ThpRuntime::current() == ThpTuple::DEFAULT;
        let judgeable = size < ThpTuple::DEFAULT_MIN_BYTES;
        if self.fresh_mapping(default_policy, judgeable) {
            Pages64k::Yes
        } else if default_policy && judgeable {
            Pages64k::Judge
        } else {
            Pages64k::No
        }
    }

    /// `windows-large-64k-pages`: the mapping asked about now exists.
    #[cfg(all(
        windows,
        target_pointer_width = "64",
        feature = "windows-large-64k-pages",
        not(feature = "numa-aware")
    ))]
    pub(in crate::alloc_core) fn note_64k_answer(
        &mut self,
        answer: Pages64k,
        payload: usize,
        size: usize,
        usable: usize,
    ) {
        if answer == Pages64k::Judge {
            self.watch(payload, size);
        }
        // A refusal switches the path off, so `available` tells what was done.
        if answer == Pages64k::Yes
            && usable.is_multiple_of(1 << 16)
            && aligned_vmem::windows_64k_pages_available()
        {
            self.note_advised(usable);
            #[cfg(feature = "bench-internals")]
            crate::alloc_core::alloc_core::counters::note_large_64k_pages();
        }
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
            #[cfg(feature = "large-region")]
            {
                self.due_wait = 0;
            }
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
        // Windows without its feature never watches: no query is built there.
        if self.pending_addr == 0 || cfg!(all(windows, not(feature = "windows-large-64k-pages"))) {
            return;
        }
        let addr = core::mem::take(&mut self.pending_addr);
        // Dense: at least half resident, so a huge page under such a block
        // commits at most twice what the program touched.
        if let Some(dense) = aligned_vmem::mostly_resident(addr, self.pending_len as usize) {
            self.sample(dense);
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
                #[cfg(feature = "large-region")]
                {
                    self.events |= OPENED;
                }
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
            #[cfg(feature = "large-region")]
            {
                self.events |= CLOSED;
            }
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

    /// Where a block of `size` bytes that a region could hold goes. A due
    /// check takes a block of at most 1 MiB, or one below 8 MiB once 64
    /// blocks have passed; [`fresh_mapping`](Self::fresh_mapping) consumes it.
    #[cfg(feature = "large-region")]
    #[inline]
    pub fn route(&mut self, size: usize) -> DenseLargeRoute {
        if !self.stats.open {
            return DenseLargeRoute::Old;
        }
        if self.check_due {
            let judgeable =
                size < crate::alloc_core::policy::large_thp_runtime::ThpTuple::DEFAULT_MIN_BYTES;
            if size <= CHECK_SMALL || (judgeable && self.due_wait >= CHECK_PATIENCE) {
                return DenseLargeRoute::Check;
            }
            self.due_wait = self.due_wait.saturating_add(1);
        }
        DenseLargeRoute::Region
    }

    /// Drop a due check that cannot be taken; the next one comes a period on.
    #[cfg(feature = "large-region")]
    pub fn postpone_check(&mut self) {
        (self.calls, self.check_due, self.due_wait) = (0, false, 0);
    }

    /// Whether the gate is open.
    #[cfg(feature = "large-region")]
    #[must_use]
    #[inline]
    pub fn is_open(&self) -> bool {
        self.stats.open
    }

    /// Whether the gate opened since the last call.
    #[cfg(feature = "large-region")]
    #[inline]
    pub fn take_opened(&mut self) -> bool {
        self.take_event(OPENED)
    }

    /// Whether the gate closed since the last call.
    #[cfg(feature = "large-region")]
    #[inline]
    pub fn take_closed(&mut self) -> bool {
        self.take_event(CLOSED)
    }

    #[cfg(feature = "large-region")]
    #[inline]
    fn take_event(&mut self, event: u8) -> bool {
        let seen = self.events & event != 0;
        if seen {
            self.events &= !event;
        }
        seen
    }

    /// The reaction to the last opening is not finished: report it again.
    #[cfg(feature = "large-region")]
    #[inline]
    pub(in crate::alloc_core) fn repeat_opened(&mut self) {
        self.events |= OPENED;
    }

    /// The reaction to the last closing is not finished: report it again.
    #[cfg(feature = "large-region")]
    #[inline]
    pub(in crate::alloc_core) fn repeat_closed(&mut self) {
        self.events |= CLOSED;
    }

    /// Closed, with no closing left to react to.
    #[cfg(feature = "large-region")]
    #[inline]
    pub(in crate::alloc_core) fn region_idle(&self) -> bool {
        !self.stats.open && self.events & CLOSED == 0
    }
}
