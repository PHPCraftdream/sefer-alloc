//! P620: `LargeCacheConfig::large_dense()` is opt-in only — every default
//! chain stays exactly as it was (no preset value leaks into `new()`,
//! `for_profile()`, `Profile::new()` or
//! `SeferAlloc::new(CachedPayloadDecommit::Keep)`).
//!
//! P623: `decommit_cached_payload` is a mandatory explicit choice
//! (`CachedPayloadDecommit`), with `Keep` preserving the unchanged default
//! behavior for every default chain.
//!
//! Counterfactual: a default field changing, or the preset leaking into any
//! default constructor, fails a pinned literal or a not-equal assertion here.
#![cfg(all(feature = "alloc-global", feature = "alloc-decommit"))]

use core::time::Duration;
use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{
    CachedPayloadDecommit, LargeCacheConfig, LargeCacheMode, LargeThpGradient, LargeThpMode,
    Profile, SeferAlloc, ThpExtent, ThpOrigins,
};

const MIB: usize = 1024 * 1024;

fn exercise(alloc: &SeferAlloc, tag: u8) {
    const SIZE: usize = 8 * MIB;
    let layout = Layout::from_size_align(SIZE, 8).unwrap();
    // SAFETY: `alloc` is a valid GlobalAlloc face and the layout is nonzero.
    let p = unsafe { alloc.alloc(layout) };
    assert!(!p.is_null());
    // SAFETY: `p` is a live allocation of SIZE bytes.
    unsafe {
        *p = tag;
        *p.add(SIZE - 1) = tag.wrapping_add(1);
    }
    // SAFETY: `p` came from the matching `alloc` call above.
    unsafe { alloc.dealloc(p, layout) };
}

fn assert_default_config(cfg: LargeCacheConfig) {
    assert_eq!(cfg.budget_bytes, None);
    assert_eq!(cfg.decommit_cached_payload, CachedPayloadDecommit::Keep);
    assert_eq!(cfg.headroom_bytes, None);
    assert_eq!(cfg.decay_interval_ms, None);
    assert_eq!(cfg.decay_rate_percent, None);
    assert_eq!(cfg.mode, None);
    assert_eq!(cfg.depot_budget_bytes, None);
    assert_eq!(cfg.route_pin_cache_slots, None);
    assert_eq!(cfg.huge_page_after_segments, None);
    assert_eq!(cfg.huge_page_mode, None);
    assert_eq!(cfg.huge_page_block_min_bytes, None);
    assert_eq!(cfg.huge_page_budget_bytes, None);
    assert_eq!(cfg.huge_page_gradient, None);
    assert_eq!(cfg.huge_page_extent, None);
    assert_eq!(cfg.huge_page_origins, None);
    assert_eq!(cfg.huge_page_realloc_min_bytes, None);
    assert_eq!(cfg.pool.pool_segments, None);
    assert_eq!(cfg.pool.pool_byte_cap, None);
    #[cfg(feature = "small-pool-adaptive")]
    {
        assert_eq!(cfg.pool.adaptive_pool_segments, None);
        assert_eq!(cfg.pool.adaptive_pool_byte_cap, None);
    }

    assert_eq!(cfg.resolved_headroom_bytes(), 256 * MIB);
    assert_eq!(cfg.resolved_decay_interval(), Duration::from_millis(1000));
    assert_eq!(cfg.resolved_decay_rate_bp(), 1000);
    assert_eq!(cfg.resolved_mode(), LargeCacheMode::Lazy);
    assert_eq!(cfg.resolved_depot_budget_bytes(), MIB);
    assert_eq!(cfg.resolved_route_pin_cache_slots(), 32);
    assert_eq!(cfg.resolved_huge_page_after_segments(), 1);
    #[cfg(all(
        feature = "large-cache-extended",
        not(feature = "large-cache-adaptive")
    ))]
    assert_eq!(cfg.resolved_budget_bytes(), Some(256 * MIB));
    #[cfg(not(all(
        feature = "large-cache-extended",
        not(feature = "large-cache-adaptive")
    )))]
    assert_eq!(cfg.resolved_budget_bytes(), None);

    let pool = cfg.resolved_pool();
    assert_eq!(pool.resolved_pool_segments(), 4);
    assert_eq!(pool.resolved_pool_byte_cap(), 16 * MIB);
    #[cfg(feature = "small-pool-adaptive")]
    {
        assert_eq!(pool.resolved_adaptive_pool_segments(), 64);
        assert_eq!(pool.resolved_adaptive_pool_byte_cap(), 256 * MIB);
    }

    let default_thp_mode = if cfg!(all(
        target_os = "linux",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    )) {
        LargeThpMode::Always
    } else {
        LargeThpMode::Off
    };
    let tuple = cfg.resolved_thp_tuple();
    assert_eq!(tuple.mode, default_thp_mode);
    assert_eq!(tuple.min_bytes, 8 * MIB);
    assert_eq!(tuple.budget_bytes, 0);
    assert_eq!(tuple.gradient, LargeThpGradient::CAUTIOUS);
    assert_eq!(tuple.extent, ThpExtent::PayloadPrefix);
    assert_eq!(tuple.origins, ThpOrigins::Both);
    assert_eq!(tuple.huge_page_realloc_min_bytes, None);

    // No preset value appears in any default chain.
    let preset = LargeCacheConfig::large_dense(CachedPayloadDecommit::Keep);
    assert_ne!(cfg.budget_bytes, preset.budget_bytes);
    assert_ne!(cfg.headroom_bytes, preset.headroom_bytes);
    assert_ne!(cfg.huge_page_mode, preset.huge_page_mode);
    assert_ne!(
        cfg.huge_page_block_min_bytes,
        preset.huge_page_block_min_bytes
    );
    assert_ne!(cfg.huge_page_extent, preset.huge_page_extent);
    assert_ne!(cfg.pool.pool_segments, preset.pool.pool_segments);
    assert_ne!(cfg.pool.pool_byte_cap, preset.pool.pool_byte_cap);
    #[cfg(feature = "small-pool-adaptive")]
    {
        assert_ne!(
            cfg.pool.adaptive_pool_segments,
            preset.pool.adaptive_pool_segments
        );
        assert_ne!(
            cfg.pool.adaptive_pool_byte_cap,
            preset.pool.adaptive_pool_byte_cap
        );
    }
    assert_ne!(
        cfg.resolved_headroom_bytes(),
        preset.resolved_headroom_bytes()
    );
    assert_ne!(cfg.resolved_budget_bytes(), preset.resolved_budget_bytes());
}

const ALLOC_NEW: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);
const ALLOC_WITH_DEFAULT: SeferAlloc =
    SeferAlloc::with_config(LargeCacheConfig::new(CachedPayloadDecommit::Keep));

#[test]
fn defaults_are_unchanged_and_preset_is_opt_in_only() {
    let new_keep = LargeCacheConfig::new(CachedPayloadDecommit::Keep);
    assert_eq!(new_keep.budget_bytes, None);
    assert!(!new_keep.resolved_decommit_cached_payload());

    let new_release = LargeCacheConfig::new(CachedPayloadDecommit::Release);
    assert_eq!(new_release.budget_bytes, None);
    assert!(new_release.resolved_decommit_cached_payload());

    assert_default_config(new_keep);

    // Profiles remain orthogonal: the default profile is the two-axis
    // default (256 MiB headroom, 4 / 16 MiB pool), never this preset.
    let profile_default =
        LargeCacheConfig::for_profile(Profile::new(), CachedPayloadDecommit::Keep);
    assert_eq!(profile_default.budget_bytes, None);
    assert_eq!(profile_default.huge_page_mode, None);
    assert_eq!(profile_default.huge_page_block_min_bytes, None);
    assert_eq!(profile_default.huge_page_extent, None);
    // A default axis writes nothing; an explicit value would switch
    // `peak-retention` off.
    assert_eq!(profile_default.headroom_bytes, None);
    assert_eq!(profile_default.pool.pool_segments, None);
    assert_eq!(profile_default.pool.pool_byte_cap, None);
    assert_eq!(profile_default.resolved_headroom_bytes(), 256 * MIB);
    let preset = LargeCacheConfig::large_dense(CachedPayloadDecommit::Keep);
    assert_eq!(profile_default.budget_bytes, None);
    assert_ne!(profile_default.budget_bytes, preset.budget_bytes);
    assert_ne!(profile_default.headroom_bytes, preset.headroom_bytes);
    assert_ne!(profile_default.huge_page_mode, preset.huge_page_mode);
    assert_ne!(
        profile_default.huge_page_block_min_bytes,
        preset.huge_page_block_min_bytes
    );
    assert_ne!(profile_default.huge_page_extent, preset.huge_page_extent);

    // The preset forwards the explicit choice too.
    assert!(!preset.resolved_decommit_cached_payload());
    let preset_release = LargeCacheConfig::large_dense(CachedPayloadDecommit::Release);
    assert!(preset_release.resolved_decommit_cached_payload());

    // `SeferAlloc::new(CachedPayloadDecommit::Keep)` and
    // `with_config(LargeCacheConfig::new(CachedPayloadDecommit::Keep))` are
    // const-constructible and both exercise a Large block through GlobalAlloc.
    exercise(&ALLOC_NEW, 0x11);
    exercise(&ALLOC_WITH_DEFAULT, 0x22);

    // Under internals: a recycled registry slot bound first by
    // `SeferAlloc::new(CachedPayloadDecommit::Keep)` and then re-claimed by
    // `with_config(LargeCacheConfig::new(CachedPayloadDecommit::Keep))` must
    // resolve identically (no config conflict). If the constructor choice
    // leaked the preset, the second re-claim would differ from the live slot
    // and count one.
    #[cfg(feature = "internals")]
    {
        use sefer_alloc::registry::config_conflicts_total;
        let before = config_conflicts_total();
        let a = SeferAlloc::new(CachedPayloadDecommit::Keep);
        let t1 = std::thread::spawn(move || exercise(&a, 0x33));
        t1.join().expect("new() worker");
        let b = SeferAlloc::with_config(LargeCacheConfig::new(CachedPayloadDecommit::Keep));
        let t2 = std::thread::spawn(move || exercise(&b, 0x44));
        t2.join().expect("with_config(Keep) worker");
        assert_eq!(
            config_conflicts_total(),
            before,
            "SeferAlloc::new(Keep) and with_config(new(Keep)) must resolve identically"
        );
    }
}
