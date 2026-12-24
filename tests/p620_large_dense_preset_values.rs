//! P620: the public dense Large preset `LargeCacheConfig::large_dense()`
//! reproduces the measured `p606_u256k` arm value-for-value.
//!
//! The test builds the raw public-setter recipe in the test and asserts
//! field-by-field equality with the constructor for every stored field and
//! for the resolved accessors, plus literal values for every knob.
//! Counterfactual: without the constructor this file does not compile; a
//! constructor drifting in any single field fails an assertion here.
#![cfg(feature = "alloc-decommit")]

use core::time::Duration;

use sefer_alloc::{
    LargeCacheConfig, LargeCacheMode, LargeThpGradient, LargeThpMode, SmallSegmentPoolConfig,
    ThpExtent, ThpOrigins,
};

const PRESET: LargeCacheConfig =
    LargeCacheConfig::large_dense(sefer_alloc::CachedPayloadDecommit::Keep);

fn recipe() -> LargeCacheConfig {
    let pool = SmallSegmentPoolConfig::new()
        .pool_segments(4)
        .pool_byte_cap(4 << 22);
    #[cfg(feature = "small-pool-adaptive")]
    let pool = pool
        .adaptive_pool_segments(32)
        .adaptive_pool_byte_cap(32 << 22);
    LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .budget_bytes(2 << 30)
        .headroom_bytes(2 << 30)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(256 << 10)
        .huge_page_extent(ThpExtent::UsablePrefix)
        .pool(pool)
}

#[test]
fn large_dense_equals_recipe_and_literals_field_by_field() {
    let preset = PRESET;
    let recipe = recipe();

    assert_eq!(preset.budget_bytes, Some(2 << 30));
    assert_eq!(preset.headroom_bytes, Some(2 << 30));
    assert_eq!(preset.decay_interval_ms, None);
    assert_eq!(preset.decay_rate_percent, None);
    assert_eq!(preset.mode, None);
    assert_eq!(preset.depot_budget_bytes, None);
    assert_eq!(preset.route_pin_cache_slots, None);
    assert_eq!(preset.huge_page_after_segments, None);
    assert_eq!(preset.huge_page_mode, Some(LargeThpMode::Always));
    assert_eq!(preset.huge_page_block_min_bytes, Some(256 << 10));
    assert_eq!(preset.huge_page_budget_bytes, None);
    assert_eq!(preset.huge_page_gradient, None);
    assert_eq!(preset.huge_page_extent, Some(ThpExtent::UsablePrefix));
    assert_eq!(preset.huge_page_origins, None);
    assert_eq!(preset.huge_page_realloc_min_bytes, None);

    assert_eq!(preset.pool.pool_segments, Some(4));
    assert_eq!(preset.pool.pool_byte_cap, Some(4 << 22));
    #[cfg(feature = "small-pool-adaptive")]
    {
        assert_eq!(preset.pool.adaptive_pool_segments, Some(32));
        assert_eq!(preset.pool.adaptive_pool_byte_cap, Some(32 << 22));
    }

    assert_eq!(preset.budget_bytes, recipe.budget_bytes);
    assert_eq!(preset.headroom_bytes, recipe.headroom_bytes);
    assert_eq!(preset.decay_interval_ms, recipe.decay_interval_ms);
    assert_eq!(preset.decay_rate_percent, recipe.decay_rate_percent);
    assert_eq!(preset.mode, recipe.mode);
    assert_eq!(preset.depot_budget_bytes, recipe.depot_budget_bytes);
    assert_eq!(preset.route_pin_cache_slots, recipe.route_pin_cache_slots);
    assert_eq!(
        preset.huge_page_after_segments,
        recipe.huge_page_after_segments
    );
    assert_eq!(preset.huge_page_mode, recipe.huge_page_mode);
    assert_eq!(
        preset.huge_page_block_min_bytes,
        recipe.huge_page_block_min_bytes
    );
    assert_eq!(preset.huge_page_budget_bytes, recipe.huge_page_budget_bytes);
    assert_eq!(preset.huge_page_gradient, recipe.huge_page_gradient);
    assert_eq!(preset.huge_page_extent, recipe.huge_page_extent);
    assert_eq!(preset.huge_page_origins, recipe.huge_page_origins);
    assert_eq!(
        preset.huge_page_realloc_min_bytes,
        recipe.huge_page_realloc_min_bytes
    );
    assert_eq!(preset.pool.pool_segments, recipe.pool.pool_segments);
    assert_eq!(preset.pool.pool_byte_cap, recipe.pool.pool_byte_cap);
    #[cfg(feature = "small-pool-adaptive")]
    {
        assert_eq!(
            preset.pool.adaptive_pool_segments,
            recipe.pool.adaptive_pool_segments
        );
        assert_eq!(
            preset.pool.adaptive_pool_byte_cap,
            recipe.pool.adaptive_pool_byte_cap
        );
    }

    // Resolved accessors: fixed value plus the existing defaults for unset knobs.
    for cfg in [preset, recipe] {
        assert_eq!(cfg.resolved_budget_bytes(), Some(2 << 30));
        assert_eq!(cfg.resolved_headroom_bytes(), 2 << 30);
        assert_eq!(cfg.resolved_decay_interval(), Duration::from_millis(1000));
        assert_eq!(cfg.resolved_decay_rate_bp(), 1000);
        assert_eq!(cfg.resolved_mode(), LargeCacheMode::Lazy);
        assert_eq!(cfg.resolved_depot_budget_bytes(), 1 << 20);
        assert_eq!(cfg.resolved_route_pin_cache_slots(), 32);
        assert_eq!(cfg.resolved_huge_page_after_segments(), 1);
        let pool = cfg.resolved_pool();
        assert_eq!(pool.resolved_pool_segments(), 4);
        assert_eq!(pool.resolved_pool_byte_cap(), 16 << 20);
        #[cfg(feature = "small-pool-adaptive")]
        {
            assert_eq!(pool.resolved_adaptive_pool_segments(), 32);
            assert_eq!(pool.resolved_adaptive_pool_byte_cap(), 128 << 20);
        }
        let tuple = cfg.resolved_thp_tuple();
        assert_eq!(tuple.mode, LargeThpMode::Always);
        assert_eq!(tuple.min_bytes, 256 << 10);
        assert_eq!(tuple.budget_bytes, 0);
        assert_eq!(tuple.gradient, LargeThpGradient::CAUTIOUS);
        assert_eq!(tuple.extent, ThpExtent::UsablePrefix);
        assert_eq!(tuple.origins, ThpOrigins::Both);
        assert_eq!(tuple.huge_page_realloc_min_bytes, None);
    }

    #[cfg(feature = "internals")]
    {
        use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpTuple;
        let expected = {
            let mut thp = ThpTuple::DEFAULT;
            thp.mode = LargeThpMode::Always;
            thp.min_bytes = 256 << 10;
            thp.budget_bytes = 0;
            thp.gradient = LargeThpGradient::CAUTIOUS;
            thp.extent = ThpExtent::UsablePrefix;
            thp.origins = ThpOrigins::Both;
            thp.huge_page_realloc_min_bytes = None;
            thp
        };
        assert_eq!(preset.dbg_resolved_thp_tuple(), expected);
        assert_eq!(recipe.dbg_resolved_thp_tuple(), expected);
    }
}
