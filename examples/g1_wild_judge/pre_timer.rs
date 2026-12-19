//! `PreTimer` — the pre-timer diagnostic bundle (task #222 pool windows, THP
//! advice/telemetry snapshots, per-run diagnostics) collected before the wall
//! timer starts. Moved verbatim out of `enabled.rs` (structure-limit split);
//! identical cfg gates, only `pub(super)` visibility added so the parent
//! module and its children keep the exact same reachability.

#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
use super::thp;
use super::{carve_first_diag, diag, p429_diag};

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]
pub(super) type PreTimerP222 = (u64, u64, u64, usize);
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) type PreTimerThp = (
    Option<thp::FreshAdviceSnapshot>,
    Option<thp::AutoTelemetrySnapshot>,
);
pub(super) type PreTimerDiagnostics = (
    u64,
    [u64; 8],
    carve_first_diag::Snap,
    [u64; 13],
    bool,
    bool,
    Option<p429_diag::Pre>,
);
pub(super) struct PreTimer {
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    pub(super) reuse_before: u64,
    pub(super) run_diag: diag::Pre,
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    pub(super) p222: PreTimerP222,
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(super) thp: PreTimerThp,
    pub(super) diagnostics: PreTimerDiagnostics,
}
