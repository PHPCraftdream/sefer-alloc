//! Module declarations and re-exports only (structure rule): the Stage B v1
//! process-wide runtime huge-page policy — the public setter/getter value
//! types and the two-bank seqlock cell behind them.

pub mod huge_page_policy;
pub mod huge_page_policy_error;
pub mod huge_page_policy_load;
pub mod huge_page_policy_snapshot;
pub mod thp_policy_cell;
pub mod thp_policy_runtime;

pub use huge_page_policy::HugePagePolicy;
pub use huge_page_policy_error::HugePagePolicyError;
pub use huge_page_policy_snapshot::HugePagePolicySnapshot;
pub use thp_policy_runtime::ThpPolicyRuntime;

// Doc-hidden internals: the fresh-path load enum and the cell type the
// actual-source concurrency model and the lint fixtures mount by path.
#[doc(hidden)]
pub use huge_page_policy_load::HugePagePolicyLoad;
#[doc(hidden)]
pub use thp_policy_cell::ThpPolicyCell;

// The cell resolves its atomics and fence through `super` so the
// actual-source concurrency model can bind (same discipline as
// `ThpTupleCell`'s `super::` import).
pub use core::hint::spin_loop;
pub use core::sync::atomic::fence;
pub use core::sync::atomic::{AtomicU64, Ordering};
