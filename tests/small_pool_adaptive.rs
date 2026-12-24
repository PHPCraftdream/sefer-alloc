#![cfg(all(
    feature = "alloc-decommit",
    feature = "small-pool-adaptive",
    feature = "internals",
    feature = "bench-internals"
))]

use core::alloc::Layout;
use sefer_alloc::{AllocCore, LargeCacheConfig, SmallSegmentPoolConfig};

const SEGMENT: usize = 4 * 1024 * 1024;
static SERIAL: std::sync::Mutex<()> = std::sync::Mutex::new(());

fn create(cap: usize) -> AllocCore {
    let config = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
        SmallSegmentPoolConfig::new()
            .pool_segments(cap)
            .pool_byte_cap(cap.saturating_mul(SEGMENT))
            .adaptive_pool_segments(32)
            .adaptive_pool_byte_cap(32 * SEGMENT),
    );
    AllocCore::new_with_config(config).expect("allocator init")
}

fn spread(core: &mut AllocCore, layout: Layout, blocks: usize) -> (Vec<*mut u8>, usize) {
    let mut pointers = Vec::with_capacity(blocks);
    let mut segment_bases = std::collections::BTreeSet::new();
    for _ in 0..blocks {
        let ptr = core.alloc(layout);
        assert!(!ptr.is_null());
        segment_bases.insert((ptr as usize) & !(SEGMENT - 1));
        pointers.push(ptr);
    }
    (pointers, segment_bases.len())
}

fn free_all(core: &mut AllocCore, pointers: Vec<*mut u8>, layout: Layout) {
    for ptr in pointers {
        // SAFETY: each pointer is a still-live allocation returned above with this layout.
        unsafe { core.dealloc(ptr, layout) };
    }
}

#[test]
fn observed_live_peak_expands_retention_and_regrow_reuses_without_os_reserve() {
    let _lock = SERIAL.lock().unwrap();
    let mut adaptive = create(4);
    let layout = Layout::from_size_align(256, 8).unwrap();
    let before_payload_decommit = AllocCore::dbg_small_payload_decommit_count();
    let (pointers, segments) = spread(&mut adaptive, layout, 140_000);
    assert!(segments >= 5, "setup must span more than baseline capacity");
    let reserves_before_empty = AllocCore::dbg_segments_reserved_total();
    free_all(&mut adaptive, pointers, layout);
    let pooled = adaptive.dbg_pooled_count();
    assert!(adaptive.dbg_adaptive_pool_target() <= adaptive.dbg_adaptive_pool_ceiling());
    assert!(adaptive.dbg_adaptive_pool_ceiling() > adaptive.dbg_pool_cap());
    assert!(pooled >= 2, "observed peak must grow target beyond floor");
    assert!(
        pooled <= adaptive.dbg_adaptive_pool_ceiling(),
        "adaptive ceiling is hard"
    );
    assert_eq!(adaptive.dbg_pool_cap(), 4, "baseline cap remains fixed");
    assert!(
        pooled > 4,
        "adaptive ceiling permits retention above baseline"
    );
    assert!(
        adaptive.dbg_adaptive_pool_target() >= pooled,
        "target expands to observed live-Small peak"
    );
    assert_eq!(
        AllocCore::dbg_small_payload_decommit_count(),
        before_payload_decommit,
        "pool admission retains committed payload"
    );

    let releases_before_regrow = AllocCore::dbg_segments_released_total();
    let reserves_before_regrow = AllocCore::dbg_segments_reserved_total();
    let reuse_before = adaptive.dbg_small_pool_reuses();
    let (regrown, _) = spread(&mut adaptive, layout, 100_000);
    assert!(
        adaptive.dbg_small_pool_reuses() > reuse_before,
        "actual pooled unlink must be observed"
    );
    assert!(
        adaptive.dbg_pooled_count() < pooled,
        "regrow must unpool reused segments"
    );
    assert_eq!(
        AllocCore::dbg_segments_released_total() - releases_before_regrow,
        0
    );
    assert_eq!(
        AllocCore::dbg_segments_reserved_total() - reserves_before_regrow,
        0
    );
    free_all(&mut adaptive, regrown, layout);
    assert!(AllocCore::dbg_segments_reserved_total() >= reserves_before_empty);
}

#[test]
fn controlled_idle_decay_returns_target_to_floor_on_empty_pool() {
    let _lock = SERIAL.lock().unwrap();
    let mut core = AllocCore::new_with_config(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
            SmallSegmentPoolConfig::new()
                .adaptive_pool_segments(8)
                .adaptive_pool_byte_cap(8 * SEGMENT),
        ),
    )
    .expect("allocator init");
    let layout = Layout::from_size_align(256, 8).unwrap();
    let (pointers, segments) = spread(&mut core, layout, 140_000);
    assert!(segments > 4);
    free_all(&mut core, pointers, layout);
    assert!(
        core.dbg_pooled_count() > 0,
        "baseline pool retains eligible segments"
    );
    assert!(
        core.dbg_drain_small_pool() > 0,
        "test seam empties the pool"
    );
    assert_eq!(core.dbg_pooled_count(), 0);

    core.dbg_set_adaptive_target(6);
    core.dbg_prime_pool_decay_clock();
    let cold = Layout::from_size_align(sefer_alloc::SegmentLayout::SMALL_MAX + 1, 8).unwrap();
    let ptr = core.alloc(cold);
    assert!(!ptr.is_null());
    assert_eq!(
        core.dbg_adaptive_pool_target(),
        5,
        "large allocation cold edge decreases excess target by one on an empty pool"
    );
    // SAFETY: pointer was returned live with `cold`.
    unsafe { core.dealloc(ptr, cold) };

    let mut previous_target = core.dbg_adaptive_pool_target();
    for _ in 0..4 {
        core.dbg_prime_pool_decay_clock();
        let ptr = core.alloc(cold);
        assert!(!ptr.is_null());
        // SAFETY: pointer was returned live with `cold`.
        unsafe { core.dealloc(ptr, cold) };
        let target = core.dbg_adaptive_pool_target();
        assert!(target < previous_target, "decay must decrease the target");
        assert!(target >= 1, "target must stay at or above the floor");
        previous_target = target;
    }
    assert_eq!(core.dbg_adaptive_pool_target(), 1);
}

#[test]
fn zero_adaptive_ceiling_remains_zero_after_empty_pool_decay() {
    let _lock = SERIAL.lock().unwrap();
    let mut core = AllocCore::new_with_config(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
            SmallSegmentPoolConfig::new()
                .pool_segments(0)
                .pool_byte_cap(0)
                .adaptive_pool_segments(0)
                .adaptive_pool_byte_cap(0),
        ),
    )
    .expect("zero-ceiling allocator");
    assert_eq!(core.dbg_adaptive_pool_target(), 0);
    core.dbg_set_adaptive_target(1);
    assert_eq!(core.dbg_adaptive_pool_target(), 0);
    core.dbg_prime_pool_decay_clock();
    let cold = Layout::from_size_align(sefer_alloc::SegmentLayout::SMALL_MAX + 1, 8).unwrap();
    let ptr = core.alloc(cold);
    assert!(!ptr.is_null());
    assert_eq!(core.dbg_adaptive_pool_target(), 0);
    // SAFETY: pointer was returned live with `cold`.
    unsafe { core.dealloc(ptr, cold) };
}

#[test]
fn pooled_payload_decommit_is_distinct_from_reservation_release() {
    let _lock = SERIAL.lock().unwrap();
    let mut core = AllocCore::new_with_config(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
            SmallSegmentPoolConfig::new()
                .pool_segments(32)
                .pool_byte_cap(32 * SEGMENT)
                .adaptive_pool_segments(32)
                .adaptive_pool_byte_cap(32 * SEGMENT),
        ),
    )
    .expect("allocator init");
    let layout = Layout::from_size_align(256, 8).unwrap();
    let mut pointers = Vec::with_capacity(140_000);
    let mut segment_bases = Vec::new();
    let mut retained_ptr = None;
    for _ in 0..140_000 {
        let ptr = core.alloc(layout);
        assert!(!ptr.is_null());
        let base = (ptr as usize) & !(SEGMENT - 1);
        if !segment_bases.contains(&base) {
            segment_bases.push(base);
            // The first base is primordial; retain a pointer in the second
            // distinct non-primordial segment discovered in allocation order.
            if segment_bases.len() == 3 {
                retained_ptr = Some(ptr);
            }
        }
        pointers.push(ptr);
    }
    assert!(
        segment_bases.len() >= 5,
        "setup must span at least five distinct Small segments"
    );
    let retained_ptr = retained_ptr.expect("second distinct segment base");
    let before_payload_decommit = AllocCore::dbg_small_payload_decommit_count();
    free_all(&mut core, pointers, layout);
    assert_eq!(
        core.dbg_pooled_count(),
        segment_bases.len() - 2,
        "exclude primordial and current carve segments from pool eligibility"
    );
    assert_eq!(
        AllocCore::dbg_small_payload_decommit_count(),
        before_payload_decommit
    );

    let releases_before_decommit = AllocCore::dbg_segments_released_total();
    // SAFETY: this allocation identified the second Small segment in allocation
    // order; all allocations are now freed, and that empty segment remains mapped
    // in `core` because it was retained in the pool.
    let before_forced_decommit = AllocCore::dbg_small_payload_decommit_count();
    assert!(unsafe { core.dbg_force_decommit_retain_for(retained_ptr) });
    assert_eq!(core.dbg_is_decommitted_for(retained_ptr), Some(true));
    assert_eq!(
        AllocCore::dbg_small_payload_decommit_count(),
        before_forced_decommit + 1,
        "forced retain decommit counts exactly the payload syscall"
    );
    assert!(
        core.dbg_pooled_count() > 0,
        "payload decommit must not unpool"
    );
    assert_eq!(
        AllocCore::dbg_segments_released_total(),
        releases_before_decommit,
        "payload decommit must not release reservation"
    );

    let drained = core.dbg_drain_small_pool();
    assert!(drained > 0);
    assert!(AllocCore::dbg_segments_released_total() > releases_before_decommit);
}

#[test]
fn zero_cap_release_bound_is_not_payload_decommit_count() {
    let _lock = SERIAL.lock().unwrap();
    let layout = Layout::from_size_align(256, 8).unwrap();
    let mut zero = AllocCore::new_with_config(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
            SmallSegmentPoolConfig::new()
                .pool_segments(0)
                .pool_byte_cap(0)
                .adaptive_pool_segments(32)
                .adaptive_pool_byte_cap(32 * SEGMENT),
        ),
    )
    .expect("zero cap allocator");
    let before_release = AllocCore::dbg_segments_released_total();

    let before_zero_decommit = AllocCore::dbg_small_payload_decommit_count();
    let (ptrs, segments) = spread(&mut zero, layout, 160_000);
    assert!(
        segments >= 3,
        "zero-cap workload must empty releasable segments"
    );
    free_all(&mut zero, ptrs, layout);
    assert_eq!(zero.dbg_adaptive_pool_ceiling(), 0);
    assert_eq!(zero.dbg_pooled_count(), 0);
    assert!(AllocCore::dbg_segments_released_total() > before_release);
    assert_eq!(
        AllocCore::dbg_small_payload_decommit_count(),
        before_zero_decommit
    );
    assert_eq!(
        zero.dbg_segment_state_reconciliation()
            .small_decommitted_retained
            .count,
        0,
        "zero-cap release leaves no decommitted retained payload"
    );

    // Fixed-cap control: retention must settle at the explicit baseline cap.
    // Explicit adaptive values equal to that resolved baseline (2 segments /
    // 2 x SEGMENT bytes) keep the adaptive ceiling from raising retention
    // above 2 segments without a zero ceiling short-circuiting the adaptive
    // code path (both adaptive knobs must be set).
    let fixed_pool = SmallSegmentPoolConfig::new()
        .pool_segments(2)
        .pool_byte_cap(2 * SEGMENT);
    let fixed_pool = fixed_pool
        .adaptive_pool_segments(2)
        .adaptive_pool_byte_cap(2 * SEGMENT);
    let fixed = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(fixed_pool);
    let mut fixed = AllocCore::new_with_config(fixed).expect("fixed control");
    let (ptrs, segments) = spread(&mut fixed, layout, 160_000);
    assert!(segments >= 10);
    let before_fixed_releases = AllocCore::dbg_segments_released_total();

    let before_fixed_decommit = AllocCore::dbg_small_payload_decommit_count();
    free_all(&mut fixed, ptrs, layout);
    assert_eq!(fixed.dbg_pool_cap(), 2);
    assert!(AllocCore::dbg_segments_released_total() > before_fixed_releases);
    assert_eq!(
        AllocCore::dbg_small_payload_decommit_count(),
        before_fixed_decommit
    );
    assert_eq!(
        fixed
            .dbg_segment_state_reconciliation()
            .small_decommitted_retained
            .count,
        0,
        "fixed-cap pooling does not decommit payload"
    );

    let mut capped = AllocCore::new_with_config(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
            SmallSegmentPoolConfig::new()
                .pool_segments(4)
                .pool_byte_cap(4 * SEGMENT)
                .adaptive_pool_segments(6)
                .adaptive_pool_byte_cap(6 * SEGMENT),
        ),
    )
    .expect("ceiling allocator");
    let (ptrs, offered_segments) = spread(&mut capped, layout, 200_000);
    assert!(
        offered_segments >= 10,
        "offer more than six eligible empties after primordial/current segments"
    );
    let before_capped_release = AllocCore::dbg_segments_released_total();

    let before_capped_decommit = AllocCore::dbg_small_payload_decommit_count();
    free_all(&mut capped, ptrs, layout);
    assert_eq!(capped.dbg_pooled_count(), 6);
    assert!(AllocCore::dbg_segments_released_total() > before_capped_release);
    assert_eq!(
        AllocCore::dbg_small_payload_decommit_count(),
        before_capped_decommit
    );
    assert_eq!(
        capped
            .dbg_segment_state_reconciliation()
            .small_decommitted_retained
            .count,
        0,
        "adaptive-cap pooling does not decommit payload"
    );
}

/// Task #612: an explicit baseline is the floor of the adaptive target. Red
/// without it: the target starts at 1 and falls back to 1, so `pool_segments`
/// changes nothing but "0 = off".
#[test]
fn an_explicit_baseline_is_the_floor_of_the_target() {
    let _lock = SERIAL.lock().unwrap();
    let pool = SmallSegmentPoolConfig::new;
    let core = |pool| {
        AllocCore::new_with_config(
            LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(pool),
        )
        .expect("allocator init")
    };
    let mut kept = core(pool().pool_segments(6).pool_byte_cap(6 * SEGMENT));
    assert_eq!(kept.dbg_pool_cap(), 6);
    assert_eq!(kept.dbg_adaptive_pool_target(), 6);
    assert_eq!(kept.dbg_adaptive_pool_ceiling(), 64);

    // Decay of an empty pool stops at the baseline.
    kept.dbg_set_adaptive_target(8);
    let cold = Layout::from_size_align(sefer_alloc::SegmentLayout::SMALL_MAX + 1, 8).unwrap();
    for _ in 0..5 {
        kept.dbg_prime_pool_decay_clock();
        let ptr = kept.alloc(cold);
        assert!(!ptr.is_null());
        // SAFETY: returned live with `cold`.
        unsafe { kept.dealloc(ptr, cold) };
    }
    assert_eq!(kept.dbg_adaptive_pool_target(), 6);

    // Unset: one segment. Explicit adaptive limits win over the baseline; an
    // unset one below the baseline follows it.
    assert_eq!(core(pool()).dbg_adaptive_pool_target(), 1);
    let limited = core(pool().pool_segments(4).adaptive_pool_segments(2));
    assert_eq!(limited.dbg_adaptive_pool_target(), 2);
    assert_eq!(limited.dbg_adaptive_pool_ceiling(), 2);
    let large = core(pool().pool_segments(100).pool_byte_cap(100 * SEGMENT));
    assert_eq!(large.dbg_adaptive_pool_ceiling(), 100);
}
