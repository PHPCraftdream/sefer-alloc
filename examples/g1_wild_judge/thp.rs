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
//! - `sefer_noadv` (task #353): ONLY `huge_page_origins(ReallocMoveOnly)`.
//! - `sefer_off` (task #353): ONLY `huge_page_mode(Off)`.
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

/// The two THP-arm allocators (const `with_config`, like P315's static).
pub static SEFER_THP2: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(THP2_CONFIG);
pub static SEFER_THP4: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(THP4_CONFIG);

pub static SEFER_RM1: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(RM1_CONFIG);
pub static SEFER_RM4: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(RM4_CONFIG);

/// Requested gradient parameter set (the shipped default, as in P315).
pub const REQUESTED_GRADIENT: LargeThpGradient = LargeThpGradient::CAUTIOUS;
/// Requested budget: the default (unlimited) — no extra knob is set.
pub const REQUESTED_BUDGET_BYTES: usize = 0;

pub static SEFER_NOADV: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(NOADV_CONFIG);
pub static SEFER_OFF: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(OFF_CONFIG);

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
        super::Arm::SeferNoadv => {
            // SAFETY: forwarded from this function's caller.
            unsafe { SEFER_NOADV.alloc(layout) }
        }
        super::Arm::SeferOff => {
            // SAFETY: forwarded from this function's caller.
            unsafe { SEFER_OFF.alloc(layout) }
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
        super::Arm::SeferNoadv => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_NOADV.dealloc(ptr, layout) }
        }
        super::Arm::SeferOff => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_OFF.dealloc(ptr, layout) }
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
        super::Arm::SeferNoadv => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_NOADV.realloc(ptr, layout, new_size) }
        }
        super::Arm::SeferOff => {
            // SAFETY: guaranteed by this function's caller.
            unsafe { SEFER_OFF.realloc(ptr, layout, new_size) }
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
/// (RM arms and the task-#353 `sefer_noadv` / `sefer_off` arms).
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
/// `bench-internals`).
fn telemetry_arm(arm: super::Arm) -> bool {
    matches!(
        arm,
        super::Arm::SeferRm1 | super::Arm::SeferRm4 | super::Arm::SeferNoadv | super::Arm::SeferOff
    )
}

/// Produce the telemetry value after the scenario timer has stopped. The
/// `sefer_off` oracle additionally requires the realloc_move attempt count to
/// be 0 (Off never advises); the RM and noadv arms keep the original
/// alloc-only requirement, unchanged.
pub fn fresh_advice_finish(arm: super::Arm, pre: Option<FreshAdviceSnapshot>) -> String {
    if !telemetry_arm(arm) {
        return String::new();
    }
    let strict_realloc_move = matches!(arm, super::Arm::SeferOff);
    #[cfg(feature = "bench-internals")]
    {
        let post = fresh_advice_snapshot();
        match pre {
            Some(before) => match fresh_advice_json(before, post, strict_realloc_move) {
                Ok(json) => json,
                Err(error) => super::thp_die(&error),
            },
            None => super::thp_die("fresh_advice_telemetry snapshot unavailable"),
        }
    }
    #[cfg(not(feature = "bench-internals"))]
    {
        let _ = (pre, strict_realloc_move);
        "null".to_string()
    }
}

#[cfg(feature = "bench-internals")]
pub fn fresh_advice_json(
    pre: FreshAdviceSnapshot,
    post: FreshAdviceSnapshot,
    strict_realloc_move: bool,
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
    if alloc_attempts != 0 {
        return Err(format!(
            "fresh_advice_telemetry: alloc attempts must be 0, got {alloc_attempts}"
        ));
    }
    if strict_realloc_move && move_attempts != 0 {
        return Err(format!(
            "fresh_advice_telemetry: realloc_move attempts must be 0, got {move_attempts}"
        ));
    }
    Ok(format!(
        r#"{{"alloc":{{"attempts":{alloc_attempts},"submitted_bytes":{alloc_bytes}}},"realloc_move":{{"attempts":{move_attempts},"submitted_bytes":{move_bytes}}}}}"#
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
