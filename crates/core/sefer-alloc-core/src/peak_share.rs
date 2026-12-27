//! `peak-retention`: the share of the process [`PeakRetentionBudget`] one
//! heap holds above its `production` limits. The Large cache, the small pool
//! and the regions each keep their own share in one [`PeakShare`]; the
//! charging rules stay path-specific (the Large cache grows in checked
//! steps, the regions in unchecked ones, the pool one segment step at a
//! time).

use sefer_policy::policy::large_thp_runtime::PeakRetentionBudget;

/// Bytes one step of the budget charges.
const STEP_BYTES: usize = PeakRetentionBudget::STEP;

/// One heap's charged share of the process budget. A byte share (`usize`)
/// stores bytes and charges in whole `UNIT` steps (`UNIT = STEP_BYTES`). The
/// pool share (`u16`) stores segments of `UNIT = os::SEGMENT` bytes. All-zero
/// bytes are a valid empty share, so the sidecars keep their all-zero
/// initialisation.
#[repr(transparent)]
pub(crate) struct PeakShare<T, const UNIT: usize = { STEP_BYTES }>(T);

impl<T, const UNIT: usize> PeakShare<T, UNIT>
where
    T: Copy + Ord + core::ops::AddAssign + core::ops::Sub<Output = T>,
{
    /// Charge `add` units of `bytes` bytes all-or-nothing and store them; no
    /// local update on refusal.
    #[inline(always)]
    fn charge(&mut self, add: T, bytes: usize, limit: usize) -> bool {
        if PeakRetentionBudget::try_take(bytes, limit) {
            self.0 += add;
            true
        } else {
            false
        }
    }

    /// Return everything above `keep`, storing `keep`. Callers release the
    /// covered memory first.
    #[inline(always)]
    fn give_back_above(&mut self, keep: T, units_to_bytes: impl FnOnce(T) -> usize) {
        if self.0 > keep {
            PeakRetentionBudget::give_back(units_to_bytes(self.0 - keep));
            self.0 = keep;
        }
    }
}

// Byte shares: the Large cache and the regions.
impl<const UNIT: usize> PeakShare<usize, UNIT> {
    /// The share in bytes.
    #[inline(always)]
    pub(crate) const fn bytes(&self) -> usize {
        self.0
    }

    /// Whether nothing is charged.
    #[cfg(feature = "large-region")]
    #[inline(always)]
    pub(crate) const fn is_empty(&self) -> bool {
        self.0 == 0
    }

    /// Charge the share up to `need` bytes in whole `UNIT` steps, checked:
    /// refused (with no local update) when the rounding or the ledger
    /// refuses, `true` when the share now covers `need`.
    #[inline(always)]
    pub(crate) fn grow_checked(&mut self, need: usize, limit: usize) -> bool {
        if need > self.0 {
            let Some(add) = (need - self.0).checked_next_multiple_of(UNIT) else {
                return false;
            };
            return self.charge(add, add, limit);
        }
        true
    }

    /// Charge the share up to `want` bytes in whole `UNIT` steps: refused
    /// (with no local update) when the ledger refuses, `true` when the share
    /// now covers `want`.
    #[cfg(feature = "large-region")]
    #[inline(always)]
    pub(crate) fn grow_unchecked(&mut self, want: usize, limit: usize) -> bool {
        if want > self.0 {
            let add = (want - self.0).next_multiple_of(UNIT);
            return self.charge(add, add, limit);
        }
        true
    }

    /// Return everything above the `floor` bytes, in whole `UNIT` steps.
    #[inline(always)]
    pub(crate) fn trim(&mut self, floor: usize) {
        self.give_back_above(floor.next_multiple_of(UNIT), |bytes| bytes);
    }

    /// Hand the whole share to the caller (teardown), leaving it empty.
    #[inline(always)]
    pub(crate) fn take(&mut self) -> usize {
        core::mem::replace(&mut self.0, 0)
    }
}

// Segment shares: the small pool.
impl<const UNIT: usize> PeakShare<u16, UNIT> {
    /// An empty share.
    pub(crate) const ZERO: Self = Self(0);

    /// The step of one charge, in segments.
    const STEP_UNITS: u16 = (STEP_BYTES / UNIT) as u16;

    /// The share in segments.
    #[inline(always)]
    pub(crate) const fn segments(&self) -> u16 {
        self.0
    }

    /// The share in bytes.
    #[inline(always)]
    pub(crate) fn bytes(&self) -> usize {
        usize::from(self.0) * UNIT
    }

    /// Whether nothing is charged.
    #[inline(always)]
    pub(crate) const fn is_empty(&self) -> bool {
        self.0 == 0
    }

    /// Charge one step of the budget; `false` when the ledger refuses.
    #[inline(always)]
    pub(crate) fn grow_step(&mut self, limit: usize) -> bool {
        self.charge(Self::STEP_UNITS, STEP_BYTES, limit)
    }

    /// Return everything above the `floor` segments, in whole steps.
    #[inline(always)]
    pub(crate) fn trim(&mut self, floor: u16) {
        self.give_back_above(floor.next_multiple_of(Self::STEP_UNITS), |units| {
            usize::from(units) * UNIT
        });
    }

    /// Return the whole share; giving back zero is the ledger's no-op.
    #[inline(always)]
    pub(crate) fn release_all(&mut self) {
        PeakRetentionBudget::give_back(self.bytes());
        self.0 = 0;
    }
}
