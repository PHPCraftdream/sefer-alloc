//! P606 coverage lever arms: `p606_u2`, `p606_u1m`, `p606_u256k`,
//! `p606_p256k`.
//!
//! All four arms take the EXACT P600 `sefer_stack_b` cache profile —
//! [`super::THP2_CONFIG`] (Always @ 2 MiB, PayloadPrefix extent, Both
//! origins, shipped CAUTIOUS gradient, unlimited THP budget) plus ONLY the
//! 2 GiB large-cache budget/headroom — and add EXACTLY the preregistered
//! coverage deltas (docs/perf/P606_COVERAGE_LEVER_ARMS_DESIGN.md §6.2):
//!
//! - `p606_u2`: `huge_page_extent(ThpExtent::UsablePrefix)`, the minimum
//!   stays 2 MiB — covers the tails `[given, usable)` of eligible (>= 2 MiB)
//!   requests.
//! - `p606_u1m`: UsablePrefix PLUS `huge_page_block_min_bytes(1 MiB)` —
//!   additionally covers whole spans of requests in the (1 MiB, 2 MiB) band.
//! - `p606_u256k`: UsablePrefix PLUS `huge_page_block_min_bytes(256 KiB)` —
//!   maximal coverage with existing handles: every Large-path request is
//!   eligible (production SMALL_MAX ~ 253 KiB) and every span is advised
//!   whole (both modeled producers of flag-less extent covered).
//! - `p606_p256k`: `huge_page_block_min_bytes(256 KiB)` ONLY, the extent
//!   stays the base `PayloadPrefix` — the preregistered NEGATIVE CONTROL
//!   (eligible-but-blind: sub-2 MiB payloads pass the gate but the pure
//!   geometry floors `payload_end < 2 MiB` to 0, so no advice is submitted).
//!
//! All four publish `prefault_fresh_large = false` and
//! `prefer_used_large_prefix = false` (stack_b carries neither). Composed
//! through `SeferDenseConfig::new().large_cache(...)` and
//! `SeferAlloc::with_dense_config` (feature `large-dense-levers`) — no
//! runtime or default changes anywhere.
//!
//! Availability mirrors the P600 stack arms exactly: the conjunction
//! `all(large-dense-levers, internals, alloc-decommit, not(numa-aware))`;
//! under any other combination `select_arm` exits 2 BEFORE the workload.
//! This module is wired from `thp.rs` via `#[path = "p606_stack.rs"]
//! mod p606_stack;` (same cfg-gating idiom as the `tail_smaps` wiring in
//! `tail_diag.rs`) so `enabled.rs` stays untouched (it is exactly 1000
//! lines).
//!
//! One export: the single `pub(in super::super) struct P606` namespace below — the
//! gate, the config consts and the allocator access are associated items
//! (`P606::...`). The four arm statics stay private at module scope and are
//! reached only through [`P606::allocator_for_diag`].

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
use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpExtent;

/// Single export of the P606 module: namespace for the four coverage lever
/// arms.
pub(in super::super) struct P606;

const P606_AVAILABLE: bool = cfg!(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
));

/// P606 arm statics: built from the config constants below through the
/// landed `SeferAlloc::with_dense_config` API (same discipline as the P601
/// statics). Private at module scope; reached only via
/// [`P606::allocator_for_diag`].
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_P606_U2: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P606::CONFIG_U2);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_P606_U1M: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P606::CONFIG_U1M);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_P606_U256K: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P606::CONFIG_U256K);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_P606_P256K: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P606::CONFIG_P256K);

impl P606 {
    /// Fail-closed availability gate consumed by `arm::select_arm`.
    pub(in super::super) const AVAILABLE: bool = P606_AVAILABLE;

    /// The stack_b base cache half of every P606 arm: the EXACT
    /// [`super::THP2_CONFIG`] profile plus ONLY the 2 GiB
    /// budget/headroom (single source of truth for the `p600_stack::CONFIG_B`
    /// cache profile the design §6.1 pins as the base).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const STACK_B_CACHE_CONFIG: sefer_alloc::LargeCacheConfig = super::THP2_CONFIG
        .budget_bytes(2 << 30)
        .headroom_bytes(2 << 30);

    /// `p606_u2`: stack_b + ONLY `huge_page_extent(UsablePrefix)`; the
    /// minimum stays 2 MiB.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const U2_CACHE_CONFIG: sefer_alloc::LargeCacheConfig =
        Self::STACK_B_CACHE_CONFIG.huge_page_extent(ThpExtent::UsablePrefix);

    /// `p606_u1m`: stack_b + UsablePrefix + `huge_page_block_min_bytes`
    /// (1 MiB).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const U1M_CACHE_CONFIG: sefer_alloc::LargeCacheConfig = Self::STACK_B_CACHE_CONFIG
        .huge_page_block_min_bytes(1 << 20)
        .huge_page_extent(ThpExtent::UsablePrefix);

    /// `p606_u256k`: stack_b + UsablePrefix + `huge_page_block_min_bytes`
    /// (256 KiB). Shared read-only base of the P607 budget/headroom/THP-cap
    /// deltas (p607_stack.rs) — visibility widened from private to
    /// `pub(in super::super)` with zero value/behavior change.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(in super::super) const U256K_CACHE_CONFIG: sefer_alloc::LargeCacheConfig =
        Self::STACK_B_CACHE_CONFIG
            .huge_page_block_min_bytes(256 << 10)
            .huge_page_extent(ThpExtent::UsablePrefix);

    /// `p606_p256k`: stack_b + ONLY `huge_page_block_min_bytes` (256 KiB);
    /// the extent stays the base `PayloadPrefix` (negative control).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const P256K_CACHE_CONFIG: sefer_alloc::LargeCacheConfig =
        Self::STACK_B_CACHE_CONFIG.huge_page_block_min_bytes(256 << 10);

    /// `p606_u2` dense config: stack_b cache profile, both dense handles
    /// false.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(in super::super) const CONFIG_U2: sefer_alloc::SeferDenseConfig =
        sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .large_cache(Self::U2_CACHE_CONFIG);

    /// `p606_u1m` dense config.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(in super::super) const CONFIG_U1M: sefer_alloc::SeferDenseConfig =
        sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .large_cache(Self::U1M_CACHE_CONFIG);

    /// `p606_u256k` dense config.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(in super::super) const CONFIG_U256K: sefer_alloc::SeferDenseConfig =
        sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .large_cache(Self::U256K_CACHE_CONFIG);

    /// `p606_p256k` dense config.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(in super::super) const CONFIG_P256K: sefer_alloc::SeferDenseConfig =
        sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .large_cache(Self::P256K_CACHE_CONFIG);

    /// Static allocator for the four P606 arms (dispatch + diagnostics).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(in super::super) fn allocator_for_diag(arm: Arm) -> &'static sefer_alloc::SeferAlloc {
        match arm {
            Arm::SeferP606U2 => &SEFER_P606_U2,
            Arm::SeferP606U1M => &SEFER_P606_U1M,
            Arm::SeferP606U256K => &SEFER_P606_U256K,
            Arm::SeferP606P256K => &SEFER_P606_P256K,
            _ => unreachable!("not a P606 arm"),
        }
    }

    /// The EXACT cache config each P606 arm publishes (the `thp_config`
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
            Arm::SeferP606U2 => &Self::U2_CACHE_CONFIG,
            Arm::SeferP606U1M => &Self::U1M_CACHE_CONFIG,
            Arm::SeferP606U256K => &Self::U256K_CACHE_CONFIG,
            Arm::SeferP606P256K => &Self::P256K_CACHE_CONFIG,
            _ => unreachable!("not a P606 arm"),
        }
    }
}
