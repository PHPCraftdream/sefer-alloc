//! P316 `sefer_thp2` / `sefer_thp4` arms — THP configuration
//! publication/verification for the G1 wild judge, mirroring the P315
//! `sefer-thp` module of `examples/p313_fault_probe/thp.rs` (same cfg API,
//! same strict requested/resolved/process contract).
//!
//! Both arms keep the `sefer` arm's allocator configuration IDENTICAL in
//! every knob (including the adaptive-pool values) and differ ONLY by the
//! two explicit Large-THP knobs:
//! - `sefer_thp2`: `huge_page_mode(Always).huge_page_block_min_bytes(2 << 20)`
//! - `sefer_thp4`: `huge_page_mode(Always).huge_page_block_min_bytes(4 << 20)`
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
//! each tuple is `{mode, min_bytes, budget_bytes, gradient}` (Debug renders
//! of public config types only — no secrets).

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

/// Requested gradient parameter set (the shipped default, as in P315).
pub const REQUESTED_GRADIENT: LargeThpGradient = LargeThpGradient::CAUTIOUS;
/// Requested budget: the default (unlimited) — no extra knob is set.
pub const REQUESTED_BUDGET_BYTES: usize = 0;

/// The two THP-arm allocators (const `with_config`, like P315's static).
pub static SEFER_THP2: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(THP2_CONFIG);
pub static SEFER_THP4: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(THP4_CONFIG);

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

/// One full THP tuple as a compact one-line JSON object body: exactly
/// `mode` (Debug string), `min_bytes`, `budget_bytes`, `gradient`.
fn tuple_json(t: ThpTuple) -> String {
    format!(
        r#"{{"mode":"{:?}","min_bytes":{},"budget_bytes":{},"gradient":"{:?}"}}"#,
        t.mode, t.min_bytes, t.budget_bytes, t.gradient
    )
}

/// Checked counter delta: a counter DECREASE is a genuine anomaly and must
/// fail loudly — never wrap into a plausible-looking huge value.
fn counter_delta(name: &str, post: u64, pre: u64) -> Result<u64, String> {
    post.checked_sub(pre)
        .ok_or_else(|| format!("thp_config: {name} counter decreased ({pre} -> {post})"))
}

/// Post-run verification + `thp_config` JSON string for one THP arm
/// (`min_bytes` = 2 MiB or 4 MiB per arm). Fails (Err) when the resolved
/// tuple, the runtime read-back tuple, or either conflict delta disagrees
/// with the requested config. All deltas use checked subtraction. Called
/// strictly OUTSIDE the timed region, after the workload.
pub fn verify_and_json(
    config: &LargeCacheConfig,
    requested_min_bytes: usize,
    pre: ThpBaseline,
) -> Result<String, String> {
    let requested = ThpTuple {
        mode: LargeThpMode::Always,
        min_bytes: requested_min_bytes,
        budget_bytes: REQUESTED_BUDGET_BYTES,
        gradient: REQUESTED_GRADIENT,
        extent: ThpExtent::PayloadPrefix,
        origins: ThpOrigins::Both,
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
        tuple_json(requested),
        tuple_json(resolved),
        tuple_json(process),
        config_conflicts_delta,
        tuple_conflicts_delta,
        advised_bytes_delta,
        charged_bytes_delta,
    ))
}
