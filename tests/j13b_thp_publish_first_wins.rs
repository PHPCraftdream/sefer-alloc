//! J13b C2: the first explicit large-THP tuple wins whole; later different
//! tuples count exactly one conflict each and never leak a single knob.
//! Process-global state: one test in this binary.
#![cfg(all(
    feature = "alloc-decommit",
    feature = "alloc-global",
    feature = "bench-internals",
    feature = "internals",
    not(feature = "numa-aware")
))]

use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpTuple;
use sefer_alloc::alloc_core::AllocCore;
use sefer_alloc::registry::config_conflicts_total;
use sefer_alloc::{LargeCacheConfig, LargeThpGradient, LargeThpMode};

const MIB: usize = 1024 * 1024;
const REALLOC_MIN: usize = 2 * MIB;

fn full(mode: LargeThpMode, min: usize, budget: usize, g: LargeThpGradient) -> LargeCacheConfig {
    LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(mode)
        .huge_page_block_min_bytes(min)
        .huge_page_budget_bytes(budget)
        .huge_page_gradient(g)
        .huge_page_realloc_min_bytes(REALLOC_MIN)
}

fn materialise(cfg: LargeCacheConfig) {
    let core = AllocCore::new_with_config(cfg).expect("primordial");
    drop(core);
}

#[test]
fn first_tuple_wins_whole_and_each_loser_counts_once() {
    // Counterfactual baseline: after ONLY the first (winning) publication
    // below the THP-tuple conflict counter is still 0; only a later differing
    // publication moves it, and an identical re-publication adds none.
    let config_conflicts_before = config_conflicts_total();
    assert_eq!(AllocCore::dbg_thp_tuple(), ThpTuple::DEFAULT);
    assert_eq!(AllocCore::dbg_thp_tuple_conflicts(), 0);
    let a_cfg = full(
        LargeThpMode::Always,
        16 * MIB,
        1024 * MIB,
        LargeThpGradient::EAGER,
    );
    let a = a_cfg.dbg_resolved_thp_tuple();
    assert_ne!(a, ThpTuple::DEFAULT);

    materialise(a_cfg);
    assert_eq!(AllocCore::dbg_thp_tuple(), a);
    assert_eq!(AllocCore::dbg_thp_tuple_conflicts(), 0);
    assert_eq!(
        config_conflicts_total(),
        config_conflicts_before,
        "the first THP tuple publication is not a per-heap config conflict"
    );

    let others = [
        full(
            LargeThpMode::Always,
            16 * MIB,
            1024 * MIB + 1,
            LargeThpGradient::EAGER,
        ),
        full(
            LargeThpMode::Always,
            16 * MIB + 1,
            1024 * MIB,
            LargeThpGradient::EAGER,
        ),
        full(
            LargeThpMode::Auto,
            16 * MIB,
            1024 * MIB,
            LargeThpGradient::EAGER,
        ),
        full(
            LargeThpMode::Always,
            16 * MIB,
            1024 * MIB,
            LargeThpGradient::STEADY,
        ),
        full(LargeThpMode::Auto, 4 * MIB, 0, LargeThpGradient::CAUTIOUS),
        full(LargeThpMode::Off, 16 * MIB, 0, LargeThpGradient::EAGER),
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .huge_page_mode(LargeThpMode::Off),
        // Differ from the winner ONLY in `huge_page_realloc_min_bytes`
        // (`Some(0)` vs `Some(REALLOC_MIN)`; `Some(REALLOC_MIN + 1)` vs
        // `Some(REALLOC_MIN)`): a differing second publication of the
        // realloc-move minimum must count exactly one THP-tuple conflict.
        full(
            LargeThpMode::Always,
            16 * MIB,
            1024 * MIB,
            LargeThpGradient::EAGER,
        )
        .huge_page_realloc_min_bytes(0),
        full(
            LargeThpMode::Always,
            16 * MIB,
            1024 * MIB,
            LargeThpGradient::EAGER,
        )
        .huge_page_realloc_min_bytes(REALLOC_MIN + 1),
    ];
    for (i, cfg) in others.into_iter().enumerate() {
        let b = cfg.dbg_resolved_thp_tuple();
        assert_ne!(b, a, "candidate {i} must differ from the winner");
        let before = AllocCore::dbg_thp_tuple_conflicts();
        materialise(cfg);
        assert_eq!(
            AllocCore::dbg_thp_tuple_conflicts(),
            before + 1,
            "candidate {i}: exactly one conflict"
        );
        assert_eq!(
            AllocCore::dbg_thp_tuple(),
            a,
            "candidate {i}: no knob leaks"
        );
    }

    let before = AllocCore::dbg_thp_tuple_conflicts();
    materialise(full(
        LargeThpMode::Always,
        16 * MIB,
        1024 * MIB,
        LargeThpGradient::EAGER,
    ));
    assert_eq!(
        AllocCore::dbg_thp_tuple_conflicts(),
        before,
        "identical tuple adds none"
    );
    assert_eq!(AllocCore::dbg_thp_tuple(), a);
    assert_eq!(
        config_conflicts_total(),
        config_conflicts_before,
        "THP tuple conflicts are separate from config_conflicts_total (per-heap re-claim/fallback policy mismatches)"
    );
}
