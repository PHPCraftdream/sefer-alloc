//! Task #332 stage A acceptance: explicit first-config-wins / conflict
//! integration for the NEW large-THP fields (`huge_page_extent`,
//! `huge_page_origins`) — not merely `has_explicit_thp_knob`. One test,
//! process-global: a config that sets only the new knobs publishes the whole
//! resolved tuple and wins; later configs changing only the extent, only the
//! origins, each count exactly one conflict and leave the winner's tuple in
//! force; re-materialising the winner counts nothing.
#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]

use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpTuple;
use sefer_alloc::alloc_core::AllocCore;
use sefer_alloc::{LargeCacheConfig, ThpExtent, ThpOrigins};

fn materialise(cfg: LargeCacheConfig) {
    let core = AllocCore::new_with_config(cfg).expect("primordial");
    drop(core);
}

#[test]
fn new_thp_fields_first_config_wins_and_conflicts_count() {
    // Fresh process: tuple must start at the shipped default with no conflicts.
    assert_eq!(AllocCore::dbg_thp_tuple(), ThpTuple::DEFAULT);
    assert_eq!(AllocCore::dbg_thp_tuple_conflicts(), 0);

    // Winner: explicit NEW knobs only (extent + origins); every other knob
    // unset, so it exercises publication by the new fields alone.
    let winner_cfg = || {
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .huge_page_extent(ThpExtent::UsablePrefix)
            .huge_page_origins(ThpOrigins::AllocOnly)
    };
    let winner = winner_cfg().dbg_resolved_thp_tuple();
    // The resolution itself: explicit new knobs, defaults elsewhere, so any
    // later deviation in the published tuple is attributable field-by-field.
    assert_eq!(winner.extent, ThpExtent::UsablePrefix);
    assert_eq!(winner.origins, ThpOrigins::AllocOnly);
    assert_eq!(winner.mode, ThpTuple::DEFAULT.mode);
    assert_eq!(winner.min_bytes, ThpTuple::DEFAULT.min_bytes);
    assert_eq!(winner.budget_bytes, ThpTuple::DEFAULT.budget_bytes);
    assert_eq!(winner.gradient, ThpTuple::DEFAULT.gradient);

    materialise(winner_cfg());
    // The FULL resolved tuple is published, new fields included.
    assert_eq!(AllocCore::dbg_thp_tuple(), winner);
    assert_eq!(AllocCore::dbg_thp_tuple_conflicts(), 0);

    // Extent-only deviation: the published extent (UsablePrefix) wins and the
    // challenger counts exactly one conflict.
    materialise(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .huge_page_extent(ThpExtent::PayloadPrefix),
    );
    assert_eq!(
        AllocCore::dbg_thp_tuple(),
        winner,
        "first-config-wins keeps the winner's extent"
    );
    assert_eq!(AllocCore::dbg_thp_tuple_conflicts(), 1);

    // Origins-only deviation: the published origins (AllocOnly) win and the
    // challenger counts exactly one conflict.
    materialise(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .huge_page_origins(ThpOrigins::Both),
    );
    assert_eq!(
        AllocCore::dbg_thp_tuple(),
        winner,
        "first-config-wins keeps the winner's origins"
    );
    assert_eq!(AllocCore::dbg_thp_tuple_conflicts(), 2);

    // Re-materialising the identical winner tuple is not a conflict.
    materialise(winner_cfg());
    assert_eq!(AllocCore::dbg_thp_tuple_conflicts(), 2);
    assert_eq!(AllocCore::dbg_thp_tuple(), winner);
}
