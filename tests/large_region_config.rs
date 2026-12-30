//! `large-region`: how the shared-region knobs resolve (P654 design sections
//! 1.1 to 1.4).
#![cfg(feature = "large-region")]

use sefer_alloc::{
    CachedPayloadDecommit, LargeCacheConfig, LargeCachePolicy, LargeRegionConfig, LargeRegionMode,
    LargeThpMode, Profile, ResolvedLargeRegion, SmallPoolPolicy, SmallSegmentPoolConfig,
};

const MIB: usize = 1 << 20;
const GIB: usize = 1 << 30;

fn base() -> LargeCacheConfig {
    LargeCacheConfig::new(CachedPayloadDecommit::Keep)
}

fn knobs(mode: LargeRegionMode) -> LargeRegionConfig {
    LargeRegionConfig::new().mode(mode)
}

fn resolve(config: LargeCacheConfig, region: LargeRegionConfig) -> ResolvedLargeRegion {
    config.large_region(region).resolved_large_region()
}

fn always(region: fn(LargeRegionConfig) -> LargeRegionConfig) -> ResolvedLargeRegion {
    resolve(base(), region(knobs(LargeRegionMode::Always)))
}

/// Rejects: a default mode other than `Auto`, and switched-off configs that
/// keep sizes and so compare unequal.
#[test]
fn unset_is_auto_and_off_resolves_to_nothing() {
    assert_eq!(base().resolved_large_region().mode(), LargeRegionMode::Auto);
    let off = resolve(base(), knobs(LargeRegionMode::Off));
    assert_eq!(off.mode(), LargeRegionMode::Off);
    assert_eq!(off.region_bytes(), 0);
    assert_eq!(off.max_bytes(), 0);
    assert_eq!(off.max_block_bytes(), 0);
    assert_eq!(off.idle_bytes(), 0);
    assert!(!off.uses_share());
    let sized = knobs(LargeRegionMode::Off)
        .region_bytes(GIB)
        .idle_bytes(GIB);
    assert_eq!(resolve(base(), sized), off);
    assert_eq!(core::mem::size_of::<ResolvedLargeRegion>(), 8);
}

/// Rejects: a changed default.
#[test]
fn defaults() {
    for mode in [LargeRegionMode::Always, LargeRegionMode::Auto] {
        let got = resolve(base(), knobs(mode));
        assert_eq!(got.mode(), mode);
        assert_eq!(got.region_bytes(), 256 * MIB);
        assert_eq!(got.max_bytes() as u64, 4 * GIB as u64);
        assert_eq!(got.max_block_bytes(), 32 * MIB);
        assert_eq!(got.idle_bytes(), 256 * MIB);
        assert!(got.uses_share());
    }
}

/// Rejects: each clamp or rounding of `region_bytes` and `max_bytes` removed.
#[test]
fn region_and_total_are_clamped() {
    assert_eq!(always(|r| r.region_bytes(0)).region_bytes(), 64 * MIB);
    assert_eq!(always(|r| r.region_bytes(usize::MAX)).region_bytes(), GIB);
    assert_eq!(
        always(|r| r.region_bytes(511 * MIB)).region_bytes(),
        256 * MIB
    );
    assert_eq!(always(|r| r.max_bytes(0)).mode(), LargeRegionMode::Off);
    assert_eq!(always(|r| r.max_bytes(1)).max_bytes(), 256 * MIB);
    assert_eq!(always(|r| r.max_bytes(700 * MIB)).max_bytes(), 512 * MIB);
    let most = always(|r| r.region_bytes(64 * MIB).max_bytes(usize::MAX));
    assert_eq!(most.max_bytes() as u64, 64 * 64 * MIB as u64);
}

/// Rejects: each clamp or rounding of `max_block_bytes` removed.
#[test]
fn block_limit_is_clamped() {
    assert_eq!(always(|r| r.max_block_bytes(0)).max_block_bytes(), MIB);
    let half = always(|r| r.region_bytes(64 * MIB).max_block_bytes(usize::MAX));
    assert_eq!(half.max_block_bytes(), 32 * MIB);
    let odd = always(|r| r.max_block_bytes(2 * MIB + 100_000));
    assert_eq!(odd.max_block_bytes(), 2 * MIB + 65_536);
}

/// Rejects: the idle limit not rounded or not saturated, and a share added to
/// an explicit limit.
#[test]
fn idle_limit() {
    let fixed = always(|r| r.idle_bytes(5 * MIB));
    assert_eq!(fixed.idle_bytes(), 4 * MIB);
    assert!(!fixed.uses_share());
    assert_eq!(always(|r| r.idle_bytes(0)).idle_bytes(), 0);
    let huge = always(|r| r.idle_bytes(usize::MAX)).idle_bytes();
    assert_eq!(huge, (u16::MAX as usize).saturating_mul(2 * MIB));
    let tall = base().headroom_bytes(GIB);
    assert_eq!(
        resolve(tall, knobs(LargeRegionMode::Always)).idle_bytes(),
        GIB
    );
}

/// `(Auto, Always)` under one more setting.
fn both(config: LargeCacheConfig) -> (ResolvedLargeRegion, ResolvedLargeRegion) {
    (
        resolve(config, knobs(LargeRegionMode::Auto)),
        resolve(config, knobs(LargeRegionMode::Always)),
    )
}

/// Rejects: the huge-page `Off` or budget row removed, or a zero budget
/// (unlimited) treated as one.
#[test]
fn a_huge_page_off_mode_or_budget_switches_regions_off() {
    for config in [
        base().huge_page_mode(LargeThpMode::Off),
        base().huge_page_budget_bytes(1),
    ] {
        let (auto, forced) = both(config);
        assert_eq!(auto.mode(), LargeRegionMode::Off);
        assert_eq!(forced.mode(), LargeRegionMode::Off);
    }
    let unlimited = both(base().huge_page_budget_bytes(0)).1;
    assert_eq!(unlimited.mode(), LargeRegionMode::Always);
}

/// Rejects: the other-huge-page-knob row removed or applied to `Always`.
#[test]
fn another_huge_page_knob_switches_auto_off() {
    for config in [
        base().huge_page_mode(LargeThpMode::Always),
        base().huge_page_block_min_bytes(MIB),
        base().huge_page_budget_bytes(0),
    ] {
        let (auto, forced) = both(config);
        assert_eq!(auto.mode(), LargeRegionMode::Off);
        assert_eq!(forced.mode(), LargeRegionMode::Always);
    }
}

/// Rejects: each row that leaves `Always` on without a share removed.
#[test]
fn settings_that_switch_peak_retention_off() {
    let pool = SmallSegmentPoolConfig::new().pool_segments(8);
    for config in [
        base().budget_bytes(GIB),
        LargeCacheConfig::new(CachedPayloadDecommit::Release),
        base().headroom_bytes(255 * MIB),
        base().pool(pool),
        base().peak_retention_bytes(0),
        LargeCacheConfig::large_dense(CachedPayloadDecommit::Keep),
    ] {
        let (auto, forced) = both(config);
        assert_eq!(auto.mode(), LargeRegionMode::Off);
        assert_eq!(forced.mode(), LargeRegionMode::Always);
        assert!(!forced.uses_share());
    }
}

/// Rejects: the budget cap or the `Release` idle row removed.
#[test]
fn budget_and_release_bound_the_idle_memory() {
    let capped = both(base().budget_bytes(8 * MIB)).1;
    assert_eq!(capped.idle_bytes(), 8 * MIB);
    let explicit = knobs(LargeRegionMode::Always).idle_bytes(GIB);
    assert_eq!(
        resolve(base().budget_bytes(8 * MIB), explicit).idle_bytes(),
        8 * MIB
    );
    let release = LargeCacheConfig::new(CachedPayloadDecommit::Release);
    assert_eq!(resolve(release, explicit).idle_bytes(), 0);
}

/// Rejects: the region values left out of the live-config comparison, so a
/// differing later config of a heap slot is not counted. 64-bit Linux only:
/// elsewhere regions are off under every config.
#[cfg(all(
    feature = "alloc-global",
    feature = "internals",
    not(feature = "hardened"),
    not(feature = "numa-aware"),
    target_os = "linux",
    target_pointer_width = "64"
))]
#[test]
fn a_differing_region_config_is_a_conflict() {
    let with = |region| base().large_region(region);
    let core = sefer_alloc::AllocCore::new_with_config(with(knobs(LargeRegionMode::Always)))
        .expect("primordial");
    let same = knobs(LargeRegionMode::Always).region_bytes(256 * MIB);
    assert!(core.live_config_matches(&with(same)));
    for other in [
        LargeRegionConfig::new(),
        knobs(LargeRegionMode::Always).region_bytes(GIB),
        knobs(LargeRegionMode::Always).idle_bytes(0),
    ] {
        assert!(!core.live_config_matches(&with(other)));
    }
}

/// Section 5 of `docs/CONFIGURATION.md`: the settings it calls safe leave
/// `Auto` and its share on. Rejects: one of them counted as an explicit
/// huge-page, budget or pool setting.
#[test]
fn settings_documented_as_safe_leave_auto_on() {
    for config in [
        base().huge_page_after_segments(0),
        base().primordial_huge_page(true),
        base().depot_budget_bytes(0),
        base().route_pin_cache_slots(8),
        base().decay_interval_ms(1).decay_rate_percent(100),
        base().peak_retention_bytes(64 * MIB),
        base().headroom_bytes(GIB),
        LargeCacheConfig::for_profile(Profile::new(), CachedPayloadDecommit::Keep),
    ] {
        let got = config.resolved_large_region();
        assert_eq!(got.mode(), LargeRegionMode::Auto);
        assert!(got.uses_share());
    }
}

/// Section 5 of `docs/CONFIGURATION.md`: the presets it lists switch `Auto`
/// off. Rejects: a preset that no longer carries the setting named there.
#[test]
fn presets_documented_as_unsafe_switch_auto_off() {
    let profile = |p| LargeCacheConfig::for_profile(p, CachedPayloadDecommit::Keep);
    for config in [
        LargeCacheConfig::low_memory(CachedPayloadDecommit::Keep),
        LargeCacheConfig::large_dense(CachedPayloadDecommit::Keep),
        profile(Profile::new().small_pool(SmallPoolPolicy::Throughput)),
        profile(Profile::new().large_cache(LargeCachePolicy::Trimmed64MiB)),
        profile(Profile::new().large_cache(LargeCachePolicy::LowHeadroom)),
    ] {
        assert_eq!(config.resolved_large_region().mode(), LargeRegionMode::Off);
    }
}
