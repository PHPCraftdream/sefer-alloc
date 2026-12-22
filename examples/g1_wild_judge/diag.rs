//! All per-run pre/post run-window diagnostics; snapshots precede the timer.
//!
//! Timer boundaries are preserved by the caller: every snapshot here is taken
//! BEFORE the first allocator call of the run, and every delta is computed
//! AFTER the caller's `wall_ns` timer stopped — nothing inside this module is
//! ever called inside the timed region.
//!
//! Reported (JSON only; all gated `all(feature = "internals",
//! feature = "bench-internals")` at minimum, matching the existing
//! bench-internals diagnostics):
//!  - `run_seg_reserved_delta` / `run_seg_released_delta`: OS segment
//!    reserve/release counter deltas over the run window (any Sefer arm;
//!    process-wide counters, NOT cache hits, NOT decommit counts).
//!  - `sefer_large_cache_used_pre/post/delta`: the calling thread's large
//!    cache used-bytes GAUGE at the run boundaries — for the baseline `b`
//!    (`sefer`) arm and the three large-cache budget arms only; a gauge, not hit
//!    counts. The PRE value is a deliberate CONSTANT ZERO (see
//!    `Pre::snapshot`): a pre-timer live gauge read could materialize/bind
//!    the calling thread's heap — i.e. part of allocator bootstrap and config
//!    publication — outside the timed window (and only for the gauged
//!    labels, biasing the comparison). The POST gauge after the timer uses
//!    the PASSIVE `dbg_current_large_cache_runtime_config` observer
//!    (`current_for_trim`-resolved, never binds); if the thread has no live
//!    heap the POST value and delta are encoded as JSON `null`, never a
//!    fabricated 0. Assumption recorded
//!    here: the judge runs one fresh process per record/scenario and no Sefer
//!    allocation precedes the PRE snapshot, so the true pre gauge is 0 in
//!    every case. The POST gauge after the timer is still the live read.
//!  - `p381_large_cache_hits_pre/delta`: the #381 large-cache hit counter
//!    as a run delta, for the baseline and cache-budget-configured arms.
//!  - NEW `thp_advised_bytes_delta`: `AllocCore::dbg_thp_advised_bytes_total()`
//!    delta over the run (advice-accepted bytes; gated additionally
//!    `alloc-decommit` + `not(numa-aware)`, that counter's own availability).
//!  - NEW `small_payload_decommit_wrapper_attempts_delta`: process-wide count
//!    of SMALL payload-decommit wrapper calls on the retain path immediately
//!    before `os::decommit_pages` (`SeferAlloc::dbg_small_payload_decommit_count()`).
//!    This is the SMALL wrapper-attempt counter — it is NOT a Large decommit
//!    count and NOT a confirmed OS-syscall count.
//!
//! Deliberately absent: any Large decommit counter. The Large cache has no
//! decommit counter to read; a freed Large mapping either stays committed in
//! the cache or its mapping is released, and nothing here distinguishes or
//! counts those cases. Likewise no per-fault cause is claimed anywhere —
//! faults-by-cause instrumentation does not exist.

use super::arm::Arm;

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]
use super::arm::{SEFER_CACHE1G, SEFER_CACHE2G, SEFER_CACHE512M};
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]
use super::SEFER;

pub(super) fn select_cache_arm(name: &str) -> Option<Arm> {
    if !CACHE_ARMS_AVAILABLE
        && matches!(name, "sefer_cache512m" | "sefer_cache1g" | "sefer_cache2g")
    {
        eprintln!(
            "g1_wild_judge: error: large-cache budget arms require internals + alloc-decommit and (bench-internals or large-dense-levers)"
        );
        std::process::exit(2);
    }
    match name {
        "sefer_cache512m" => Some(Arm::SeferCache512m),
        "sefer_cache1g" => Some(Arm::SeferCache1g),
        "sefer_cache2g" => Some(Arm::SeferCache2g),
        _ => None,
    }
}

// P601: the clean `production internals large-dense-levers` row must be able
// to run the cache arms too, so `large-dense-levers` (which implies
// `alloc-decommit`) joins `bench-internals` in the availability conjunction —
// purely additive: every previously available row stays available.
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    any(feature = "bench-internals", feature = "large-dense-levers")
))]
const CACHE_ARMS_AVAILABLE: bool = true;
#[cfg(not(all(
    feature = "internals",
    feature = "alloc-decommit",
    any(feature = "bench-internals", feature = "large-dense-levers")
)))]
const CACHE_ARMS_AVAILABLE: bool = false;

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]
pub(super) fn large_cache_config_json(arm: Arm, conflicts_before: u64) -> Result<String, String> {
    // RAW requested knobs the judge itself passes per arm. For the baseline
    // `b` (`sefer`) arm both are `None`: the judge sets NO budget or headroom
    // knob there — the 256 MiB below is the allocator's own resolved
    // `large-cache-extended` default, recorded separately as `saved_budget`
    // (and expected as the resolved headroom). Each treatment arm sets both
    // explicitly, so its raw entries are `Some(value)`.
    let (raw_requested_budget, raw_requested_headroom) = match arm {
        Arm::Sefer => (None, None),
        Arm::SeferStackA => (None, None),
        Arm::SeferStackB | Arm::SeferStackC => (Some(2usize << 30), Some(2usize << 30)),
        Arm::SeferCache512m => (Some(512usize << 20), Some(512usize << 20)),
        Arm::SeferCache1g => (Some(1usize << 30), Some(1usize << 30)),
        Arm::SeferCache2g => (Some(2usize << 30), Some(2usize << 30)),
        Arm::SeferThp2Cache2g | Arm::SeferThp2Cache2gPrefix => {
            (Some(2usize << 30), Some(2usize << 30))
        }
        _ => return Ok(String::new()),
    };
    // EXPECTED decay defaults and the allocator's FIXED reuse factor —
    // computed from the config RESOLVERS (not hardcoded numbers), so a
    // resolver-default change is caught here instead of silently passing.
    // These are not raw configuration requests.
    let default_cfg = sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep);
    let expected_decay_rate_bp: u32 = default_cfg.resolved_decay_rate_bp();
    let expected_decay_interval_ms: u64 = default_cfg.resolved_decay_interval().as_millis() as u64;
    let expected_reuse_factor: usize = LARGE_CACHE_REUSE_FACTOR_EXPECTED;
    let allocator = match arm {
        Arm::Sefer => &super::SEFER,
        #[cfg(all(
            feature = "large-dense-levers",
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        Arm::SeferStackA => &super::p600_stack::SEFER_STACK_A,
        #[cfg(all(
            feature = "large-dense-levers",
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        Arm::SeferStackB => &super::p600_stack::SEFER_STACK_B,
        #[cfg(all(
            feature = "large-dense-levers",
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        Arm::SeferStackC => &super::p600_stack::SEFER_STACK_C,
        #[cfg(not(all(
            feature = "large-dense-levers",
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        )))]
        Arm::SeferStackA | Arm::SeferStackB | Arm::SeferStackC => {
            unreachable!("P600 arm unavailable")
        }
        #[cfg(all(
            feature = "large-dense-levers",
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        Arm::SeferThp2Cache2g | Arm::SeferThp2Cache2gPrefix => {
            super::p601_stack::P601::allocator_for_diag(arm)
        }
        #[cfg(not(all(
            feature = "large-dense-levers",
            feature = "internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        )))]
        Arm::SeferThp2Cache2g | Arm::SeferThp2Cache2gPrefix => {
            unreachable!("P601 arm unavailable")
        }
        Arm::SeferCache512m => &super::arm::SEFER_CACHE512M,
        Arm::SeferCache1g => &super::arm::SEFER_CACHE1G,
        Arm::SeferCache2g => &super::arm::SEFER_CACHE2G,
        _ => unreachable!("non-cache arm filtered above"),
    };
    // PASSIVE read (post-timer only): `dbg_current_large_cache_runtime_config`
    // resolves via `current_for_trim` and never binds a heap or publishes
    // config as a side effect of being read.
    let cfg = allocator
        .dbg_current_large_cache_runtime_config()
        .ok_or_else(|| {
            "large_cache_config: workload did not bind an owned Sefer heap".to_owned()
        })?;
    // Expected SAVED budget, computed from the config RESOLVER, not
    // hardcoded: an explicit budget request wins; a caller-unset budget
    // resolves via `resolved_budget_bytes` (the `large-cache-extended`
    // default, Some(256 MiB), under that feature; `None` without it).
    let expected_saved =
        raw_requested_budget.map_or_else(|| default_cfg.resolved_budget_bytes(), Some);
    if cfg.saved_budget != expected_saved {
        return Err(format!(
            "large_cache_config: saved_budget {:?} disagrees with expected {expected_saved:?}",
            cfg.saved_budget
        ));
    }
    // Expected EFFECTIVE admission budget, computed from the RUNTIME
    // GATING (never assumed): mirroring the core's
    // `large_cache_effective_budget` — under `large-cache-adaptive` a
    // caller-unset budget delegates admission to the adaptive policy
    // (`None` effective while saved stays Some(default)); WITHOUT adaptive
    // (the P422 idle build) the effective budget EQUALS the saved one, so
    // the baseline `sefer` arm expects Some(256 MiB), not None.
    #[cfg(feature = "large-cache-adaptive")]
    let expected_effective = raw_requested_budget;
    #[cfg(not(feature = "large-cache-adaptive"))]
    let expected_effective = expected_saved;
    if cfg.effective_budget != expected_effective {
        return Err(format!(
            "large_cache_config: effective_budget {:?} disagrees with expected {expected_effective:?}",
            cfg.effective_budget
        ));
    }
    // Expected resolved headroom: for the baseline arm the raw headroom is
    // `None` and the RESOLVER default (256 MiB) is expected; treatment
    // arms expect exactly the explicit headroom cap they requested.
    let expected_headroom =
        raw_requested_headroom.unwrap_or_else(|| default_cfg.resolved_headroom_bytes());
    if cfg.headroom_bytes != expected_headroom
        || cfg.decay_rate_bp != expected_decay_rate_bp
        || cfg.decay_interval_ms != expected_decay_interval_ms
        || cfg.reuse_factor != expected_reuse_factor
    {
        return Err(format!(
            "large_cache_config: resolved headroom/decay/reuse {:?} disagrees with expected ({expected_headroom}, {expected_decay_rate_bp}, {expected_decay_interval_ms}, {expected_reuse_factor})",
            (
                cfg.headroom_bytes,
                cfg.decay_rate_bp,
                cfg.decay_interval_ms,
                cfg.reuse_factor
            )
        ));
    }
    let conflicts_after = sefer_alloc::registry::config_conflicts_total();
    let conflicts_delta = conflicts_after.checked_sub(conflicts_before).ok_or_else(|| {
            format!(
                "large_cache_config: config_conflicts_total decreased ({conflicts_before} -> {conflicts_after})"
            )
        })?;
    if conflicts_delta != 0 {
        return Err(format!(
            "large_cache_config: nonzero config_conflicts_total delta {conflicts_delta}"
        ));
    }
    let budget_json =
        |budget: Option<usize>| budget.map_or_else(|| "null".to_owned(), |n| n.to_string());
    let slots_json =
        |active: Option<usize>| active.map_or_else(|| "null".to_owned(), |n| n.to_string());
    Ok(format!(
            concat!(
                ",\"large_cache_config\":{{\"raw_requested_budget_bytes\":{},\"raw_requested_headroom_bytes\":{},\"expected_decay_rate_bp\":{},\"expected_decay_interval_ms\":{},\"fixed_reuse_factor\":{},",
                "\"saved_budget_bytes\":{},\"effective_budget_bytes\":{},",
                "\"resolved_headroom_bytes\":{},\"resolved_decay_rate_bp\":{},\"resolved_decay_interval_ms\":{},\"resolved_reuse_factor\":{},",
                "\"slots\":{{\"active_extension\":{},\"total\":{}}},\"cached_used_bytes\":{},\"config_conflicts_delta\":{}}}"
            ),
        budget_json(raw_requested_budget),
        budget_json(raw_requested_headroom),
        expected_decay_rate_bp,
        expected_decay_interval_ms,
        expected_reuse_factor,
        budget_json(cfg.saved_budget),
        budget_json(cfg.effective_budget),
        cfg.headroom_bytes,
        cfg.decay_rate_bp,
        cfg.decay_interval_ms,
        cfg.reuse_factor,
        slots_json(cfg.active_slots),
        cfg.total_slots,
        cfg.cached_used,
        conflicts_delta,
    ))
}

#[cfg(not(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
)))]
pub(super) fn large_cache_config_json(_arm: Arm, _conflicts_before: u64) -> Result<String, String> {
    Ok(String::new())
}

/// Reuse is not configurable; this expected effective value mirrors the
/// core's crate-private `LARGE_CACHE_SIZE_FACTOR`, verified as 2.
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]
const LARGE_CACHE_REUSE_FACTOR_EXPECTED: usize = 2;

/// Re-export for the idle protocol module (same fixed reuse factor).
/// Gated to the full idle availability conjunction: only the gated idle
/// protocol readback in `idle_diag.rs` consumes it.
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub(super) const IDLE_REUSE_FACTOR_EXPECTED: usize = LARGE_CACHE_REUSE_FACTOR_EXPECTED;

pub(super) fn post_run_json(
    run_diag: &Pre,
    arm: Arm,
    conflicts_before: u64,
) -> Result<String, String> {
    let run_json = run_diag.finish(arm);
    let config_json = large_cache_config_json(arm, conflicts_before)?;
    Ok(format!("{run_json}{config_json}"))
}

/// advice-bytes and decommit counters are re-gated internally.
#[cfg(all(feature = "internals", feature = "bench-internals"))]
pub(super) struct Pre {
    reserves_before_run: u64,
    releases_before_run: u64,
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    sefer_large_cache_used_pre: usize,
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    p381_large_cache_hits_pre: u64,
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    thp_advised_bytes_pre: u64,
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    small_payload_decommit_pre: u64,
}

#[cfg(all(feature = "internals", feature = "bench-internals"))]
impl Pre {
    /// Snapshot BEFORE the first allocator call of the run (the caller takes
    /// this immediately after the p222 baselines, before the timer starts).
    pub(super) fn snapshot(arm: Arm) -> Self {
        Self {
            reserves_before_run: sefer_alloc::AllocCore::dbg_segments_reserved_total(),
            releases_before_run: sefer_alloc::AllocCore::dbg_segments_released_total(),
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit"
            ))]
            sefer_large_cache_used_pre: match arm {
                // Deliberate CONSTANT 0, not `dbg_current_large_cache_used_bytes()`:
                // that accessor calls `current_heap()`, which can materialize/bind
                // the thread heap on first touch — moving allocator bootstrap and
                // config publication outside the timer, for these labels only.
                // Recorded assumption: one fresh process/scenario per record and
                // no Sefer allocation precedes this snapshot, so the true pre
                // gauge is 0 for the baseline and budget-configured sefer arms.
                Arm::Sefer | Arm::SeferCache512m | Arm::SeferCache1g | Arm::SeferCache2g | Arm::SeferStackA | Arm::SeferStackB | Arm::SeferStackC => 0,
                _ => 0,
            },
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit"
            ))]
            // One fresh process per record with no Sefer allocation before
            // the timer, so both the used-byte gauge and monotone hit counter
            // have an exact hard-zero baseline. Reading the Sefer accessors
            // here could initialize a thread heap before timing.
            p381_large_cache_hits_pre: match arm {
                Arm::Sefer | Arm::SeferCache512m | Arm::SeferCache1g | Arm::SeferCache2g | Arm::SeferStackA | Arm::SeferStackB | Arm::SeferStackC => 0,
                _ => 0,
            },
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            thp_advised_bytes_pre: sefer_alloc::AllocCore::dbg_thp_advised_bytes_total(),
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit"
            ))]
            small_payload_decommit_pre: sefer_alloc::SeferAlloc::dbg_small_payload_decommit_count(),
        }
    }

    /// The OS segment counters are shared with the legacy p222 window deltas
    /// in `enabled.rs`; expose the raw baselines.
    pub(super) fn seg_counters(&self) -> (u64, u64) {
        (self.reserves_before_run, self.releases_before_run)
    }

    /// All deltas computed strictly AFTER the caller's timer stopped, and the
    /// JSON fragment appended to the run's record. Prints one RESULT line per
    /// field (the same pattern the surrounding p222 diagnostics use).
    pub(super) fn finish(&self, arm: Arm) -> String {
        let _ = arm;
        let run_seg_reserved_delta = sefer_alloc::AllocCore::dbg_segments_reserved_total()
            .saturating_sub(self.reserves_before_run);
        let run_seg_released_delta = sefer_alloc::AllocCore::dbg_segments_released_total()
            .saturating_sub(self.releases_before_run);
        println!("RESULT run_seg_reserved_delta={run_seg_reserved_delta}");
        println!("RESULT run_seg_released_delta={run_seg_released_delta}");
        let mut os = format!(
            ",\"run_seg_reserved_delta\":{run_seg_reserved_delta},\"run_seg_released_delta\":{run_seg_released_delta}"
        );
        #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-decommit"
        ))]
        {
            // PASSIVE post-timer gauge: the runtime-config observer resolves
            // via `current_for_trim` and returns `None` on a thread with no
            // live heap; encode absence as JSON `null`, never a fabricated 0
            // (the p381 slot build always binds, so the number branch is the
            // expected one there).
            let runtime_cfg = match arm {
                Arm::Sefer => SEFER.dbg_current_large_cache_runtime_config(),
                #[cfg(all(
                    feature = "large-dense-levers",
                    feature = "internals",
                    feature = "alloc-decommit",
                    not(feature = "numa-aware")
                ))]
                Arm::SeferStackA | Arm::SeferStackB | Arm::SeferStackC => {
                    super::p600_stack::allocator_for_diag(arm)
                        .dbg_current_large_cache_runtime_config()
                }
                #[cfg(all(
                    feature = "large-dense-levers",
                    feature = "internals",
                    feature = "alloc-decommit",
                    not(feature = "numa-aware")
                ))]
                Arm::SeferThp2Cache2g | Arm::SeferThp2Cache2gPrefix => {
                    super::p601_stack::P601::allocator_for_diag(arm)
                        .dbg_current_large_cache_runtime_config()
                }
                Arm::SeferCache512m => SEFER_CACHE512M.dbg_current_large_cache_runtime_config(),
                Arm::SeferCache1g => SEFER_CACHE1G.dbg_current_large_cache_runtime_config(),
                Arm::SeferCache2g => SEFER_CACHE2G.dbg_current_large_cache_runtime_config(),
                // P422: the idle arm reports its gauges in the `idle_protocol`
                // object (idle_diag.rs) at the three protocol checkpoints.
                _ => None,
            };
            let (used_post_json, used_delta_json) = match runtime_cfg.map(|c| c.cached_used) {
                Some(post) => {
                    let delta = post.saturating_sub(self.sefer_large_cache_used_pre);
                    (post.to_string(), delta.to_string())
                }
                None => ("null".to_owned(), "null".to_owned()),
            };
            println!("RESULT sefer_large_cache_used_delta={used_delta_json}");
            let p381_large_cache_hits_post = match arm {
                Arm::Sefer => SEFER.dbg_current_p381_large_cache_hits(),
                #[cfg(all(
                    feature = "large-dense-levers",
                    feature = "internals",
                    feature = "alloc-decommit",
                    not(feature = "numa-aware")
                ))]
                Arm::SeferStackA | Arm::SeferStackB | Arm::SeferStackC => {
                    super::p600_stack::allocator_for_diag(arm).dbg_current_p381_large_cache_hits()
                }
                #[cfg(all(
                    feature = "large-dense-levers",
                    feature = "internals",
                    feature = "alloc-decommit",
                    not(feature = "numa-aware")
                ))]
                Arm::SeferThp2Cache2g | Arm::SeferThp2Cache2gPrefix => {
                    super::p601_stack::P601::allocator_for_diag(arm)
                        .dbg_current_p381_large_cache_hits()
                }
                Arm::SeferCache512m => SEFER_CACHE512M.dbg_current_p381_large_cache_hits(),
                Arm::SeferCache1g => SEFER_CACHE1G.dbg_current_p381_large_cache_hits(),
                Arm::SeferCache2g => SEFER_CACHE2G.dbg_current_p381_large_cache_hits(),
                _ => 0,
            };
            let p381_large_cache_hits_delta =
                p381_large_cache_hits_post.saturating_sub(self.p381_large_cache_hits_pre);
            // SMALL payload-decommit WRAPPER ATTEMPTS (retain-path calls right
            // before `os::decommit_pages`), NOT Large decommits, NOT confirmed
            // syscalls. The field name says so explicitly; no Large decommit
            // counter exists (cache keeps committed, or the mapping is
            // released) and none is claimed.
            let small_payload_decommit_wrapper_attempts_delta =
                sefer_alloc::SeferAlloc::dbg_small_payload_decommit_count()
                    .saturating_sub(self.small_payload_decommit_pre);
            println!("RESULT p381_large_cache_hits_delta={p381_large_cache_hits_delta}");
            println!(
                "RESULT small_payload_decommit_wrapper_attempts_delta={small_payload_decommit_wrapper_attempts_delta}"
            );
            os = format!(
                "{os},\"sefer_large_cache_used_pre\":{},\"sefer_large_cache_used_post\":{used_post_json},\"sefer_large_cache_used_delta\":{used_delta_json},\"p381_large_cache_hits_pre\":{},\"p381_large_cache_hits_delta\":{p381_large_cache_hits_delta},\"small_payload_decommit_wrapper_attempts_delta\":{small_payload_decommit_wrapper_attempts_delta}",
                self.sefer_large_cache_used_pre, self.p381_large_cache_hits_pre
            );
        }
        #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        {
            let thp_advised_bytes_delta = sefer_alloc::AllocCore::dbg_thp_advised_bytes_total()
                .saturating_sub(self.thp_advised_bytes_pre);
            println!("RESULT thp_advised_bytes_delta={thp_advised_bytes_delta}");
            os = format!("{os},\"thp_advised_bytes_delta\":{thp_advised_bytes_delta}");
        }
        os
    }
}

#[cfg(not(all(feature = "internals", feature = "bench-internals")))]
pub(super) struct Pre;
#[cfg(not(all(feature = "internals", feature = "bench-internals")))]
impl Pre {
    pub(super) fn snapshot(_arm: Arm) -> Self {
        Pre
    }
    pub(super) fn seg_counters(&self) -> (u64, u64) {
        (0, 0)
    }
    pub(super) fn finish(&self, _arm: Arm) -> String {
        String::new()
    }
}
