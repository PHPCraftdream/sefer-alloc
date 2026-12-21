//! P610 lean-arm stack: `sefer_lean_pool` and `sefer_lean_large` (design
//! `docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_DESIGN.md` SS4.1 arms 2-3).
//!
//! Both arms are CONSTANT configurations of the EXISTING memory-return engine,
//! built through the public `SeferAlloc::with_config` surface (the P381
//! `sefer_cache*` pattern in `arm.rs`) — no allocator, default, feature or
//! Cargo.toml change anywhere:
//! - `sefer_lean_pool` (design SS4.1 arm 2): the default Large config plus a
//!   `SmallSegmentPoolConfig` whose adaptive retention ceiling is pinned to
//!   4 segments / 16 MiB per heap (`adaptive_pool_segments(4)` /
//!   `adaptive_pool_byte_cap(16 << 20)`, `small_segment_pool_config.rs`),
//!   with the same 4 segments / 16 MiB baseline pool as the `sefer` arm.
//!   Unlike the baseline chain, the pin ignores `WJ_SMALL_POOL_ADAPTIVE_OFF`:
//!   the lean arm IS the pinned 4/16 MiB ceiling by definition.
//! - `sefer_lean_large` (design SS4.1 arm 3): the EXACT baseline `sefer`
//!   cache/pool chain (the `CACHE_BASE_CONFIG` pattern, including the
//!   `WJ_SMALL_POOL_ADAPTIVE_OFF` pin) plus ONLY
//!   `budget_bytes(64 MiB) = headroom_bytes(64 MiB)` — the P381 recipe
//!   (`README.md:298-305`).
//!
//! Availability conjunction: `all(internals, bench-internals,
//! alloc-decommit, not(numa-aware))` — exactly the features the design SS4.3
//! R26-4/R30-8 readbacks need (`dbg_current_pool_cap` /
//! `dbg_current_adaptive_pool_ceiling` /
//! `dbg_current_large_cache_runtime_config` are gated
//! `internals + bench-internals [+ small-pool-adaptive] + alloc-decommit`).
//! Under any other combination `select_arm` exits 2 BEFORE the workload and
//! before any JSON (the idle/P601 fail-closed pattern).
//!
//! Oracle evidence emitted per lean arm (root key `p610_stack`):
//! - R26-4 config evidence: the REQUESTED constants (the same objects the
//!   statics are built from — single source of truth), the RESOLVED read-back
//!   from the allocator's own diagnostic surface (pool cap + adaptive
//!   ceiling for the pool arm; saved/effective budget + headroom for the
//!   large arm), and a `config_conflicts_total()` delta == 0. Process/thread
//!   identity boundary: the judge runs ONE scenario per process on the main
//!   thread only; first-config-wins binds the single thread's heap to THIS
//!   arm's config, so the read-backs below describe exactly the arm's own
//!   heap.
//! - R30-8 mechanism evidence: process-wide `dbg_segments_reserved_total` /
//!   `dbg_segments_released_total` deltas, the P381 large-cache hit counter
//!   delta, and the small-pool reuse counter delta. Fail-closed activation
//!   gate (BEFORE any JSON, the P601 precedent): `sefer_lean_large` must
//!   show at least one confirmed large-cache hit in the `large` / `wild`
//!   scenarios (the cache path activated; `phase` may legitimately be
//!   cache-quiet and is deliberately not gated). `sefer_lean_pool` proves
//!   the REDUCED-retention configuration by read-back (ceiling 4 vs the
//!   baseline 32): a resolved ceiling of 32 on a lean row is a config
//!   violation, not a measurement.

use super::Arm;

/// Single export of the P610 module: namespace for the two lean arms.
pub(super) struct P610;

const P610_AVAILABLE: bool = cfg!(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
));

impl P610 {
    /// Fail-closed availability gate consumed by `arm::select_arm`.
    pub(super) const AVAILABLE: bool = P610_AVAILABLE;

    /// The lean-pool arm's EXACT requested config (design SS4.1 arm 2). The
    /// adaptive ceiling is pinned to 4 segments / 16 MiB REGARDLESS of
    /// `WJ_SMALL_POOL_ADAPTIVE_OFF` — see the module docs.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
        feature = "small-pool-adaptive"
    ))]
    const LEAN_POOL_CONFIG: sefer_alloc::LargeCacheConfig =
        sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
            sefer_alloc::SmallSegmentPoolConfig::new()
                .pool_segments(4)
                .pool_byte_cap(4 << 22)
                .adaptive_pool_segments(4)
                .adaptive_pool_byte_cap(16 << 20),
        );
    /// Without `small-pool-adaptive` the adaptive setters do not exist and
    /// the resolved retention IS the 4 segments / 16 MiB baseline pool, so
    /// the lean-pool request collapses to the plain baseline pool.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
        not(feature = "small-pool-adaptive")
    ))]
    const LEAN_POOL_CONFIG: sefer_alloc::LargeCacheConfig =
        sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
            sefer_alloc::SmallSegmentPoolConfig::new()
                .pool_segments(4)
                .pool_byte_cap(4 << 22),
        );

    /// The baseline `sefer` cache/pool chain (the `arm.rs::CACHE_BASE_CONFIG`
    /// pattern; duplicated because that const is `internals`-gated only and
    /// this arm additionally needs `bench-internals`), plus ONLY the
    /// 64 MiB budget/headroom pair (design SS4.1 arm 3, the P381 recipe).
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
        feature = "small-pool-adaptive"
    ))]
    const LEAN_LARGE_CONFIG: sefer_alloc::LargeCacheConfig =
        match option_env!("WJ_SMALL_POOL_ADAPTIVE_OFF") {
            Some(_) => sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
                .pool(
                    sefer_alloc::SmallSegmentPoolConfig::new()
                        .pool_segments(4)
                        .pool_byte_cap(4 << 22)
                        .adaptive_pool_segments(4)
                        .adaptive_pool_byte_cap(4 << 22),
                ),
            None => sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
                .pool(
                    sefer_alloc::SmallSegmentPoolConfig::new()
                        .pool_segments(4)
                        .pool_byte_cap(4 << 22)
                        .adaptive_pool_segments(32)
                        .adaptive_pool_byte_cap(32 << 22),
                ),
        }
        .budget_bytes(64 << 20)
        .headroom_bytes(64 << 20);
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
        not(feature = "small-pool-adaptive")
    ))]
    const LEAN_LARGE_CONFIG: sefer_alloc::LargeCacheConfig =
        sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .budget_bytes(64 << 20)
            .headroom_bytes(64 << 20);

    /// The EXACT config a lean arm requests, for the requested/readback JSON
    /// (never a hardcoded duplicate).
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(super) fn requested_config(arm: Arm) -> &'static sefer_alloc::LargeCacheConfig {
        match arm {
            Arm::SeferLeanPool => &Self::LEAN_POOL_CONFIG,
            Arm::SeferLeanLarge => &Self::LEAN_LARGE_CONFIG,
            _ => unreachable!("not a P610 arm"),
        }
    }
}

/// P610 arm statics: constant configurations through the public
/// `SeferAlloc::with_config` surface (the P381 cache-arm pattern).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_LEAN_POOL: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(P610::LEAN_POOL_CONFIG);
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_LEAN_LARGE: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(P610::LEAN_LARGE_CONFIG);

/// Static allocator for the two P610 arms (dispatch + diagnostics reuse).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) fn allocator(arm: Arm) -> &'static sefer_alloc::SeferAlloc {
    match arm {
        Arm::SeferLeanPool => &SEFER_LEAN_POOL,
        Arm::SeferLeanLarge => &SEFER_LEAN_LARGE,
        _ => unreachable!("not a P610 arm"),
    }
}

/// Pure enum predicate (always compiled; no allocator access).
pub(super) fn is_p610(arm: Arm) -> bool {
    matches!(arm, Arm::SeferLeanPool | Arm::SeferLeanLarge)
}

/// Pre-timer counter baselines, all PROCESS-WIDE and taken before the first
/// allocator call of the run (the caller invokes `begin` next to
/// `p600_stack::begin`, before the timer starts). The recorded assumption is
/// the same one `diag.rs::Pre::snapshot` makes: one fresh process per record
/// and no Sefer allocation before this snapshot, so the P381 hit baseline is
/// an exact hard zero.
/// Pre-timer baselines; the struct exists in every build (unit in
/// unavailable rows) so `begin`/`finish` signatures stay stable.
#[allow(dead_code)]
pub(super) struct Pre {
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    conflicts_before: u64,
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    reserves_before: u64,
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    releases_before: u64,
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    hits_before: u64,
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    reuses_before: u64,
}

pub(super) fn begin(arm: Arm) -> Option<Pre> {
    if !P610_AVAILABLE || !is_p610(arm) {
        return None;
    }
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    {
        Some(Pre {
            conflicts_before: sefer_alloc::registry::config_conflicts_total(),
            reserves_before: sefer_alloc::AllocCore::dbg_segments_reserved_total(),
            releases_before: sefer_alloc::AllocCore::dbg_segments_released_total(),
            hits_before: sefer_alloc::AllocCore::dbg_p381_large_cache_hits(),
            reuses_before: allocator(arm).dbg_current_small_pool_reuses(),
        })
    }
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    )))]
    {
        None
    }
}

/// Post-timer fail-closed oracles + JSON. Never called inside the timed
/// region (the caller invokes it next to `p600_stack::finish`).
pub(super) fn finish(scenario: &str, arm: Arm, pre: Option<Pre>) -> String {
    if !P610_AVAILABLE || !is_p610(arm) {
        return String::new();
    }
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    )))]
    {
        let _ = (scenario, pre);
        String::new()
    }
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    finish_p610(
        scenario,
        arm,
        pre.unwrap_or_else(|| super::thp_die("P610 missing pre-timer baseline")),
    )
}

/// The design SS4.1 arm-3 constants, restated here so a constant drift is a
/// judge failure, not a silent pass (same resolve-from-config discipline as
/// `diag.rs`: the values are read from the allocator's RESOLVED surface and
/// compared against the design's preregistered figures).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
const DESIGN_LEAN_BUDGET_BYTES: usize = 64 << 20;
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
const DESIGN_LEAN_HEADROOM_BYTES: usize = 64 << 20;
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
const DESIGN_LEAN_POOL_SEGMENTS: usize = 4;

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
fn finish_p610(scenario: &str, arm: Arm, pre: Pre) -> String {
    let name = match arm {
        Arm::SeferLeanPool => "sefer_lean_pool",
        Arm::SeferLeanLarge => "sefer_lean_large",
        _ => unreachable!("not a P610 arm"),
    };
    let allocator = allocator(arm);
    let conflicts_delta = sefer_alloc::registry::config_conflicts_total()
        .checked_sub(pre.conflicts_before)
        .unwrap_or_else(|| super::thp_die("P610: config_conflicts_total decreased"));
    if conflicts_delta != 0 {
        super::thp_die(&format!(
            "P610: nonzero config_conflicts_total delta {conflicts_delta}"
        ));
    }
    let seg_reserved_delta =
        sefer_alloc::AllocCore::dbg_segments_reserved_total().saturating_sub(pre.reserves_before);
    let seg_released_delta =
        sefer_alloc::AllocCore::dbg_segments_released_total().saturating_sub(pre.releases_before);
    let hits_delta = sefer_alloc::AllocCore::dbg_p381_large_cache_hits()
        .checked_sub(pre.hits_before)
        .unwrap_or_else(|| super::thp_die("P610: P381 large-cache hits decreased"));
    let reuses_delta = allocator
        .dbg_current_small_pool_reuses()
        .saturating_sub(pre.reuses_before);
    let resolved_json = match arm {
        Arm::SeferLeanPool => {
            // R26-4: passive post-timer read-backs (never bind; the workload
            // already bound the thread's heap to THIS arm's config).
            let cap = allocator.dbg_current_pool_cap();
            if cap == 0 {
                super::thp_die("P610 lean_pool: workload did not bind an owned Sefer heap");
            }
            if cap != DESIGN_LEAN_POOL_SEGMENTS {
                super::thp_die(&format!(
                    "P610 lean_pool: resolved pool cap {cap} != {DESIGN_LEAN_POOL_SEGMENTS}"
                ));
            }
            #[cfg(feature = "small-pool-adaptive")]
            {
                let ceiling = allocator.dbg_current_adaptive_pool_ceiling();
                if ceiling != DESIGN_LEAN_POOL_SEGMENTS {
                    super::thp_die(&format!(
                        "P610 lean_pool: resolved adaptive pool ceiling {ceiling} != {DESIGN_LEAN_POOL_SEGMENTS}"
                    ));
                }
                format!(
                    r#"{{"pool_cap_segments":{cap},"adaptive_pool_ceiling_segments":{ceiling}}}"#
                )
            }
            #[cfg(not(feature = "small-pool-adaptive"))]
            {
                let _ = DESIGN_LEAN_POOL_SEGMENTS;
                format!(r#"{{"pool_cap_segments":{cap}}}"#)
            }
        }
        Arm::SeferLeanLarge => {
            let cfg = allocator
                .dbg_current_large_cache_runtime_config()
                .unwrap_or_else(|| {
                    super::thp_die("P610 lean_large: workload did not bind an owned Sefer heap")
                });
            if cfg.saved_budget != Some(DESIGN_LEAN_BUDGET_BYTES) {
                super::thp_die(&format!(
                    "P610 lean_large: resolved saved_budget {:?} != {:?}",
                    cfg.saved_budget,
                    Some(DESIGN_LEAN_BUDGET_BYTES)
                ));
            }
            if cfg.headroom_bytes != DESIGN_LEAN_HEADROOM_BYTES {
                super::thp_die(&format!(
                    "P610 lean_large: resolved headroom {} != {DESIGN_LEAN_HEADROOM_BYTES}",
                    cfg.headroom_bytes
                ));
            }
            // R30-8 activation oracle (P601 precedent): a lean arm whose
            // counters are indistinguishable from the default arm proves
            // nothing; in the cache-exercising scenarios at least one
            // confirmed hit is required. `phase` may legitimately be
            // cache-quiet and is deliberately not gated.
            if matches!(scenario, "large" | "wild") && hits_delta == 0 {
                super::thp_die(&format!(
                    "P610: zero P381 large-cache hits on {name} in scenario {scenario} (cache path did not activate)"
                ));
            }
            format!(
                r#"{{"saved_budget_bytes":{},"effective_budget_bytes":{},"headroom_bytes":{}}}"#,
                cfg.saved_budget
                    .map_or_else(|| "null".to_owned(), |n| n.to_string(),),
                cfg.effective_budget
                    .map_or_else(|| "null".to_owned(), |n| n.to_string(),),
                cfg.headroom_bytes
            )
        }
        _ => unreachable!("not a P610 arm"),
    };
    let requested = P610::requested_config(arm);
    // The REQUESTED halves of the two arms are design constants; publish them
    // from the config object's RESOLVER so a resolver-default change is
    // caught here instead of silently passing (same discipline as diag.rs).
    let requested_json = match arm {
        Arm::SeferLeanPool => {
            let pool = requested.resolved_pool();
            format!(
                r#"{{"pool_segments":{},"pool_byte_cap_bytes":{},"adaptive_pool_segments":{},"adaptive_pool_byte_cap_bytes":{}}}"#,
                pool.resolved_pool_segments(),
                pool.resolved_pool_byte_cap(),
                pool.resolved_adaptive_pool_segments(),
                pool.resolved_adaptive_pool_byte_cap(),
            )
        }
        Arm::SeferLeanLarge => format!(
            r#"{{"budget_bytes":{},"headroom_bytes":{}}}"#,
            DESIGN_LEAN_BUDGET_BYTES, DESIGN_LEAN_HEADROOM_BYTES
        ),
        _ => unreachable!("not a P610 arm"),
    };
    format!(
        concat!(
            r#","p610_stack":{{"arm":"{n}","#,
            r#""requested":{req},"resolved":{res},"#,
            r#""config_conflicts_delta":{conf},"p381_large_cache_hits_delta":{hits},"#,
            r#""seg_reserved_delta":{sr},"seg_released_delta":{srel},"small_pool_reuses_delta":{reuse}}}"#,
        ),
        n = name,
        req = requested_json,
        res = resolved_json,
        conf = conflicts_delta,
        hits = hits_delta,
        sr = seg_reserved_delta,
        srel = seg_released_delta,
        reuse = reuses_delta,
    )
}
