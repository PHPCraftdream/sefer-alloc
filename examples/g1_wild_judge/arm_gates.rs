//! THP/idle arm availability gates and the THP failure exit, moved verbatim
//! out of `enabled.rs` (structure-limit split). Identical cfg gates, docs,
//! and reachability: the parent re-exports them via `use`, so every sibling
//! diagnostic module keeps reaching them as `super::THP_ARMS_AVAILABLE` /
//! `super::IDLE_ARMS_AVAILABLE` / `super::thp_die` exactly as before.

#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) const THP_ARMS_AVAILABLE: bool = true;
#[cfg(any(
    not(feature = "internals"),
    not(feature = "alloc-decommit"),
    feature = "numa-aware"
))]
pub(super) const THP_ARMS_AVAILABLE: bool = false;
/// Explicit exit code 2 for THP-arm unavailability / verification failure
/// (never a fallback or an unverified run).
pub(super) fn thp_die(msg: &str) -> ! {
    eprintln!("g1_wild_judge: error: {msg}");
    std::process::exit(2);
}

/// P422/task #391: idle-protocol arm/scenario availability conjunction —
/// see `idle_diag.rs`. A plain `cfg!` value so every row compiles; the
/// arm (in `arm.rs`) and both idle scenarios (in `idle_diag::begin`) fail
/// closed with exit code 2 BEFORE the workload when it does not hold.
pub(super) const IDLE_ARMS_AVAILABLE: bool = cfg!(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
));
