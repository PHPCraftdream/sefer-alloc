//! Module declarations and re-exports only (structure rule): the Stage B v1
//! process-wide runtime huge-page policy — the public setter/getter value
//! types and, without `numa-aware`, the two-bank seqlock cell behind them.

pub mod huge_page_policy;
pub mod huge_page_policy_error;
#[cfg(not(feature = "numa-aware"))]
pub mod huge_page_policy_load;
pub mod huge_page_policy_snapshot;
#[cfg(not(feature = "numa-aware"))]
pub mod thp_policy_cell;
#[cfg(not(feature = "numa-aware"))]
pub mod thp_policy_runtime;

pub use huge_page_policy::HugePagePolicy;
pub use huge_page_policy_error::HugePagePolicyError;
pub use huge_page_policy_snapshot::HugePagePolicySnapshot;
#[cfg(not(feature = "numa-aware"))]
pub use thp_policy_runtime::ThpPolicyRuntime;

// Doc-hidden internals: the fresh-path load enum and the cell type the
// actual-source concurrency model and the lint fixtures mount by path.
#[cfg(not(feature = "numa-aware"))]
#[doc(hidden)]
pub use huge_page_policy_load::HugePagePolicyLoad;
#[cfg(not(feature = "numa-aware"))]
#[doc(hidden)]
pub use thp_policy_cell::ThpPolicyCell;

// The cell resolves its atomics and fence through `super` so the
// actual-source concurrency model can bind (same discipline as
// `ThpTupleCell`'s `super::` import).
#[cfg(not(feature = "numa-aware"))]
pub use core::hint::spin_loop;
#[cfg(not(feature = "numa-aware"))]
pub use core::sync::atomic::fence;
#[cfg(not(feature = "numa-aware"))]
pub use core::sync::atomic::{AtomicU64, Ordering};
