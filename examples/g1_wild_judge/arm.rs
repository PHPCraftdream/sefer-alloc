#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
use std::alloc::GlobalAlloc;

#[derive(Clone, Copy, Debug)]
pub(super) enum Arm {
    Sefer,
    SeferPool,
    /// P316: `sefer` config + Large-THP Always @ 2 MiB.
    SeferThp2,
    /// P316: `sefer` config + Large-THP Always @ 4 MiB.
    SeferThp4,
    /// G1 RM1: `sefer` config + Always @ 1 MiB, PayloadPrefix, ReallocMoveOnly.
    SeferRm1,
    /// G1 RM4: `sefer` config + Always @ 4 MiB, PayloadPrefix, ReallocMoveOnly.
    SeferRm4,
    /// Task #410: `sefer` config + ONLY `huge_page_realloc_min_bytes(1 << 20)`
    /// (mode/min/extent/origins stay the shipped defaults).
    SeferRmmin1,
    /// Task #353: `sefer` config + ONLY `huge_page_origins(ReallocMoveOnly)`
    /// (every other knob at the shipped default).
    SeferNoadv,
    /// Task #353: `sefer` config + ONLY `huge_page_mode(Off)`.
    SeferOff,
    /// Task #358: `sefer` config + `huge_page_mode(LargeThpMode::Auto)` and a
    /// 2 MiB minimum (extent PayloadPrefix, origins Both, CAUTIOUS gradient,
    /// unlimited budget — all shipped defaults).
    SeferAuto2,
    /// Task #358: the same Auto tuple as [`Arm::SeferAuto2`] at a 4 MiB minimum.
    SeferAuto4,
    /// Task #358: `sefer` config + `huge_page_mode(Always)` +
    /// `huge_page_extent(ThpExtent::UsablePrefix)`; the minimum stays the
    /// shipped 8 MiB default.
    SeferUsable8,
    /// #381: `sefer` config + a 512 MiB large-cache budget and headroom.
    SeferCache512m,
    /// #381: `sefer` config + a 1 GiB large-cache budget and headroom.
    SeferCache1g,
    /// #381: `sefer` config + a 2 GiB large-cache budget and headroom.
    SeferCache2g,
    /// Task #388 (P336): the baseline `sefer` config with ONLY the
    /// process-level first-config-wins `carve_first(true)` switch enabled
    /// (published via `SeferConfig` / `with_sefer_config`). Compiled only
    /// under `feature = "carve-first"`; the arm name is `sefer_carve1`.
    SeferCarve1,
    /// Task #388 slot repair (P419 §6 two-binary/four-arm comparison): the
    /// EXACT `sefer_carve1` baseline config with `carve_first(false)` — the
    /// explicit feature-on FALSE arm, so the feature-on `sefer` default
    /// never has to double as the false candidate and stays distinctly
    /// identifiable from the feature-off baseline via the record's
    /// `binary_mode` field. Compiled only under `feature = "carve-first"`;
    /// the arm name is `sefer_carve0`.
    SeferCarve0,
    /// Task P621 S0 (P453 §4.1): the EXACT `sefer_carve1` baseline config
    /// with ONLY the carve-first MODE set to `Conditional` (published via
    /// `SeferCarveConfig` / `with_carve_config`; observe-only in S0 — the
    /// refill order is unchanged, only the predictor/counters move).
    /// Compiled only under `feature = "carve-first"`; the arm name is
    /// `sefer_carve_cond`.
    SeferCarveCond,
    /// P422: the EXACT [`Arm::SeferCache1g`] cache profile config (same
    /// budget/headroom/pool knobs) plus ONLY `release_after_idle()`. P381
    /// caveat: the idle build excludes `large-cache-adaptive`, so this uses
    /// the `large-cache-extended` idle slot layout: 8 base slots + up to 32
    /// sidecar slots (40 total when materialized), not the adaptive 8 + 248
    /// = 256-slot layout with learned activation — exact P381 adaptive slot
    /// geometry is NOT reproduced. Compiled only under the idle conjunction.
    SeferCache1gIdle1,
    /// P422: the EXACT [`Arm::SeferCache2g`] cache profile config plus ONLY
    /// `release_after_idle()`; same caveat as [`Arm::SeferCache1gIdle1`].
    SeferCache2gIdle1,
    /// P422/task #391 G1 idle protocol treatment arm B: the `sefer`
    /// configuration (every knob and default preserved, NO adaptive feature
    /// active in this build — the idle feature excludes it) plus EXACTLY
    /// `release_after_idle()`. Compiled only under the idle conjunction;
    /// any other row rejects the arm with exit 2 BEFORE the workload
    /// (see `idle_diag.rs` and the `IDLE_ARMS_AVAILABLE` gate).
    ///
    /// `#[allow(dead_code)]`: under the all-features build this variant is
    /// INTENTIONALLY unconstructable — the fail-closed availability gate
    /// (`IDLE_ARMS_AVAILABLE`) rejects `sefer_idle1` before any static or
    /// config for it is built, so the variant itself is never constructed in
    /// that row even though its name is matched by arm parsing/dispatch.
    #[allow(dead_code)]
    SeferIdle1,
    /// P429/task #427 lever arms: the EXACT baseline `sefer` config plus
    /// EXACTLY ONE new opt-in handle each (see the `SEFER_PREFAULT_CONFIG` /
    /// `SEFER_PREFER_PREFIX_CONFIG` constants below and the fail-closed
    /// availability gate). Selectable under `large-dense-levers` (which
    /// implies `alloc-global` + `alloc-decommit`) alone — `internals` /
    /// `bench-internals` only gate the diagnostic activation telemetry
    /// (`p429_diag.rs`), never the arms. The arm names are
    /// `sefer_prefault` / `sefer_prefer_prefix`.
    SeferPrefault,
    SeferPreferPrefix,
    SeferStackA,
    SeferStackB,
    SeferStackC,
    /// P601: the EXACT `sefer_thp2` THP profile plus ONLY the 2 GiB
    /// large-cache budget/headroom (prefault false, prefix false); see
    /// `p601_stack.rs`.
    SeferThp2Cache2g,
    /// P601: the [`Arm::SeferThp2Cache2g`] profile plus ONLY
    /// `prefer_used_large_prefix(true)`.
    SeferThp2Cache2gPrefix,
    /// P606: the EXACT `sefer_stack_b` cache profile (THP2 + 2 GiB
    /// budget/headroom) plus ONLY `huge_page_extent(UsablePrefix)`; the
    /// minimum stays 2 MiB (tail coverage). See `p606_stack.rs`.
    SeferP606U2,
    /// P606: the [`Arm::SeferP606U2`] profile plus ONLY
    /// `huge_page_block_min_bytes(1 MiB)`.
    SeferP606U1M,
    /// P606: the [`Arm::SeferP606U2`] profile with the minimum at 256 KiB —
    /// maximal coverage with existing handles (every Large-path request
    /// eligible, every span advised whole).
    SeferP606U256K,
    /// P606 negative control: stack_b + ONLY `huge_page_block_min_bytes`
    /// (256 KiB); the extent stays `PayloadPrefix` (eligible-but-blind:
    /// sub-2 MiB payloads pass the gate but the geometry advises nothing).
    SeferP606P256K,
    /// P610 lean-pool arm: the default Large config plus a small-pool whose
    /// adaptive retention ceiling is pinned to 4 segments / 16 MiB (design
    /// `docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_DESIGN.md` SS4.1 arm 2).
    /// See `p610_stack.rs`.
    SeferLeanPool,
    /// P610 lean-large arm: the EXACT baseline `sefer` cache/pool chain plus
    /// ONLY `budget_bytes(64 MiB) = headroom_bytes(64 MiB)` (design SS4.1
    /// arm 3, the P381 recipe). See `p610_stack.rs`.
    SeferLeanLarge,
    /// P613 cache-off boundary arm: the EXACT baseline `sefer` cache/pool
    /// chain plus ONLY `budget_bytes(0)` (stored `Some(0)` = cache disabled;
    /// design `docs/perf/P613_PEAK_RSS_RETENTION_SHARE_DESIGN.md` SS2.1).
    /// NOT the THP-mode [`Arm::SeferOff`] arm. See `p613_stack.rs`.
    SeferCacheOff,
    /// P613 pool-off boundary arm: the baseline chain with ONLY the
    /// small-segment pool disabled (`pool_segments(0)` + `pool_byte_cap(0)`;
    /// either zero disables the pool entirely, adaptively included).
    /// See `p613_stack.rs`.
    SeferPoolOff,
    /// P613 floor boundary arm: BOTH off — the retention CEILING: whatever
    /// remains above the comparators is the structural residual. See
    /// `p613_stack.rs`.
    SeferFloor,
    /// P619 measurement-slot candidate arm: the baseline `sefer` cache/pool
    /// chain plus ONLY `.decommit_cached_payload(true)` (design
    /// `docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_FLAG_DESIGN.md` SS3.1).
    /// See `p619_stack.rs`.
    SeferDecommitOn,
    /// P607: the EXACT `p606_u256k` cache profile (stack_b + UsablePrefix +
    /// 256 KiB minimum + 2 GiB budget/headroom) plus ONLY
    /// `budget_bytes(1 GiB)`; the headroom stays 2 GiB. See `p607_stack.rs`.
    SeferP607B1G,
    /// P607: the [`Arm::SeferP607B1G`] base with ONLY
    /// `budget_bytes(512 MiB)`.
    SeferP607B512M,
    /// P607: the [`Arm::SeferP607B1G`] base with ONLY
    /// `budget_bytes(256 MiB)`.
    SeferP607B256M,
    /// P607: the EXACT `p606_u256k` profile with ONLY
    /// `headroom_bytes(512 MiB)`; the budget stays 2 GiB.
    SeferP607H512M,
    /// P607 guard-oriented arm: the EXACT `p606_u256k` profile with ONLY
    /// `huge_page_budget_bytes(1 GiB)` — the THP advised-bytes cap (was
    /// unlimited/0).
    SeferP607ThpCap,
    /// P607 two-factor arm: `budget_bytes(1 GiB)` +
    /// `huge_page_budget_bytes(1 GiB)` on the `p606_u256k` profile.
    SeferP607B1GCap,
    /// P615 fault-path arm: the EXACT `p606_u256k` dense config plus ONLY
    /// `prefault_fresh_large(true)` (Handle A, CAND-1). See `p615_stack.rs`.
    SeferP615A,
    /// P615 fault-path arm: the EXACT `p606_u256k` dense config plus ONLY
    /// `prefer_used_large_prefix(true)` (Handle B, CAND-2). See
    /// `p615_stack.rs`.
    SeferP615B,
    /// P615 fault-path composition arm: the EXACT `p606_u256k` dense config
    /// plus BOTH handles. See `p615_stack.rs`.
    SeferP615Ab,
    Mi,
    Sys,
}

/// `sefer`-arm baseline pool config for the large-cache budget arms —
/// identical to the `BASE_CONFIG` of the gated `thp` module (4 segments / 4 MiB cap,
/// adaptive ceiling 32 segments / 32 x 4 MiB, both `WJ_SMALL_POOL_ADAPTIVE_OFF`
/// pins preserved; plain default without `small-pool-adaptive`). Duplicated
/// here because the `thp` module (which owns the original) is not compiled
/// under `numa-aware` and these arms must be.
#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
#[cfg(feature = "small-pool-adaptive")]
const CACHE_BASE_CONFIG: sefer_alloc::LargeCacheConfig =
    match option_env!("WJ_SMALL_POOL_ADAPTIVE_OFF") {
        Some(_) => sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .pool(
                sefer_alloc::SmallSegmentPoolConfig::new()
                    .pool_segments(4)
                    .pool_byte_cap(4 << 22)
                    .adaptive_pool_segments(4)
                    .adaptive_pool_byte_cap(4 << 22),
            ),
        None => sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
            sefer_alloc::SmallSegmentPoolConfig::new()
                .pool_segments(4)
                .pool_byte_cap(4 << 22)
                .adaptive_pool_segments(32)
                .adaptive_pool_byte_cap(32 << 22),
        ),
    };
#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
#[cfg(not(feature = "small-pool-adaptive"))]
const CACHE_BASE_CONFIG: sefer_alloc::LargeCacheConfig =
    sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep);

/// The budget arms change only the cache budget and headroom; decay settings
/// remain at their `LargeCacheConfig` defaults.
#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
pub const SEFER_CACHE512M_CONFIG: sefer_alloc::LargeCacheConfig = CACHE_BASE_CONFIG
    .budget_bytes(512 << 20)
    .headroom_bytes(512 << 20);
#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
pub const SEFER_CACHE1G_CONFIG: sefer_alloc::LargeCacheConfig = CACHE_BASE_CONFIG
    .budget_bytes(1 << 30)
    .headroom_bytes(1 << 30);
#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
pub const SEFER_CACHE2G_CONFIG: sefer_alloc::LargeCacheConfig = CACHE_BASE_CONFIG
    .budget_bytes(2 << 30)
    .headroom_bytes(2 << 30);
#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
pub static SEFER_CACHE512M: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(SEFER_CACHE512M_CONFIG);
#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
pub static SEFER_CACHE1G: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(SEFER_CACHE1G_CONFIG);
#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
pub static SEFER_CACHE2G: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(SEFER_CACHE2G_CONFIG);

/// P422 P381-profile idle REQUEST configs: EXACTLY the corresponding P381
/// cache profile config (`SEFER_CACHE1G_CONFIG` / `SEFER_CACHE2G_CONFIG`)
/// plus ONLY `.release_after_idle()`. Exposed as consts so the statics below
/// and the idle_diag expectations read the SAME config object (single source
/// of truth — the request fields an idle row publishes are read from these,
/// the very configs the statics pass to `SeferAlloc::with_config`).
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub const SEFER_CACHE1G_IDLE1_CONFIG: sefer_alloc::LargeCacheConfig =
    SEFER_CACHE1G_CONFIG.release_after_idle();
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub const SEFER_CACHE2G_IDLE1_CONFIG: sefer_alloc::LargeCacheConfig =
    SEFER_CACHE2G_CONFIG.release_after_idle();

/// P422 treatment-B P381-profile arms: EXACTLY the corresponding P381 cache
/// profile config (`SEFER_CACHE1G_CONFIG` / `SEFER_CACHE2G_CONFIG`) plus
/// ONLY `.release_after_idle()` — no other knob differs from the P381
/// `sefer_cache1g` / `sefer_cache2g` judge profiles. Compiled only under the
/// idle conjunction; note again: the idle feature excludes
/// `large-cache-adaptive`, so these arms use the `large-cache-extended` idle
/// slot layout (8 base slots + up to 32 sidecar slots, 40 total when
/// materialized), not the adaptive 8 + 248 = 256-slot layout with learned
/// activation — exact P381 adaptive slot geometry is not reproduced.
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub static SEFER_CACHE1G_IDLE1: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(SEFER_CACHE1G_IDLE1_CONFIG);
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub static SEFER_CACHE2G_IDLE1: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(SEFER_CACHE2G_IDLE1_CONFIG);

/// P422 treatment-B REQUEST config: identical base config to the `sefer`
/// arm (same pool knobs, same `WJ_SMALL_POOL_ADAPTIVE_OFF` pin, all other
/// defaults preserved) plus EXACTLY `.release_after_idle()`. Exposed as a
/// const for the same single-source-of-truth reason as the P381-profile idle
/// configs above.
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
#[cfg(feature = "small-pool-adaptive")]
pub const SEFER_IDLE1_CONFIG: sefer_alloc::LargeCacheConfig =
    match option_env!("WJ_SMALL_POOL_ADAPTIVE_OFF") {
        Some(_) => sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .pool(
                sefer_alloc::SmallSegmentPoolConfig::new()
                    .pool_segments(4)
                    .pool_byte_cap(4 << 22)
                    .adaptive_pool_segments(4)
                    .adaptive_pool_byte_cap(4 << 22),
            ),
        None => sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
            sefer_alloc::SmallSegmentPoolConfig::new()
                .pool_segments(4)
                .pool_byte_cap(4 << 22)
                .adaptive_pool_segments(32)
                .adaptive_pool_byte_cap(32 << 22),
        ),
    }
    .release_after_idle();
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
#[cfg(not(feature = "small-pool-adaptive"))]
pub const SEFER_IDLE1_CONFIG: sefer_alloc::LargeCacheConfig =
    sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .release_after_idle();

/// P422 treatment arm B static: built from [`SEFER_IDLE1_CONFIG`].
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
#[cfg(feature = "small-pool-adaptive")]
pub static SEFER_IDLE1: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(SEFER_IDLE1_CONFIG);
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
#[cfg(not(feature = "small-pool-adaptive"))]
pub static SEFER_IDLE1: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(SEFER_IDLE1_CONFIG);

/// Cache-arm dispatch helpers (`enabled.rs` a_alloc/a_dealloc/a_realloc):
/// one place maps a cache `Arm` to its static allocator. The budget arms
/// share the same base segment-pool config; only budget and headroom differ.
/// The P422 idle arm has its own three helpers below (same discipline).
#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
pub(super) unsafe fn cache_alloc(arm: Arm, l: std::alloc::Layout) -> *mut u8 {
    // SAFETY: nonzero size, power-of-two align (caller's invariant).
    unsafe {
        match arm {
            Arm::SeferCache512m => SEFER_CACHE512M.alloc(l),
            Arm::SeferCache1g => SEFER_CACHE1G.alloc(l),
            Arm::SeferCache2g => SEFER_CACHE2G.alloc(l),
            _ => unreachable!("cache_alloc called with non-cache arm"),
        }
    }
}
#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
pub(super) unsafe fn cache_dealloc(arm: Arm, p: *mut u8, l: std::alloc::Layout) {
    // SAFETY: `p` came from this arm with `l` bytes and is freed once.
    unsafe {
        match arm {
            Arm::SeferCache512m => SEFER_CACHE512M.dealloc(p, l),
            Arm::SeferCache1g => SEFER_CACHE1G.dealloc(p, l),
            Arm::SeferCache2g => SEFER_CACHE2G.dealloc(p, l),
            _ => unreachable!("cache_dealloc called with non-cache arm"),
        }
    }
}
#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
pub(super) fn cache_realloc(arm: Arm, p: *mut u8, l: std::alloc::Layout, new: usize) -> *mut u8 {
    // SAFETY: `p` is a live block of `l` bytes from this arm; `new` > 0.
    unsafe {
        match arm {
            Arm::SeferCache512m => SEFER_CACHE512M.realloc(p, l, new),
            Arm::SeferCache1g => SEFER_CACHE1G.realloc(p, l, new),
            Arm::SeferCache2g => SEFER_CACHE2G.realloc(p, l, new),
            _ => unreachable!("cache_realloc called with non-cache arm"),
        }
    }
}

/// Task #388 (P336) `sefer_carve1` config: the EXACT baseline `sefer`
/// configuration (the same pool baseline [`CACHE_BASE_CONFIG`] documents —
/// 4 segments / 4 MiB cap with the adaptive ceilings as resolved by
/// `WJ_SMALL_POOL_ADAPTIVE_OFF`, and the plain default without
/// `small-pool-adaptive`) with ONLY `carve_first(true)` layered on top
/// through [`sefer_alloc::SeferConfig`]. Duplicated (not aliased to
/// [`CACHE_BASE_CONFIG`]) because that constant is gated on
/// `all(internals, alloc-decommit)` while this arm needs only `carve-first`.
#[cfg(feature = "carve-first")]
#[cfg(feature = "small-pool-adaptive")]
const CARVE1_BASE_CONFIG: sefer_alloc::LargeCacheConfig =
    match option_env!("WJ_SMALL_POOL_ADAPTIVE_OFF") {
        Some(_) => sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .pool(
                sefer_alloc::SmallSegmentPoolConfig::new()
                    .pool_segments(4)
                    .pool_byte_cap(4 << 22)
                    .adaptive_pool_segments(4)
                    .adaptive_pool_byte_cap(4 << 22),
            ),
        None => sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
            sefer_alloc::SmallSegmentPoolConfig::new()
                .pool_segments(4)
                .pool_byte_cap(4 << 22)
                .adaptive_pool_segments(32)
                .adaptive_pool_byte_cap(32 << 22),
        ),
    };
#[cfg(feature = "carve-first")]
#[cfg(not(feature = "small-pool-adaptive"))]
const CARVE1_BASE_CONFIG: sefer_alloc::LargeCacheConfig =
    sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep);
/// Task #388 (P336): the `sefer_carve1` allocator — baseline `sefer` config
/// + `carve_first(true)` via `SeferAlloc::with_sefer_config`, nothing else.
#[cfg(feature = "carve-first")]
pub static SEFER_CARVE1: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_sefer_config(
    sefer_alloc::SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .large_cache(CARVE1_BASE_CONFIG)
        .carve_first(true),
);

/// Task #388 slot repair: the `sefer_carve0` allocator — the EXACT
/// `sefer_carve1` config with ONLY the carve-first switch set to `false`
/// (the explicit feature-on FALSE arm). One knob differs between the two
/// carve arms; everything else is byte-identical.
#[cfg(feature = "carve-first")]
pub static SEFER_CARVE0: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_sefer_config(
    sefer_alloc::SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .large_cache(CARVE1_BASE_CONFIG)
        .carve_first(false),
);

/// Task P621 S0: the `sefer_carve_cond` allocator — the EXACT
/// `sefer_carve1` baseline config with ONLY the carve-first MODE set to
/// `Conditional` via `SeferCarveConfig` / `with_carve_config` (P621 §3.1(d));
/// observe-only in S0. One knob differs from `sefer_carve1`; everything else
/// is byte-identical.
#[cfg(feature = "carve-first")]
pub static SEFER_CARVE_COND: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_carve_config(
    &sefer_alloc::SeferCarveConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .large_cache(CARVE1_BASE_CONFIG)
        .carve_first_mode(sefer_alloc::CarveFirstMode::Conditional),
);

/// Task #388 slot repair: the carve-first switch the arm's config REQUESTS,
/// for the requested/resolved fail-closed readback. `Some` only for arms
/// whose config goes through the carve-first `SeferConfig` surface in THIS
/// build (`sefer_carve0` / `sefer_carve1` always; the plain `sefer` arm
/// requests the shipped default `false` only in the feature-on build). In
/// the feature-off build no arm requests anything: `None` everywhere, and
/// the readback is `n/a`.
#[cfg(feature = "carve-first")]
pub(super) fn carve_first_requested(arm: Arm) -> Option<bool> {
    match arm {
        Arm::Sefer | Arm::SeferCarve0 => Some(false),
        Arm::SeferCarve1 => Some(true),
        _ => None,
    }
}

/// Task P621 S0: the carve-first MODE the arm's config REQUESTS, for the
/// fail-closed requested/resolved MODE readback (P453 §4.1: read MODE, not
/// the shared bool; the legacy bool projection maps `Conditional` to
/// `false`). `Some` only for arms whose config goes through a carve-first
/// config surface in THIS build; `None` everywhere else (feature-off build
/// included), same n/a discipline as [`carve_first_requested`]. The old
/// bool semantics above stay byte-identical for the existing arms.
#[cfg(feature = "carve-first")]
pub(super) fn carve_first_mode_requested(arm: Arm) -> Option<sefer_alloc::CarveFirstMode> {
    match arm {
        Arm::Sefer | Arm::SeferCarve0 => Some(sefer_alloc::CarveFirstMode::Off),
        Arm::SeferCarve1 => Some(sefer_alloc::CarveFirstMode::Unconditional),
        Arm::SeferCarveCond => Some(sefer_alloc::CarveFirstMode::Conditional),
        _ => None,
    }
}

/// P422 idle-arm dispatch helpers: direct routes to [`SEFER_IDLE1`],
/// compiled only under the idle conjunction.
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub(super) unsafe fn idle1_alloc(l: std::alloc::Layout) -> *mut u8 {
    // SAFETY: nonzero size, power-of-two align (caller's invariant).
    unsafe { SEFER_IDLE1.alloc(l) }
}
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub(super) unsafe fn idle1_dealloc(p: *mut u8, l: std::alloc::Layout) {
    // SAFETY: `p` came from this arm with `l` bytes and is freed once.
    unsafe { SEFER_IDLE1.dealloc(p, l) }
}
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub(super) fn idle1_realloc(p: *mut u8, l: std::alloc::Layout, new: usize) -> *mut u8 {
    // SAFETY: `p` is a live block of `l` bytes from this arm; `new` > 0.
    unsafe { SEFER_IDLE1.realloc(p, l, new) }
}

/// P422 P381-profile idle-arm dispatch helpers: routes to the two
/// P381-profile + idle statics above, compiled only under the idle
/// conjunction (the same discipline as the `idle1_*` helpers).
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub(super) unsafe fn idle_cache_alloc(arm: Arm, l: std::alloc::Layout) -> *mut u8 {
    // SAFETY: nonzero size, power-of-two align (caller's invariant).
    unsafe {
        match arm {
            Arm::SeferCache1gIdle1 => SEFER_CACHE1G_IDLE1.alloc(l),
            Arm::SeferCache2gIdle1 => SEFER_CACHE2G_IDLE1.alloc(l),
            _ => unreachable!("idle_cache_alloc called with non-idle-cache arm"),
        }
    }
}
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub(super) unsafe fn idle_cache_dealloc(arm: Arm, p: *mut u8, l: std::alloc::Layout) {
    // SAFETY: `p` came from this arm with `l` bytes and is freed once.
    unsafe {
        match arm {
            Arm::SeferCache1gIdle1 => SEFER_CACHE1G_IDLE1.dealloc(p, l),
            Arm::SeferCache2gIdle1 => SEFER_CACHE2G_IDLE1.dealloc(p, l),
            _ => unreachable!("idle_cache_dealloc called with non-idle-cache arm"),
        }
    }
}
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub(super) fn idle_cache_realloc(
    arm: Arm,
    p: *mut u8,
    l: std::alloc::Layout,
    new: usize,
) -> *mut u8 {
    // SAFETY: `p` is a live block of `l` bytes from this arm; `new` > 0.
    unsafe {
        match arm {
            Arm::SeferCache1gIdle1 => SEFER_CACHE1G_IDLE1.realloc(p, l, new),
            Arm::SeferCache2gIdle1 => SEFER_CACHE2G_IDLE1.realloc(p, l, new),
            _ => unreachable!("idle_cache_realloc called with non-idle-cache arm"),
        }
    }
}

/// P429/task #427 (large-dense lever slot): baseline-`sefer`-plus-one-handle
/// configs, built through the LANDED additive API
/// `SeferAlloc::with_dense_config(sefer_alloc::SeferDenseConfig)` (see
/// `src/global/sefer_alloc/sefer_dense_config.rs` and
/// `with_dense_config` in `src/global/sefer_alloc/core.rs`; feature
/// `large-dense-levers`, which implies `alloc-global` + `alloc-decommit`).
/// Each arm adds EXACTLY ONE opt-in handle on top of the EXACT baseline
/// `sefer` config ([`DENSE_BASE_CONFIG`], mirroring the `sefer` static's
/// `WJ_SMALL_POOL_ADAPTIVE_OFF` pin): a config conflict or a missing
/// feature fails closed via the `select_arm` availability gate below
/// (exit 2 BEFORE the workload and before any JSON).
#[cfg(feature = "large-dense-levers")]
#[cfg(feature = "small-pool-adaptive")]
const DENSE_BASE_CONFIG: sefer_alloc::LargeCacheConfig =
    match option_env!("WJ_SMALL_POOL_ADAPTIVE_OFF") {
        Some(_) => sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .pool(
                sefer_alloc::SmallSegmentPoolConfig::new()
                    .pool_segments(4)
                    .pool_byte_cap(4 << 22)
                    .adaptive_pool_segments(4)
                    .adaptive_pool_byte_cap(4 << 22),
            ),
        None => sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
            sefer_alloc::SmallSegmentPoolConfig::new()
                .pool_segments(4)
                .pool_byte_cap(4 << 22)
                .adaptive_pool_segments(32)
                .adaptive_pool_byte_cap(32 << 22),
        ),
    };
#[cfg(feature = "large-dense-levers")]
#[cfg(not(feature = "small-pool-adaptive"))]
const DENSE_BASE_CONFIG: sefer_alloc::LargeCacheConfig =
    sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep);

/// P429: the EXACT dense config the lever static passes to the allocator,
/// exposed so the judge's requested-value report is read from the same
/// object the arm actually builds (never a hardcoded duplicate).
#[cfg(feature = "large-dense-levers")]
pub(super) const SEFER_PREFAULT_CONFIG: sefer_alloc::SeferDenseConfig =
    sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .large_cache(DENSE_BASE_CONFIG)
        .prefault_fresh_large(true);
#[cfg(feature = "large-dense-levers")]
pub(super) const SEFER_PREFER_PREFIX_CONFIG: sefer_alloc::SeferDenseConfig =
    sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .large_cache(DENSE_BASE_CONFIG)
        .prefer_used_large_prefix(true);
#[cfg(feature = "large-dense-levers")]
pub static SEFER_PREFAULT: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(SEFER_PREFAULT_CONFIG);
#[cfg(feature = "large-dense-levers")]
pub static SEFER_PREFER_PREFIX: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(SEFER_PREFER_PREFIX_CONFIG);

/// P429: the dense-handle pair the DEFAULT constructors request — the
/// `SeferDenseConfig::new()` defaults the default chains settle after the
/// cold bind (never an explicit dense config).
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]
pub(super) const DENSE_BASELINE_REQUEST: sefer_alloc::SeferDenseConfig =
    sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep);

#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]
impl Arm {
    pub(super) fn dense_request(self) -> Option<(bool, bool)> {
        match self {
            Arm::Mi | Arm::Sys => None,
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferStackA => Some((
                super::p600_stack::CONFIG_A.prefault_fresh_large,
                super::p600_stack::CONFIG_A.prefer_used_large_prefix,
            )),
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferStackB => Some((
                super::p600_stack::CONFIG_B.prefault_fresh_large,
                super::p600_stack::CONFIG_B.prefer_used_large_prefix,
            )),
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferStackC => Some((
                super::p600_stack::CONFIG_C.prefault_fresh_large,
                super::p600_stack::CONFIG_C.prefer_used_large_prefix,
            )),
            #[cfg(any(not(feature = "large-dense-levers"), feature = "numa-aware"))]
            Arm::SeferStackA | Arm::SeferStackB | Arm::SeferStackC => {
                unreachable!("P600 unavailable")
            }
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferThp2Cache2g => Some((
                super::p601_stack::P601::CONFIG_THP2_CACHE2G.prefault_fresh_large,
                super::p601_stack::P601::CONFIG_THP2_CACHE2G.prefer_used_large_prefix,
            )),
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferThp2Cache2gPrefix => Some((
                super::p601_stack::P601::CONFIG_THP2_CACHE2G_PREFIX.prefault_fresh_large,
                super::p601_stack::P601::CONFIG_THP2_CACHE2G_PREFIX.prefer_used_large_prefix,
            )),
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferP615A => Some((
                super::p615_stack::P615::CONFIG_A.prefault_fresh_large,
                super::p615_stack::P615::CONFIG_A.prefer_used_large_prefix,
            )),
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferP615B => Some((
                super::p615_stack::P615::CONFIG_B.prefault_fresh_large,
                super::p615_stack::P615::CONFIG_B.prefer_used_large_prefix,
            )),
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferP615Ab => Some((
                super::p615_stack::P615::CONFIG_AB.prefault_fresh_large,
                super::p615_stack::P615::CONFIG_AB.prefer_used_large_prefix,
            )),
            #[cfg(any(not(feature = "large-dense-levers"), feature = "numa-aware"))]
            Arm::SeferP615A | Arm::SeferP615B | Arm::SeferP615Ab => {
                unreachable!("P615 unavailable")
            }
            Arm::SeferPrefault => Some((
                SEFER_PREFAULT_CONFIG.prefault_fresh_large,
                SEFER_PREFAULT_CONFIG.prefer_used_large_prefix,
            )),
            Arm::SeferPreferPrefix => Some((
                SEFER_PREFER_PREFIX_CONFIG.prefault_fresh_large,
                SEFER_PREFER_PREFIX_CONFIG.prefer_used_large_prefix,
            )),
            _ => Some((
                DENSE_BASELINE_REQUEST.prefault_fresh_large,
                DENSE_BASELINE_REQUEST.prefer_used_large_prefix,
            )),
        }
    }
}

/// P429 fail-closed availability gate: the lever arms are selectable whenever
/// `large-dense-levers` (the additive dense-handle API, implying
/// `alloc-global` + `alloc-decommit`) is enabled — the SAME conjunction
/// `dispatch.rs` uses to route the two statics. `internals` /
/// `bench-internals` are deliberately NOT required here: they only gate the
/// `dbg_dense_counters` activation/refusal readback, which is diagnostic-only
/// telemetry, so requiring them would make the CLEAN
/// `production,internals,large-dense-levers` series unable to run its
/// `sefer_prefault` / `sefer_prefer_prefix` labels. Without
/// `large-dense-levers`, `select_arm` still exits 2 before the workload and
/// before any JSON is printed.
///
/// The diagnostic-only activation readback and the alloc/write/free windows
/// are emitted by `p429_diag.rs` as the `p429_activation` / `p429_windows`
/// root objects, gated there on `internals` + `bench-internals` +
/// `alloc-decommit` + `large-dense-levers`.
#[cfg(all(feature = "large-dense-levers", feature = "alloc-decommit"))]
pub(super) const P429_LEVER_ARMS_AVAILABLE: bool = true;
#[cfg(not(all(feature = "large-dense-levers", feature = "alloc-decommit")))]
pub(super) const P429_LEVER_ARMS_AVAILABLE: bool = false;

/// P606 fail-closed availability gate for the four coverage arms
/// (`p606_u2` / `p606_u1m` / `p606_u256k` / `p606_p256k`): the SAME
/// conjunction the P600/P601 stack arms use. The true arm is delegated to
/// `thp::p606_stack::P606::AVAILABLE` (the module that owns the configs);
/// under any other feature combination the arms die with exit code 2 BEFORE
/// the workload and before any JSON.
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) const P606_ARMS_AVAILABLE: bool = super::thp::p606_stack::P606::AVAILABLE;
#[cfg(not(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
)))]
pub(super) const P606_ARMS_AVAILABLE: bool = false;

/// P607 fail-closed availability gate for the six coverage + cache-budget
/// combination arms (`p607_b1g` / `p607_b512m` / `p607_b256m` / `p607_h512m` /
/// `p607_thp_cap` / `p607_b1g_cap`): the SAME conjunction the P600/P601/P606
/// stack arms use. The true arm is delegated to
/// `thp::p607_stack::P607::AVAILABLE` (the module that owns the configs);
/// under any other feature combination the arms die with exit code 2 BEFORE
/// the workload and before any JSON.
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) const P607_ARMS_AVAILABLE: bool = super::thp::p607_stack::P607::AVAILABLE;
#[cfg(not(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
)))]
pub(super) const P607_ARMS_AVAILABLE: bool = false;

/// Large-cache budget arm selection is delegated to diag.rs (along with
/// the guarded arm-config evidence).
pub(super) fn select_arm(name: &str) -> Arm {
    if !super::IDLE_ARMS_AVAILABLE
        && matches!(
            name,
            "sefer_idle1" | "sefer_cache1g_idle1" | "sefer_cache2g_idle1"
        )
    {
        super::thp_die(
            "idle arms sefer_idle1/sefer_cache1g_idle1/sefer_cache2g_idle1 require internals + bench-internals + alloc-decommit + large-cache-idle-release and not large-cache-adaptive and not numa-aware",
        );
    }
    if let Some(cache_arm) = super::diag::select_cache_arm(name) {
        return cache_arm;
    }
    match name {
        "sefer" => Arm::Sefer,
        // P619 control anchor (the P607/P615 `sefer_control` idiom): the
        // `sefer` static/config relabelled. The judge prints the CLI arm
        // label into the record's `arm` field, so the record reads
        // `sefer_control` while the allocator and every path are the EXACT
        // `sefer` ones.
        "sefer_control" => Arm::Sefer,
        "sefer_pool" => Arm::SeferPool,
        "mi" => Arm::Mi,
        "sys" => Arm::Sys,
        "sefer_rm1" | "sefer_rm4" if !super::THP_ARMS_AVAILABLE => super::thp_die(
            "arm sefer_rm1/sefer_rm4 requires internals + alloc-decommit and not numa-aware",
        ),
        "sefer_rm1" => Arm::SeferRm1,
        "sefer_rm4" => Arm::SeferRm4,
        "sefer_rmmin1" if !super::THP_ARMS_AVAILABLE => super::thp_die(
            "arm sefer_rmmin1 requires internals + alloc-decommit and not numa-aware",
        ),
        "sefer_rmmin1" => Arm::SeferRmmin1,
        "sefer_thp2" | "sefer_thp4" if !super::THP_ARMS_AVAILABLE => super::thp_die(
            "arm sefer_thp2/sefer_thp4 requires internals + alloc-decommit and not numa-aware",
        ),
        "sefer_thp2" => Arm::SeferThp2,
        "sefer_thp4" => Arm::SeferThp4,
        "sefer_noadv" | "sefer_off" if !super::THP_ARMS_AVAILABLE => super::thp_die(
            "arm sefer_noadv/sefer_off requires internals + alloc-decommit and not numa-aware",
        ),
        "sefer_noadv" => Arm::SeferNoadv,
        "sefer_off" => Arm::SeferOff,
        "sefer_auto2" | "sefer_auto4" | "sefer_usable8" if !super::THP_ARMS_AVAILABLE => super::thp_die(
            "arm sefer_auto2/sefer_auto4/sefer_usable8 requires internals + alloc-decommit and not numa-aware",
        ),
        "sefer_auto2" => Arm::SeferAuto2,
        "sefer_auto4" => Arm::SeferAuto4,
        "sefer_usable8" => Arm::SeferUsable8,
        "sefer_stack_a" | "sefer_stack_b" | "sefer_stack_c" if !super::p600_stack::AVAILABLE => super::thp_die(
            "P600 stack arms require large-dense-levers + internals + alloc-decommit and not numa-aware",
        ),
        "sefer_stack_a" => Arm::SeferStackA,
        "sefer_stack_b" => Arm::SeferStackB,
        "sefer_stack_c" => Arm::SeferStackC,
        "sefer_thp2_cache2g" | "sefer_thp2_cache2g_prefix" if !super::p601_stack::P601::AVAILABLE => {
            super::thp_die(
                "P601 arms sefer_thp2_cache2g/sefer_thp2_cache2g_prefix require large-dense-levers + internals + alloc-decommit and not numa-aware",
            )
        }
        "sefer_thp2_cache2g" => Arm::SeferThp2Cache2g,
        "sefer_thp2_cache2g_prefix" => Arm::SeferThp2Cache2gPrefix,
        "p606_u2" | "p606_u1m" | "p606_u256k" | "p606_p256k" if !P606_ARMS_AVAILABLE => {
            super::thp_die(
                "P606 arms p606_u2/p606_u1m/p606_u256k/p606_p256k require large-dense-levers + internals + alloc-decommit and not numa-aware",
            )
        }
        "p606_u2" => Arm::SeferP606U2,
        "p606_u1m" => Arm::SeferP606U1M,
        "p606_u256k" => Arm::SeferP606U256K,
        "p606_p256k" => Arm::SeferP606P256K,
        "sefer_lean_pool" | "sefer_lean_large" if !super::p610_stack::P610::AVAILABLE => {
            super::thp_die(
                "P610 arms sefer_lean_pool/sefer_lean_large require internals + bench-internals + alloc-decommit and not numa-aware",
            )
        }
        "sefer_lean_pool" => Arm::SeferLeanPool,
        "sefer_lean_large" => Arm::SeferLeanLarge,
        "sefer_cache_off" | "sefer_pool_off" | "sefer_floor"
        if !super::p613_stack::P613::AVAILABLE =>
        {
            super::thp_die(
                "P613 arms sefer_cache_off/sefer_pool_off/sefer_floor require internals + bench-internals + alloc-decommit and not numa-aware",
            )
        }
        "sefer_cache_off" => Arm::SeferCacheOff,
        "sefer_pool_off" => Arm::SeferPoolOff,
        "sefer_floor" => Arm::SeferFloor,
        "sefer_decommit_on" if !super::p619_stack::P619::AVAILABLE => {
            super::thp_die(
                "P619 arm sefer_decommit_on requires internals + bench-internals + alloc-decommit and not numa-aware",
            )
        }
        "sefer_decommit_on" => Arm::SeferDecommitOn,
        "p607_b1g" | "p607_b512m" | "p607_b256m" | "p607_h512m" | "p607_thp_cap"
        | "p607_b1g_cap" if !P607_ARMS_AVAILABLE => {
            super::thp_die(
                "P607 arms p607_b1g/p607_b512m/p607_b256m/p607_h512m/p607_thp_cap/p607_b1g_cap require large-dense-levers + internals + alloc-decommit and not numa-aware",
            )
        }
        "p607_b1g" => Arm::SeferP607B1G,
        "p607_b512m" => Arm::SeferP607B512M,
        "p607_b256m" => Arm::SeferP607B256M,
        "p607_h512m" => Arm::SeferP607H512M,
        "p607_thp_cap" => Arm::SeferP607ThpCap,
        "p607_b1g_cap" => Arm::SeferP607B1GCap,
        "p615_a" | "p615_b" | "p615_ab" if !super::p615_stack::P615::AVAILABLE => {
            super::thp_die(
                "P615 arms p615_a/p615_b/p615_ab require large-dense-levers + internals + alloc-decommit and not numa-aware",
            )
        }
        "p615_a" => Arm::SeferP615A,
        "p615_b" => Arm::SeferP615B,
        "p615_ab" => Arm::SeferP615Ab,
        "sefer_carve0" | "sefer_carve1" if !super::carve_first_diag::CARVE_ARMS_AVAILABLE => {
            super::thp_die("arm sefer_carve0/sefer_carve1 requires feature carve-first")
        }
        "sefer_carve0" => Arm::SeferCarve0,
        "sefer_carve1" => Arm::SeferCarve1,
        "sefer_carve_cond" if !super::carve_first_diag::CARVE_ARMS_AVAILABLE => {
            super::thp_die("arm sefer_carve_cond requires feature carve-first")
        }
        "sefer_carve_cond" => Arm::SeferCarveCond,
        "sefer_prefault" | "sefer_prefer_prefix" if !P429_LEVER_ARMS_AVAILABLE => {
            super::thp_die(
                "arm sefer_prefault/sefer_prefer_prefix requires feature large-dense-levers (P429)",
            )
        }
        "sefer_prefault" => Arm::SeferPrefault,
        "sefer_prefer_prefix" => Arm::SeferPreferPrefix,
        "sefer_idle1" => Arm::SeferIdle1,
        "sefer_cache1g_idle1" => Arm::SeferCache1gIdle1,
        "sefer_cache2g_idle1" => Arm::SeferCache2gIdle1,
        other => panic!("unknown arm {other}"),
    }
}
