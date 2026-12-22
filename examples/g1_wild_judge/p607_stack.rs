//! P607 coverage + cache-budget combination arms: `p607_b1g`, `p607_b512m`,
//! `p607_b256m`, `p607_h512m`, `p607_thp_cap`, `p607_b1g_cap`.
//!
//! All six arms are EXACTLY one-or-two-setter deltas on the P606 winner
//! [`super::p606_stack::P606::U256K_CACHE_CONFIG`] (UsablePrefix extent,
//! 256 KiB minimum, 2 GiB budget/headroom; design
//! docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_DESIGN.md §7) — every knob is
//! an existing user handle on `LargeCacheConfig`, no runtime or default
//! change anywhere:
//!
//! - `p607_b1g`: `budget_bytes(1 GiB)`, headroom stays the u256k 2 GiB.
//! - `p607_b512m`: `budget_bytes(512 MiB)` (headroom stays 2 GiB).
//! - `p607_b256m`: `budget_bytes(256 MiB)` (headroom stays 2 GiB).
//! - `p607_h512m`: `headroom_bytes(512 MiB)`, budget stays 2 GiB.
//! - `p607_thp_cap`: `huge_page_budget_bytes(1 GiB)` — the THP
//!   advised-bytes cap (was unlimited/0); the resolved THP tuple's
//!   `budget_bytes` moves 0 -> 1 GiB.
//! - `p607_b1g_cap`: `budget_bytes(1 GiB)` + `huge_page_budget_bytes(1 GiB)`
//!   (the two-factor composition arm).
//!
//! Decay/`release_after_idle` arms are DROPPED per design §6.4 (every
//! per-record window is below the 1000 ms default `decay_interval_ms`, so a
//! decay arm would be empty by construction). Composed through
//! `SeferDenseConfig::new().large_cache(...)` and
//! `SeferAlloc::with_dense_config` (feature `large-dense-levers`).
//!
//! Availability mirrors the P606 stack arms exactly: the conjunction
//! `all(large-dense-levers, internals, alloc-decommit, not(numa-aware))`;
//! under any other combination `select_arm` exits 2 BEFORE the workload.
//! Wired from `thp.rs` via `#[path = "p607_stack.rs"] mod p607_stack;`
//! (same idiom as `p606_stack.rs`) so `enabled.rs` stays untouched.
//!
//! One export: the single `pub(in super::super) struct P607` namespace below
//! — the gate, the config consts and the allocator access are associated
//! items (`P607::...`). The six arm statics stay private at module scope and
//! are reached only through [`P607::allocator_for_diag`].

/// Compiled only where a caller exists: every `Arm` user in this module is
/// gated by the same cfg (dead_code under `--all-features`, which enables
/// `numa-aware`).
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
use super::Arm;

/// Single export of the P607 module: namespace for the six
/// coverage + cache-budget combination arms.
pub(in super::super) struct P607;

const P607_AVAILABLE: bool = cfg!(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
));

/// P607 arm statics: built from the config constants below through the
/// landed `SeferAlloc::with_dense_config` API (same discipline as the P601
/// and P606 statics). Private at module scope; reached only via
/// [`P607::allocator_for_diag`].
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_P607_B1G: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P607::CONFIG_B1G);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_P607_B512M: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P607::CONFIG_B512M);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_P607_B256M: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P607::CONFIG_B256M);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_P607_H512M: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P607::CONFIG_H512M);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_P607_THP_CAP: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P607::CONFIG_THP_CAP);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_P607_B1G_CAP: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P607::CONFIG_B1G_CAP);

impl P607 {
    /// Fail-closed availability gate consumed by `arm::select_arm`.
    pub(in super::super) const AVAILABLE: bool = P607_AVAILABLE;

    /// `p607_b1g`: u256k + ONLY `budget_bytes(1 GiB)`; the headroom stays
    /// the u256k 2 GiB.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const B1G_CACHE_CONFIG: sefer_alloc::LargeCacheConfig =
        super::p606_stack::P606::U256K_CACHE_CONFIG.budget_bytes(1 << 30);

    /// `p607_b512m`: u256k + ONLY `budget_bytes(512 MiB)`.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const B512M_CACHE_CONFIG: sefer_alloc::LargeCacheConfig =
        super::p606_stack::P606::U256K_CACHE_CONFIG.budget_bytes(512 << 20);

    /// `p607_b256m`: u256k + ONLY `budget_bytes(256 MiB)`.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const B256M_CACHE_CONFIG: sefer_alloc::LargeCacheConfig =
        super::p606_stack::P606::U256K_CACHE_CONFIG.budget_bytes(256 << 20);

    /// `p607_h512m`: u256k + ONLY `headroom_bytes(512 MiB)`; the budget
    /// stays 2 GiB.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const H512M_CACHE_CONFIG: sefer_alloc::LargeCacheConfig =
        super::p606_stack::P606::U256K_CACHE_CONFIG.headroom_bytes(512 << 20);

    /// `p607_thp_cap`: u256k + ONLY `huge_page_budget_bytes(1 GiB)` — the
    /// THP advised-bytes cap (the u256k tuple's budget is unlimited/0).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const THP_CAP_CACHE_CONFIG: sefer_alloc::LargeCacheConfig =
        super::p606_stack::P606::U256K_CACHE_CONFIG.huge_page_budget_bytes(1 << 30);

    /// `p607_b1g_cap`: u256k + `budget_bytes(1 GiB)` +
    /// `huge_page_budget_bytes(1 GiB)` (two-factor composition arm).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const B1G_CAP_CACHE_CONFIG: sefer_alloc::LargeCacheConfig =
        super::p606_stack::P606::U256K_CACHE_CONFIG
            .budget_bytes(1 << 30)
            .huge_page_budget_bytes(1 << 30);

    /// `p607_b1g` dense config.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(in super::super) const CONFIG_B1G: sefer_alloc::SeferDenseConfig =
        sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .large_cache(Self::B1G_CACHE_CONFIG);

    /// `p607_b512m` dense config.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(in super::super) const CONFIG_B512M: sefer_alloc::SeferDenseConfig =
        sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .large_cache(Self::B512M_CACHE_CONFIG);

    /// `p607_b256m` dense config.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(in super::super) const CONFIG_B256M: sefer_alloc::SeferDenseConfig =
        sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .large_cache(Self::B256M_CACHE_CONFIG);

    /// `p607_h512m` dense config.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(in super::super) const CONFIG_H512M: sefer_alloc::SeferDenseConfig =
        sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .large_cache(Self::H512M_CACHE_CONFIG);

    /// `p607_thp_cap` dense config.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(in super::super) const CONFIG_THP_CAP: sefer_alloc::SeferDenseConfig =
        sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .large_cache(Self::THP_CAP_CACHE_CONFIG);

    /// `p607_b1g_cap` dense config.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(in super::super) const CONFIG_B1G_CAP: sefer_alloc::SeferDenseConfig =
        sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .large_cache(Self::B1G_CAP_CACHE_CONFIG);

    /// Static allocator for the six P607 arms (dispatch + diagnostics).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(in super::super) fn allocator_for_diag(arm: Arm) -> &'static sefer_alloc::SeferAlloc {
        match arm {
            Arm::SeferP607B1G => &SEFER_P607_B1G,
            Arm::SeferP607B512M => &SEFER_P607_B512M,
            Arm::SeferP607B256M => &SEFER_P607_B256M,
            Arm::SeferP607H512M => &SEFER_P607_H512M,
            Arm::SeferP607ThpCap => &SEFER_P607_THP_CAP,
            Arm::SeferP607B1GCap => &SEFER_P607_B1G_CAP,
            _ => unreachable!("not a P607 arm"),
        }
    }

    /// The EXACT cache config each P607 arm publishes (the `thp_config`
    /// oracle reads the resolved tuple from this object — never a
    /// duplicate).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(in super::super) fn cache_config(arm: Arm) -> &'static sefer_alloc::LargeCacheConfig {
        match arm {
            Arm::SeferP607B1G => &Self::B1G_CACHE_CONFIG,
            Arm::SeferP607B512M => &Self::B512M_CACHE_CONFIG,
            Arm::SeferP607B256M => &Self::B256M_CACHE_CONFIG,
            Arm::SeferP607H512M => &Self::H512M_CACHE_CONFIG,
            Arm::SeferP607ThpCap => &Self::THP_CAP_CACHE_CONFIG,
            Arm::SeferP607B1GCap => &Self::B1G_CAP_CACHE_CONFIG,
            _ => unreachable!("not a P607 arm"),
        }
    }
}
