#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
use std::alloc::GlobalAlloc;

#[derive(Clone, Copy, Debug)]
pub(super) enum Arm {
    Sefer,
    /// P637: `SeferAlloc::new(Keep)`, no explicit pool or budget setting.
    SeferDefault,
    /// P646: `production-fast` plus huge-page advice on every Large block.
    SeferFastAdv,
    /// P654: `sefer_default` with shared Large regions in mode `Always`.
    #[cfg(feature = "large-region")]
    SeferRegionAlways,
    /// P646 stage 0: throwaway region allocator (`region_arm.rs`).
    Region(super::region_arm::Kind),
    SeferPool,
    /// Dummy arm (`--cfg judge_extra_arms`).
    #[cfg(judge_extra_arms)]
    Extra1,
    /// Dummy arm (`--cfg judge_extra_arms`).
    #[cfg(judge_extra_arms)]
    Extra2,
    /// Dummy arm (`--cfg judge_extra_arms`).
    #[cfg(judge_extra_arms)]
    Extra3,
    /// Dummy arm (`--cfg judge_extra_arms`).
    #[cfg(judge_extra_arms)]
    Extra4,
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
        // P619 control anchor (the `sefer_control` idiom): the
        // `sefer` static/config relabelled. The judge prints the CLI arm
        // label into the record's `arm` field, so the record reads
        // `sefer_control` while the allocator and every path are the EXACT
        // `sefer` ones.
        "sefer_control" => Arm::Sefer,
        "sefer_default" => Arm::SeferDefault,
        "sefer_fast_adv" | "region_r64" | "region_r64g" | "region_r4m"
            if !super::region_arm::AVAILABLE =>
        {
            super::thp_die("P646 arms require Linux and a production-fast build")
        }
        "sefer_fast_adv" => Arm::SeferFastAdv,
        #[cfg(feature = "large-region")]
        "sefer_region_always" => Arm::SeferRegionAlways,
        "region_r64" => Arm::Region(super::region_arm::Kind::R64),
        "region_r64g" => Arm::Region(super::region_arm::Kind::R64g),
        "region_r4m" => Arm::Region(super::region_arm::Kind::R4m),
        "sefer_pool" => Arm::SeferPool,
        #[cfg(judge_extra_arms)]
        "extra1" => Arm::Extra1,
        #[cfg(judge_extra_arms)]
        "extra2" => Arm::Extra2,
        #[cfg(judge_extra_arms)]
        "extra3" => Arm::Extra3,
        #[cfg(judge_extra_arms)]
        "extra4" => Arm::Extra4,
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
        "sefer_idle1" => Arm::SeferIdle1,
        "sefer_cache1g_idle1" => Arm::SeferCache1gIdle1,
        "sefer_cache2g_idle1" => Arm::SeferCache2gIdle1,
        other => panic!("unknown arm {other}"),
    }
}
