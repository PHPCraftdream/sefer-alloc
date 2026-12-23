//! `PeakRetentionBudget` — the process-wide bound on the memory that
//! `peak-retention` holds above the `production` limits.

use super::thp_budget_ledger::ThpBudgetLedger;
use super::AtomicU64;

static LEDGER: ThpBudgetLedger = ThpBudgetLedger {
    used: AtomicU64::new(0),
};

/// Shares are charged and returned in whole [`STEP`](Self::STEP)s, each
/// against the limit of the charging heap, so the charged total never exceeds
/// the largest configured limit.
pub struct PeakRetentionBudget;

impl PeakRetentionBudget {
    /// The default limit of the process.
    pub const BYTES: usize = 768 << 20;
    /// The unit of a share.
    pub const STEP: usize = 32 << 20;

    /// Charge `bytes` (a multiple of [`STEP`](Self::STEP)), all or nothing:
    /// refused if the total would exceed `limit`.
    #[must_use]
    pub fn try_take(bytes: usize, limit: usize) -> bool {
        let got = LEDGER.try_reserve(bytes, limit);
        if got != bytes {
            LEDGER.give_back(got);
        }
        got == bytes
    }

    /// Return a share; call it only after the covered memory went to the OS.
    pub fn give_back(bytes: usize) {
        LEDGER.give_back(bytes);
    }

    /// Bytes currently charged.
    #[must_use]
    pub fn used() -> usize {
        LEDGER.used()
    }
}
