//! P613 boundary-arm stack: `sefer_cache_off`, `sefer_pool_off` and
//! `sefer_floor` (design
//! `docs/perf/P613_PEAK_RSS_RETENTION_SHARE_DESIGN.md` SS2.1).
//!
//! All three arms are CONSTANT configurations of the EXISTING retention
//! engine, built through the public `SeferAlloc::with_config` surface (the
//! P610/P381 pattern) — no allocator, default, feature or Cargo.toml change:
//! - `sefer_cache_off`: the EXACT baseline `sefer` cache/pool chain (the
//!   `CACHE_BASE_CONFIG` pattern, `WJ_SMALL_POOL_ADAPTIVE_OFF` pins
//!   preserved) plus ONLY `.budget_bytes(0)`. `Some(0)` is a stored,
//!   least-surprising finite ceiling meaning "cache nothing": every Large
//!   deposit immediately fails the budget check and is released to the OS
//!   (`crates/core/sefer-policy/src/large_cache_config.rs`,
//!   `budget_bytes` doc). UPPER bound of the memory win of flag SS3.7.1 and
//!   of the time cost (it also destroys slot reuse).
//! - `sefer_pool_off`: the baseline chain with ONLY the pool disabled:
//!   `SmallSegmentPoolConfig::new().pool_segments(0).pool_byte_cap(0)`.
//!   Either baseline knob resolving to zero disables the pool ENTIRELY,
//!   adaptively included (the adaptive hard ceiling "is forced to zero when
//!   EITHER baseline knob resolves to zero",
//!   `crates/core/sefer-policy/src/small_segment_pool_config.rs`).
//! - `sefer_floor`: BOTH off — the retention CEILING arm: whatever remains
//!   above the comparators is the structural residual no retention flag can
//!   return.
//! The two P610 anchor arms (`sefer_lean_pool` / `sefer_lean_large`) ARE the
//! existing P610 arms themselves: their configs, statics and oracles live
//! untouched in `p610_stack.rs` (this module neither duplicates nor modifies
//! their definitions — the anchor blocks enter the grid through the very same
//! P610 dispatch and emit the very same `p610_stack` oracle objects).
//!
//! Availability conjunction: `all(internals, bench-internals,
//! alloc-decommit, not(numa-aware))` — the same preregistered build
//! deviation as P610. Under any other combination `select_arm` exits 2
//! BEFORE the workload and before any JSON.
//!
//! Oracle evidence per boundary arm (root key `p613_stack`, appended to the
//! record ONLY for these arms — every pre-existing record stays
//! byte-identical):
//! - R26-4: requested constants (read from the same config objects the
//!   statics are built from) + RESOLVED read-backs + a
//!   `config_conflicts_total()` delta == 0.
//! - Inverted R30-8 (design SS2.3): the off-arm must PROVE the
//!   reduced-retention behavior, fail-closed BEFORE any JSON:
//!   cache arms (`sefer_cache_off` / `sefer_floor`) — the resolved
//!   `saved_budget == Some(0)`, the post-run `cached_used` gauge == 0
//!   (freed Large is NOT retained) and `dbg_p381_large_cache_hits` delta
//!   == 0 in EVERY scenario; pool arms (`sefer_pool_off` /
//!   `sefer_floor`) — the resolved pool cap == 0 (and, under
//!   `small-pool-adaptive`, the adaptive ceiling == 0) and the
//!   small-pool reuse delta == 0.
//! - Live bytes of the load (design SS2.3): the maximum `Run.live` observed
//!   at the EXISTING `sample_smaps` boundaries (plus one post-timer read)
//!   is published as `live_bytes` on P613 records only. The observation is
//!   gated on the ARM (`is_p613`), so non-P613 arms keep zero new work at
//!   the sampler points (design SS2.3 "no new work inside the timed
//!   region"); P613's own window carries one enum-predicate branch + one
//!   atomic max per sparse sample point, symmetric within the run — the
//!   slot compares only within-run cells, all P613 arms carry the same
//!   instrumentation. VmHWM is continuous while these are sampled points,
//!   so `live_bytes` can UNDERESTIMATE live-at-peak and every retention
//!   share derived from it is an upper bound (design SS4).

use super::Arm;
use std::sync::atomic::{AtomicUsize, Ordering};

/// Single export of the P613 module: namespace for the three boundary arms.
pub(super) struct P613;

const P613_AVAILABLE: bool = cfg!(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
));

/// Maximum `Run.live` observed at the existing sampler boundaries (the
/// sparse `sample_smaps` call sites) plus the post-timer read. Process-wide:
/// the judge runs ONE scenario per process, so process-wide coincides with
/// this run. Zero until the first sample; P613 records fail closed on
/// `live_bytes == 0` (the sampler sites always fire before the peak).
static LIVE_MAX: AtomicUsize = AtomicUsize::new(0);

/// Record the live bytes of the load at one existing sampler boundary.
/// Called from `scenarios.rs::sample_smaps` — an existing, sparse call site
/// (grow/fill peaks, `free_all` live peak, phase boundaries); the atomic
/// max is negligible next to the sampler itself and publishes nothing by
/// itself (only `p613_stack::finish` reads it, on P613 arms only).
pub(super) fn observe_live(v: usize) {
    LIVE_MAX.fetch_max(v, Ordering::Relaxed);
}

impl P613 {
    /// Fail-closed availability gate consumed by `arm::select_arm`.
    pub(super) const AVAILABLE: bool = P613_AVAILABLE;

    /// The baseline `sefer` cache/pool chain (the `arm.rs::CACHE_BASE_CONFIG`
    /// pattern; duplicated because that const is `internals`-gated only and
    /// these arms additionally need `bench-internals`).
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
        feature = "small-pool-adaptive"
    ))]
    const BASE_CONFIG: sefer_alloc::LargeCacheConfig =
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
        };
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
        not(feature = "small-pool-adaptive")
    ))]
    const BASE_CONFIG: sefer_alloc::LargeCacheConfig =
        sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep);

    /// `sefer_cache_off` (design SS2.1): the baseline chain plus ONLY
    /// `.budget_bytes(0)` — the stored `Some(0)` "cache nothing" ceiling.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const CACHE_OFF_CONFIG: sefer_alloc::LargeCacheConfig = Self::BASE_CONFIG.budget_bytes(0);

    /// `sefer_pool_off` (design SS2.1): the baseline chain with ONLY the
    /// small-segment pool disabled (`Some(0)` on BOTH baseline knobs; either
    /// zero disables the pool entirely, adaptively included).
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const POOL_OFF_CONFIG: sefer_alloc::LargeCacheConfig = Self::BASE_CONFIG.pool(
        sefer_alloc::SmallSegmentPoolConfig::new()
            .pool_segments(0)
            .pool_byte_cap(0),
    );

    /// `sefer_floor` (design SS2.1): BOTH off — the retention ceiling.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const FLOOR_CONFIG: sefer_alloc::LargeCacheConfig = Self::BASE_CONFIG.budget_bytes(0).pool(
        sefer_alloc::SmallSegmentPoolConfig::new()
            .pool_segments(0)
            .pool_byte_cap(0),
    );

    /// The EXACT config a boundary arm requests, for the requested/readback
    /// JSON (never a hardcoded duplicate).
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(super) fn requested_config(arm: Arm) -> &'static sefer_alloc::LargeCacheConfig {
        match arm {
            Arm::SeferCacheOff => &Self::CACHE_OFF_CONFIG,
            Arm::SeferPoolOff => &Self::POOL_OFF_CONFIG,
            Arm::SeferFloor => &Self::FLOOR_CONFIG,
            _ => unreachable!("not a P613 arm"),
        }
    }
}

/// Boundary-arm statics: constant configurations through the public
/// `SeferAlloc::with_config` surface (the P610 pattern).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_CACHE_OFF: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(P613::CACHE_OFF_CONFIG);
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_POOL_OFF: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(P613::POOL_OFF_CONFIG);
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_FLOOR: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(P613::FLOOR_CONFIG);

/// Static allocator for the three P613 arms (dispatch + diagnostics reuse).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) fn allocator(arm: Arm) -> &'static sefer_alloc::SeferAlloc {
    match arm {
        Arm::SeferCacheOff => &SEFER_CACHE_OFF,
        Arm::SeferPoolOff => &SEFER_POOL_OFF,
        Arm::SeferFloor => &SEFER_FLOOR,
        _ => unreachable!("not a P613 arm"),
    }
}

/// Pure enum predicate (always compiled; no allocator access).
pub(super) fn is_p613(arm: Arm) -> bool {
    matches!(
        arm,
        Arm::SeferCacheOff | Arm::SeferPoolOff | Arm::SeferFloor
    )
}

/// Pre-timer counter baselines (the `p610_stack` shape; the struct exists in
/// every build so `begin`/`finish` signatures stay stable).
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
    if !P613_AVAILABLE || !is_p613(arm) {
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
/// region (the caller invokes it next to `p610_stack::finish`); `post_live`
/// is the post-timer `Run.live` read folded into the sampled maximum.
pub(super) fn finish(scenario: &str, arm: Arm, post_live: usize, pre: Option<Pre>) -> String {
    if !P613_AVAILABLE || !is_p613(arm) {
        return String::new();
    }
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    )))]
    {
        let _ = (scenario, post_live, pre);
        String::new()
    }
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    {
        finish_p613(
            scenario,
            arm,
            post_live,
            pre.unwrap_or_else(|| super::thp_die("P613 missing pre-timer baseline")),
        )
    }
}

/// Preregistered boundary-arm constants (design SS2.1; frozen before data) —
/// restated so a constant drift is a judge failure, not a silent pass.
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
const DESIGN_OFF: usize = 0;

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
fn finish_p613(scenario: &str, arm: Arm, post_live: usize, pre: Pre) -> String {
    let name = match arm {
        Arm::SeferCacheOff => "sefer_cache_off",
        Arm::SeferPoolOff => "sefer_pool_off",
        Arm::SeferFloor => "sefer_floor",
        _ => unreachable!("not a P613 arm"),
    };
    let allocator = allocator(arm);
    let is_cache_arm = matches!(arm, Arm::SeferCacheOff | Arm::SeferFloor);
    let is_pool_arm = matches!(arm, Arm::SeferPoolOff | Arm::SeferFloor);
    let conflicts_delta = sefer_alloc::registry::config_conflicts_total()
        .checked_sub(pre.conflicts_before)
        .unwrap_or_else(|| super::thp_die("P613: config_conflicts_total decreased"));
    if conflicts_delta != 0 {
        super::thp_die(&format!(
            "P613: nonzero config_conflicts_total delta {conflicts_delta}"
        ));
    }
    let seg_reserved_delta =
        sefer_alloc::AllocCore::dbg_segments_reserved_total().saturating_sub(pre.reserves_before);
    let seg_released_delta =
        sefer_alloc::AllocCore::dbg_segments_released_total().saturating_sub(pre.releases_before);
    let hits_delta = sefer_alloc::AllocCore::dbg_p381_large_cache_hits()
        .checked_sub(pre.hits_before)
        .unwrap_or_else(|| super::thp_die("P613: P381 large-cache hits decreased"));
    let reuses_delta = allocator
        .dbg_current_small_pool_reuses()
        .saturating_sub(pre.reuses_before);
    // Inverted R30-8 (design SS2.3), fail-closed BEFORE any JSON.
    if is_cache_arm {
        let cfg = allocator
            .dbg_current_large_cache_runtime_config()
            .unwrap_or_else(|| {
                super::thp_die("P613 cache-off arm: workload did not bind an owned Sefer heap")
            });
        if cfg.saved_budget != Some(DESIGN_OFF) {
            super::thp_die(&format!(
                "P613 {name}: resolved saved_budget {:?} != Some(0)",
                cfg.saved_budget
            ));
        }
        if cfg.cached_used != 0 {
            super::thp_die(&format!(
                "P613 {name}: freed Large is retained (cached_used {} != 0)",
                cfg.cached_used
            ));
        }
        if hits_delta != 0 {
            super::thp_die(&format!(
                "P613 {name}: {hits_delta} P381 large-cache hits in scenario {scenario} (cache is off; reduced-retention behavior not shown)"
            ));
        }
    }
    if is_pool_arm {
        // POSITIVE bind evidence (the P610 lean_pool precedent): the pool
        // readbacks are zero BOTH for "pool off" and for "no Sefer heap
        // bound", so a bare 0 proves nothing; the SAME-heap
        // `dbg_current_large_cache_runtime_config` readback is Some() only
        // when the workload actually bound an owned Sefer heap (the pool
        // arms keep the cache enabled, so it resolves for them too).
        let bind = allocator
            .dbg_current_large_cache_runtime_config()
            .unwrap_or_else(|| {
                super::thp_die(&format!(
                    "P613 {name}: no bound Sefer heap (pool readbacks of 0 are \
                     not positive bind evidence)"
                ))
            });
        let _ = bind;
        let cap = allocator.dbg_current_pool_cap();
        if cap != DESIGN_OFF {
            super::thp_die(&format!("P613 {name}: resolved pool cap {cap} != 0"));
        }
        if reuses_delta != 0 {
            super::thp_die(&format!(
                "P613 {name}: {reuses_delta} small-pool reuses (pool is off; reduced-retention behavior not shown)"
            ));
        }
        #[cfg(feature = "small-pool-adaptive")]
        {
            let ceiling = allocator.dbg_current_adaptive_pool_ceiling();
            if ceiling != DESIGN_OFF {
                super::thp_die(&format!(
                    "P613 {name}: resolved adaptive pool ceiling {ceiling} != 0"
                ));
            }
        }
    }
    // Live bytes of the load (design SS2.3): the sampled maximum over the
    // EXISTING sampler boundaries plus the post-timer read. Fail-closed on
    // zero: every scenario samples at its live peak before the record.
    let live = LIVE_MAX.load(Ordering::Relaxed).max(post_live);
    if live == 0 {
        super::thp_die("P613: no live-bytes sample was taken at any sampler boundary");
    }
    let requested = P613::requested_config(arm);
    // REQUESTED halves from the config object's RESOLVER (single source of
    // truth; a resolver-default change is caught here).
    let pool = requested.resolved_pool();
    let requested_json = format!(
        r#"{{"budget_bytes":{},"headroom_bytes":{},"pool_segments":{},"pool_byte_cap_bytes":{},"adaptive_pool_segments":{},"adaptive_pool_byte_cap_bytes":{}}}"#,
        requested
            .resolved_budget_bytes()
            .map_or_else(|| "null".to_owned(), |n| n.to_string(),),
        requested.resolved_headroom_bytes(),
        pool.resolved_pool_segments(),
        pool.resolved_pool_byte_cap(),
        pool.resolved_adaptive_pool_segments(),
        pool.resolved_adaptive_pool_byte_cap(),
    );
    // RESOLVED halves: publish per-axis readbacks actually asserted above.
    let resolved_cache = if is_cache_arm || matches!(arm, Arm::SeferPoolOff) {
        let cfg = allocator
            .dbg_current_large_cache_runtime_config()
            .unwrap_or_else(|| super::thp_die("P613: runtime cache config vanished"));
        format!(
            r#"{{"saved_budget_bytes":{},"cached_used_bytes":{},"headroom_bytes":{}}}"#,
            cfg.saved_budget
                .map_or_else(|| "null".to_owned(), |n| n.to_string(),),
            cfg.cached_used,
            cfg.headroom_bytes,
        )
    } else {
        "null".to_owned()
    };
    let resolved_pool = if is_pool_arm {
        let cap = allocator.dbg_current_pool_cap();
        #[cfg(feature = "small-pool-adaptive")]
        let ceiling = allocator.dbg_current_adaptive_pool_ceiling();
        #[cfg(not(feature = "small-pool-adaptive"))]
        let ceiling = 0;
        format!(
            r#"{{"pool_cap_segments":{},"adaptive_pool_ceiling_segments":{}}}"#,
            cap, ceiling,
        )
    } else {
        "null".to_owned()
    };
    format!(
        concat!(
            r#","p613_stack":{{"arm":"{n}","#,
            r#""requested":{req},"resolved_cache":{rc},"resolved_pool":{rp},"#,
            r#""config_conflicts_delta":{conf},"p381_large_cache_hits_delta":{hits},"#,
            r#""seg_reserved_delta":{sr},"seg_released_delta":{srel},"#,
            r#""small_pool_reuses_delta":{reuse},"live_bytes":{live}}}"#,
        ),
        n = name,
        req = requested_json,
        rc = resolved_cache,
        rp = resolved_pool,
        conf = conflicts_delta,
        hits = hits_delta,
        sr = seg_reserved_delta,
        srel = seg_released_delta,
        reuse = reuses_delta,
        live = live,
    )
}
