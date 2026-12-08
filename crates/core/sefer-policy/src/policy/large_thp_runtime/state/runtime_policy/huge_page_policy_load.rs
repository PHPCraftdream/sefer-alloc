//! `HugePagePolicyLoad` — the internal result of the fresh Large advice
//! path's single policy load (task #343 Stage B v1). Doc-hidden: consumed by
//! `advise_fresh_large` (sefer-alloc-core) and the internals test surface;
//! never part of the user-facing API — the public getter returns a coherent
//! [`HugePagePolicySnapshot`](super::huge_page_policy_snapshot::HugePagePolicySnapshot)
//! and never this enum.

use crate::policy::large_thp_runtime::ThpTuple;

/// The outcome of the one bounded policy load per fresh Large reservation.
pub enum HugePagePolicyLoad {
    /// A coherent runtime snapshot: the policy tuple and its version. Every
    /// subsequent `ThpRuntime::current()`-shaped read on this reservation
    /// uses exactly this snapshot.
    Runtime(ThpTuple, u64),
    /// Descriptor 0: the runtime setter has never published. The reservation
    /// proceeds with the pre-existing `ThpRuntime::current()` behavior,
    /// byte-identically to before Stage B.
    Unpublished,
    /// Bounded reader retries exhausted (a setter is mid-publication under
    /// this reservation): conservative SkipAdvice. The caller returns before
    /// ALL side effects — no VMA advice, no `MADV_NOHUGEPAGE`, no ledger
    /// charge, no telemetry.
    Skip,
}
