//! P615 fault-path slot stack: `p615_a`, `p615_b`, `p615_ab` (design
//! `docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md` §2 arms 4-6).
//!
//! All three arms are EXACTLY one-or-two-setter deltas on the P606 winner
//! [`super::thp::p606_stack::P606::U256K_CACHE_CONFIG`] composed through the
//! existing public `SeferDenseConfig` setters and
//! `SeferAlloc::with_dense_config` (feature `large-dense-levers`) — no
//! allocator, default, feature or Cargo.toml change anywhere:
//! - `p615_a` (CAND-1): u256k + ONLY `prefault_fresh_large(true)`
//!   (Handle A: MADV_POPULATE_WRITE on fresh ordinary Large reservations).
//! - `p615_b` (CAND-2): u256k + ONLY `prefer_used_large_prefix(true)`
//!   (Handle B: equal-best-fit tie-break preferring the THP-usable cached
//!   payload prefix).
//! - `p615_ab`: u256k + BOTH handles (interaction / composition).
//!
//! Availability conjunction (design §1(a), exactly the P607 arm gate):
//! `all(large-dense-levers, internals, alloc-decommit, not(numa-aware))`;
//! under any other combination `select_arm` exits 2 BEFORE the workload and
//! before any JSON. The DIAG build additionally carries `bench-internals`
//! for the P481 activation counters (`dbg_large_dense_counters` is gated
//! `large-dense-levers + alloc-decommit + bench-internals`); the CLEAN build
//! still carries the R26-4 config half of the oracle, exactly like the P601
//! clean records carry the three-key `p601_cache_stack` object.
//!
//! Oracle evidence emitted per P615 arm (root key `p615_stack`):
//! - R26-4 (EVERY build where the arm is selectable): the REQUESTED pair
//!   (the same config constants the statics are built from — single source
//!   of truth), the post-run PUBLICATION (`Option` pair, must be settled),
//!   the RESOLVED read-back, and a `dense_config_conflicts` delta == 0
//!   (checked against the process-wide registry conflict counter).
//!   Fail-closed: publication/resolved/requested disagreement or a nonzero
//!   conflict delta dies with exit code 2 BEFORE any JSON.
//! - R30-8 (diag build only): the five P481 mechanism counter deltas
//!   (prefault_attempts, prefault_activations, prefault_refusals,
//!   prefix_cache_hits, prefix_tie_deviations) over
//!   `[timer start, timer stop)`. Fail-closed activation gates apply in the
//!   PRIMARY scenario `large_dense` ONLY (design §1(b); the guards `large` /
//!   `wild` / `phase` record the counters WITHOUT gating them — the P610
//!   precedent): Handle A arms (`p615_a`, `p615_ab`) require
//!   `prefault_attempts > 0`; Handle B arms (`p615_b`, `p615_ab`) require
//!   `prefix_cache_hits > 0`. The counters are MECHANISM evidence, never
//!   time evidence (design §3).
//!
//! Process/thread identity boundary (the P610 wording applies verbatim):
//! the judge runs ONE scenario per process on the main thread only;
//! first-config-wins binds the single thread's heap to THIS arm's config,
//! so the process-wide publication/read-backs describe exactly the arm's
//! own heap. The module is wired from `enabled.rs` via
//! `#[path = "p615_stack.rs"] mod p615_stack;` (the P610 wiring idiom) with
//! cfg stubs so unavailable builds compile clean, and `begin`/`finish` sit
//! OUTSIDE the timed window (next to `p600_stack`/`p610_stack`).

use super::Arm;

/// Single export of the P615 module: namespace for the three fault-path
/// arms.
pub(super) struct P615;

const P615_AVAILABLE: bool = cfg!(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
));

/// P615 arm statics: built from the config constants below through the
/// landed `SeferAlloc::with_dense_config` API (the P601/P606/P607
/// discipline). Private at module scope; reached only via
/// [`P615::allocator`].
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_P615_A: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P615::CONFIG_A);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_P615_B: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P615::CONFIG_B);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
static SEFER_P615_AB: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(P615::CONFIG_AB);

impl P615 {
    /// Fail-closed availability gate consumed by `arm::select_arm`.
    pub(super) const AVAILABLE: bool = P615_AVAILABLE;

    /// `p615_a`: the EXACT `p606_u256k` dense config plus ONLY
    /// `prefault_fresh_large(true)` (Handle A, CAND-1).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(super) const CONFIG_A: sefer_alloc::SeferDenseConfig =
        sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .large_cache(super::thp::p606_stack::P606::U256K_CACHE_CONFIG)
            .prefault_fresh_large(true);

    /// `p615_b`: the EXACT `p606_u256k` dense config plus ONLY
    /// `prefer_used_large_prefix(true)` (Handle B, CAND-2).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(super) const CONFIG_B: sefer_alloc::SeferDenseConfig =
        sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .large_cache(super::thp::p606_stack::P606::U256K_CACHE_CONFIG)
            .prefer_used_large_prefix(true);

    /// `p615_ab`: the EXACT `p606_u256k` dense config plus BOTH handles
    /// (interaction / composition arm).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(super) const CONFIG_AB: sefer_alloc::SeferDenseConfig =
        sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .large_cache(super::thp::p606_stack::P606::U256K_CACHE_CONFIG)
            .prefault_fresh_large(true)
            .prefer_used_large_prefix(true);

    /// The EXACT requested dense-handle pair each P615 arm publishes, read
    /// from the same config object the static passes to the allocator
    /// (never a duplicate).
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    pub(super) fn dense_pair(arm: Arm) -> (bool, bool) {
        let config = match arm {
            Arm::SeferP615A => Self::CONFIG_A,
            Arm::SeferP615B => Self::CONFIG_B,
            Arm::SeferP615Ab => Self::CONFIG_AB,
            _ => unreachable!("not a P615 arm"),
        };
        (config.prefault_fresh_large, config.prefer_used_large_prefix)
    }
}

/// Static allocator for the three P615 arms (dispatch + diagnostics reuse).
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) fn allocator(arm: Arm) -> &'static sefer_alloc::SeferAlloc {
    match arm {
        Arm::SeferP615A => &SEFER_P615_A,
        Arm::SeferP615B => &SEFER_P615_B,
        Arm::SeferP615Ab => &SEFER_P615_AB,
        _ => unreachable!("not a P615 arm"),
    }
}

/// Pure enum predicate (always compiled; no allocator access).
pub(super) fn is_p615(arm: Arm) -> bool {
    matches!(arm, Arm::SeferP615A | Arm::SeferP615B | Arm::SeferP615Ab)
}

/// Pre-timer baselines; the struct exists in every build (unit-like fields
/// in unavailable rows) so `begin`/`finish` signatures stay stable.
/// The registry conflict baseline is taken wherever the arm is selectable
/// (clean build included); the P481 counter baseline only in the diag
/// build.
#[allow(dead_code)]
pub(super) struct Pre {
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    conflicts_before: u64,
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    counters_before: [u64; 6],
}

pub(super) fn begin(arm: Arm) -> Option<Pre> {
    if !P615_AVAILABLE || !is_p615(arm) {
        return None;
    }
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    {
        Some(Pre {
            conflicts_before: sefer_alloc::registry::config_conflicts_total(),
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            counters_before: {
                let c = sefer_alloc::SeferAlloc::dbg_large_dense_counters();
                [c.0, c.1, c.2, c.3, c.4, c.5]
            },
        })
    }
    #[cfg(not(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    )))]
    {
        None
    }
}

/// Post-timer fail-closed oracles + JSON. Never called inside the timed
/// region (the caller invokes it next to `p610_stack::finish`).
pub(super) fn finish(scenario: &str, arm: Arm, pre: Option<Pre>) -> String {
    if !P615_AVAILABLE || !is_p615(arm) {
        return String::new();
    }
    #[cfg(not(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    )))]
    {
        let _ = (scenario, pre);
        String::new()
    }
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    finish_p615(
        scenario,
        arm,
        pre.unwrap_or_else(|| super::thp_die("P615 missing pre-timer baseline")),
    )
}

#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
fn finish_p615(scenario: &str, arm: Arm, pre: Pre) -> String {
    let _ = scenario; // re-read inside the counters gate below
    let name = match arm {
        Arm::SeferP615A => "p615_a",
        Arm::SeferP615B => "p615_b",
        Arm::SeferP615Ab => "p615_ab",
        _ => unreachable!("not a P615 arm"),
    };
    let conflicts_delta = sefer_alloc::registry::config_conflicts_total()
        .checked_sub(pre.conflicts_before)
        .unwrap_or_else(|| super::thp_die("P615: config_conflicts_total decreased"));
    if conflicts_delta != 0 {
        super::thp_die(&format!(
            "P615: nonzero config_conflicts_total delta {conflicts_delta}"
        ));
    }
    // R26-4: passive post-timer read-backs (never bind; the workload
    // already bound the thread's heap to THIS arm's config).
    let publication = match sefer_alloc::SeferAlloc::dbg_large_dense_publication() {
        (Some(a), Some(b)) => (a, b),
        other => super::thp_die(&format!(
            "P615: dense publication unset after workload on {name}: {other:?}"
        )),
    };
    let resolved = sefer_alloc::SeferAlloc::dbg_large_dense_readback();
    let requested = P615::dense_pair(arm);
    if publication != resolved {
        super::thp_die(&format!(
            "P615: dense publication {publication:?} != resolved {resolved:?} on {name}"
        ));
    }
    if requested != resolved {
        super::thp_die(&format!(
            "P615: dense requested {requested:?} != resolved {resolved:?} on {name}"
        ));
    }
    let pair_json = |pair: (bool, bool)| {
        format!(
            r#"{{"prefault_fresh_large":{},"prefer_used_large_prefix":{}}}"#,
            pair.0, pair.1
        )
    };
    // R30-8 (diag build only): checked P481 counter deltas, then the
    // fail-closed activation gates in the PRIMARY scenario `large_dense`
    // ONLY. The guards record the counters without gating them (P610
    // precedent; design §1(b)/§2).
    let counters_json;
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    {
        let post = sefer_alloc::SeferAlloc::dbg_large_dense_counters();
        let vals = [post.0, post.1, post.2, post.3, post.4, post.5];
        let mut delta = [0u64; 6];
        for i in 0..6 {
            delta[i] = vals[i]
                .checked_sub(pre.counters_before[i])
                .unwrap_or_else(|| {
                    super::thp_die(&format!(
                        "P615: P481 counter {i} decreased during the timed region"
                    ))
                });
        }
        let handle_a = matches!(arm, Arm::SeferP615A | Arm::SeferP615Ab);
        let handle_b = matches!(arm, Arm::SeferP615B | Arm::SeferP615Ab);
        if scenario == "large_dense" {
            if handle_a && delta[0] == 0 {
                super::thp_die(&format!(
                    "P615: zero prefault attempts on {name} in large_dense (Handle A never activated)"
                ));
            }
            if handle_b && delta[3] == 0 {
                super::thp_die(&format!(
                    "P615: zero prefix cache hits on {name} in large_dense (Handle B never activated)"
                ));
            }
        }
        counters_json = format!(
            r#","counters":{{"prefault_attempts":{},"prefault_activations":{},"prefault_refusals":{},"prefix_cache_hits":{},"prefix_tie_deviations":{}}}"#,
            delta[0], delta[1], delta[2], delta[3], delta[4],
        );
    }
    #[cfg(not(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    )))]
    {
        counters_json = String::new();
    }
    format!(
        concat!(
            r#","p615_stack":{{"arm":"{n}","#,
            r#""requested":{req},"publication":{pub_},"resolved":{res},"#,
            r#""config_conflicts_delta":{conf}{counters}}}"#,
        ),
        n = name,
        req = pair_json(requested),
        pub_ = pair_json(publication),
        res = pair_json(resolved),
        conf = conflicts_delta,
        counters = counters_json,
    )
}
