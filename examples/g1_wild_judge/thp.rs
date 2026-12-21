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

use super::Arm;

#[path = "thp_telemetry.rs"]
mod telemetry;

/// P606 coverage lever arms (`p606_u2` / `p606_u1m` / `p606_u256k` /
/// `p606_p256k`): stack_b cache profile + preregistered extent/minimum
/// deltas. Wired here (NOT from `enabled.rs`, which must stay exactly 1000
/// lines) with the same cfg idiom as the `tail_smaps` wiring in
/// `tail_diag.rs`; the conjunction mirrors the P600/P601 stack-arm
/// availability gate exactly.
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
#[path = "p606_stack.rs"]
pub(super) mod p606_stack;
/// P607 coverage + cache-budget combination arms (`p607_b1g` / `p607_b512m` /
/// `p607_b256m` / `p607_h512m` / `p607_thp_cap` / `p607_b1g_cap`): one-or-two
/// setter deltas on `p606_stack::P606::U256K_CACHE_CONFIG` (design
/// docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_DESIGN.md §7), gated by the
/// SAME conjunction as the P600/P601/P606 stack arms; wired here with the
/// same cfg idiom so `enabled.rs` stays untouched.
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
#[path = "p607_stack.rs"]
pub(super) mod p607_stack;
#[cfg(feature = "bench-internals")]
pub use telemetry::fresh_advice_snapshot;
pub use telemetry::{
    auto_telemetry_finish, auto_telemetry_start, fresh_advice_finish, fresh_advice_start,
    AutoTelemetrySnapshot, FreshAdviceSnapshot,
};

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
    Some(_) => LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
        sefer_alloc::SmallSegmentPoolConfig::new()
            .pool_segments(4)
            .pool_byte_cap(4 << 22)
            .adaptive_pool_segments(4)
            .adaptive_pool_byte_cap(4 << 22),
    ),
    None => LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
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
const BASE_CONFIG: LargeCacheConfig =
    LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep);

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

/// Scenario label of the current judge run, recorded by
/// `p600_stack::finish` (which always runs BEFORE the post-timer
/// `thp_config` verification in enabled.rs). Recorded here so the
/// fail-closed THP advice gate in [`verify_and_json`] can read the scenario
/// WITHOUT any `enabled.rs` change (the `config_json` call site keeps its
/// exact two-argument shape).
static RUN_SCENARIO: std::sync::Mutex<String> = std::sync::Mutex::new(String::new());

/// Record the current scenario label for the THP advice gate. Called from
/// `p600_stack::finish` under the same cfg conjunction as the `mod thp;`
/// declaration in enabled.rs.
pub(super) fn record_scenario(scenario: &str) {
    *RUN_SCENARIO.lock().unwrap() = scenario.to_owned();
}

pub(super) fn config_json(arm: super::Arm, baseline: ThpBaseline) -> Result<String, String> {
    // The EXPECTED (requested) tuple is constructed INDEPENDENTLY of the
    // config resolver, per arm — comparing it against
    // `config.dbg_resolved_thp_tuple()` is a genuine strict config oracle,
    // not a tautology. Existing arms keep their pre-#353 hand-built tuples
    // (byte-identical JSON); the new arms are `ThpTuple::DEFAULT` with
    // exactly one knob overridden, mirroring their configs.
    let (config, requested, include_extent_origins) = match arm {
        #[cfg(all(
            feature = "large-dense-levers",
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        super::Arm::SeferStackA | super::Arm::SeferStackB | super::Arm::SeferStackC => {
            let config = match arm {
                super::Arm::SeferStackA => &super::p600_stack::CONFIG_A.large_cache,
                super::Arm::SeferStackB => &super::p600_stack::CONFIG_B.large_cache,
                super::Arm::SeferStackC => &super::p600_stack::CONFIG_C.large_cache,
                _ => unreachable!(),
            };
            (
                config,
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
            )
        }
        #[cfg(not(all(
            feature = "large-dense-levers",
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        )))]
        super::Arm::SeferStackA | super::Arm::SeferStackB | super::Arm::SeferStackC => {
            unreachable!("P600 config unavailable")
        }
        #[cfg(all(
            feature = "large-dense-levers",
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        super::Arm::SeferThp2Cache2g | super::Arm::SeferThp2Cache2gPrefix => (
            super::p601_stack::P601::cache_config(arm),
            // P601: the EXACT THP2 requested tuple (THP2's own policy budget
            // stays REQUESTED_BUDGET_BYTES/0, exactly like `sefer_thp2` and
            // the P600 stack arms). The 2 GiB figure is ONLY the
            // LargeCacheConfig cache budget/headroom carried by
            // `p601_stack::THP2_CACHE2G_CACHE_CONFIG` and reported as cache
            // evidence in the `large_cache_config` diag object — it never
            // enters the THP tuple.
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
        #[cfg(all(
            feature = "large-dense-levers",
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        super::Arm::SeferP606U2
        | super::Arm::SeferP606U1M
        | super::Arm::SeferP606U256K
        | super::Arm::SeferP606P256K => {
            let extent = match arm {
                super::Arm::SeferP606P256K => ThpExtent::PayloadPrefix,
                _ => ThpExtent::UsablePrefix,
            };
            let min_bytes = match arm {
                super::Arm::SeferP606U2 => 2 << 20,
                super::Arm::SeferP606U1M => 1 << 20,
                super::Arm::SeferP606U256K | super::Arm::SeferP606P256K => 256 << 10,
                _ => unreachable!("not a P606 arm"),
            };
            (
                p606_stack::P606::cache_config(arm),
                // P606: the requested tuple is the stack_b THP tuple (THP2's
                // own policy budget stays REQUESTED_BUDGET_BYTES/0, gradient
                // CAUTIOUS, origins Both) with EXACTLY the preregistered
                // extent/minimum delta per arm. The 2 GiB figure is ONLY the
                // LargeCacheConfig cache budget/headroom inherited from
                // `sefer_stack_b` — it never enters the THP tuple.
                ThpTuple {
                    mode: LargeThpMode::Always,
                    min_bytes,
                    budget_bytes: REQUESTED_BUDGET_BYTES,
                    gradient: REQUESTED_GRADIENT,
                    extent,
                    origins: ThpOrigins::Both,
                    huge_page_realloc_min_bytes: None,
                },
                true,
            )
        }
        #[cfg(all(
            feature = "large-dense-levers",
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        super::Arm::SeferP607B1G
        | super::Arm::SeferP607B512M
        | super::Arm::SeferP607B256M
        | super::Arm::SeferP607H512M
        | super::Arm::SeferP607ThpCap
        | super::Arm::SeferP607B1GCap => (
            p607_stack::P607::cache_config(arm),
            // P607: the requested tuple is the p606_u256k THP tuple (mode
            // Always, minimum 256 KiB, policy budget 0, gradient CAUTIOUS,
            // origins Both) with EXACTLY the design §7 THP-cap delta: the
            // two cap arms set `huge_page_budget_bytes(1 GiB)` (advised
            // bytes, previously unlimited/0), every other P607 arm leaves
            // the u256k tuple untouched — the cache budget/headroom deltas
            // live ONLY in the `LargeCacheConfig` half and never enter the
            // THP tuple.
            ThpTuple {
                mode: LargeThpMode::Always,
                min_bytes: 256 << 10,
                budget_bytes: if matches!(
                    arm,
                    super::Arm::SeferP607ThpCap | super::Arm::SeferP607B1GCap
                ) {
                    1 << 30
                } else {
                    REQUESTED_BUDGET_BYTES
                },
                gradient: REQUESTED_GRADIENT,
                extent: ThpExtent::UsablePrefix,
                origins: ThpOrigins::Both,
                huge_page_realloc_min_bytes: None,
            },
            true,
        ),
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
    let scenario = RUN_SCENARIO.lock().unwrap().clone();
    // Fail-closed positive THP advice gate, restricted EXACTLY to the P601
    // THP arms; every other arm (including the pre-existing P600 THP arms)
    // keeps the previous verification behavior in every scenario.
    let thp_advice_gate = matches!(
        arm,
        super::Arm::SeferThp2
            | super::Arm::SeferThp2Cache2g
            | super::Arm::SeferThp2Cache2gPrefix
            | super::Arm::SeferStackB
            | super::Arm::SeferP606U2
            | super::Arm::SeferP606U1M
            | super::Arm::SeferP606U256K
            | super::Arm::SeferP606P256K
            | super::Arm::SeferP607B1G
            | super::Arm::SeferP607B512M
            | super::Arm::SeferP607B256M
            | super::Arm::SeferP607H512M
            | super::Arm::SeferP607ThpCap
            | super::Arm::SeferP607B1GCap
    );
    // The p606/p607 arms can lower the THP minimum far below 2 MiB and DO place
    // THP advice even in `phase`, so the "exactly 0 in phase" requirement
    // does not apply to them (the observed delta stays in the record as a
    // plain observation). Every other gated arm keeps the strict rule.
    let phase_advice_free = matches!(
        arm,
        super::Arm::SeferP606U2
            | super::Arm::SeferP606U1M
            | super::Arm::SeferP606U256K
            | super::Arm::SeferP606P256K
            | super::Arm::SeferP607B1G
            | super::Arm::SeferP607B512M
            | super::Arm::SeferP607B256M
            | super::Arm::SeferP607H512M
            | super::Arm::SeferP607ThpCap
            | super::Arm::SeferP607B1GCap
    );
    verify_and_json(
        config,
        requested,
        include_extent_origins,
        &scenario,
        thp_advice_gate,
        phase_advice_free,
        baseline,
    )
}

/// Post-run verification + `thp_config` JSON string for one THP arm. The
/// REQUESTED tuple is built independently per arm in [`config_json`]
/// (hand-built constants / `ThpTuple::DEFAULT` overrides) and compared
/// against the config-resolved tuple (`dbg_resolved_thp_tuple`); the runtime
/// read-back tuple is then compared against the resolved one. Fails (Err)
/// when the resolved tuple, the runtime read-back tuple, or either conflict
/// delta disagrees with the requested config. All deltas use checked
/// subtraction. Called strictly OUTSIDE the timed region, after the workload.
/// `scenario` is the current judge scenario label; when `thp_advice_gate` is
/// set (ONLY the P601 THP arms, decided in [`config_json`]), the checked
/// `advised_bytes_delta` must additionally be positive in
/// `large`/`large_dense`/`wild` and exactly zero in `phase` (the
/// preregistration's THP advice requirement), EXCEPT when
/// `phase_advice_free` is set (ONLY the p606 arms with the reduced THP
/// minimum, decided in [`config_json`]): for those, the `phase` scenario
/// imposes no constraint on `advised_bytes_delta` (the value is recorded
/// as an observation). The gate is enforced BEFORE the
/// JSON string is built, so a violation aborts the run before any JSON.
pub fn verify_and_json(
    config: &LargeCacheConfig,
    requested: ThpTuple,
    include_extent_origins: bool,
    scenario: &str,
    thp_advice_gate: bool,
    phase_advice_free: bool,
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
    if thp_advice_gate
        && match scenario {
            "phase" => !phase_advice_free && advised_bytes_delta != 0,
            "large" | "large_dense" | "wild" => advised_bytes_delta == 0,
            _ => false,
        }
    {
        return Err(format!(
            "thp_config: P601 THP advice gate failed in scenario {scenario}: \
             advised_bytes_delta {advised_bytes_delta} (must be > 0 in \
             large/large_dense/wild, exactly 0 in phase)"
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
