//! P422 — `LargeCacheMode::IdleRelease` runtime integration test (opt-in
//! feature `large-cache-idle-release`, task #391 runtime chunk).
//!
//! One sequential `#[test]` covering: constructor opt-in changes only `.mode`
//! (every other public knob compared member-wise against
//! `LargeCacheConfig::new()` defaults) and resolves identically; default
//! `Lazy` below headroom is untouched after a backdated timer; IdleRelease's
//! first eligible event after a timer reset only arms (no eviction, idle
//! counter delta 0), and a subsequent no-pause event also does not evict;
//! after a backdated timer (resolved interval + slack) one whole
//! FIFO-oldest span is released with a byte delta equal to its recorded
//! usable size and a separate idle-counter delta of exactly 1; an explicitly
//! zero `decay_interval_ms` under IdleRelease is clamped to the default
//! resolved interval at config resolution (Lazy zero semantics unchanged,
//! runtime interval-zero conflict counter stays at 0); the exact-span
//! headroom floor-override case evicts exactly the recorded span;
//! under `exact-span-large` the released byte delta equals the recorded
//! cached usable size (slot geometry), never a SEGMENT multiple of the
//! request; and (fault-injection builds, Linux) a failed release retains the
//! THP charge while a real, non-injected idle release (`munmap` of a live
//! mapping — deterministically successful) refunds the charge exactly once
//! with the ledger dropping to 0. All timing is deterministic via `dbg_backdate_decay_timer` — no
//! sleeps. The whole file is `internals`-gated (every hidden hook it calls
//! needs that feature, as the exhaustive hook gate requires of a test crate);
//! global diagnostic counters are additionally `bench-internals`-gated.

#![cfg(all(
    feature = "large-cache-idle-release",
    feature = "internals",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]

use sefer_alloc::AllocCore;

#[cfg(feature = "internals")]
use std::alloc::Layout;

#[cfg(feature = "internals")]
const MIB: usize = 1024 * 1024;

/// Test idle interval: 24h. Timing-critical no-pause proofs (C1) must survive
/// arbitrarily slow, loaded CI runners between owner events — a real pause
/// cannot plausibly exceed this, so the armed-but-not-due assertions stay
/// deterministic without sleeps.
#[cfg(feature = "internals")]
const IDLE_TEST_INTERVAL_MS: u32 = 86_400_000;

#[cfg(feature = "internals")]
fn layout(mib: usize) -> Layout {
    Layout::from_size_align(mib * MIB, 8).unwrap()
}

/// Alloc/free one `mib`-MiB block on `ac`, returning the cache's TOTAL cached
/// bytes (`dbg_large_cache_used()`, the running sum of `usable_size` over all
/// occupied slots) after the deposit — NOT the deposited span's own size.
/// Per-span sizes derive by subtracting the previous total; the first deposit
/// is the first span. Returns `None` on OOM (after cleanup).
#[cfg(feature = "internals")]
fn deposit_one(ac: &mut AllocCore, mib: usize) -> Option<usize> {
    let l = layout(mib);
    let ptr = ac.alloc(l);
    if ptr.is_null() {
        return None;
    }
    // SAFETY (R6-MS-1/2): the pointer was returned by the matching alloc
    // above, is live, and is freed exactly once here.
    unsafe { ac.dealloc(ptr, l) };
    Some(ac.dbg_large_cache_used())
}

/// One large alloc+free cycle that hits an already-cached span of the same
/// size class (an owner event without changing slot occupancy).
#[cfg(feature = "internals")]
fn owner_event_cached_hit(ac: &mut AllocCore, mib: usize) {
    let l = layout(mib);
    let ptr = ac.alloc(l);
    assert!(
        !ptr.is_null(),
        "owner_event_cached_hit: allocation of {mib} MiB returned null; \
         the owner event was never observed"
    );
    // SAFETY (R6-MS-1/2): the pointer was returned by the matching alloc
    // above, is live, and is freed exactly once here.
    unsafe { ac.dealloc(ptr, l) };
}

/// A fresh-reservation large alloc used as the owner event that triggers the
/// idle tick; the pointer is kept live so its later free deposits AFTER the
/// caller's measurement.
#[cfg(feature = "internals")]
fn fresh_owner_event(ac: &mut AllocCore, mib: usize) -> Option<(core::ptr::NonNull<u8>, Layout)> {
    let l = layout(mib);
    let ptr = ac.alloc(l);
    if ptr.is_null() {
        return None;
    }
    // SAFETY: ptr came from alloc and is non-null here.
    Some((unsafe { core::ptr::NonNull::new_unchecked(ptr) }, l))
}

/// O-26 (#662): each historical `AdviceReleaseCause` tag `0..=4` lands in
/// bits 12..14 of `words[0]` of a tagged large RELEASED event and decodes
/// back verbatim; a reserved tag shifted into the wire bits is rejected on
/// decode. Wire-level only — no allocator is exercised.
#[test]
#[cfg(feature = "bench-internals")]
fn release_cause_wire_golden_bits() {
    use aligned_vmem::AdviceEvent;
    use sefer_alloc_core::AdviceReleaseCause;

    for (cause, expected) in [
        (AdviceReleaseCause::UNSPECIFIED, 0u8),
        (AdviceReleaseCause::IDLE_RELEASE, 1),
        (AdviceReleaseCause::FIFO_ADMISSION, 2),
        (AdviceReleaseCause::LAZY_DECAY, 3),
        (AdviceReleaseCause::TRIM, 4),
    ] {
        let event =
            AdviceEvent::large_released_at_tagged(0x1000, 0x2000, true, 3, 0x1000, cause).unwrap();
        assert_eq!(
            (event.words()[0] >> 12) & 7,
            u64::from(expected),
            "bits 12..14 must carry the historical wire tag {expected}"
        );
        assert_eq!(
            AdviceEvent::from_words(event.words())
                .unwrap()
                .release_cause(),
            expected
        );
    }

    let mut reserved = AdviceEvent::large_released_at_tagged(
        0x1000,
        0x2000,
        true,
        3,
        0x1000,
        AdviceReleaseCause::UNSPECIFIED,
    )
    .unwrap()
    .words();
    reserved[0] |= 5 << 12;
    assert!(
        AdviceEvent::from_words(reserved).is_err(),
        "reserved tag 5 must be rejected on decode"
    );
}

#[test]
fn idle_release_policy() {
    // ── A. one-handle opt-in resolves every other knob to defaults ──────────
    #[cfg(all(
        feature = "internals",
        not(feature = "large-cache-adaptive"),
        not(feature = "numa-aware")
    ))]
    {
        use sefer_alloc::{LargeCacheConfig, LargeCacheMode};
        let plain = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
        let base = AllocCore::new_with_config(LargeCacheConfig::new(
            sefer_alloc::CachedPayloadDecommit::Keep,
        ))
        .expect("primordial");
        let idle = AllocCore::new_with_config(
            LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).release_after_idle(),
        )
        .expect("primordial");
        assert_eq!(
            plain.dbg_decay_config(),
            base.dbg_decay_config(),
            "AllocCore::new() must resolve identically to LargeCacheConfig::new()"
        );
        assert_eq!(
            base.dbg_decay_config(),
            idle.dbg_decay_config(),
            "release_after_idle() must not change any other resolved knob"
        );
        assert_eq!(base.dbg_large_cache_mode(), LargeCacheMode::Lazy);
        assert_eq!(
            idle.dbg_large_cache_mode(),
            LargeCacheMode::IdleRelease,
            "release_after_idle() must store IdleRelease"
        );
        // Explicit knob-by-knob acceptance of the opt-in constructor itself
        // (`LargeCacheConfig` derives no `PartialEq`, so compare members;
        // `pool` likewise — compare its own `Option` members).
        let base_cfg = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep);
        let idle_cfg = base_cfg.release_after_idle();
        assert_eq!(
            base_cfg.budget_bytes, idle_cfg.budget_bytes,
            "budget unchanged"
        );
        assert_eq!(
            base_cfg.headroom_bytes, idle_cfg.headroom_bytes,
            "headroom unchanged"
        );
        assert_eq!(
            base_cfg.decay_interval_ms, idle_cfg.decay_interval_ms,
            "decay interval unchanged"
        );
        assert_eq!(
            base_cfg.decay_rate_percent, idle_cfg.decay_rate_percent,
            "decay rate unchanged"
        );
        assert_eq!(
            base_cfg.pool.pool_segments, idle_cfg.pool.pool_segments,
            "pool segments unchanged"
        );
        assert_eq!(
            base_cfg.pool.pool_byte_cap, idle_cfg.pool.pool_byte_cap,
            "pool byte cap unchanged"
        );
        #[cfg(feature = "small-pool-adaptive")]
        assert_eq!(
            base_cfg.pool.adaptive_pool_segments, idle_cfg.pool.adaptive_pool_segments,
            "adaptive pool segments unchanged"
        );
        #[cfg(feature = "small-pool-adaptive")]
        assert_eq!(
            base_cfg.pool.adaptive_pool_byte_cap, idle_cfg.pool.adaptive_pool_byte_cap,
            "adaptive pool byte cap unchanged"
        );
        assert_eq!(
            base_cfg.depot_budget_bytes, idle_cfg.depot_budget_bytes,
            "depot budget unchanged"
        );
        assert_eq!(
            base_cfg.route_pin_cache_slots, idle_cfg.route_pin_cache_slots,
            "route pin cache unchanged"
        );
        assert_eq!(
            base_cfg.huge_page_after_segments, idle_cfg.huge_page_after_segments,
            "huge_page_after unchanged"
        );
        assert_eq!(
            base_cfg.huge_page_mode, idle_cfg.huge_page_mode,
            "huge page mode unchanged"
        );
        assert_eq!(
            base_cfg.huge_page_block_min_bytes, idle_cfg.huge_page_block_min_bytes,
            "huge page block minimum unchanged"
        );
        assert_eq!(
            base_cfg.huge_page_budget_bytes, idle_cfg.huge_page_budget_bytes,
            "huge page budget unchanged"
        );
        assert_eq!(
            base_cfg.huge_page_gradient, idle_cfg.huge_page_gradient,
            "huge page gradient unchanged"
        );
        assert_eq!(
            base_cfg.huge_page_extent, idle_cfg.huge_page_extent,
            "huge page extent unchanged"
        );
        assert_eq!(
            base_cfg.huge_page_origins, idle_cfg.huge_page_origins,
            "huge page origins unchanged"
        );
        assert_eq!(
            base_cfg.huge_page_realloc_min_bytes, idle_cfg.huge_page_realloc_min_bytes,
            "p410 huge page realloc minimum unchanged"
        );
        assert_eq!(
            base_cfg.mode, None,
            "default config stores no explicit mode (resolves Lazy)"
        );
        assert_eq!(
            idle_cfg.mode,
            Some(LargeCacheMode::IdleRelease),
            "the only changed knob is the mode, and it is IdleRelease"
        );
    }

    // ── B. default Lazy below headroom: backdated timer changes nothing ─────
    #[cfg(feature = "internals")]
    {
        let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
        ac.dbg_set_large_cache_budget(None);
        let used = deposit_one(&mut ac, 4).expect("OOM: 4 MiB deposit failed");
        let (rate_bp, interval_ms, headroom) = ac.dbg_decay_config();
        assert!(
            used <= headroom,
            "premise: single span ({used}) below default headroom ({headroom})"
        );
        ac.dbg_backdate_decay_timer(core::time::Duration::from_millis(interval_ms + 1_000));
        owner_event_cached_hit(&mut ac, 4);
        assert_eq!(
            ac.dbg_large_cache_used(),
            used,
            "Lazy below headroom must not release even after a backdated timer \
             (rate_bp={rate_bp})"
        );
    }

    // ── C. IdleRelease runtime ──────────────────────────────────────────────
    #[cfg(all(
        feature = "internals",
        not(feature = "large-cache-adaptive"),
        not(feature = "numa-aware")
    ))]
    {
        use sefer_alloc::{LargeCacheConfig, LargeCacheMode};

        // C1. First eligible event only ARMS; a second no-pause event does
        // not evict. The deposits above are fill events — no claim is made
        // about which deposit was the "first" Idle event; instead the idle
        // timer is deterministically reset below so counting starts clean.
        //
        // Exact cache arithmetic (verified in `alloc_core_large.rs`):
        // `alloc_large` computes `usable = ceil((payload_offset + size) /
        // SEGMENT) * SEGMENT` with the feature OFF and page-rounds it under
        // `exact-span-large`. A cached-slot HIT removes the slot at ALLOC
        // time (`large_cache_used_bytes -= slot.usable_size` happens before
        // the caller ever sees the pointer), so a cached-hit owner event
        // transiently SHRINKS the cache by exactly that span; the free then
        // re-deposits the SAME span. Hit matching is by the REQUEST's
        // computed usable size: a 4 MiB request matches the deposited `s1`
        // span exactly under BOTH geometries (feature OFF:
        // ceil((4 MiB + one page)/4 MiB) = 2 SEGMENTs = 8 MiB; exact-span:
        // page-rounded ~4 MiB — the same value recorded by the slot), while
        // an 8 MiB request computes a DIFFERENT usable size (`s2 - s1`
        // feature OFF) and would MISS the 4 MiB deposit. The assertions
        // below therefore use a 4 MiB first event and the recorded `s1`
        // value verbatim; no "cache unchanged" claim is made between the
        // hit alloc and the free, and a hit/free RE-SEQUENCES the hit span
        // to newest — which changes the next FIFO victim (see C2).
        let mut ac = AllocCore::new_with_config(
            LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
                .release_after_idle()
                .decay_interval_ms(IDLE_TEST_INTERVAL_MS),
        )
        .expect("primordial");
        ac.dbg_set_large_cache_budget(None);
        let s1 = deposit_one(&mut ac, 4).expect("OOM: 4 MiB deposit failed");
        let s2 = deposit_one(&mut ac, 8).expect("OOM: 8 MiB deposit failed");
        assert_ne!(s1, s2, "premise: distinct usable sizes");
        let slots_before = ac.dbg_large_cache_slot_sizes();
        let used_before = ac.dbg_large_cache_used();
        assert_eq!(slots_before.iter().filter(|s| s.is_some()).count(), 2);
        // Reset the idle timer and the baseline counter: `dbg_set_decay_config`
        // with the SAME resolved config clears `last_decay_tick` (the first
        // eligible event then only primes) while retaining IdleRelease mode.
        let (rate_bp, interval_ms, headroom) = ac.dbg_decay_config();
        ac.dbg_set_decay_config(rate_bp, interval_ms, headroom);
        assert_eq!(
            ac.dbg_decay_config(),
            (rate_bp, interval_ms, headroom),
            "same resolved config must be retained after the reset"
        );
        assert_eq!(
            ac.dbg_large_cache_mode(),
            LargeCacheMode::IdleRelease,
            "reset must retain the IdleRelease mode"
        );
        // Counter deltas are only meaningful under `bench-internals` (the
        // runtime counters are absent otherwise, so a wrapper zero is not
        // evidence); byte/slot behavioral assertions above stay unconditional.
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        let idle_before = idle_releases();
        // First eligible event after the reset: a 4 MiB request that HITS
        // the cached `s1` span exactly under both geometries. The idle
        // tick runs BEFORE the cache scan inside `alloc_large`, so this
        // event only primes; the hit then removes the slot and drops
        // `used` by exactly `s1` BEFORE the free (see the arithmetic
        // comment above).
        let (event, event_layout) =
            fresh_owner_event(&mut ac, 4).expect("OOM: 4 MiB fresh owner event failed");
        let slots_after_hit = ac.dbg_large_cache_slot_sizes();
        let used_after_hit = ac.dbg_large_cache_used();
        assert_eq!(
            slots_before.iter().filter(|s| s.is_some()).count()
                - slots_after_hit.iter().filter(|s| s.is_some()).count(),
            1,
            "the cached 4-MiB (s1) hit must remove exactly one slot at alloc time"
        );
        assert_eq!(
            used_before - used_after_hit,
            s1,
            "used must drop by exactly the recorded s1 cached span at alloc time"
        );
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        assert_eq!(
            idle_releases() - idle_before,
            0,
            "the first eligible event only arms (no eviction attempted)"
        );
        // SAFETY (R6-MS-1/2): the live event pointer is freed exactly once
        // here; the free re-deposits the SAME `s1` span it hit through
        // `reclaim_large_segment`, which assigns a NEW larger seq — so the
        // re-deposited `s1` span is the NEWEST slot and the FIFO-oldest slot
        // is the second-deposit span (`s2 - s1` usable bytes).
        unsafe { ac.dealloc(event.as_ptr(), event_layout) };
        assert_eq!(ac.dbg_large_cache_slot_sizes(), slots_before);
        assert_eq!(ac.dbg_large_cache_used(), used_before);
        // Second no-pause event: timer is armed but not due — no eviction.
        // Same cached-hit geometry: the 4 MiB request again hits the
        // (re-deposited) `s1` span, the alloc removes it, and the free
        // re-deposits it newest; net effect is an unchanged cache with the
        // same FIFO ordering (the `s2 - s1` span still oldest).
        owner_event_cached_hit(&mut ac, 4);
        assert_eq!(ac.dbg_large_cache_slot_sizes(), slots_before);
        assert_eq!(ac.dbg_large_cache_used(), used_before);
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        assert_eq!(
            idle_releases() - idle_before,
            0,
            "a no-pause event while armed must not evict"
        );

        // C2. Deterministic quiet interval: exactly one FIFO-oldest whole
        // span. Backdate by the test interval plus slack; the idle
        // counter delta is asserted separately from the slot/byte deltas.
        //
        // COUNTERFACTUAL COVERAGE (explicit): the assertions below are what
        // FAIL if the policy misbehaves in either direction. If the release
        // DOES NOT happen (no eviction attempted, or the tick only
        // refreshed the timer), the slot count stays at the pre-event
        // `slots_before` occupancy and `used_before - used_after` is 0, not
        // one span's bytes. If the eviction were a DRAIN LOOP releasing MORE
        // than one span (the "never a loop" rule of
        // `maybe_idle_release_large_cache`), the slot count would fall by 2+
        // and the byte delta would exceed one span. After the C1 hit/free
        // cycles the re-deposited `s1` span is the NEWEST slot (fresh seq
        // from `reclaim_large_segment`), so the FIFO-oldest victim is the
        // second-deposit span, whose usable size is `s2 - s1` (`s1` is the
        // total after the first deposit = the first span; `s2` is the total
        // after both) — any byte delta other than exactly `s2_span` (and
        // any slot delta other than exactly 1) counters both failure modes.
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        let idle_releases_before = idle_releases();
        ac.dbg_backdate_decay_timer(core::time::Duration::from_millis(
            u64::from(IDLE_TEST_INTERVAL_MS) + 1_000,
        ));
        let (_probe, probe_layout) =
            fresh_owner_event(&mut ac, 16).expect("OOM: 16 MiB probe alloc failed");
        let used_after = ac.dbg_large_cache_used();
        let slots_after = ac.dbg_large_cache_slot_sizes();
        // SAFETY (R6-MS-1/2): the live probe pointer is freed exactly once here.
        unsafe { ac.dealloc(_probe.as_ptr(), probe_layout) };
        let s2_span = s2 - s1; // usable size of the FIFO-oldest victim span
        assert_eq!(
            slots_after.iter().filter(|s| s.is_some()).count(),
            slots_before.iter().filter(|s| s.is_some()).count() - 1,
            "exactly one span removed (probe not yet deposited at measurement)"
        );
        assert_eq!(
            used_before - used_after,
            s2_span,
            "byte delta must equal the usable size of the FIFO-oldest slot \
             (the second-deposit span, s2 - s1 — s1 was re-deposited newest by C1)"
        );
        assert_eq!(used_after, used_before - s2_span);
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        assert_eq!(
            idle_releases() - idle_releases_before,
            1,
            "exactly one IdleRelease policy eviction attempted"
        );

        // C3. interval=0 under IdleRelease: CLAMPED AT CONFIG RESOLUTION.
        // The old assumption ("explicit zero stays as a fail-closed runtime
        // conflict, one diagnostic per event") no longer holds: the resolver
        // replaces an explicitly requested `0` with the default interval when
        // the resolved mode is IdleRelease, so a normal config never reaches
        // the runtime defensive interval-zero guard/counter.
        let clamp_cfg = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .release_after_idle()
            .decay_interval_ms(0);
        let default_resolved = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .resolved_decay_interval();
        assert_eq!(
            clamp_cfg.resolved_decay_interval(),
            default_resolved,
            "IdleRelease + explicit decay_interval_ms(0) must resolve to the \
             default config's resolved interval"
        );
        assert!(
            !default_resolved.is_zero(),
            "the clamped resolved interval must be nonzero"
        );
        let mut ac0 = AllocCore::new_with_config(clamp_cfg).expect("primordial");
        ac0.dbg_set_large_cache_budget(None);
        let (_, resolved_ms0, _) = ac0.dbg_decay_config();
        assert_eq!(
            resolved_ms0,
            default_resolved.as_millis() as u64,
            "AllocCore's resolved decay interval must match the default \
             config's resolved interval after the clamp"
        );
        assert_eq!(
            ac0.dbg_large_cache_mode(),
            LargeCacheMode::IdleRelease,
            "the clamp must not change the resolved mode"
        );
        // The runtime defensive counter must stay untouched under a normal
        // (clamped-at-resolution) config — bench-internals-gated.
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        {
            let conflicts_before = idle_zero_conflicts();
            // 3 eligible events: allocs are kept live so each event is a
            // fresh reservation; `fresh_owner_event` performs alloc only
            // (no free), so `maybe_decay_large_cache` runs exactly once
            // per event.
            let mut events: Vec<(core::ptr::NonNull<u8>, Layout)> = Vec::with_capacity(3);
            for _ in 0..3 {
                events.push(fresh_owner_event(&mut ac0, 8).expect("OOM: 8 MiB owner event failed"));
            }
            assert_eq!(
                idle_zero_conflicts() - conflicts_before,
                0,
                "resolution-time clamp: no runtime interval-zero conflict may fire"
            );
            // Free the live events exactly once, after all measurements.
            for (ptr, l) in events.drain(..) {
                // SAFETY (R6-MS-1/2): ptr came from fresh_owner_event's matching
                // alloc, is live, and is freed exactly once here.
                unsafe { ac0.dealloc(ptr.as_ptr(), l) };
            }
        }

        // Lazy keeps its existing zero semantics: an explicit `0` in Lazy
        // mode resolves to zero (per-event tick), unaffected by the clamp.
        let lazy_zero = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .mode(LargeCacheMode::Lazy)
            .decay_interval_ms(0);
        assert_eq!(
            lazy_zero.resolved_decay_interval(),
            core::time::Duration::ZERO,
            "Lazy mode must keep the explicit-zero per-event resolution"
        );

        // C4. Exact-span headroom: floor override releases the whole recorded
        // span even though used == headroom (Lazy would keep it).
        let mut ac1 = AllocCore::new_with_config(
            LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
                .release_after_idle()
                .decay_interval_ms(IDLE_TEST_INTERVAL_MS),
        )
        .expect("primordial");
        ac1.dbg_set_large_cache_budget(None);
        let span = deposit_one(&mut ac1, 4).expect("OOM: 4 MiB deposit failed");
        let (_, _, _) = ac1.dbg_decay_config();
        ac1.dbg_set_decay_config(10_000, u64::from(IDLE_TEST_INTERVAL_MS), span);
        assert_eq!(
            ac1.dbg_decay_config(),
            (10_000, u64::from(IDLE_TEST_INTERVAL_MS), span)
        );
        // Preparatory owner hit MUST match the ONE 4-MiB deposited span: an
        // identical-size request computes `usable == span` (feature OFF:
        // 2 SEGMENTs = 8 MiB, matching the recorded slot exactly), so the
        // alloc hits, removes and its free re-deposits the SAME single span
        // — the cache holds exactly one span for the eviction below. An
        // 8-MiB request here would compute a LARGER usable (12 MiB feature
        // OFF) that MISSES the 8-MiB slot; its free would deposit a SECOND
        // span and the quiet-interval event would then evict the WRONG
        // geometry, breaking the exactly-one-span premise.
        owner_event_cached_hit(&mut ac1, 4); // re-arm after config reset
        ac1.dbg_backdate_decay_timer(core::time::Duration::from_millis(
            u64::from(IDLE_TEST_INTERVAL_MS) + 1_000,
        ));
        let (_probe1, probe_layout1) =
            fresh_owner_event(&mut ac1, 16).expect("OOM: 16 MiB probe alloc failed");
        let used1 = ac1.dbg_large_cache_used();
        // SAFETY (R6-MS-1/2): the live probe pointer is freed exactly once here.
        unsafe { ac1.dealloc(_probe1.as_ptr(), probe_layout1) };
        assert_eq!(
            used1, 0,
            "floor override must release the exact-span ({span}) whole span"
        );

        // C5. exact-span-large variant: the release respects the RECORDED
        // cached slot geometry (usable size as deposited), not a SEGMENT
        // multiple of the request and not a size derived from the owner
        // event's request.
        #[cfg(feature = "exact-span-large")]
        {
            let mut ac2 = AllocCore::new_with_config(
                LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
                    .release_after_idle()
                    .decay_interval_ms(IDLE_TEST_INTERVAL_MS),
            )
            .expect("primordial");
            ac2.dbg_set_large_cache_budget(None);
            let span2 = deposit_one(&mut ac2, 4).expect("OOM: 4 MiB deposit failed");
            // Exact recorded slot geometry from the cache itself.
            let slots2 = ac2.dbg_large_cache_slot_sizes();
            assert_eq!(
                slots2.iter().filter(|s| s.is_some()).count(),
                1,
                "premise: exactly one cached slot"
            );
            let recorded = slots2.iter().flatten().find(|s| **s == span2);
            assert_eq!(
                recorded,
                Some(&span2),
                "premise: the deposited span is recorded verbatim by slot size"
            );
            // Headroom at the floor: used == headroom, forcing the
            // exact-span floor-override path; the same-value config reset
            // also clears `last_decay_tick` while retaining IdleRelease.
            ac2.dbg_set_decay_config(10_000, u64::from(IDLE_TEST_INTERVAL_MS), span2);
            assert_eq!(
                ac2.dbg_decay_config(),
                (10_000, u64::from(IDLE_TEST_INTERVAL_MS), span2)
            );
            owner_event_cached_hit(&mut ac2, 4); // first eligible event arms; same-span cached hit (see C4)
            ac2.dbg_backdate_decay_timer(core::time::Duration::from_millis(
                u64::from(IDLE_TEST_INTERVAL_MS) + 1_000,
            ));
            let used2_before = ac2.dbg_large_cache_used();
            let (_probe2, probe_layout2) =
                fresh_owner_event(&mut ac2, 16).expect("OOM: 16 MiB probe alloc failed");
            let slots2_after = ac2.dbg_large_cache_slot_sizes();
            let used2_after = ac2.dbg_large_cache_used();
            // SAFETY (R6-MS-1/2): the live probe pointer is freed exactly once here.
            unsafe { ac2.dealloc(_probe2.as_ptr(), probe_layout2) };
            assert_eq!(
                slots2_after.iter().filter(|s| s.is_some()).count(),
                0,
                "the single occupied slot must be gone before the probe free"
            );
            assert_eq!(
                used2_before - used2_after,
                span2,
                "used delta must equal the recorded CachedLarge size, even at the floor"
            );
        }
    }

    // ── D. THP charge ledger: confirmed release refunds exactly once;
    // failed release retains the charge (deterministic via fault injection;
    // mirrors tests/j13b_thp_release_failure_retains_charge.rs helper
    // contracts). ORDER MATTERS: the SUCCESS subcase runs FIRST from a
    // pristine process-global `ThpRuntime` ledger, then the FAILURE
    // subcase runs LAST. The ledger is process-global — a failed release
    // leaves its charge parked there forever (until process exit), so if
    // failure ran first the subsequent success subcase could never obtain
    // a second BUDGET-sized charge and `large_thp_charge_for_test`
    // would return None. Success first, failure last.
    //
    // SUCCESS: a real Linux `try_release_segment` on a live mapping is a
    // plain `munmap` of a valid, uniquely-owned reservation
    // (`aligned-vmem`'s `try_release` → `dispatch_try_release`), which
    // deterministically succeeds — no injection is needed for the success
    // case (and arming `arm_fail_next_release_backend_result(0)` merely
    // disarms the surrogate; success comes from the real syscall). The
    // successful mapping's charge is refunded exactly once; the failed
    // one's is retained until process exit.
    #[cfg(all(
        target_os = "linux",
        not(miri),
        feature = "internals",
        feature = "bench-internals",
        feature = "lazy-commit-fault-injection",
        not(feature = "numa-aware"),
        not(feature = "large-cache-adaptive")
    ))]
    {
        use aligned_vmem::fault_injection;
        use sefer_alloc::{LargeCacheConfig, LargeThpMode};

        const BUDGET: usize = 8 * MIB;
        let mut ac = AllocCore::new_with_config(
            LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
                .release_after_idle()
                .decay_interval_ms(IDLE_TEST_INTERVAL_MS)
                .huge_page_mode(LargeThpMode::Always)
                .huge_page_block_min_bytes(0)
                .huge_page_budget_bytes(BUDGET),
        )
        .expect("primordial");

        // ── D-success (FIRST, pristine global ledger). ─────────────────────
        // Global THP ledger arithmetic: `charged_total` and `returned_total`
        // are cumulative process-global counters; `ledger_used` is the
        // live outstanding charge. The initial alloc charges BUDGET
        // (charged_total +BUDGET, ledger BUDGET); its free only DEPOSITS
        // the charged span into the IdleRelease cache — no release is
        // attempted, so the charge stays parked in the ledger.
        let l = Layout::from_size_align(16 * MIB, 8).unwrap();
        let ptr = ac.alloc(l);
        assert!(!ptr.is_null());
        assert_eq!(ac.large_thp_charge_for_test(ptr), Some(BUDGET));
        assert_eq!(AllocCore::dbg_thp_ledger_used(), BUDGET);
        // SAFETY (R6-MS-1/2): live pointer from the alloc above, freed once.
        unsafe { ac.dealloc(ptr, l) };
        assert_eq!(AllocCore::dbg_thp_ledger_used(), BUDGET);
        // Snapshot the counter window BEFORE the qualifying owner event;
        // the only release inside the window is the idle eviction itself
        // (the probe's later free only DEPOSITS — no release — so unrelated
        // cleanup cannot muddy the counters while they are being read).
        let charged_before = AllocCore::dbg_thp_charged_total();
        let returned_before = AllocCore::dbg_thp_returned_total();
        let idle_success_before = AllocCore::dbg_large_cache_idle_release_count();
        ac.dbg_backdate_decay_timer(core::time::Duration::from_millis(
            u64::from(IDLE_TEST_INTERVAL_MS) + 1_000,
        ));
        let (probe, probe_layout_s) =
            fresh_owner_event(&mut ac, 16).expect("OOM: 16 MiB success-case owner event failed");
        assert_eq!(
            AllocCore::dbg_large_cache_idle_release_count() - idle_success_before,
            1,
            "the idle policy must have attempted exactly one eviction"
        );
        // The tick runs before the scan inside `alloc_large`, so within
        // this window the eviction first refunds BUDGET (returned_total
        // +BUDGET), then the fresh probe reservation charges BUDGET once, so
        // the delta window adds exactly one fresh probe charge, not two.
        // Both counters move by exactly one
        // BUDGET-sized step inside the window.
        assert_eq!(
            AllocCore::dbg_thp_returned_total() - returned_before,
            u64::try_from(BUDGET).unwrap(),
            "the confirmed native release must refund the THP charge exactly once"
        );
        assert_eq!(
            AllocCore::dbg_thp_charged_total() - charged_before,
            u64::try_from(BUDGET).unwrap(),
            "the delta window must add only the fresh probe's single BUDGET charge"
        );
        // SAFETY (R6-MS-1/2): the live probe pointer is freed exactly once
        // here, strictly after the counter window was read; its free only
        // DEPOSITS the charged span into the IdleRelease cache, retaining
        // the charge.
        unsafe { ac.dealloc(probe.as_ptr(), probe_layout_s) };
        assert_eq!(
            AllocCore::dbg_thp_ledger_used(),
            BUDGET,
            "after eviction refund + fresh charge + deposit, the ledger must hold exactly the probe's retained charge"
        );

        // ── D-failure (LAST, reusing the same `AllocCore`). ────────────────
        // The cache now holds exactly one BUDGET-charged span (the success
        // subcase's deposited probe). Budget is fully exhausted
        // (ledger BUDGET == huge_page_budget), so a fresh THP charge
        // cannot be obtained: a fresh owner alloc becomes an uncharged
        // reservation. Backdate, snapshot, arm the backend surrogate to
        // fail, then perform ONE fresh 16 MiB owner alloc; its idle tick
        // evicts the cached probe span — the backend failure retains the
        // mapping and its charge.
        let returned_before_failure = AllocCore::dbg_thp_returned_total();
        let charged_before_failure = AllocCore::dbg_thp_charged_total();
        let idle_before = AllocCore::dbg_large_cache_idle_release_count();
        ac.dbg_backdate_decay_timer(core::time::Duration::from_millis(
            u64::from(IDLE_TEST_INTERVAL_MS) + 1_000,
        ));
        fault_injection::arm_fail_next_release_backend_result(1);
        let (fail_probe, fail_probe_layout) =
            fresh_owner_event(&mut ac, 16).expect("OOM: 16 MiB failure-case owner event failed");
        // Disarm BEFORE any panicking assert: if an assertion below fired,
        // a still-armed surrogate would poison the rest of the process.
        // (No RAII guard exists; the plain disarm call is our hook.)
        fault_injection::arm_fail_next_release_backend_result(0);
        // SAFETY (R6-MS-1/2): the live failure-case probe pointer is freed
        // exactly once here; its free only deposits an UNCHARGED span
        // (fresh reservations carry no THP charge once budget is
        // exhausted), so the ledger arithmetic below is unaffected.
        unsafe { ac.dealloc(fail_probe.as_ptr(), fail_probe_layout) };
        assert_eq!(
            AllocCore::dbg_large_cache_idle_release_count() - idle_before,
            1,
            "the idle policy must have attempted exactly one eviction"
        );
        assert_eq!(
            AllocCore::dbg_thp_returned_total() - returned_before_failure,
            0,
            "failed release must not count a THP return"
        );
        assert_eq!(
            AllocCore::dbg_thp_charged_total() - charged_before_failure,
            0,
            "budget-exhausted fresh reservation must not add a THP charge"
        );
        assert_eq!(
            AllocCore::dbg_thp_ledger_used(),
            BUDGET,
            "failed idle release must retain the THP charge (ledger unchanged)"
        );
    }
}

/// bench-internals global counter readers (the counters do not exist in
/// other builds, so counter-delta assertions are gated at their call sites).
#[cfg(all(feature = "internals", feature = "bench-internals"))]
fn idle_releases() -> u64 {
    AllocCore::dbg_large_cache_idle_release_count()
}

#[cfg(all(feature = "internals", feature = "bench-internals"))]
fn idle_zero_conflicts() -> u64 {
    AllocCore::dbg_large_cache_idle_interval_zero_conflicts()
}
