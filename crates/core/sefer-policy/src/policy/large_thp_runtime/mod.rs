//! `large_thp_runtime` — the resolved large-THP tuple, its packed word form,
//! the pure advice geometry, the budget ledger, and (under the decommit,
//! non-NUMA mechanism gate) its publication cell and process statics.

#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
#[path = "state/large_thp_cadence.rs"]
pub mod large_thp_cadence;
/// `peak-retention`: the process-wide budget of the retention above the
/// `production` limits.
#[cfg(feature = "peak-retention")]
#[path = "state/peak_retention_budget.rs"]
pub mod peak_retention_budget;
#[path = "state/origin_config/reservation_origin.rs"]
pub mod reservation_origin;
pub mod thp_advice;
#[path = "state/thp_advice_outcome.rs"]
pub mod thp_advice_outcome;
pub mod thp_budget_ledger;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
#[path = "state/thp_cadence_cell.rs"]
pub mod thp_cadence_cell;
#[path = "state/origin_config/thp_extent.rs"]
pub mod thp_extent;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
#[path = "state/thp_learning_cell.rs"]
pub mod thp_learning_cell;
#[path = "state/origin_config/thp_origins.rs"]
pub mod thp_origins;
// Task #343 Stage B v1: the process-wide runtime huge-page policy (setter /
// versioned snapshot, two-bank seqlock cell). Same mechanism gate as
// `thp_runtime`; absent under `numa-aware` and without `alloc-decommit`.
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
#[doc(hidden)]
#[path = "state/runtime_policy/mod.rs"]
pub mod runtime_policy;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub mod thp_runtime;
pub mod thp_tuple;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub mod thp_tuple_cell;

// Consumed in-crate by the mechanism-gated fresh-path advice (ThpAdvice/
// ThpAdviceOutcome/ThpRuntime) and the config resolvers (ThpTuple);
// `ThpBudgetLedger` is re-exported for the internals test surface.
#[cfg(feature = "peak-retention")]
#[doc(hidden)]
pub use peak_retention_budget::PeakRetentionBudget;
pub use thp_advice::ThpAdvice;
pub use thp_advice_outcome::ThpAdviceOutcome;
// Re-exported for the internals test surface only; no in-crate consumer uses
// this re-export path.
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub use runtime_policy::{HugePagePolicy, HugePagePolicyError, HugePagePolicySnapshot};
#[allow(unused_imports)]
pub use thp_budget_ledger::ThpBudgetLedger;
pub use thp_extent::ThpExtent;
pub use thp_origins::ThpOrigins;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub use thp_runtime::ThpRuntime;
// Doc-hidden internals consumed by sefer-alloc-core (the fresh-path load
// enum and the runtime statics namespace); no user-facing reexport.
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
#[doc(hidden)]
pub use runtime_policy::{HugePagePolicyLoad, ThpPolicyRuntime};
// Doc-hidden internal cross-crate origin tag threaded through every fresh
// Large advice decision (task #332 stage A); no user-facing reexport.
#[doc(hidden)]
pub use reservation_origin::ReservationOrigin;
pub use thp_tuple::ThpTuple;

// Atomics through `super` so the actual-source concurrency model can bind.
// Ungated: the ungated ledger module takes its `AtomicU64`/`Ordering` here.
pub use core::sync::atomic::fence;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub use core::sync::atomic::AtomicU8;
pub use core::sync::atomic::{AtomicU64, Ordering};
