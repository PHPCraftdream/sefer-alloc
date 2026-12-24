//! Task #337 judge-arms config oracle — strict post-run configuration
//! verification for every Sefer arm of the P337 fault probe, plus the
//! per-origin fresh-advice telemetry deltas.
//!
//! Compiled under `all(internals, alloc-decommit, not(numa-aware))` — the
//! availability conjunction of `LargeCacheConfig::dbg_resolved_thp_tuple`
//! (`internals`) and the `ThpRuntime` mechanism gate. The example target
//! requires `production` (which implies `alloc-decommit`, non-NUMA), so the
//! oracle is always present in the check matrices.
//!
//! The per-origin fresh-advice telemetry (`AllocCore::dbg_thp_fresh_advice_telemetry`)
//! additionally requires `bench-internals`; it is feature-gated to JSON null
//! here so BOTH check rows compile (`production alloc-stats internals` and
//! `production alloc-stats bench-internals internals`).
//!
//! Oracle contract: requested == resolved == process (full tuple: mode,
//! min_bytes, budget_bytes, gradient, extent, origins); registry and runtime
//! conflict deltas are 0; advised/charged deltas are checked-subtracted and
//! included. The config-counter baseline is taken BEFORE the shared
//! validation allocation; the read-back happens strictly after the measured
//! cell, OUTSIDE any timed region. The fresh-advice telemetry snapshots are
//! NOT part of that baseline: they bracket ONLY the timed phase (taken after
//! phase setup, immediately before and after `phase.timed`), so
//! validation/warmup/setup telemetry never contaminates the reported
//! deltas. All JSON is config/diagnostic data only.

use sefer_alloc::alloc_core::policy::large_thp_runtime::{
    ThpExtent, ThpOrigins, ThpRuntime, ThpTuple,
};
use sefer_alloc::registry::config_conflicts_total;
use sefer_alloc::{LargeCacheConfig, LargeThpGradient, LargeThpMode};

/// Requested THP tuple for the `sefer` arm: the full default tuple.
pub const REQUESTED_DEFAULT: ThpTuple = ThpTuple::DEFAULT;

/// `sefer-usable-prefix`: Always, min 1 MiB, budget 0, CAUTIOUS,
/// `UsablePrefix`, Both.
pub const CONFIG_USABLE_PREFIX: LargeCacheConfig =
    LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(1 << 20)
        .huge_page_extent(ThpExtent::UsablePrefix)
        .huge_page_origins(ThpOrigins::Both);

/// `sefer-realloc-move`: Always, min 1 MiB, budget 0, CAUTIOUS, default
/// `PayloadPrefix`, `ReallocMoveOnly`.
pub const CONFIG_REALLOC_MOVE: LargeCacheConfig =
    LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(1 << 20)
        .huge_page_extent(ThpExtent::PayloadPrefix)
        .huge_page_origins(ThpOrigins::ReallocMoveOnly);

/// `sefer-alloc-only`: Always, min 1 MiB, budget 0, CAUTIOUS,
/// `UsablePrefix`, AllocOnly — `UsablePrefix` so 1 MiB fresh allocations
/// have measurable activation, `AllocOnly` for origin isolation.
pub const CONFIG_ALLOC_ONLY: LargeCacheConfig =
    LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(1 << 20)
        .huge_page_extent(ThpExtent::UsablePrefix)
        .huge_page_origins(ThpOrigins::AllocOnly);

/// Requested tuples for the three explicitly configured arms.
pub const REQUESTED_USABLE_PREFIX: ThpTuple = {
    let mut thp = ThpTuple::DEFAULT;
    thp.mode = LargeThpMode::Always;
    thp.min_bytes = 1 << 20;
    thp.budget_bytes = 0;
    thp.gradient = LargeThpGradient::CAUTIOUS;
    thp.extent = ThpExtent::UsablePrefix;
    thp.origins = ThpOrigins::Both;
    thp.huge_page_realloc_min_bytes = None;
    thp
};
pub const REQUESTED_REALLOC_MOVE: ThpTuple = {
    let mut thp = ThpTuple::DEFAULT;
    thp.mode = LargeThpMode::Always;
    thp.min_bytes = 1 << 20;
    thp.budget_bytes = 0;
    thp.gradient = LargeThpGradient::CAUTIOUS;
    thp.extent = ThpExtent::PayloadPrefix;
    thp.origins = ThpOrigins::ReallocMoveOnly;
    thp.huge_page_realloc_min_bytes = None;
    thp
};
pub const REQUESTED_ALLOC_ONLY: ThpTuple = {
    let mut thp = ThpTuple::DEFAULT;
    thp.mode = LargeThpMode::Always;
    thp.min_bytes = 1 << 20;
    thp.budget_bytes = 0;
    thp.gradient = LargeThpGradient::CAUTIOUS;
    thp.extent = ThpExtent::UsablePrefix;
    thp.origins = ThpOrigins::AllocOnly;
    thp.huge_page_realloc_min_bytes = None;
    thp
};

/// Counter baseline taken BEFORE the shared validation allocation.
#[derive(Clone, Copy)]
pub struct OracleBaseline {
    pub registry_config_conflicts: u64,
    pub tuple_conflicts: u64,
    pub advised_bytes_total: u64,
    pub charged_bytes_total: u64,
}

pub fn baseline() -> OracleBaseline {
    OracleBaseline {
        registry_config_conflicts: config_conflicts_total(),
        tuple_conflicts: ThpRuntime::conflicts(),
        advised_bytes_total: ThpRuntime::advised_bytes_total(),
        charged_bytes_total: ThpRuntime::charged_total(),
    }
}

/// Per-origin fresh-advice telemetry: `[origin][field]` — index 0 = `Alloc`,
/// 1 = `ReallocMove`; field 0 = syscall attempts, field 1 = submitted bytes.
/// Available only with `bench-internals`.
#[cfg(feature = "bench-internals")]
pub fn fresh_advice_snapshot() -> [[u64; 2]; 2] {
    use sefer_alloc::AllocCore;
    AllocCore::dbg_thp_fresh_advice_telemetry()
}

/// Per-origin fresh-advice telemetry snapshot, or `None` without
/// `bench-internals` (the reducer requires non-null under bench-internals).
pub fn telemetry_snapshot() -> Option<[[u64; 2]; 2]> {
    #[cfg(feature = "bench-internals")]
    {
        Some(fresh_advice_snapshot())
    }
    #[cfg(not(feature = "bench-internals"))]
    {
        None
    }
}

fn tuple_json(t: ThpTuple) -> String {
    format!(
        r#"{{"mode":"{:?}","min_bytes":{},"budget_bytes":{},"gradient":"{:?}","extent":"{:?}","origins":"{:?}"}}"#,
        t.mode, t.min_bytes, t.budget_bytes, t.gradient, t.extent, t.origins
    )
}

fn counter_delta(name: &str, post: u64, pre: u64) -> Result<u64, String> {
    post.checked_sub(pre)
        .ok_or_else(|| format!("thp_config: {name} counter decreased ({pre} -> {post})"))
}

/// Strict post-run verification + JSON. Errors when the resolved tuple, the
/// live process tuple, or either conflict delta disagrees; the advised and
/// charged deltas are reported, not asserted (they reflect the workload).
pub fn verify_and_json(
    requested: ThpTuple,
    config: &LargeCacheConfig,
    pre: OracleBaseline,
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
        post.tuple_conflicts,
        pre.tuple_conflicts,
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

/// Fresh-advice telemetry JSON: per-origin attempt/submitted-byte deltas,
/// or JSON null when the snapshots are unavailable (no `bench-internals`).
/// Attempt and submitted-byte counters are CHECKED-subtracted: a decrease
/// is a hard error (never saturated to zero).
#[cfg(feature = "bench-internals")]
pub fn telemetry_json(
    pre: Option<[[u64; 2]; 2]>,
    post: Option<[[u64; 2]; 2]>,
) -> Result<String, String> {
    match (pre, post) {
        (Some(p), Some(q)) => {
            let field = |origin: &str, i: usize, j: usize| -> Result<u64, String> {
                q[i][j].checked_sub(p[i][j]).ok_or_else(|| {
                    format!(
                        "fresh_advice_telemetry: {origin} counter decreased \
                         ({} -> {}) despite checked subtraction",
                        p[i][j], q[i][j]
                    )
                })
            };
            let alloc_attempts = field("alloc attempts", 0, 0)?;
            let alloc_bytes = field("alloc submitted_bytes", 0, 1)?;
            let realloc_attempts = field("realloc_move attempts", 1, 0)?;
            let realloc_bytes = field("realloc_move submitted_bytes", 1, 1)?;
            Ok(format!(
                r#"{{"alloc":{{"attempts":{},"submitted_bytes":{}}},"realloc_move":{{"attempts":{},"submitted_bytes":{}}}}}"#,
                alloc_attempts, alloc_bytes, realloc_attempts, realloc_bytes
            ))
        }
        _ => Ok("null".to_string()),
    }
}

#[cfg(not(feature = "bench-internals"))]
pub fn telemetry_json(
    _pre: Option<[[u64; 2]; 2]>,
    _post: Option<[[u64; 2]; 2]>,
) -> Result<String, String> {
    Ok("null".to_string())
}
