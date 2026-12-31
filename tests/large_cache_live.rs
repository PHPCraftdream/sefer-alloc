//! #748: adaptive Large-cache live-byte ledger regressions.
//!
//! These are white-box `AllocCore` tests. The adaptive sidecar is deliberately
//! materialized only after the first eight cacheable deposits, so every test
//! pins both the materialization boundary and post-materialization accounting.
#![cfg(all(
    feature = "production",
    feature = "internals",
    feature = "alloc-core",
    not(feature = "numa-aware"),
    not(miri)
))]

use core::alloc::Layout;
use sefer_alloc::{AllocCore, CachedPayloadDecommit, SegmentLayout};

#[path = "support/child_process.rs"]
mod child_process;

const SEGMENT: usize = SegmentLayout::SEGMENT;

fn layout(size: usize, align: usize) -> Layout {
    Layout::from_size_align(size, align).expect("valid Large layout")
}

fn cacheable_layout() -> Layout {
    layout(SegmentLayout::SMALL_MAX + SegmentLayout::PAGE, 8)
}

/// Allocate and free nine same-layout Large blocks, materializing the adaptive
/// sidecar on the ninth deposit. Returns that final block's physical span for
/// the precise peak-seeding oracle.
fn materialize_adaptive_extension(ac: &mut AllocCore, l: Layout) -> usize {
    let warm: Vec<_> = (0..9)
        .map(|_| {
            let p = ac.alloc(l);
            assert!(!p.is_null(), "adaptive warm-up allocation");
            p
        })
        .collect();
    let final_span = ac.dbg_span_usable_of(*warm.last().unwrap());
    for p in warm {
        // SAFETY: each warm-up block is live with `l`, freed once.
        unsafe { ac.dealloc(p, l) };
    }
    assert!(ac.dbg_large_cache_extension_materialised());
    final_span
}

/// First sidecar initialization must seed the normal cacheable survivor but
/// must exclude a SEGMENT-aligned Large allocation. The peak also includes the
/// last still-live warm-up span present at the exact materialization point.
#[test]
fn materialization_seeds_only_cacheable_live_survivors() {
    let mut ac = AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial");
    ac.dbg_set_large_cache_adaptive(true);
    let cached = cacheable_layout();
    let aligned = layout(2 * SEGMENT, SEGMENT);

    let survivor = ac.alloc(cached);
    let aligned_live = ac.alloc(aligned);
    assert!(!survivor.is_null() && !aligned_live.is_null());
    let survivor_span = ac.dbg_span_usable_of(survivor);
    let aligned_span = ac.dbg_span_usable_of(aligned_live);
    assert!(ac.dbg_large_cache_adaptive().is_none());

    let final_warm_span = materialize_adaptive_extension(&mut ac, cached);
    let state = ac
        .dbg_large_cache_adaptive()
        .expect("extension materialized");
    assert_eq!(
        state.1, survivor_span,
        "only cacheable live survivor bytes seed the ledger"
    );
    assert_eq!(
        state.2,
        survivor_span + final_warm_span,
        "peak includes the survivor plus the final warm span"
    );
    // SAFETY: both survivors are live with their original layouts.
    unsafe {
        ac.dealloc(aligned_live, aligned);
        ac.dealloc(survivor, cached);
    }
    assert_eq!(ac.dbg_large_cache_adaptive().unwrap().1, 0);
    assert!(aligned_span >= 2 * SEGMENT);
}

/// Rejects: a policy switched back on with the count from before the pause.
#[test]
fn switching_the_policy_back_on_counts_the_live_blocks_anew() {
    let mut ac = AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial");
    let cached = cacheable_layout();
    materialize_adaptive_extension(&mut ac, cached);
    let counted = ac.alloc(cached);
    assert!(!counted.is_null());

    ac.dbg_set_large_cache_adaptive(false);
    // Two for one: the count from before the pause differs from the right one.
    let survivors = [ac.alloc(cached), ac.alloc(cached)];
    assert!(survivors.iter().all(|p| !p.is_null()));
    // SAFETY: live with its layout, freed once.
    unsafe { ac.dealloc(counted, cached) };
    ac.dbg_set_large_cache_adaptive(true);
    let spans = survivors.map(|p| ac.dbg_span_usable_of(p));
    assert_eq!(
        ac.dbg_large_cache_adaptive().unwrap().1,
        spans[0] + spans[1]
    );

    // SAFETY: live with its layout, freed once.
    unsafe { ac.dealloc(survivors[0], cached) };
    assert_eq!(ac.dbg_large_cache_adaptive().unwrap().1, spans[1]);
    // SAFETY: live with its layout, freed once.
    unsafe { ac.dealloc(survivors[1], cached) };
    assert_eq!(ac.dbg_large_cache_adaptive().unwrap().1, 0);
}

/// In plain production, a SEGMENT-aligned Large alloc does not credit the
/// adaptive ledger and its free does not subtract the normal survivor. With
/// large-reserved-capacity, grow that same aligned allocation in place; the
/// committed span grows, but it remains excluded from the ledger.
#[test]
fn aligned_large_alloc_free_and_reserved_growth_preserve_live_ledger() {
    let mut ac = AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial");
    ac.dbg_set_large_cache_adaptive(true);
    let cached = cacheable_layout();
    let aligned = layout(2 * SEGMENT, SEGMENT);
    materialize_adaptive_extension(&mut ac, cached);

    let survivor = ac.alloc(cached);
    assert!(!survivor.is_null());
    let survivor_span = ac.dbg_span_usable_of(survivor);
    let aligned_live = ac.alloc(aligned);
    assert!(!aligned_live.is_null());
    let aligned_span = ac.dbg_span_usable_of(aligned_live);
    assert_eq!(
        ac.dbg_large_cache_adaptive().unwrap().1,
        survivor_span,
        "SEGMENT-aligned Large allocation is not counted"
    );
    assert!(aligned_span >= 2 * SEGMENT);

    #[cfg(feature = "large-reserved-capacity")]
    let (final_ptr, final_layout) = {
        let (_, _, _, payload_offset, reserved) = ac
            .large_geometry_for_test(aligned_live)
            .expect("aligned Large geometry");
        let new_size = aligned_span;
        let required_end = payload_offset
            .checked_add(new_size)
            .expect("growth endpoint");
        assert!(
            required_end <= reserved,
            "reserved capacity must cover the in-place aligned growth"
        );
        // SAFETY: aligned_live is live with `aligned`, consumed by this realloc.
        let grown = unsafe { ac.realloc(aligned_live, aligned, new_size) };
        assert_eq!(
            grown, aligned_live,
            "reserved-capacity growth stays in place"
        );
        let grown_span = ac.dbg_span_usable_of(grown);
        assert!(
            grown_span > aligned_span,
            "growth must commit additional span"
        );
        assert_eq!(
            ac.dbg_large_cache_adaptive().unwrap().1,
            survivor_span,
            "aligned growth remains excluded from the live ledger"
        );
        (grown, layout(new_size, SEGMENT))
    };
    #[cfg(not(feature = "large-reserved-capacity"))]
    let (final_ptr, final_layout) = (aligned_live, aligned);

    // SAFETY: use the final layout after the optional in-place growth; each
    // live allocation is freed exactly once.
    unsafe {
        ac.dealloc(final_ptr, final_layout);
        assert_eq!(ac.dbg_large_cache_adaptive().unwrap().1, survivor_span);
        ac.dealloc(survivor, cached);
    }
    assert_eq!(ac.dbg_large_cache_adaptive().unwrap().1, 0);
}

/// A fresh reservation whose registration is deterministically refused must
/// not leave a failed Large cache miss credited in live or peak. The process-
/// global hook is isolated in a child process.
#[test]
fn refused_cache_miss_does_not_change_live_or_peak() {
    const CHILD: &str = "SEFER_LARGE_CACHE_LIVE_REGISTER_CHILD";
    if std::env::var_os(CHILD).is_none() {
        let output = child_process::child_process()
            .args(["--exact", "refused_cache_miss_does_not_change_live_or_peak"])
            .env(CHILD, "1")
            .output()
            .expect("isolated registration-refusal child");
        let stdout = String::from_utf8_lossy(&output.stdout);
        let stderr = String::from_utf8_lossy(&output.stderr);
        assert!(
            output.status.success() && stdout.contains("1 passed"),
            "refusal child must run exactly one test; stdout:\n{stdout}\nstderr:\n{stderr}"
        );
        return;
    }

    struct ResetInject;
    impl Drop for ResetInject {
        fn drop(&mut self) {
            AllocCore::dbg_set_inject_large_register_fail(false);
        }
    }

    let mut ac = AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial");
    ac.dbg_set_large_cache_adaptive(true);
    let cached = cacheable_layout();
    materialize_adaptive_extension(&mut ac, cached);
    let survivor = ac.alloc(cached);
    assert!(!survivor.is_null());
    let before = ac.dbg_large_cache_adaptive().unwrap();
    assert_eq!(before.1, ac.dbg_span_usable_of(survivor));

    let _reset = ResetInject;
    AllocCore::dbg_set_inject_large_register_fail(true);
    // The equal-layout warm-up entries are smaller than this 4-SEGMENT
    // request, so allocation must miss the cache before fresh registration is
    // refused.
    let impossible = layout(4 * SEGMENT, 8);
    // Injected Large registration refusal yields null and leaves the live
    // survivor unchanged.
    let refused = ac.alloc(impossible);
    assert!(refused.is_null(), "injected fresh registration must fail");
    let after = ac.dbg_large_cache_adaptive().unwrap();
    assert_eq!(after.1, before.1, "failed cache miss must not remain live");
    assert_eq!(after.2, before.2, "failed cache miss must not raise peak");
    // SAFETY: survivor is still live with its original layout.
    unsafe { ac.dealloc(survivor, cached) };
}

/// The process-global recommit hook is isolated in a child test process. A
/// smaller compatible request proves that the cached larger span was claimed;
/// real release/decommit activation then exercises the refused-recommit fallback.
#[test]
#[cfg(all(feature = "alloc-decommit", any(target_os = "linux", windows)))]
fn recommit_refusal_credits_fresh_fallback_and_preserves_survivor() {
    const CHILD: &str = "SEFER_LARGE_CACHE_LIVE_RECOMMIT_CHILD";
    if std::env::var_os(CHILD).is_none() {
        let output = child_process::child_process()
            .args([
                "--exact",
                "recommit_refusal_credits_fresh_fallback_and_preserves_survivor",
            ])
            .env(CHILD, "1")
            .output()
            .expect("isolated recommit child");
        let stdout = String::from_utf8_lossy(&output.stdout);
        let stderr = String::from_utf8_lossy(&output.stderr);
        assert!(
            output.status.success() && stdout.contains("1 passed"),
            "recommit child must run exactly one test; stdout:\n{stdout}\nstderr:\n{stderr}"
        );
        return;
    }

    struct ResetInject;
    impl Drop for ResetInject {
        fn drop(&mut self) {
            AllocCore::dbg_set_inject_large_recommit_fail(false);
        }
    }

    let platform_decommits = aligned_vmem::Reservation::decommit_reclaims_and_zeroes();
    let mut ac = AllocCore::new(CachedPayloadDecommit::Release).expect("primordial");
    assert!(
        ac.dbg_decommit_cached_payload(),
        "Release must resolve to decommit"
    );
    assert!(
        platform_decommits,
        "recommit injection requires real release/decommit activation"
    );
    ac.dbg_set_large_cache_adaptive(true);
    // The cached target is ~2 * SEGMENT while the fresh request is 1.5 *
    // SEGMENT, so the request is compatible with the larger cached target and
    // the two actual rounded spans must differ for the fallback oracle.
    let cached_layout = layout(2 * SEGMENT, 8);
    let fresh_layout = layout(2 * SEGMENT - SEGMENT / 2, 8);
    materialize_adaptive_extension(&mut ac, cached_layout);

    let survivor = ac.alloc(cached_layout);
    let cached_target = ac.alloc(cached_layout);
    assert!(!survivor.is_null() && !cached_target.is_null());
    let survivor_span = ac.dbg_span_usable_of(survivor);
    let cached_span = ac.dbg_span_usable_of(cached_target);
    assert_eq!(
        ac.dbg_large_cache_adaptive().unwrap().1,
        survivor_span + cached_span
    );
    // SAFETY: target is live with `cached_layout` and deposited once to the cache.
    unsafe { ac.dealloc(cached_target, cached_layout) };
    let cache_before = ac.dbg_large_cache_used();
    assert!(
        cache_before >= cached_span,
        "precondition: cache deposit admitted"
    );
    assert_eq!(ac.dbg_large_cache_adaptive().unwrap().1, survivor_span);

    let _reset = ResetInject;
    AllocCore::dbg_set_inject_large_recommit_fail(true);
    // Requesting a smaller but compatible Large span can use the cached
    // target; when recommit refusal really fires, fallback must return a
    // smaller fresh span. Without the refusal this would be the cached span.
    let fresh = ac.alloc(fresh_layout);
    assert!(!fresh.is_null(), "fallback must allocate a fresh mapping");
    assert!(
        ac.dbg_large_cache_used() < cache_before,
        "fallback releases cached slot"
    );
    let fresh_span = ac.dbg_span_usable_of(fresh);
    assert!(
        fresh_span < cached_span,
        "fresh fallback must not return the larger cached span"
    );
    assert_eq!(
        ac.dbg_large_cache_adaptive().unwrap().1,
        survivor_span + fresh_span,
        "fresh miss fallback is credited alongside the survivor"
    );
    // SAFETY: both allocations remain live and retain their stamped prefixes.
    unsafe {
        survivor.write_bytes(0x3C, cached_layout.size());
        fresh.write_bytes(0x7E, fresh_layout.size());
        assert_eq!(survivor.read(), 0x3C);
        assert_eq!(fresh.read(), 0x7E);
        ac.dealloc(fresh, fresh_layout);
    }
    assert_eq!(ac.dbg_large_cache_adaptive().unwrap().1, survivor_span);
    // SAFETY: survivor remains live with `cached_layout`, freed once.
    unsafe { ac.dealloc(survivor, cached_layout) };
    assert_eq!(ac.dbg_large_cache_adaptive().unwrap().1, 0);
}
