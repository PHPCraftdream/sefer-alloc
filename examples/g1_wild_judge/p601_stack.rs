//! P601 stacked dense levers: `sefer_thp2_cache2g` and
//! `sefer_thp2_cache2g_prefix`.
//!
//! Both arms take the EXACT `sefer_thp2` profile
//! ([`super::thp::THP2_CONFIG`]: Always @ 2 MiB, PayloadPrefix
//! extent, Both origins, shipped CAUTIOUS gradient, unlimited budget) and
//! add EXACTLY the 2 GiB large-cache budget/headroom — the same cache
//! profile as the P381 `sefer_cache2g` arm and P600 `CONFIG_B`'s cache
//! knobs. Both publish `prefault_fresh_large = false`; the prefix arm adds
//! ONLY `prefer_used_large_prefix(true)`. Composed through
//! `SeferDenseConfig::new().large_cache(...)` and
//! `SeferAlloc::with_dense_config` (feature `large-dense-levers`) — no
//! runtime or default changes anywhere.
//!
//! Availability mirrors the P600 stack arms exactly: the conjunction
//! `all(large-dense-levers, internals, alloc-decommit, not(numa-aware))`.
//! `large-dense-levers` implies `alloc-global` + `alloc-decommit`, so the
//! arms are selectable in both the clean
//! `production internals large-dense-levers` row and the diagnostic
//! `production internals bench-internals alloc-decommit large-dense-levers`
//! row; under any other combination `select_arm` exits 2 BEFORE the
//! workload and before any JSON. `internals` (+ `not(numa-aware)`) is
//! required because the diagnostic requested/resolved THP-tuple oracle
//! lives behind `dbg_resolved_thp_tuple` and the THP2 profile const lives
//! in the `thp` module (same conjunction).
//!
//! One export: the single `pub(super) struct P601` namespace below — every
//! gate, config const, oracle and allocator access is an associated item
//! (`P601::...`). The two arm statics stay private at module scope and are
//! reached only through the associated functions.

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

/// Single export of the P601 module: namespace for the stacked dense
/// `sefer_thp2_cache2g` / `sefer_thp2_cache2g_prefix` levers.
pub(super) struct P601;

const P601_AVAILABLE: bool = cfg!(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
));

/// P601 arm statics: built from the config constants below through the
/// landed `SeferAlloc::with_dense_config` API (same discipline as the P429
/// lever and P600 stack statics). Private at module scope; reached only via
/// [`P601::allocator_for_diag`].
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_THP2_CACHE2G: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P601::CONFIG_THP2_CACHE2G);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_THP2_CACHE2G_PREFIX: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P601::CONFIG_THP2_CACHE2G_PREFIX);

impl P601 {
    /// Fail-closed availability gate consumed by `arm::select_arm`.
    pub(super) const AVAILABLE: bool = P601_AVAILABLE;

    /// The cache half of both P601 arms: the EXACT `THP2_CONFIG` profile plus
    /// ONLY the 2 GiB budget/headroom (single source of truth for the statics
    /// above, `arm::dense_request` and the THP `config_json` oracle).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const THP2_CACHE2G_CACHE_CONFIG: sefer_alloc::LargeCacheConfig = super::thp::THP2_CONFIG
        .budget_bytes(2 << 30)
        .headroom_bytes(2 << 30);

    /// P601: THP2 + 2 GiB cache budget/headroom, both dense handles false.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(super) const CONFIG_THP2_CACHE2G: sefer_alloc::SeferDenseConfig =
        sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .large_cache(Self::THP2_CACHE2G_CACHE_CONFIG);

    /// P601: the [`Self::CONFIG_THP2_CACHE2G`] profile plus ONLY
    /// `prefer_used_large_prefix(true)`.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(super) const CONFIG_THP2_CACHE2G_PREFIX: sefer_alloc::SeferDenseConfig =
        Self::CONFIG_THP2_CACHE2G.prefer_used_large_prefix(true);

    /// The P601 arms (pure enum predicate). Compiled only where a caller
    /// exists: the sole caller (`p600_stack::finish_p600`) is gated by the
    /// same cfg (dead_code under `--all-features`, which enables
    /// `numa-aware`).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(super) fn is_p601_cache(arm: Arm) -> bool {
        matches!(
            arm,
            Arm::SeferCache2g | Arm::SeferThp2Cache2g | Arm::SeferThp2Cache2gPrefix
        )
    }

    /// Static allocator for the two P601 arms (diagnostics + dispatch reuse).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(super) fn allocator_for_diag(arm: Arm) -> &'static sefer_alloc::SeferAlloc {
        match arm {
            Arm::SeferThp2Cache2g => &SEFER_THP2_CACHE2G,
            Arm::SeferThp2Cache2gPrefix => &SEFER_THP2_CACHE2G_PREFIX,
            _ => unreachable!("not a P601 arm"),
        }
    }

    /// The EXACT cache config both P601 arms publish (the `thp_config` oracle
    /// reads the resolved tuple from this object — never a duplicate).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(super) fn cache_config(arm: Arm) -> &'static sefer_alloc::LargeCacheConfig {
        match arm {
            Arm::SeferThp2Cache2g | Arm::SeferThp2Cache2gPrefix => &Self::THP2_CACHE2G_CACHE_CONFIG,
            _ => unreachable!("not a P601 arm"),
        }
    }
}
