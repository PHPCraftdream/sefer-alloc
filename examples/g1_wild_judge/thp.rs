//! G1 runtime arms `sefer_thp2` / `sefer_thp4` and `sefer_rm1` / `sefer_rm4` — THP configuration publication/verification for the G1 wild judge.
//! `sefer-thp` module of `examples/p313_fault_probe/thp.rs` (same cfg API,
//! same strict requested/resolved/process contract).
//!
//! Both RM arms preserve every `sefer` setting and add Always, a 1/4 MiB
//! minimum, PayloadPrefix extent and ReallocMoveOnly origins.
//! - `sefer_thp2`: `huge_page_mode(Always).huge_page_block_min_bytes(2 << 20)`
//! - `sefer_thp4`: `huge_page_mode(Always).huge_page_block_min_bytes(4 << 20)`
//! - `sefer_rm1` / `sefer_rm4`: matching minimum, plus PayloadPrefix and
//!   ReallocMoveOnly origins.
//! - `sefer_rmmin1` (task #410): ONLY `huge_page_realloc_min_bytes(1 << 20)`
//!   — mode/min/extent/origins stay the shipped defaults; it is NOT a
//!   ReallocMoveOnly arm, so it carries no `thp_config` verification tuple
//!   and no `fresh_advice_telemetry`.
//! - `sefer_noadv` (task #353): ONLY `huge_page_origins(ReallocMoveOnly)`.
//! - `sefer_off` (task #353): ONLY `huge_page_mode(Off)`.
//! - `sefer_auto2` / `sefer_auto4` (task #358): ONLY
//!   `huge_page_mode(Auto).huge_page_block_min_bytes(2 << 20)` /
//!   `(4 << 20)` — an explicit Auto tuple (extent PayloadPrefix, origins
//!   Both, CAUTIOUS gradient, unlimited budget, all shipped defaults), never
//!   the platform default mode. These two arms additionally append the
//!   `auto_telemetry` JSON object (see the Auto telemetry section below).
//! - `sefer_usable8` (task #358): ONLY
//!   `huge_page_mode(Always).huge_page_extent(UsablePrefix)`; the minimum
//!   stays the shipped 8 MiB. No Auto telemetry (its mode is Always).
//!
//! ## Auto control/learning path (task #358, source refs)
//!
//! In `advise_fresh_large.rs` under `LargeThpMode::Auto`, and only for an
//! ELIGIBLE fresh mapping (origin allowed by the filter first, then the Off
//! pin, then the minimum gate `request_size >= tuple.min_bytes`, then
//! `ThpAdvice::eligible`): the deterministic control selector
//! `ThpRuntime::next_control(request_size)` decides once per fresh
//! reservation whether the mapping becomes a no-THP control —
//! `try_disable_transparent_huge_pages` is ATTEMPTED before the header write (the
//! fresh-premise ordering; the attempt, not a guaranteed pin), and only owner-free releases of such pinned
//! controls may later produce valid observations that feed the per-group
//! learning estimator. Every non-selected eligible mapping is advised with
//! `ThpRuntime::learned_share(request_size, &tuple.gradient)` under the
//! CAUTIOUS gradient instead of the static `ThpAdvice::share_for`. Control
//! tokens encode the six request-size groups `LargeThpRequestGroup`
//! (`crates/core/sefer-policy/src/policy/large_thp/
//! large_thp_request_group.rs`): `[0,1)` / `[1,8)` / `[8,32)` / `[32,128)` /
//! `[128,512)` / `[512,∞)` MiB; the sampling cadence and estimator update
//! live in `crates/core/sefer-policy/src/policy/large_thp_runtime/state/`
//! (`large_thp_cadence.rs`, `thp_cadence_cell.rs`). Cadence (per code): it
//! starts at 1/8; every FOUR consecutive valid observations applied in
//! agreement with the group's estimate (within 1/8 of it) raise the level
//! (1/16, 1/32, 1/64, 1/128, 1/256 after twenty agreements), and the FIRST
//! disagreeing observation resets the cadence back to 1/8. Valid
//! observations arise ONLY from owner-free releases of pinned control
//! mappings after owner validation — not from every free. The CAUTIOUS
//! estimator is updated per applied observation (not per unit of time): one
//! applied observation updates `e` (a below-estimate observation shifts `e`
//! by 1/4, an above-estimate one by 1/32) and the slow mean by 1/32;
//! `learned_share` then reads the updated `(e, m)` pair. Group coverage in
//! THIS harness: the `large` / `large_dense` scenarios request 64 KiB..32
//! MiB (log-uniform, generally replacing whole blocks); the `clamp(lo, hi)`
//! upper bound is inclusive, so request sizes never EXCEED 32 MiB. Of the
//! six groups, group 0 `[0,1)`, group 1 `[1,8)` (eligible within it:
//! `[2,8)` under auto2, `[4,8)` under auto4) and group 2 `[8,32)` occur
//! below that boundary; a request of exactly 32 MiB falls into group 3
//! `[32,128)`, so group 3 must not be called impossible here (should such a
//! row ever appear, it can only correspond to a 32 MiB request — no run is
//! guaranteed to produce one, and no positive check is made); groups 4..=5
//! are unreachable. The arm's
//! minimum gate truncates part of group 1; it is WRONG to say groups 1..=5
//! all "receive controls". No positive-count expectation follows from any
//! of this: zero remains a legal value for every field. The telemetry oracle
//! below checks MONOTONICITY ONLY (`checked_sub` on genuinely monotone
//! counters); an Auto arm is never required to have scored controls, valid
//! observations or advice attempts during one run.
//!
//! ## Auto telemetry JSON (`auto_telemetry`, only `sefer_auto2`/`sefer_auto4`)
//!
//! `null` without `bench-internals`. With it:
//! `{"advice":{"alloc":{"attempts","submitted_bytes"},
//! "realloc_move":{...}},"control_by_group":[6 rows],"learning_by_group":[6
//! rows]}`. Each control row is
//! `[selections, premise_failures, valid_observations, invalidated_remote_reclaim,
//! invalidated_realloc, errors, resident_pages, sampled_pages]` — all eight
//! fields are monotone-counter deltas (checked subtraction): the first six
//! directly, and the last two because `note_valid_observation` feeds
//! `resident_pages` / `sampled_pages` into `note_group_counter`, which is a
//! `fetch_add` — process-lifetime cumulative counters, NOT gauges. Each learning row is
//! `[[e_before,e_after],[m_before,m_after],[share_before,share_after],
//! applied_delta, dropped_delta]` — the first three columns are estimator
//! STATES (before/after, NOT monotone counters); applied/dropped are
//! monotone-counter deltas.
//!
//! ## Where ReallocMoveOnly actually activates (source refs)
//!
//! - Origin filter, before any mapping touch or syscall:
//!   `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs`
//!   (lines ~99-106): under `ReallocMoveOnly` only
//!   `ReservationOrigin::ReallocMove` reservations proceed; the Alloc origin
//!   attempts neither positive advice nor a `MADV_NOHUGEPAGE` pin — this is
//!   what the `alloc.attempts == 0` oracle pins.
//! - Eligibility (requested size >= `min_bytes`) and Off/min gates:
//!   `crates/core/sefer-policy/src/policy/large_thp_runtime/thp_advice.rs`
//!   (`ThpAdvice::eligible`, lines ~52-57) and `advise_fresh_large.rs`
//!   (Off pin ~130-137, minimum gate ~138+). Eligibility is per FRESH MOVE
//!   destination: a realloc whose growth still fits its span may extend in
//!   place, creating no fresh destination and no advice opportunity, and the
//!   Large cache may serve a moving call from a reused mapping — so
//!   eligibility does not imply every realloc call advises.
//! - Advice rounding: on an eligible FRESH move destination the advised
//!   prefix is the 2 MiB-rounded-down prefix of its span,
//!   `floor(min(span, share*span, budget) / GRANULE) * GRANULE` with
//!   `GRANULE = 2 MiB` (`ThpAdvice::extent`, thp_advice.rs lines ~19-45), so
//!   an `sefer_rm1` 1 MiB request is ELIGIBLE but advises nothing until its
//!   span covers a whole 2 MiB huge page; rm4 needs 4 MiB.
//! - The mappings come from the Large cache's fresh Large reservations
//!   (`crates/core/sefer-alloc-core/src/alloc_core/large/`,
//!   `advise_fresh_large` called from `alloc_core_large.rs`).
//!
//! `sefer_off` on Linux publishes an explicit Off tuple (write-once, first
//! config with a THP knob wins — `lifecycle.rs` line ~221), so
//! `advise_fresh_large` pins `MADV_NOHUGEPAGE` per fresh Large mapping and
//! never advises (Off branch) — both telemetry attempt counts stay 0.
//!
//! ## Feature availability (mirrors `p313_fault_probe/thp.rs`)
//!
//! `LargeCacheConfig::dbg_resolved_thp_tuple` is `#[cfg(feature =
//! "internals")]`, and the `large_thp_runtime::{ThpRuntime, ...}` module +
//! `ThpRuntime` re-export are
//! `#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]`
//! (`crates/core/sefer-policy/src/policy/large_thp_runtime/mod.rs`). This
//! file is therefore only COMPILED under the exact conjunction
//! `all(internals, alloc-decommit, not(numa-aware))`, enforced by the
//! `#[cfg]` on the `mod thp;` declaration in `g1_wild_judge/enabled.rs`.
//! Under any other combination (including `--all-features`, which turns on
//! `numa-aware`) the module does not exist and the arms die explicitly with
//! exit code 2 BEFORE any workload (no fallback, no unverified run).
//!
//! ## Verification contract
//!
//! The counter baseline is taken BEFORE the first allocator call of the run;
//! after the measured workload — strictly OUTSIDE the timed region — the
//! resolved tuple (`dbg_resolved_thp_tuple`), the runtime read-back tuple
//! (`ThpRuntime::current()`), both conflict deltas (registry config
//! conflicts and THP tuple conflicts) and the advised/charged byte deltas
//! are read back. Any `requested != resolved`, `process != resolved` or
//! nonzero conflict delta fails with exit code 2. JSON stays one-line:
//! `{requested, resolved, process, config_conflicts_delta,
//! tuple_conflicts_delta, advised_bytes_delta, charged_bytes_delta}` where
//! sefer_thp2/4 tuples retain the legacy mode/min/budget/gradient keys and
//! sefer_rm1/4 tuples append extent/origins.

use std::alloc::GlobalAlloc;

use sefer_alloc::alloc_core::policy::large_thp_runtime::{
    ThpExtent, ThpOrigins, ThpRuntime, ThpTuple,
};
use sefer_alloc::registry::config_conflicts_total;
use sefer_alloc::{LargeCacheConfig, LargeThpGradient, LargeThpMode};

/// `sefer`-arm baseline pool config under `small-pool-adaptive` (identical
/// to the `SEFER` static: 4 segments / 4 MiB cap, adaptive ceiling 32
/// segments / 32 x 4 MiB, both `WJ_SMALL_POOL_ADAPTIVE_OFF` pins preserved).
#[cfg(feature = "small-pool-adaptive")]
const BASE_CONFIG: LargeCacheConfig = match option_env!("WJ_SMALL_POOL_ADAPTIVE_OFF") {
    Some(_) => LargeCacheConfig::DEFAULT.pool(
        sefer_alloc::SmallSegmentPoolConfig::new()
            .pool_segments(4)
            .pool_byte_cap(4 << 22)
            .adaptive_pool_segments(4)
            .adaptive_pool_byte_cap(4 << 22),
    ),
    None => LargeCacheConfig::DEFAULT.pool(
        sefer_alloc::SmallSegmentPoolConfig::new()
            .pool_segments(4)
            .pool_byte_cap(4 << 22)
            .adaptive_pool_segments(32)
            .adaptive_pool_byte_cap(32 << 22),
    ),
};

/// `sefer`-arm baseline config without `small-pool-adaptive`: the plain
/// default (mirrors `SeferAlloc::new()`).
#[cfg(not(feature = "small-pool-adaptive"))]
const BASE_CONFIG: LargeCacheConfig = LargeCacheConfig::new();

/// `sefer_thp2` config: `sefer` config + Always @ 2 MiB.
pub const THP2_CONFIG: LargeCacheConfig = BASE_CONFIG
    .huge_page_mode(LargeThpMode::Always)
    .huge_page_block_min_bytes(2 << 20);

/// `sefer_thp4` config: `sefer` config + Always @ 4 MiB.
pub const THP4_CONFIG: LargeCacheConfig = BASE_CONFIG
    .huge_page_mode(LargeThpMode::Always)
    .huge_page_block_min_bytes(4 << 20);

pub const RM1_CONFIG: LargeCacheConfig = BASE_CONFIG
    .huge_page_mode(LargeThpMode::Always)
    .huge_page_block_min_bytes(1 << 20)
    .huge_page_extent(ThpExtent::PayloadPrefix)
    .huge_page_origins(ThpOrigins::ReallocMoveOnly);

pub const RM4_CONFIG: LargeCacheConfig = BASE_CONFIG
    .huge_page_mode(LargeThpMode::Always)
    .huge_page_block_min_bytes(4 << 20)
    .huge_page_extent(ThpExtent::PayloadPrefix)
    .huge_page_origins(ThpOrigins::ReallocMoveOnly);

/// `sefer_noadv` (task #353): `sefer` config + ONLY
/// `huge_page_origins(ReallocMoveOnly)` — every other knob stays at its
/// shipped default, so `mode` resolves to the platform default of
/// [`ThpTuple::DEFAULT`] (Always on Linux with `alloc-decommit`, Off
/// elsewhere) and `min_bytes` to the shipped 8 MiB. Expected ReallocMoveOnly
/// activation on Linux: only realloc-move Large reservations of at least
/// 8 MiB requested size are advised (`ThpAdvice::eligible`), the advised
/// prefix is the 2 MiB-granule floor (`ThpAdvice::extent`, `GRANULE`), and the
/// fresh-allocation origin attempts NEITHER advice nor a `MADV_NOHUGEPAGE`
/// pin (origin filter at the top of `advise_fresh_large`) — the telemetry
/// oracle below pins `alloc.attempts == 0` on exactly that filter
/// (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/
/// advise_fresh_large.rs`, origin filter lines ~99-106).
pub const NOADV_CONFIG: LargeCacheConfig =
    BASE_CONFIG.huge_page_origins(ThpOrigins::ReallocMoveOnly);

/// `sefer_off` (task #353): `sefer` config + ONLY `huge_page_mode(Off)`.
/// On Linux this publishes an explicit Off tuple write-once, so
/// `advise_fresh_large` pins `MADV_NOHUGEPAGE` on every fresh Large mapping
/// and never issues positive advice (Off branch, lines ~130-137) — the
/// telemetry oracle therefore requires BOTH origin attempt counts to stay 0.
pub const OFF_CONFIG: LargeCacheConfig = BASE_CONFIG.huge_page_mode(LargeThpMode::Off);

/// `sefer_auto2` (task #358): `sefer` config + ONLY
/// `huge_page_mode(Auto).huge_page_block_min_bytes(2 << 20)`. Extent stays
/// `PayloadPrefix`, origins `Both`, gradient the shipped CAUTIOUS default and
/// the budget unlimited (0), so the resolved tuple is the DEFAULT tuple with
/// `mode: Auto` and `min_bytes: 2 MiB` — an explicit Auto tuple, never
/// `ThpTuple::DEFAULT`'s platform mode. On an eligible fresh mapping
/// (requested >= 2 MiB, origin allowed) the deterministic control selector
/// (`ThpRuntime::next_control`, called once per fresh eligible reservation in
/// `advise_fresh_large`) may pick the mapping as a no-THP control
/// (`MADV_NOHUGEPAGE` pin BEFORE the header write — the fresh-premise
/// ordering); only owner-free releases of such pinned controls may later
/// produce valid observations that feed the per-group learning estimator;
/// every non-selected eligible mapping is advised with
/// `ThpRuntime::learned_share` under the CAUTIOUS gradient. The control
/// tokens encode the six request-size groups (`LargeThpRequestGroup`:
/// [0,1) / [1,8) / [8,32) / [32,128) / [128,512) / [512,∞) MiB); the
/// sampling cadence lives in `large_thp_cadence.rs`.
pub const AUTO2_CONFIG: LargeCacheConfig = BASE_CONFIG
    .huge_page_mode(LargeThpMode::Auto)
    .huge_page_block_min_bytes(2 << 20);

/// `sefer_auto4` (task #358): the Auto tuple of [`AUTO2_CONFIG`] at a 4 MiB
/// minimum — requests below 4 MiB are neither advised nor sampled as
/// controls (the minimum gate runs BEFORE the Auto control selector in
/// `advise_fresh_large`).
pub const AUTO4_CONFIG: LargeCacheConfig = BASE_CONFIG
    .huge_page_mode(LargeThpMode::Auto)
    .huge_page_block_min_bytes(4 << 20);

/// `sefer_usable8` (task #358): `sefer` config + ONLY
/// `huge_page_mode(Always).huge_page_extent(UsablePrefix)` — the minimum
/// stays the shipped `ThpTuple::DEFAULT_MIN_BYTES` of 8 MiB. Unlike the
/// default `PayloadPrefix`, `UsablePrefix` feeds the WHOLE usable span
/// (including the rounding slack of the final 2 MiB granule) into the pure
/// advice geometry (`advise_fresh_large.rs`, extent match), so the advised
/// prefix can cover slack pages the payload never touches. This arm carries
/// NO Auto telemetry: its mode is Always, the control selector and learning
/// path never run, and its oracle is the plain six-key `thp_config`
/// requested/resolved/process contract.
pub const USABLE8_CONFIG: LargeCacheConfig = BASE_CONFIG
    .huge_page_mode(LargeThpMode::Always)
    .huge_page_extent(ThpExtent::UsablePrefix);

/// The two THP-arm allocators (const `with_config`, like P315's static).
pub static SEFER_THP2: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(THP2_CONFIG);
pub static SEFER_THP4: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(THP4_CONFIG);

pub static SEFER_RM1: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(RM1_CONFIG);
pub static SEFER_RM4: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(RM4_CONFIG);

/// `sefer_rmmin1` (task #410): `sefer` config + ONLY
/// `huge_page_realloc_min_bytes(1 << 20)` — every other THP knob stays at its
/// shipped default (platform-default mode, 8 MiB `min_bytes`, PayloadPrefix
/// extent, Both origins). Because nothing about the published tuple changes,
/// this arm publishes no `thp_config` entry in [`config_json`], but IS a
/// `fresh_advice_telemetry` arm (see `telemetry_arm`): its rmmin minimum is
/// a first-config field, so its fresh-advice attempts are real measured
/// traffic.
pub const RMMIN1_CONFIG: LargeCacheConfig = BASE_CONFIG.huge_page_realloc_min_bytes(1 << 20);

pub static SEFER_RMMIN1: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(RMMIN1_CONFIG);

/// Requested gradient parameter set (the shipped default, as in P315).
pub const REQUESTED_GRADIENT: LargeThpGradient = LargeThpGradient::CAUTIOUS;
/// Requested budget: the default (unlimited) — no extra knob is set.
pub const REQUESTED_BUDGET_BYTES: usize = 0;

pub static SEFER_NOADV: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(NOADV_CONFIG);
pub static SEFER_OFF: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(OFF_CONFIG);

pub static SEFER_AUTO2: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(AUTO2_CONFIG);
pub static SEFER_AUTO4: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(AUTO4_CONFIG);
pub static SEFER_USABLE8: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(USABLE8_CONFIG);

/// Dispatch THP-arm allocation through its configured allocator.
///
/// # Safety
/// `layout` must be valid for allocation and follow `GlobalAlloc::alloc`'s contract.
#[inline(always)]
pub(super) unsafe fn alloc(arm: super::Arm, layout: std::alloc::Layout) -> *mut u8 {
    match arm {
        super::Arm::SeferThp2 => {
            // SAFETY: forwarded from this function's caller.
            unsafe { SEFER_THP2.alloc(layout) }
        }
        super::Arm::SeferThp4 => {
            // SAFETY: forwarded from this function's caller.
            unsafe { SEFER_THP4.alloc(layout) }
        }
        super::Arm::SeferRm1 => {
            // SAFETY: forwarded from this function's caller.
            unsafe { SEFER_RM1.alloc(layout) }
        }
        super::Arm::SeferRm4 => {
            // SAFETY: forwarded from this function's caller.
            unsafe { SEFER_RM4.alloc(layout) }
        }
        super::Arm::SeferRmmin1 => {
            // SAFETY: forwarded from this function's caller.
            unsafe { SEFER_RMMIN1.alloc(layout) }
        }
        super::Arm::SeferNoadv => {
            // SAFETY: forwarded from this function's caller.
            unsafe { SEFER_NOADV.alloc(layout) }
        }
        super::Arm::SeferOff => {
            // SAFETY: forwarded from this function's caller.
            unsafe { SEFER_OFF.alloc(layout) }
        }
        super::Arm::SeferAuto2 => {
            // SAFETY: forwarded from this function's caller.
            unsafe { SEFER_AUTO2.alloc(layout) }
        }
        super::Arm::SeferAuto4 => {
            // SAFETY: forwarded from this function's caller.
            unsafe { SEFER_AUTO4.alloc(layout) }
        }
        super::Arm::SeferUsable8 => {
            // SAFETY: forwarded from this function's caller.
            unsafe { SEFER_USABLE8.alloc(layout) }
        }
        _ => unreachable!("not a THP arm"),
    }
}

/// Dispatch deallocation through the allocator that produced `ptr`.
///
/// # Safety
/// `ptr` must be a live allocation from the selected arm with `layout`.
#[inline(always)]
pub(super) unsafe fn dealloc(arm: super::Arm, ptr: *mut u8, layout: std::alloc::Layout) {
    match arm {
        super::Arm::SeferThp2 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_THP2.dealloc(ptr, layout) }
        }
        super::Arm::SeferThp4 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_THP4.dealloc(ptr, layout) }
        }
        super::Arm::SeferRm1 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_RM1.dealloc(ptr, layout) }
        }
        super::Arm::SeferRm4 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_RM4.dealloc(ptr, layout) }
        }
        super::Arm::SeferRmmin1 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_RMMIN1.dealloc(ptr, layout) }
        }
        super::Arm::SeferNoadv => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_NOADV.dealloc(ptr, layout) }
        }
        super::Arm::SeferOff => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_OFF.dealloc(ptr, layout) }
        }
        super::Arm::SeferAuto2 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_AUTO2.dealloc(ptr, layout) }
        }
        super::Arm::SeferAuto4 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_AUTO4.dealloc(ptr, layout) }
        }
        super::Arm::SeferUsable8 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_USABLE8.dealloc(ptr, layout) }
        }
        _ => unreachable!("not a THP arm"),
    }
}

/// Dispatch reallocation through the allocator that produced `ptr`.
///
/// # Safety
/// `ptr` must be a live allocation from the selected arm with `layout`;
/// `new_size` must satisfy `GlobalAlloc::realloc`'s contract.
#[inline(always)]
pub(super) unsafe fn realloc(
    arm: super::Arm,
    ptr: *mut u8,
    layout: std::alloc::Layout,
    new_size: usize,
) -> *mut u8 {
    match arm {
        super::Arm::SeferThp2 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_THP2.realloc(ptr, layout, new_size) }
        }
        super::Arm::SeferThp4 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_THP4.realloc(ptr, layout, new_size) }
        }
        super::Arm::SeferRm1 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_RM1.realloc(ptr, layout, new_size) }
        }
        super::Arm::SeferRm4 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_RM4.realloc(ptr, layout, new_size) }
        }
        super::Arm::SeferRmmin1 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_RMMIN1.realloc(ptr, layout, new_size) }
        }
        super::Arm::SeferNoadv => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_NOADV.realloc(ptr, layout, new_size) }
        }
        super::Arm::SeferOff => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_OFF.realloc(ptr, layout, new_size) }
        }
        super::Arm::SeferAuto2 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_AUTO2.realloc(ptr, layout, new_size) }
        }
        super::Arm::SeferAuto4 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_AUTO4.realloc(ptr, layout, new_size) }
        }
        super::Arm::SeferUsable8 => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_USABLE8.realloc(ptr, layout, new_size) }
        }
        _ => unreachable!("not a THP arm"),
    }
}

pub type FreshAdviceSnapshot = [[u64; 2]; 2];

#[cfg(feature = "bench-internals")]
pub fn fresh_advice_snapshot() -> FreshAdviceSnapshot {
    sefer_alloc::AllocCore::dbg_thp_fresh_advice_telemetry()
}

/// Capture the pre-workload telemetry snapshot immediately before timing
/// (RM arms, the task-#353 `sefer_noadv` / `sefer_off` arms and the
/// task-#410 `sefer_rmmin1` arm).
pub fn fresh_advice_start(arm: super::Arm) -> Option<FreshAdviceSnapshot> {
    #[cfg(feature = "bench-internals")]
    {
        if telemetry_arm(arm) {
            return Some(fresh_advice_snapshot());
        }
    }
    let _ = arm;
    None
}

/// The arms that append `fresh_advice_telemetry` (null without
/// `bench-internals`): the RM arms, the task-#353 `sefer_noadv` /
/// `sefer_off` arms and the task-#410 `sefer_rmmin1` arm (rmmin IS
/// telemetry-covered; it deliberately carries NO `thp_config`).
fn telemetry_arm(arm: super::Arm) -> bool {
    matches!(
        arm,
        super::Arm::SeferRm1
            | super::Arm::SeferRm4
            | super::Arm::SeferRmmin1
            | super::Arm::SeferNoadv
            | super::Arm::SeferOff
    )
}

/// Produce the telemetry value after the scenario timer has stopped.
/// Per-arm oracle, see [`FreshAdviceOracle`].
pub fn fresh_advice_finish(arm: super::Arm, pre: Option<FreshAdviceSnapshot>) -> String {
    if !telemetry_arm(arm) {
        return String::new();
    }
    // Fail-closed arm mapping: every telemetry arm is matched explicitly and
    // the default (any arm we forgot to reason about) falls back to the
    // STRICTEST oracle (`Off`), never to a permissive one.
    let oracle = match arm {
        super::Arm::SeferOff => FreshAdviceOracle::Off,
        // rmmin1 keeps the shipped `Both` origins + 8 MiB global Alloc
        // minimum, so Alloc-origin advice is legitimate on its guard runs.
        super::Arm::SeferRmmin1 => FreshAdviceOracle::BothOrigins,
        // rm1/rm4/noadv are ReallocMove-only origin filters: the historical
        // oracle (alloc attempts == 0) is preserved exactly.
        super::Arm::SeferRm1 | super::Arm::SeferRm4 | super::Arm::SeferNoadv => {
            FreshAdviceOracle::AllocForbidden
        }
        // Telemetry arms are exhausted above; anything else fails closed.
        _ => FreshAdviceOracle::Off,
    };
    #[cfg(feature = "bench-internals")]
    {
        let post = fresh_advice_snapshot();
        match pre {
            Some(before) => match fresh_advice_json(before, post, oracle) {
                Ok(json) => json,
                Err(error) => super::thp_die(&error),
            },
            None => super::thp_die("fresh_advice_telemetry snapshot unavailable"),
        }
    }
    #[cfg(not(feature = "bench-internals"))]
    {
        let _ = (pre, oracle);
        "null".to_string()
    }
}

/// Per-arm fresh-advice attempt oracle. Attempt-count rules only; every
/// variant still requires per-counter monotonicity (checked subtraction in
/// [`fresh_advice_json`]).
enum FreshAdviceOracle {
    /// rm1/rm4/noadv: ReallocMove-only origins, Alloc-origin advice must never
    /// fire (alloc attempts == 0). This is the P350/P353-era oracle,
    /// byte-for-byte unchanged.
    AllocForbidden,
    /// `sefer_off`: Large-THP off — nothing may advise at all (alloc and
    /// realloc_move attempts both == 0).
    Off,
    /// `sefer_rmmin1`: the arm only overrides
    /// `huge_page_realloc_min_bytes`; mode/extent/origins stay the shipped
    /// defaults (`Both`, 8 MiB global Alloc minimum). G1 guard scenarios
    /// `large` / `large_dense` can therefore allocate eligible Alloc-origin
    /// blocks inside the timed window; forbidding alloc attempts here would
    /// wrongly die before the JSON is emitted. Alloc attempts are REPORTED,
    /// not forbidden. Deliberately NO realloc_move attempt-count rule in this
    /// function: the x2 exact-1 ReallocMove activation oracle lives in
    /// `realloc_diag::rm1_activation_oracle` (chain-specific; a
    /// realloc_move-count rule here would misfire on the guard scenarios,
    /// where a fresh-advice activation count is not deterministic).
    BothOrigins,
}

#[cfg(feature = "bench-internals")]
fn fresh_advice_json(
    pre: FreshAdviceSnapshot,
    post: FreshAdviceSnapshot,
    oracle: FreshAdviceOracle,
) -> Result<String, String> {
    let delta = |origin: usize, field: usize, label: &str| {
        post[origin][field]
            .checked_sub(pre[origin][field])
            .ok_or_else(|| format!("fresh_advice_telemetry: {label} counter decreased"))
    };
    let alloc_attempts = delta(0, 0, "alloc.attempts")?;
    let alloc_bytes = delta(0, 1, "alloc.submitted_bytes")?;
    let move_attempts = delta(1, 0, "realloc_move.attempts")?;
    let move_bytes = delta(1, 1, "realloc_move.submitted_bytes")?;
    // Old RM/noadv/off oracle (alloc_attempts == 0) is kept for the arms
    // whose origin filter excludes Alloc; rmmin1 is exempted above.
    if matches!(
        oracle,
        FreshAdviceOracle::AllocForbidden | FreshAdviceOracle::Off
    ) && alloc_attempts != 0
    {
        return Err(format!(
            "fresh_advice_telemetry: alloc attempts must be 0, got {alloc_attempts}"
        ));
    }
    if matches!(oracle, FreshAdviceOracle::Off) && move_attempts != 0 {
        return Err(format!(
            "fresh_advice_telemetry: realloc_move attempts must be 0, got {move_attempts}"
        ));
    }
    Ok(format!(
        r#"{{"alloc":{{"attempts":{alloc_attempts},"submitted_bytes":{alloc_bytes}}},"realloc_move":{{"attempts":{move_attempts},"submitted_bytes":{move_bytes}}}}}"#
    ))
}

/// Task #358 Auto telemetry: all three reader snapshots taken together as one
/// pre-workload baseline (fresh advice by origin, per-group control
/// selections/observations, per-group learning states + counters). Captured
/// immediately before timing, BEFORE the first allocator call of the run.
pub type AutoTelemetrySnapshot = (FreshAdviceSnapshot, [[u64; 8]; 6], [[u64; 5]; 6]);

#[cfg(feature = "bench-internals")]
pub fn auto_telemetry_snapshot() -> AutoTelemetrySnapshot {
    (
        fresh_advice_snapshot(),
        sefer_alloc::AllocCore::dbg_thp_control_telemetry(),
        sefer_alloc::AllocCore::dbg_thp_learning_telemetry(),
    )
}

/// The arms that append `auto_telemetry` (task #358): ONLY the two Auto arms.
/// `sefer_usable8` runs Always and deliberately carries no Auto telemetry;
/// the RM/noadv/off arms keep their existing `fresh_advice_telemetry` shape.
fn auto_telemetry_arm(arm: super::Arm) -> bool {
    matches!(arm, super::Arm::SeferAuto2 | super::Arm::SeferAuto4)
}

/// Capture the pre-workload Auto telemetry snapshot immediately before timing.
pub fn auto_telemetry_start(arm: super::Arm) -> Option<AutoTelemetrySnapshot> {
    #[cfg(feature = "bench-internals")]
    {
        if auto_telemetry_arm(arm) {
            return Some(auto_telemetry_snapshot());
        }
    }
    let _ = arm;
    None
}

/// Produce the `auto_telemetry` value after the scenario timer has stopped.
/// `"null"` without `bench-internals`; `Err` (exit 2 upstream) only on a
/// counter that DECREASED (genuine anomaly). Never requires the Auto arms to
/// have scored any controls, valid observations or advice attempts during the
/// run — an Auto run may legitimately advise nothing and sample nothing.
pub fn auto_telemetry_finish(arm: super::Arm, pre: Option<AutoTelemetrySnapshot>) -> String {
    if !auto_telemetry_arm(arm) {
        return String::new();
    }
    #[cfg(feature = "bench-internals")]
    {
        let post = auto_telemetry_snapshot();
        match pre {
            Some(before) => match auto_telemetry_json(before, post) {
                Ok(json) => json,
                Err(error) => super::thp_die(&error),
            },
            None => super::thp_die("auto_telemetry snapshot unavailable"),
        }
    }
    #[cfg(not(feature = "bench-internals"))]
    {
        let _ = (pre, arm);
        "null".to_string()
    }
}

/// Checked delta for a genuinely MONOTONE counter (a decrease is an anomaly).
#[cfg(feature = "bench-internals")]
fn monotone_delta(name: &str, post: u64, pre: u64) -> Result<u64, String> {
    post.checked_sub(pre)
        .ok_or_else(|| format!("auto_telemetry: {name} counter decreased ({pre} -> {post})"))
}

#[cfg(feature = "bench-internals")]
fn auto_telemetry_json(
    pre: AutoTelemetrySnapshot,
    post: AutoTelemetrySnapshot,
) -> Result<String, String> {
    // 1) Fresh-advice attempts and submitted bytes by origin (monotone
    //    counters): the JSON must let a reader recover how many advice
    //    attempts and how many submitted bytes each origin issued. No
    //    hard-coded positive minimum: zero attempts is a legal run.
    let (pre_adv, post_adv) = (pre.0, post.0);
    let adv_delta = |origin: usize, field: usize, label: &str| -> Result<u64, String> {
        monotone_delta(label, post_adv[origin][field], pre_adv[origin][field])
    };
    let origin_json = |origin: usize| -> Result<String, String> {
        let attempts = adv_delta(origin, 0, "attempts")?;
        let bytes = adv_delta(origin, 1, "submitted_bytes")?;
        Ok(format!(
            r#"{{"attempts":{attempts},"submitted_bytes":{bytes}}}"#
        ))
    };
    let alloc_json = origin_json(0)?;
    let move_json = origin_json(1)?;

    // 2) Control telemetry per size group. ALL eight columns are monotone
    //    counters -> deltas. Columns 0..=5 are the selection/invalidation/
    //    error counters; columns 6 (resident pages) and 7 (sampled pages)
    //    are also cumulative counters — `note_valid_observation` calls
    //    `note_group_counter(..., resident_pages / sampled_pages)`, which is
    //    a `fetch_add` (process-lifetime totals, not page gauges) — so they
    //    get the same checked-subtraction delta treatment.
    let mut control_groups = String::new();
    for g in 0..6 {
        if g > 0 {
            control_groups.push(',');
        }
        let mut cols = [0u64; 8];
        for (f, c) in cols.iter_mut().enumerate() {
            *c = monotone_delta("control", post.1[g][f], pre.1[g][f])?;
        }
        control_groups.push_str(&format!(
            "[{},{},{},{},{},{},{},{}]",
            cols[0], cols[1], cols[2], cols[3], cols[4], cols[5], cols[6], cols[7],
        ));
    }

    // 3) Learning telemetry per size group. Columns 0 (empty state e), 1
    //    (m) and 2 (learned share) are ESTIMATOR STATES, not monotone
    //    counters -> published as raw before/after pairs; columns 3 (applied)
    //    and 4 (dropped) are monotone counters -> deltas.
    let mut learning_groups = String::new();
    for g in 0..6 {
        if g > 0 {
            learning_groups.push(',');
        }
        let applied = monotone_delta("learning.applied", post.2[g][3], pre.2[g][3])?;
        let dropped = monotone_delta("learning.dropped", post.2[g][4], pre.2[g][4])?;
        learning_groups.push_str(&format!(
            "[[{},{}],[{},{}],[{},{}],{},{}]",
            pre.2[g][0],
            post.2[g][0],
            pre.2[g][1],
            post.2[g][1],
            pre.2[g][2],
            post.2[g][2],
            applied,
            dropped,
        ));
    }
    Ok(format!(
        concat!(
            r#"{{"advice":{{"alloc":{alloc_json},"realloc_move":{move_json}}},"#,
            r#""control_by_group":[{control_groups}],"#,
            r#""learning_by_group":[{learning_groups}]}}"#
        ),
        alloc_json = alloc_json,
        move_json = move_json,
        control_groups = control_groups,
        learning_groups = learning_groups,
    ))
}

/// Counter baselines taken BEFORE the first allocator call of the run.
#[derive(Clone, Copy)]
pub struct ThpBaseline {
    pub registry_config_conflicts: u64,
    pub thp_tuple_conflicts: u64,
    pub advised_bytes_total: u64,
    pub charged_bytes_total: u64,
}

/// Snapshot the process-wide THP counters (pre-workload baseline).
pub fn baseline() -> ThpBaseline {
    ThpBaseline {
        registry_config_conflicts: config_conflicts_total(),
        thp_tuple_conflicts: ThpRuntime::conflicts(),
        advised_bytes_total: ThpRuntime::advised_bytes_total(),
        charged_bytes_total: ThpRuntime::charged_total(),
    }
}

/// One full THP tuple as a compact one-line JSON object body. Legacy THP
/// arms retain the original four-key shape; RM arms include extent/origins.
fn tuple_json(t: ThpTuple, include_extent_origins: bool) -> String {
    if include_extent_origins {
        format!(
            r#"{{"mode":"{:?}","min_bytes":{},"budget_bytes":{},"gradient":"{:?}","extent":"{:?}","origins":"{:?}"}}"#,
            t.mode, t.min_bytes, t.budget_bytes, t.gradient, t.extent, t.origins
        )
    } else {
        format!(
            r#"{{"mode":"{:?}","min_bytes":{},"budget_bytes":{},"gradient":"{:?}"}}"#,
            t.mode, t.min_bytes, t.budget_bytes, t.gradient
        )
    }
}

/// Checked counter delta: a counter DECREASE is a genuine anomaly and must
/// fail loudly — never wrap into a plausible-looking huge value.
fn counter_delta(name: &str, post: u64, pre: u64) -> Result<u64, String> {
    post.checked_sub(pre)
        .ok_or_else(|| format!("thp_config: {name} counter decreased ({pre} -> {post})"))
}

pub(super) fn config_json(arm: super::Arm, baseline: ThpBaseline) -> Result<String, String> {
    // The EXPECTED (requested) tuple is constructed INDEPENDENTLY of the
    // config resolver, per arm — comparing it against
    // `config.dbg_resolved_thp_tuple()` is a genuine strict config oracle,
    // not a tautology. Existing arms keep their pre-#353 hand-built tuples
    // (byte-identical JSON); the new arms are `ThpTuple::DEFAULT` with
    // exactly one knob overridden, mirroring their configs.
    let (config, requested, include_extent_origins) = match arm {
        super::Arm::SeferThp2 => (
            &THP2_CONFIG,
            ThpTuple {
                mode: LargeThpMode::Always,
                min_bytes: 2 << 20,
                budget_bytes: REQUESTED_BUDGET_BYTES,
                gradient: REQUESTED_GRADIENT,
                extent: ThpExtent::PayloadPrefix,
                origins: ThpOrigins::Both,
                huge_page_realloc_min_bytes: None,
            },
            false,
        ),
        super::Arm::SeferThp4 => (
            &THP4_CONFIG,
            ThpTuple {
                mode: LargeThpMode::Always,
                min_bytes: 4 << 20,
                budget_bytes: REQUESTED_BUDGET_BYTES,
                gradient: REQUESTED_GRADIENT,
                extent: ThpExtent::PayloadPrefix,
                origins: ThpOrigins::Both,
                huge_page_realloc_min_bytes: None,
            },
            false,
        ),
        super::Arm::SeferRm1 => (
            &RM1_CONFIG,
            ThpTuple {
                mode: LargeThpMode::Always,
                min_bytes: 1 << 20,
                budget_bytes: REQUESTED_BUDGET_BYTES,
                gradient: REQUESTED_GRADIENT,
                extent: ThpExtent::PayloadPrefix,
                origins: ThpOrigins::ReallocMoveOnly,
                huge_page_realloc_min_bytes: None,
            },
            true,
        ),
        super::Arm::SeferRm4 => (
            &RM4_CONFIG,
            ThpTuple {
                mode: LargeThpMode::Always,
                min_bytes: 4 << 20,
                budget_bytes: REQUESTED_BUDGET_BYTES,
                gradient: REQUESTED_GRADIENT,
                extent: ThpExtent::PayloadPrefix,
                origins: ThpOrigins::ReallocMoveOnly,
                huge_page_realloc_min_bytes: None,
            },
            true,
        ),
        // Task #353: both new arms publish the FULL six-key tuple. `sefer_noadv`
        // sets only the origins knob (mode/min/budget/gradient/extent resolve to
        // the shipped defaults, i.e. Always/8 MiB on Linux), `sefer_off` sets
        // only `huge_page_mode(Off)`.
        super::Arm::SeferNoadv => (
            &NOADV_CONFIG,
            ThpTuple {
                origins: ThpOrigins::ReallocMoveOnly,
                ..ThpTuple::DEFAULT
            },
            true,
        ),
        super::Arm::SeferOff => (
            &OFF_CONFIG,
            ThpTuple {
                mode: LargeThpMode::Off,
                ..ThpTuple::DEFAULT
            },
            true,
        ),
        // Task #358: all three new arms publish the FULL six-key tuple. The
        // Auto arms explicitly publish `mode: Auto` with their own minimum
        // (extent/origins/gradient/budget resolve to the shipped defaults
        // PayloadPrefix/Both/CAUTIOUS/0) — an Auto tuple is NEVER
        // `ThpTuple::DEFAULT`'s platform mode. `sefer_usable8` publishes
        // DEFAULT with exactly `mode: Always` and `extent: UsablePrefix`
        // (min stays the shipped 8 MiB) — the Always requested here matches
        // the published `huge_page_mode(Always)` config on every supported
        // path.
        super::Arm::SeferAuto2 => (
            &AUTO2_CONFIG,
            ThpTuple {
                mode: LargeThpMode::Auto,
                min_bytes: 2 << 20,
                ..ThpTuple::DEFAULT
            },
            true,
        ),
        super::Arm::SeferAuto4 => (
            &AUTO4_CONFIG,
            ThpTuple {
                mode: LargeThpMode::Auto,
                min_bytes: 4 << 20,
                ..ThpTuple::DEFAULT
            },
            true,
        ),
        super::Arm::SeferUsable8 => (
            &USABLE8_CONFIG,
            ThpTuple {
                mode: LargeThpMode::Always,
                extent: ThpExtent::UsablePrefix,
                ..ThpTuple::DEFAULT
            },
            true,
        ),
        _ => return Ok(String::new()),
    };
    verify_and_json(config, requested, include_extent_origins, baseline)
}

/// Post-run verification + `thp_config` JSON string for one THP arm. The
/// REQUESTED tuple is built independently per arm in [`config_json`]
/// (hand-built constants / `ThpTuple::DEFAULT` overrides) and compared
/// against the config-resolved tuple (`dbg_resolved_thp_tuple`); the runtime
/// read-back tuple is then compared against the resolved one. Fails (Err)
/// when the resolved tuple, the runtime read-back tuple, or either conflict
/// delta disagrees with the requested config. All deltas use checked
/// subtraction. Called strictly OUTSIDE the timed region, after the workload.
pub fn verify_and_json(
    config: &LargeCacheConfig,
    requested: ThpTuple,
    include_extent_origins: bool,
    pre: ThpBaseline,
) -> Result<String, String> {
    let resolved = config.dbg_resolved_thp_tuple();
    let process = ThpRuntime::current();
    let post = baseline();
    let config_conflicts_delta = counter_delta(
        "registry_config_conflicts",
        post.registry_config_conflicts,
        pre.registry_config_conflicts,
    )?;
    let tuple_conflicts_delta = counter_delta(
        "thp_tuple_conflicts",
        post.thp_tuple_conflicts,
        pre.thp_tuple_conflicts,
    )?;
    let advised_bytes_delta = counter_delta(
        "advised_bytes_total",
        post.advised_bytes_total,
        pre.advised_bytes_total,
    )?;
    let charged_bytes_delta = counter_delta(
        "charged_bytes_total",
        post.charged_bytes_total,
        pre.charged_bytes_total,
    )?;
    if requested != resolved {
        return Err(format!(
            "thp_config: resolved tuple {resolved:?} disagrees with requested {requested:?}"
        ));
    }
    if process != resolved {
        return Err(format!(
            "thp_config: process (runtime) tuple {process:?} disagrees with resolved {resolved:?}"
        ));
    }
    if config_conflicts_delta != 0 || tuple_conflicts_delta != 0 {
        return Err(format!(
            "thp_config: nonzero conflict deltas (registry {config_conflicts_delta}, \
             tuple {tuple_conflicts_delta})"
        ));
    }
    Ok(format!(
        concat!(
            r#"{{"requested":{},"resolved":{},"process":{},"#,
            r#""config_conflicts_delta":{},"tuple_conflicts_delta":{},"#,
            r#""advised_bytes_delta":{},"charged_bytes_delta":{}}}"#
        ),
        tuple_json(requested, include_extent_origins),
        tuple_json(resolved, include_extent_origins),
        tuple_json(process, include_extent_origins),
        config_conflicts_delta,
        tuple_conflicts_delta,
        advised_bytes_delta,
        charged_bytes_delta,
    ))
}
