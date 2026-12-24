//! `LargeThpControlSelector` — which eligible fresh Large requests are the
//! controls of the J13b observation (`docs/perf/J13B_BOUNDED_THP_PREREG.md`
//! §3/§4): exactly one in every aligned cohort of 8, at a position drawn from
//! `(seed, cohort)`.
//!
//! - The bound holds per aligned cohort. A window of 8 requests across a cohort
//!   boundary may hold two controls.
//! - The draw depends on nothing but its two inputs: no share, no learner, no
//!   thread, no free.
//! - Total: a zero seed is defined, nothing panics, and the stream repeats after
//!   `2^64` requests.
//!
//! The allocator treats each control as a candidate: the per-group cadence
//! (`large_thp_runtime::large_thp_cadence`) keeps one per window of `8 * 2^l`.

use super::bounded_mix::bounded_mix;

/// The pure control selector.
pub struct LargeThpControlSelector;

impl LargeThpControlSelector {
    /// Requests of one cohort; one of them is the control.
    pub const COHORT_LEN: u64 = 8;

    /// Whether the request number `ordinal` is the control of its cohort.
    #[must_use]
    pub const fn decision_at(seed: u64, ordinal: u64) -> bool {
        let cohort = ordinal / Self::COHORT_LEN;
        let local = ordinal % Self::COHORT_LEN;
        local == bounded_mix(seed, cohort) % Self::COHORT_LEN
    }
}
