//! P315 `sefer-thp` arm — THP configuration publication/verification for the
//! P313 fault probe (`internals`-gated; the check command always runs with
//! `internals`). The requested config is
//! `LargeCacheConfig::new().huge_page_mode(LargeThpMode::Always)
//! .huge_page_block_min_bytes(1 << 20)`; this module snapshots the THP
//! runtime counters BEFORE the common out-of-timer validation block (whose
//! per-cell validation allocation — 1 MiB alloc_zeroed for zero cells,
//! 64 -> 72 realloc for realloc cells — materializes the heap and publishes
//! the config; no dedicated preflight allocation is made), then after the
//! measured run reads back the resolved + live tuples and the counter
//! deltas — all OUTSIDE any timed region — and fails (returns Err) on any
//! mismatches or nonzero conflict delta. JSON stays one-line.
//!
//! ## Feature availability (CI --all-features correctness)
//!
//! Every API used here is conditionally available in sefer-policy:
//! `LargeCacheConfig::dbg_resolved_thp_tuple` is `#[cfg(feature = "internals")]`
//! (`crates/core/sefer-policy/src/large_cache_config.rs`), and the
//! `large_thp_runtime::{ThpRuntime, ...}` module + `ThpRuntime` re-export are
//! `#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]`
//! (`crates/core/sefer-policy/src/policy/large_thp_runtime/mod.rs`). This
//! file is therefore only COMPILED into the example under the precise
//! conjunction `all(internals, alloc-decommit, not(numa-aware))` — enforced
//! by the `#[cfg]` on the `mod thp;` declaration in
//! `examples/p313_fault_probe.rs`. Under any other feature combination the
//! module does not exist and the `sefer-thp` arm dies explicitly before any
//! common validation work (`die("arm sefer-thp requires alloc-decommit and
//! not numa-aware")`, exit 2); the fallback JSON emits `"thp_config":null`.
//!
//! `thp_config` schema (exact, per the P315 driver/reducer contract):
//! `{requested, resolved, process, config_conflicts_delta,
//! tuple_conflicts_delta, advised_bytes_delta, charged_bytes_delta}` where
//! each of requested/resolved/process is the full tuple object
//! `{mode, min_bytes, budget_bytes, gradient}`. Only configuration data is
//! serialized (Debug renders of the public config types) — no secrets.

use sefer_alloc::alloc_core::policy::large_thp_runtime::{
    ThpExtent, ThpOrigins, ThpRuntime, ThpTuple,
};
use sefer_alloc::registry::config_conflicts_total;
use sefer_alloc::{LargeCacheConfig, LargeThpGradient, LargeThpMode};

/// Requested THP tuple values for the `sefer-thp` arm (P315).
pub const REQUESTED_MODE: LargeThpMode = LargeThpMode::Always;
/// 1 MiB — every fresh Large block in the probe workload is eligible.
pub const REQUESTED_MIN_BYTES: usize = 1 << 20;
/// 0 — no fresh-path budget is requested for the probe arm.
pub const REQUESTED_BUDGET_BYTES: usize = 0;
/// The preset gradient parameter set the probe arm expects (default).
pub const REQUESTED_GRADIENT: LargeThpGradient = LargeThpGradient::CAUTIOUS;

/// Counter baselines taken BEFORE the shared out-of-timer validation block.
#[derive(Clone, Copy)]
pub struct ThpBaseline {
    pub registry_config_conflicts: u64,
    pub thp_tuple_conflicts: u64,
    pub advised_bytes_total: u64,
    pub charged_bytes_total: u64,
}

/// Snapshot the process-wide THP counters (pre-validation baseline).
pub fn baseline() -> ThpBaseline {
    ThpBaseline {
        registry_config_conflicts: config_conflicts_total(),
        thp_tuple_conflicts: ThpRuntime::conflicts(),
        advised_bytes_total: ThpRuntime::advised_bytes_total(),
        charged_bytes_total: ThpRuntime::charged_total(),
    }
}

/// One full THP tuple as a compact one-line JSON object body: exactly
/// `mode` (Debug string), `min_bytes`, `budget_bytes`, `gradient`
/// (Debug string of the public gradient parameter set — config data only).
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

/// Post-run verification + `thp_config` JSON string. Fails (Err) when the
/// resolved tuple, the runtime read-back tuple (`ThpRuntime::current()`),
/// or either conflict delta disagrees with the requested config — the FULL
/// tuple (mode, min_bytes, budget_bytes, gradient) is compared, not just
/// mode/min_bytes. All deltas use checked subtraction. Called strictly
/// OUTSIDE the timed region (after `emit`'s inputs are otherwise final).
pub fn verify_and_json(config: &LargeCacheConfig, pre: ThpBaseline) -> Result<String, String> {
    let requested = {
        let mut thp = ThpTuple::DEFAULT;
        thp.mode = REQUESTED_MODE;
        thp.min_bytes = REQUESTED_MIN_BYTES;
        thp.budget_bytes = REQUESTED_BUDGET_BYTES;
        thp.gradient = REQUESTED_GRADIENT;
        thp.extent = ThpExtent::PayloadPrefix;
        thp.origins = ThpOrigins::Both;
        thp.huge_page_realloc_min_bytes = None;
        thp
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
