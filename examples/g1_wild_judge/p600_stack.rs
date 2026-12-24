use super::Arm;

#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) const CONFIG_A: sefer_alloc::SeferDenseConfig =
    sefer_alloc::SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .large_cache(super::thp::THP2_CONFIG)
        .prefault_fresh_large(true);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) const CONFIG_B: sefer_alloc::SeferDenseConfig = CONFIG_A.large_cache(
    super::thp::THP2_CONFIG
        .budget_bytes(2 << 30)
        .headroom_bytes(2 << 30),
);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) const CONFIG_C: sefer_alloc::SeferDenseConfig = CONFIG_B.prefer_used_large_prefix(true);

#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) static SEFER_STACK_A: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(CONFIG_A);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) static SEFER_STACK_B: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(CONFIG_B);
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) static SEFER_STACK_C: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_dense_config(CONFIG_C);

const P600_AVAILABLE: bool = cfg!(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
));

pub(super) const AVAILABLE: bool = P600_AVAILABLE;

pub(super) fn is_candidate(arm: Arm) -> bool {
    matches!(
        arm,
        Arm::Sefer
            | Arm::SeferThp2
            | Arm::SeferPrefault
            | Arm::SeferCache2g
            | Arm::SeferThp2Cache2g
            | Arm::SeferThp2Cache2gPrefix
            | Arm::SeferStackA
            | Arm::SeferStackB
            | Arm::SeferStackC
    )
}

/// Arms whose diagnostics read the P481/P381 counter baselines: every P600
/// candidate arm, so the disabled-prefault/prefix counter checks also have a
/// baseline to diff against.
pub(super) fn needs_pre(arm: Arm) -> bool {
    is_candidate(arm)
}

/// Stack-arm predicate. Compiled only where a caller exists: the sole
/// caller (`finish_p600`) is gated by the same cfg (dead_code under
/// `--all-features`, which enables `numa-aware`).
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) fn is_stack(arm: Arm) -> bool {
    matches!(arm, Arm::SeferStackA | Arm::SeferStackB | Arm::SeferStackC)
}

#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) fn allocator_for_diag(arm: Arm) -> &'static sefer_alloc::SeferAlloc {
    match arm {
        Arm::SeferStackA => &SEFER_STACK_A,
        Arm::SeferStackB => &SEFER_STACK_B,
        Arm::SeferStackC => &SEFER_STACK_C,
        Arm::SeferThp2Cache2g | Arm::SeferThp2Cache2gPrefix => {
            super::p601_stack::P601::allocator_for_diag(arm)
        }
        Arm::SeferCache2g => &super::arm::SEFER_CACHE2G,
        _ => unreachable!(),
    }
}

pub(super) struct Pre {
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    dense: [u64; 6],
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    hits: u64,
}

pub(super) fn begin(arm: Arm) -> Option<Pre> {
    if !needs_pre(arm) {
        return None;
    }
    Some(Pre {
        #[cfg(all(
            feature = "large-dense-levers",
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        dense: {
            let c = sefer_alloc::SeferAlloc::dbg_large_dense_counters();
            [c.0, c.1, c.2, c.3, c.4, c.5]
        },
        #[cfg(all(
            feature = "large-dense-levers",
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        ))]
        hits: sefer_alloc::AllocCore::dbg_p381_large_cache_hits(),
    })
}

pub(super) fn finish(scenario: &str, arm: Arm, pre: Option<Pre>) -> String {
    // Record the scenario label for the THP judge (fail-closed positive
    // THP-advice gate on the P601 THP arms); the THP module is gated exactly
    // like the `thp_config` verification call site in enabled.rs.
    #[cfg(all(
        feature = "internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    super::thp::record_scenario(scenario);
    if !is_candidate(arm) {
        return String::new();
    }
    if !P600_AVAILABLE {
        return String::new();
    }
    finish_p600(scenario, arm, pre)
}

#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
fn finish_p600(scenario: &str, arm: Arm, _pre: Option<Pre>) -> String {
    // `scenario` is consumed only by the bench-internals-gated P601
    // positive-hit gate below (same n/a discipline as diag.rs `let _ = arm`).
    let _ = scenario;
    let expected = match arm {
        Arm::Sefer | Arm::SeferThp2 | Arm::SeferCache2g | Arm::SeferThp2Cache2g => (false, false),
        Arm::SeferPrefault => (true, false),
        Arm::SeferThp2Cache2gPrefix => (
            super::p601_stack::P601::CONFIG_THP2_CACHE2G_PREFIX.prefault_fresh_large,
            super::p601_stack::P601::CONFIG_THP2_CACHE2G_PREFIX.prefer_used_large_prefix,
        ),
        Arm::SeferStackA => (
            CONFIG_A.prefault_fresh_large,
            CONFIG_A.prefer_used_large_prefix,
        ),
        Arm::SeferStackB => (
            CONFIG_B.prefault_fresh_large,
            CONFIG_B.prefer_used_large_prefix,
        ),
        Arm::SeferStackC => (
            CONFIG_C.prefault_fresh_large,
            CONFIG_C.prefer_used_large_prefix,
        ),
        _ => unreachable!(),
    };
    let publication = sefer_alloc::SeferAlloc::dbg_large_dense_publication();
    let resolved = sefer_alloc::SeferAlloc::dbg_large_dense_readback();
    if publication != (Some(expected.0), Some(expected.1)) || resolved != expected {
        super::thp_die("P600 dense publication/resolution mismatch");
    }
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let (deltas, hits) = {
        let pre = _pre.unwrap_or_else(|| super::thp_die("P600 missing pre-timer baseline"));
        let c = sefer_alloc::SeferAlloc::dbg_large_dense_counters();
        let post = [c.0, c.1, c.2, c.3, c.4, c.5];
        let deltas = std::array::from_fn::<_, 6, _>(|i| {
            post[i]
                .checked_sub(pre.dense[i])
                .unwrap_or_else(|| super::thp_die("P600 P481 counter decreased"))
        });
        let hits = sefer_alloc::AllocCore::dbg_p381_large_cache_hits()
            .checked_sub(pre.hits)
            .unwrap_or_else(|| super::thp_die("P600 P381 large-cache hits decreased"));
        // Fail-closed judge-side P601 activation oracle: before emitting any
        // JSON (and before any early return), the P481 counter deltas must
        // prove the requested lever actually activated
        // (eligible/accepted/refusals) and the prefix counters agree with the
        // P381 hit counter, or nothing was requested. The predicates are
        // factored into pure helpers so the table-driven tests below exercise
        // the exact conditions the judge enforces here.
        if !prefault_oracle_ok(expected.0, &deltas) {
            super::thp_die(if expected.0 {
                "P600 prefault requested but P481 eligible/accepted/refusal oracle failed"
            } else {
                "P600 prefault not requested but nonzero prefault counter deltas"
            });
        }
        if !prefix_oracle_ok(expected.1, &deltas, hits) {
            super::thp_die(if expected.1 {
                "P600 prefix requested but P481/P381 prefix oracle failed"
            } else {
                "P600 prefix not requested but nonzero prefix counter deltas"
            });
        }
        if deltas[5] != 0 {
            super::thp_die("P600 nonzero P481 config conflict delta");
        }
        // Fail-closed positive judge gate, BEFORE any early return and before
        // any JSON emission, using the per-run checked P381 hit delta computed
        // above: in the designated scenarios every P601 cache-config arm AND
        // the cache-config arms shipped with this slot (`sefer` (also serving
        // `sefer_control`, which shares `Arm::Sefer`), `sefer_cache2g`,
        // `sefer_stack_b`) must show at least one confirmed P381 large-cache
        // hit (by inspection: `large`/`large_dense` replace 5000 random
        // blocks and `wild` recycles its 50000 slots, so freed Large mappings
        // are re-served from the cache). The `phase` scenario may legitimately
        // produce zero cache activity, so it is deliberately NOT gated; the
        // existing prefault/prefix oracles above are unchanged.
        if matches!(scenario, "large" | "large_dense" | "wild")
            && hits == 0
            && (super::p601_stack::P601::is_p601_cache(arm)
                || matches!(arm, Arm::Sefer | Arm::SeferCache2g | Arm::SeferStackB))
        {
            super::thp_die(&format!(
                "P601: zero P381 large-cache hits on cache arm in scenario {scenario} (cache path did not activate)"
            ));
        }
        (deltas, hits)
    };
    if !is_stack(arm) && !super::p601_stack::P601::is_p601_cache(arm) {
        return String::new();
    }
    // P601 arms report under their own root key; the pre-existing P600
    // stack arms keep the exact previous `p600_stack` JSON bytes.
    let key = if is_stack(arm) {
        "p600_stack"
    } else {
        "p601_cache_stack"
    };
    let mut json = format!(
        ",\"{key}\":{{\"requested\":{{\"prefault_fresh_large\":{},\"prefer_used_large_prefix\":{}}},\"publication\":{{\"prefault_fresh_large\":{},\"prefer_used_large_prefix\":{}}},\"resolved\":{{\"prefault_fresh_large\":{},\"prefer_used_large_prefix\":{}}}",
        expected.0,
        expected.1,
        publication.0.unwrap(),
        publication.1.unwrap(),
        resolved.0,
        resolved.1
    );
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    {
        let used = allocator_for_diag(arm)
            .dbg_current_large_cache_runtime_config()
            .unwrap_or_else(|| super::thp_die("P600 missing runtime cache config"))
            .cached_used;
        json.push_str(&format!(
            ",\"p381_large_cache_hits_delta\":{hits},\"sefer_large_cache_used_post\":{used},\"p481_deltas\":[{},{},{},{},{},{}]",
            deltas[0], deltas[1], deltas[2], deltas[3], deltas[4], deltas[5]
        ));
    }
    json.push('}');
    json
}

#[cfg(not(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
)))]
fn finish_p600(_scenario: &str, _arm: Arm, _pre: Option<Pre>) -> String {
    String::new()
}

/// Pure judge-side activation-oracle predicate: given whether prefault was
/// requested and the P481 delta vector, decide whether the prefault counters
/// are consistent with the request. Pure so it can be unit-tested without an
/// allocator.
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
fn prefault_oracle_ok(prefault: bool, deltas: &[u64; 6]) -> bool {
    if prefault {
        deltas[0] > 0 && deltas[1] == deltas[0] && deltas[2] == 0
    } else {
        deltas[0] == 0 && deltas[1] == 0 && deltas[2] == 0
    }
}

/// Pure judge-side activation-oracle predicate: given whether prefix mode was
/// requested, the P481 delta vector and the independent P381 hit delta,
/// decide whether the prefix counters are consistent with the request. Pure
/// so it can be unit-tested without an allocator.
#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
fn prefix_oracle_ok(prefix: bool, deltas: &[u64; 6], hits: u64) -> bool {
    if prefix {
        deltas[3] > 0 && deltas[4] > 0 && deltas[4] <= deltas[3] && hits == deltas[3]
    } else {
        deltas[3] == 0 && deltas[4] == 0
    }
}

#[cfg(all(
    test,
    feature = "large-dense-levers",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
mod tests {
    use super::{prefault_oracle_ok, prefix_oracle_ok};

    #[test]
    fn prefault_oracle_table() {
        // (prefault requested, [eligible, accepted, refusals, ..unused], expected)
        let cases: &[(bool, [u64; 6], bool)] = &[
            // requested + clean full activation
            (true, [5, 5, 0, 0, 0, 0], true),
            // requested but zero eligible
            (true, [0, 0, 0, 0, 0, 0], false),
            // requested but accepted < eligible (refusals implicitly nonzero)
            (true, [5, 4, 0, 0, 0, 0], false),
            // requested but accepted > eligible (impossible but fail closed)
            (true, [4, 5, 0, 0, 0, 0], false),
            // requested but explicit refusals
            (true, [5, 3, 2, 0, 0, 0], false),
            // not requested but eligible moved
            (false, [1, 0, 0, 0, 0, 0], false),
            // not requested but accepted moved
            (false, [0, 1, 0, 0, 0, 0], false),
            // not requested but refusals moved
            (false, [0, 0, 1, 0, 0, 0], false),
            // not requested and all quiet
            (false, [0, 0, 0, 0, 0, 0], true),
            // not requested: prefix counters irrelevant to the prefault oracle
            (false, [0, 0, 0, 7, 3, 0], true),
            // requested: prefix counters irrelevant to the prefault oracle
            (true, [2, 2, 0, 7, 3, 0], true),
        ];
        for &(requested, deltas, expected) in cases {
            assert_eq!(
                prefault_oracle_ok(requested, &deltas),
                expected,
                "prefault oracle: requested={requested} deltas={deltas:?}"
            );
        }
    }

    #[test]
    fn prefix_oracle_table() {
        // (prefix requested, [.., prefix_hits, deviations, conflicts], p381 hits, expected)
        let cases: &[(bool, [u64; 6], u64, bool)] = &[
            // requested + clean activation, P381 agrees
            (true, [0, 0, 0, 6, 2, 0], 6, true),
            // requested but zero prefix hits
            (true, [0, 0, 0, 0, 0, 0], 0, false),
            // requested but zero deviations (tie-break never engaged)
            (true, [0, 0, 0, 6, 0, 0], 6, false),
            // requested but deviations exceed prefix hits
            (true, [0, 0, 0, 2, 3, 0], 2, false),
            // requested but P381 hits disagree with P481 prefix hits
            (true, [0, 0, 0, 6, 2, 0], 5, false),
            // requested but P381 saw zero hits
            (true, [0, 0, 0, 6, 2, 0], 0, false),
            // not requested but prefix hits moved
            (false, [0, 0, 0, 1, 0, 0], 0, false),
            // not requested but deviations moved
            (false, [0, 0, 0, 0, 1, 0], 0, false),
            // not requested and both quiet (P381 delta may still be nonzero
            // from plain cache reuse without prefix selection)
            (false, [0, 0, 0, 0, 0, 0], 4, true),
            // not requested: prefault counters irrelevant to the prefix oracle
            (false, [3, 3, 0, 0, 0, 0], 0, true),
        ];
        for &(requested, deltas, hits, expected) in cases {
            assert_eq!(
                prefix_oracle_ok(requested, &deltas, hits),
                expected,
                "prefix oracle: requested={requested} deltas={deltas:?} hits={hits}"
            );
        }
    }
}
