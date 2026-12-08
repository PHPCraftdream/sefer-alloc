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

/// Requested gradient parameter set (the shipped default, as in P315).
pub const REQUESTED_GRADIENT: LargeThpGradient = LargeThpGradient::CAUTIOUS;
/// Requested budget: the default (unlimited) — no extra knob is set.
pub const REQUESTED_BUDGET_BYTES: usize = 0;

/// The two THP-arm allocators (const `with_config`, like P315's static).
pub static SEFER_THP2: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(THP2_CONFIG);
pub static SEFER_THP4: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(THP4_CONFIG);

pub static SEFER_RM1: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(RM1_CONFIG);
pub static SEFER_RM4: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(RM4_CONFIG);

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
        _ => unreachable!("not a THP arm"),
    }
}

pub type FreshAdviceSnapshot = [[u64; 2]; 2];

#[cfg(feature = "bench-internals")]
pub fn fresh_advice_snapshot() -> FreshAdviceSnapshot {
    sefer_alloc::AllocCore::dbg_thp_fresh_advice_telemetry()
}

/// Capture the RM-only pre-workload telemetry snapshot immediately before timing.
pub fn fresh_advice_start(arm: super::Arm) -> Option<FreshAdviceSnapshot> {
    #[cfg(feature = "bench-internals")]
    {
        if matches!(arm, super::Arm::SeferRm1 | super::Arm::SeferRm4) {
            return Some(fresh_advice_snapshot());
        }
    }
    let _ = arm;
    None
}

/// Produce the RM-only telemetry value after the scenario timer has stopped.
pub fn fresh_advice_finish(arm: super::Arm, pre: Option<FreshAdviceSnapshot>) -> String {
    if !matches!(arm, super::Arm::SeferRm1 | super::Arm::SeferRm4) {
        return String::new();
    }
    #[cfg(feature = "bench-internals")]
    {
        let post = fresh_advice_snapshot();
        match pre {
            Some(before) => match fresh_advice_json(before, post) {
                Ok(json) => json,
                Err(error) => super::thp_die(&error),
            },
            None => super::thp_die("fresh_advice_telemetry snapshot unavailable"),
        }
    }
    #[cfg(not(feature = "bench-internals"))]
    {
        let _ = pre;
        "null".to_string()
    }
}

#[cfg(feature = "bench-internals")]
pub fn fresh_advice_json(
    pre: FreshAdviceSnapshot,
    post: FreshAdviceSnapshot,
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
    let (config, min_bytes, origins, include_extent_origins) = match arm {
        super::Arm::SeferThp2 => (&THP2_CONFIG, 2 << 20, ThpOrigins::Both, false),
        super::Arm::SeferThp4 => (&THP4_CONFIG, 4 << 20, ThpOrigins::Both, false),
        super::Arm::SeferRm1 => (&RM1_CONFIG, 1 << 20, ThpOrigins::ReallocMoveOnly, true),
        super::Arm::SeferRm4 => (&RM4_CONFIG, 4 << 20, ThpOrigins::ReallocMoveOnly, true),
        _ => return Ok(String::new()),
    };
    verify_and_json(
        config,
        min_bytes,
        ThpExtent::PayloadPrefix,
        origins,
        include_extent_origins,
        baseline,
    )
}

/// Post-run verification + `thp_config` JSON string for one THP arm
/// (`min_bytes` = 2 MiB or 4 MiB per arm). Fails (Err) when the resolved
/// tuple, the runtime read-back tuple, or either conflict delta disagrees
/// with the requested config. All deltas use checked subtraction. Called
/// strictly OUTSIDE the timed region, after the workload.
pub fn verify_and_json(
    config: &LargeCacheConfig,
    requested_min_bytes: usize,
    expected_extent: ThpExtent,
    expected_origins: ThpOrigins,
    include_extent_origins: bool,
    pre: ThpBaseline,
) -> Result<String, String> {
    let requested = ThpTuple {
        mode: LargeThpMode::Always,
        min_bytes: requested_min_bytes,
        budget_bytes: REQUESTED_BUDGET_BYTES,
        gradient: REQUESTED_GRADIENT,
        extent: expected_extent,
        origins: expected_origins,
    };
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
