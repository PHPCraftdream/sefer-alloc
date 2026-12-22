//! P620: first-config-wins interaction and the TWO conflict counters for the
//! dense Large preset `LargeCacheConfig::large_dense()`.
//!
//! - THP-tuple counter: a differing THP-only publication increments
//!   `dbg_thp_tuple_conflicts()` once, leaves the first tuple in force, and
//!   does NOT increment `config_conflicts_total()`.
//! - Per-heap counter: a recycled, already-materialised slot re-claimed with
//!   a different budget/pool is absorbed (first claim wins) and increments
//!   `config_conflicts_total()` once; an equal-valued re-claim adds none;
//!   explicit setters chained after the preset win.
//!
//! Counterfactual: without the second differing publication both counters
//! must stay at their baseline deltas of 0; a counting or absorption
//! regression fails the assertions below.
//! Compiled only under `alloc-decommit` + `internals` (the file-level gate).
#![cfg(all(feature = "alloc-decommit", feature = "internals"))]

#[cfg(any(
    all(feature = "alloc-global", feature = "internals"),
    all(
        feature = "bench-internals",
        feature = "internals",
        not(feature = "numa-aware")
    )
))]
static SERIAL: std::sync::Mutex<()> = std::sync::Mutex::new(());

#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    not(feature = "numa-aware")
))]
#[test]
fn thp_tuple_conflict_is_separate_from_per_heap_config_conflicts() {
    use sefer_alloc::alloc_core::AllocCore;
    use sefer_alloc::LargeCacheConfig;

    let _guard = SERIAL
        .lock()
        .unwrap_or_else(|poisoned| poisoned.into_inner());
    let preset = LargeCacheConfig::large_dense(sefer_alloc::CachedPayloadDecommit::Keep);
    let preset_tuple = preset.resolved_thp_tuple();
    let tuple_before = AllocCore::dbg_thp_tuple_conflicts();
    #[cfg(feature = "alloc-global")]
    let config_before = sefer_alloc::registry::config_conflicts_total();

    // Counterfactual baseline: the preset tuple is published once and is
    // not a per-heap config conflict.
    let core = AllocCore::new_with_config(preset).expect("primordial");
    drop(core);
    assert_eq!(AllocCore::dbg_thp_tuple(), preset_tuple);
    assert_eq!(
        AllocCore::dbg_thp_tuple_conflicts(),
        tuple_before,
        "first preset tuple publication adds no tuple conflict"
    );
    #[cfg(feature = "alloc-global")]
    assert_eq!(
        sefer_alloc::registry::config_conflicts_total(),
        config_before,
        "preset publication is not a per-heap config conflict"
    );

    // An identical re-publication adds nothing either.
    let core = AllocCore::new_with_config(preset).expect("primordial");
    drop(core);
    assert_eq!(AllocCore::dbg_thp_tuple_conflicts(), tuple_before);
    assert_eq!(AllocCore::dbg_thp_tuple(), preset_tuple);

    // A THP-only differing publication: ignored (first tuple wins whole),
    // exactly one tuple conflict, and the per-heap counter unchanged.
    let differing = LargeCacheConfig::large_dense(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_block_min_bytes(4 << 20);
    assert_ne!(differing.resolved_thp_tuple(), preset_tuple);
    let core = AllocCore::new_with_config(differing).expect("primordial");
    drop(core);
    assert_eq!(
        AllocCore::dbg_thp_tuple(),
        preset_tuple,
        "first THP tuple wins whole"
    );
    assert_eq!(
        AllocCore::dbg_thp_tuple_conflicts(),
        tuple_before + 1,
        "a THP-only difference counts one tuple conflict"
    );
    #[cfg(feature = "alloc-global")]
    assert_eq!(
        sefer_alloc::registry::config_conflicts_total(),
        config_before,
        "THP-only difference must not increment config_conflicts_total()"
    );

    // Another identical winner tuple adds none.
    let core = AllocCore::new_with_config(preset).expect("primordial");
    drop(core);
    assert_eq!(AllocCore::dbg_thp_tuple_conflicts(), tuple_before + 1);
    assert_eq!(AllocCore::dbg_thp_tuple(), preset_tuple);
}

#[cfg(all(feature = "alloc-global", feature = "internals"))]
#[test]
fn preset_recycled_slot_first_claim_wins_and_counts_one_config_conflict() {
    use sefer_alloc::registry::{bootstrap, config_conflicts_total, HeapRegistry};
    use sefer_alloc::{LargeCacheConfig, SmallSegmentPoolConfig};

    let _guard = SERIAL
        .lock()
        .unwrap_or_else(|poisoned| poisoned.into_inner());
    let _ = bootstrap::ensure();
    let preset = LargeCacheConfig::large_dense(sefer_alloc::CachedPayloadDecommit::Keep);
    let before = config_conflicts_total();

    // First claim materialises the slot with the preset.
    let mut lease = HeapRegistry::dbg_claim_lease_with_config(preset).expect("claim");
    let slot = lease.slot_index();
    #[cfg(feature = "bench-internals")]
    {
        let core = lease.core();
        assert_eq!(core.dbg_large_cache_budget(), Some(2 << 30));
        assert_eq!(core.dbg_pool_cap(), 4);
        #[cfg(feature = "small-pool-adaptive")]
        assert_eq!(core.dbg_adaptive_pool_ceiling(), 32);
    }
    #[cfg(not(feature = "bench-internals"))]
    let _ = lease.core();
    drop(lease);
    assert_eq!(
        config_conflicts_total(),
        before,
        "first claim is not a conflict"
    );

    // Recycled-slot re-claim with a DIFFERENT budget and pool: absorbed
    // (first claim wins) and counted exactly once.
    let differing = LargeCacheConfig::large_dense(sefer_alloc::CachedPayloadDecommit::Keep)
        .budget_bytes(1 << 30)
        .pool(
            SmallSegmentPoolConfig::new()
                .pool_segments(8)
                .pool_byte_cap(8 << 22),
        );
    let mut other = HeapRegistry::dbg_claim_lease_with_config(differing).expect("re-claim");
    assert_eq!(other.slot_index(), slot, "the recycled slot is reused");
    assert_eq!(
        config_conflicts_total(),
        before + 1,
        "a differing re-claim of an already-materialised slot counts one conflict"
    );
    #[cfg(feature = "bench-internals")]
    {
        let core = other.core();
        assert_eq!(
            core.dbg_large_cache_budget(),
            Some(2 << 30),
            "first claim keeps the preset budget"
        );
        assert_eq!(core.dbg_pool_cap(), 4, "first claim keeps the preset pool");
        #[cfg(feature = "small-pool-adaptive")]
        assert_eq!(core.dbg_adaptive_pool_ceiling(), 32);
    }
    #[cfg(not(feature = "bench-internals"))]
    let _ = other.core();
    drop(other);

    // Equal-valued re-claim of the recycled slot adds no conflict.
    let same = HeapRegistry::dbg_claim_lease_with_config(LargeCacheConfig::large_dense(
        sefer_alloc::CachedPayloadDecommit::Keep,
    ))
    .expect("same-valued re-claim");
    assert_eq!(same.slot_index(), slot);
    assert_eq!(
        config_conflicts_total(),
        before + 1,
        "an equal-valued re-claim adds none"
    );
    drop(same);

    // Explicit setters chained after the preset win at resolution time.
    let explicit = LargeCacheConfig::large_dense(sefer_alloc::CachedPayloadDecommit::Keep)
        .budget_bytes(3 << 30);
    assert_eq!(explicit.budget_bytes, Some(3 << 30));
    assert_eq!(explicit.resolved_budget_bytes(), Some(3 << 30));
    assert_eq!(explicit.headroom_bytes, preset.headroom_bytes);
    assert_eq!(explicit.huge_page_mode, preset.huge_page_mode);
    assert_eq!(explicit.pool.pool_segments, preset.pool.pool_segments);
    let pool_override = LargeCacheConfig::large_dense(sefer_alloc::CachedPayloadDecommit::Keep)
        .pool(SmallSegmentPoolConfig::new().pool_segments(0));
    assert_eq!(pool_override.pool.pool_segments, Some(0));
    assert_eq!(pool_override.budget_bytes, preset.budget_bytes);
}
