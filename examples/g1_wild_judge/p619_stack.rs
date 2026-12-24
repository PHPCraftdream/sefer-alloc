//! P619 measurement-slot stack: `sefer_decommit_on` (the candidate), with
//! the off-arm `sefer`, the relabelled control anchor `sefer_control` and
//! the reused P613 boundary arm `sefer_cache_off` (design
//! `docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_FLAG_DESIGN.md` §3).
//!
//! Every arm is a CONSTANT configuration of the EXISTING retention engine,
//! built through the public `SeferAlloc::with_config` surface (the
//! P610/P613 pattern) — no allocator, default, feature or Cargo.toml
//! change:
//! - `sefer_decommit_on`: the baseline `sefer` cache/pool chain (the
//!   `p613_stack::P613::BASE_CONFIG` pattern, `WJ_SMALL_POOL_ADAPTIVE_OFF`
//!   pins preserved) plus ONLY `.decommit_cached_payload(true)`.
//! - `sefer`: the EXISTING `sefer` static/config itself (the off-arm).
//! - `sefer_control`: `sefer`, relabelled — the P607/P615 control-anchor
//!   idiom; `arm::select_arm` maps the label to `Arm::Sefer`, so the
//!   allocator, config and every path are the EXACT `sefer` ones (the
//!   judge prints the CLI arm label into the record's `arm` field).
//! - `sefer_cache_off`: the EXISTING P613 boundary arm itself
//!   (`p613_stack::P613::requested_config`/`allocator`, untouched) — a
//!   within-run boundary block, never a re-run conclusion.
//!
//! Availability conjunction: `all(internals, bench-internals,
//! alloc-decommit, not(numa-aware))` — the same preregistered build
//! deviation as P610/P613. Under any other combination `select_arm` exits 2
//! BEFORE the workload and before any JSON, and `begin`/`finish` return
//! empty so every other arm's JSON stays byte-identical.
//!
//! Oracle evidence per P619 arm (root key `p619_stack`, appended ONLY for
//! `sefer` / `sefer_control` / `sefer_decommit_on` / `sefer_cache_off`
//! records; empty suffix on every other arm):
//! - R26-4 (config): the REQUESTED `decommit_cached_payload` flag read from
//!   the same config object the arm's static passes to the allocator (single
//!   source of truth — for `sefer_decommit_on` it is the ON config, for the
//!   off arms the baseline/off config), the RESOLVED flag from
//!   `dbg_current_large_cache_runtime_config().decommit_cached_payload`, and
//!   a `config_conflicts_total()` delta == 0. Process/thread identity
//!   boundary: the judge runs ONE scenario per process on the main thread
//!   only (subprocess-isolated arm statics, one process per record), so
//!   first-config-wins binds the single thread's heap to THIS arm's config
//!   and the passive post-timer read-backs describe exactly the arm's own
//!   heap.
//! - R30-8 (mechanism): the `LARGE_PAYLOAD_DECOMMITS` delta via
//!   `SeferAlloc::dbg_large_payload_decommit_count` and the
//!   `P381_LARGE_CACHE_HITS` delta via `AllocCore::dbg_p381_large_cache_hits`
//!   over `[begin, finish)`, plus segment reserve/release deltas. Fail-closed
//!   BEFORE any JSON: an ON arm with zero decommits in `large`/`wild`/`phase`
//!   on a platform where `Reservation::decommit_reclaims_and_zeroes()` is
//!   true (or nonzero decommits in `growmix`/`regrow`/`grow1k`, which have no
//!   Large deposits), an ON arm without a single confirmed large-cache hit in
//!   `large`/`wild` (the hit-side re-fault cost would never be exercised),
//!   or ANY decommit on an OFF arm (`sefer`/`sefer_control`/
//!   `sefer_cache_off`) dies with exit code 2. On a query-false platform the
//!   ON arm's counter legitimately stays 0 and is asserted 0.
//! - All reads happen strictly AFTER the timer (the `finish` contract);
//!   `begin` only snapshots process-wide counter baselines before the first
//!   allocator call.

use super::Arm;

/// Single export of the P619 module: namespace for the P619 arms.
pub(super) struct P619;

const P619_AVAILABLE: bool = cfg!(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
));

/// `sefer_decommit_on` static: the ON config through the public
/// `SeferAlloc::with_config` surface (the P610/P613 pattern).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_DECOMMIT_ON: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(P619::DECOMMIT_ON_CONFIG);

impl P619 {
    /// Fail-closed availability gate consumed by `arm::select_arm`.
    pub(super) const AVAILABLE: bool = P619_AVAILABLE;

    /// The baseline `sefer` cache/pool chain (the `p613_stack` `BASE_CONFIG`
    /// pattern; duplicated because that const is private and this module
    /// additionally needs the ON config layered on top of it).
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
        feature = "small-pool-adaptive"
    ))]
    const BASELINE_CONFIG: sefer_alloc::LargeCacheConfig =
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
    const BASELINE_CONFIG: sefer_alloc::LargeCacheConfig =
        sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep);

    /// `sefer_decommit_on` (design §3.1 arm 3): the baseline chain plus ONLY
    /// `CachedPayloadDecommit::Release`.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    const DECOMMIT_ON_CONFIG: sefer_alloc::LargeCacheConfig =
        sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Release);

    /// The EXACT config a P619 arm requests, for the requested/readback JSON
    /// (never a hardcoded duplicate). `sefer_cache_off` reads the existing
    /// P613 constant through the untouched P613 module.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(super) fn requested_config(arm: Arm) -> &'static sefer_alloc::LargeCacheConfig {
        match arm {
            Arm::SeferDecommitOn => &Self::DECOMMIT_ON_CONFIG,
            Arm::Sefer => &Self::BASELINE_CONFIG,
            Arm::SeferCacheOff => super::p613_stack::P613::requested_config(arm),
            _ => unreachable!("not a P619 arm"),
        }
    }
}

/// Static allocator for the P619 arms (diagnostics + the ON-arm dispatch).
/// `sefer` and `sefer_cache_off` delegate to their existing statics — this
/// module neither duplicates nor modifies their definitions.
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) fn allocator(arm: Arm) -> &'static sefer_alloc::SeferAlloc {
    match arm {
        Arm::SeferDecommitOn => &SEFER_DECOMMIT_ON,
        Arm::Sefer => &super::SEFER,
        Arm::SeferCacheOff => super::p613_stack::allocator(arm),
        _ => unreachable!("not a P619 arm"),
    }
}

/// Pure enum predicate (always compiled; no allocator access).
pub(super) fn is_p619(arm: Arm) -> bool {
    matches!(arm, Arm::Sefer | Arm::SeferDecommitOn | Arm::SeferCacheOff)
}

/// Pre-timer counter baselines (the `p610_stack`/`p613_stack` shape; the
/// struct exists in every build so `begin`/`finish` signatures stay stable).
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
    decommits_before: u64,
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
    reserves_before: u64,
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    releases_before: u64,
}

pub(super) fn begin(arm: Arm) -> Option<Pre> {
    if !P619_AVAILABLE || !is_p619(arm) {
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
            decommits_before: sefer_alloc::SeferAlloc::dbg_large_payload_decommit_count(),
            hits_before: sefer_alloc::AllocCore::dbg_p381_large_cache_hits(),
            reserves_before: sefer_alloc::AllocCore::dbg_segments_reserved_total(),
            releases_before: sefer_alloc::AllocCore::dbg_segments_released_total(),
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
/// region (the caller invokes it next to `p613_stack::finish`).
pub(super) fn finish(scenario: &str, arm: Arm, pre: Option<Pre>) -> String {
    if !P619_AVAILABLE || !is_p619(arm) {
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
    finish_p619(
        scenario,
        arm,
        pre.unwrap_or_else(|| super::thp_die("P619 missing pre-timer baseline")),
    )
}

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
fn finish_p619(scenario: &str, arm: Arm, pre: Pre) -> String {
    let name = match arm {
        Arm::Sefer => "sefer",
        Arm::SeferDecommitOn => "sefer_decommit_on",
        Arm::SeferCacheOff => "sefer_cache_off",
        _ => unreachable!("not a P619 arm"),
    };
    let allocator = allocator(arm);
    let conflicts_delta = sefer_alloc::registry::config_conflicts_total()
        .checked_sub(pre.conflicts_before)
        .unwrap_or_else(|| super::thp_die("P619: config_conflicts_total decreased"));
    if conflicts_delta != 0 {
        super::thp_die(&format!(
            "P619: nonzero config_conflicts_total delta {conflicts_delta}"
        ));
    }
    let seg_reserved_delta =
        sefer_alloc::AllocCore::dbg_segments_reserved_total().saturating_sub(pre.reserves_before);
    let seg_released_delta =
        sefer_alloc::AllocCore::dbg_segments_released_total().saturating_sub(pre.releases_before);
    let hits_delta = sefer_alloc::AllocCore::dbg_p381_large_cache_hits()
        .checked_sub(pre.hits_before)
        .unwrap_or_else(|| super::thp_die("P619: P381 large-cache hits decreased"));
    let decommits_delta = sefer_alloc::SeferAlloc::dbg_large_payload_decommit_count()
        .checked_sub(pre.decommits_before)
        .unwrap_or_else(|| super::thp_die("P619: LARGE_PAYLOAD_DECOMMITS decreased"));
    // R26-4: passive post-timer read-back (never binds; the workload already
    // bound the thread's heap to THIS arm's config).
    let cfg = allocator
        .dbg_current_large_cache_runtime_config()
        .unwrap_or_else(|| {
            super::thp_die(&format!(
                "P619 {name}: workload did not bind an owned Sefer heap"
            ))
        });
    let requested = P619::requested_config(arm);
    let requested_flag = requested.resolved_decommit_cached_payload();
    let expect_flag = matches!(arm, Arm::SeferDecommitOn);
    if requested_flag != expect_flag {
        super::thp_die(&format!(
            "P619 {name}: requested decommit_cached_payload {requested_flag} != design {expect_flag}"
        ));
    }
    if cfg.decommit_cached_payload != requested_flag {
        super::thp_die(&format!(
            "P619 {name}: RESOLVED decommit_cached_payload {} != REQUESTED {requested_flag} (R26-4)",
            cfg.decommit_cached_payload
        ));
    }
    // R30-8: path-activation oracle, fail-closed BEFORE any JSON.
    let platform = aligned_vmem::Reservation::decommit_reclaims_and_zeroes();
    if expect_flag {
        if platform {
            if matches!(scenario, "large" | "wild" | "phase") && decommits_delta == 0 {
                super::thp_die(&format!(
                    "P619 {name}: zero LARGE_PAYLOAD_DECOMMITS in scenario {scenario} (R30-8: the deposit decommit never activated)"
                ));
            }
            if matches!(scenario, "growmix" | "regrow" | "grow1k") && decommits_delta != 0 {
                super::thp_die(&format!(
                    "P619 {name}: {decommits_delta} LARGE_PAYLOAD_DECOMMITS in scenario {scenario} (no Large deposits exist there)"
                ));
            }
        } else if decommits_delta != 0 {
            super::thp_die(&format!(
                "P619 {name}: {decommits_delta} LARGE_PAYLOAD_DECOMMITS on a platform where the query is false"
            ));
        }
        if matches!(scenario, "large" | "wild") && hits_delta == 0 {
            super::thp_die(&format!(
                "P619 {name}: zero P381 large-cache hits in scenario {scenario} (the hit-side re-fault cost was never exercised)"
            ));
        }
    } else if decommits_delta != 0 {
        super::thp_die(&format!(
            "P619 {name}: {decommits_delta} LARGE_PAYLOAD_DECOMMITS on an OFF arm (R30-8 inverse)"
        ));
    }
    let budget_json =
        |budget: Option<usize>| budget.map_or_else(|| "null".to_owned(), |n| n.to_string());
    format!(
        concat!(
            r#","p619_stack":{{"arm":"{n}","#,
            r#""requested":{{"decommit_cached_payload":{req}}},"#,
            r#""resolved":{{"decommit_cached_payload":{res},"saved_budget_bytes":{sb},"headroom_bytes":{hb},"cached_used_bytes":{cu}}},"#,
            r#""decommit_platform_reclaims_and_zeroes":{plat},"#,
            r#""config_conflicts_delta":{conf},"large_payload_decommits_delta":{dec},"#,
            r#""p381_large_cache_hits_delta":{hits},"seg_reserved_delta":{sr},"seg_released_delta":{srel}}}"#,
        ),
        n = name,
        req = requested_flag,
        res = cfg.decommit_cached_payload,
        sb = budget_json(cfg.saved_budget),
        hb = cfg.headroom_bytes,
        cu = cfg.cached_used,
        plat = platform,
        conf = conflicts_delta,
        dec = decommits_delta,
        hits = hits_delta,
        sr = seg_reserved_delta,
        srel = seg_released_delta,
    )
}
