use super::Arm;

#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(super) const CONFIG_A: sefer_alloc::SeferDenseConfig = sefer_alloc::SeferDenseConfig::new()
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
            | Arm::SeferStackA
            | Arm::SeferStackB
            | Arm::SeferStackC
    )
}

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
    if !is_stack(arm) {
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

pub(super) fn finish(arm: Arm, pre: Option<Pre>) -> String {
    if !is_candidate(arm) {
        return String::new();
    }
    if !P600_AVAILABLE {
        return String::new();
    }
    finish_p600(arm, pre)
}

#[cfg(all(
    feature = "large-dense-levers",
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
fn finish_p600(arm: Arm, _pre: Option<Pre>) -> String {
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    let pre = if is_stack(arm) {
        Some(_pre.unwrap_or_else(|| super::thp_die("P600 missing pre-timer baseline")))
    } else {
        None
    };
    let expected = match arm {
        Arm::Sefer | Arm::SeferThp2 => (false, false),
        Arm::SeferPrefault => (true, false),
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
    if !is_stack(arm) {
        return String::new();
    }
    let mut json = format!(
        ",\"p600_stack\":{{\"requested\":{{\"prefault_fresh_large\":{},\"prefer_used_large_prefix\":{}}},\"publication\":{{\"prefault_fresh_large\":{},\"prefer_used_large_prefix\":{}}},\"resolved\":{{\"prefault_fresh_large\":{},\"prefer_used_large_prefix\":{}}}",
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
        let pre = pre.unwrap_or_else(|| super::thp_die("P600 missing pre-timer baseline"));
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
        if deltas[5] != 0 {
            super::thp_die("P600 nonzero P481 config conflict delta");
        }
        if expected.1 && hits != deltas[3] {
            super::thp_die("P600 P381 hits disagree with P481 prefix hits");
        }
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
fn finish_p600(_arm: Arm, _pre: Option<Pre>) -> String {
    String::new()
}
