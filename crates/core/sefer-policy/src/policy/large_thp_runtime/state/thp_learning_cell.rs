//! Coherent bounded updates of one request group's Q31 estimator pair.

use super::{AtomicU64, Ordering};
use crate::policy::large_thp::{LargeThpEstimator, LargeThpGradient, LargeThpShare};

/// Both estimator components live in one atomic word; no external payload is
/// published. Relaxed accesses suffice for the pair's indivisible value.
pub struct ThpLearningCell {
    pub state: AtomicU64,
}

impl ThpLearningCell {
    pub const INITIAL: u64 = ((LargeThpShare::SCALE as u64) << 32) | LargeThpShare::SCALE as u64;
    const MAX_ATTEMPTS: usize = 8;

    // Process statics initialize directly; actual-source tests use new().
    #[allow(dead_code)]
    pub fn new() -> Self {
        Self {
            state: AtomicU64::new(Self::INITIAL),
        }
    }

    /// Convert one valid residency observation, never accumulated diagnostic
    /// loads. The widened product is below 2^95; the quotient is at most SCALE.
    #[allow(dead_code)] // the runtime calls this via ThpRuntime::note_valid_observation_with_gradient; actual-source tests call it directly
    pub fn observation(resident_pages: u64, sampled_pages: u64) -> Option<LargeThpShare> {
        if sampled_pages == 0 || resident_pages > sampled_pages {
            return None;
        }
        let raw = (resident_pages as u128 * LargeThpShare::SCALE as u128) / sampled_pages as u128;
        Some(LargeThpShare::from_raw(raw as u32))
    }

    /// One load obtains a coherent pair, not two independently sampled states.
    pub fn snapshot(&self) -> LargeThpEstimator {
        Self::decode(self.state.load(Ordering::Relaxed))
    }

    /// At most eight CAS attempts. False means the observation was not
    /// applied; the caller must account for that loss, never retry it later.
    /// Success linearizes exactly one update of both components together.
    #[allow(dead_code)] // the runtime calls try_observe_with_prior; actual-source tests call this
    pub fn try_observe(&self, gradient: &LargeThpGradient, observation: LargeThpShare) -> bool {
        self.try_observe_with_prior(gradient, observation).is_some()
    }

    /// The single bounded update loop: at most eight CAS attempts. `Some`
    /// carries the estimate in force immediately before the winning update,
    /// derived from exactly the predecessor pair that CAS replaced (no
    /// second load). `None` means the observation was not applied.
    pub fn try_observe_with_prior(
        &self,
        gradient: &LargeThpGradient,
        observation: LargeThpShare,
    ) -> Option<LargeThpShare> {
        let mut current = self.state.load(Ordering::Relaxed);
        let mut attempts = 0;
        while attempts < Self::MAX_ATTEMPTS {
            attempts += 1;
            let mut next = Self::decode(current);
            let prior = next.estimate(gradient);
            next.observe(gradient, observation);
            let packed = Self::encode(next);
            match self
                .state
                .compare_exchange(current, packed, Ordering::Relaxed, Ordering::Relaxed)
            {
                Ok(_) => return Some(prior),
                Err(actual) => current = actual,
            }
        }
        None
    }

    fn encode(estimator: LargeThpEstimator) -> u64 {
        ((estimator.e_raw() as u64) << 32) | estimator.m_raw() as u64
    }

    fn decode(packed: u64) -> LargeThpEstimator {
        LargeThpEstimator::with_state((packed >> 32) as u32, packed as u32)
    }
}

impl Default for ThpLearningCell {
    fn default() -> Self {
        Self::new()
    }
}
