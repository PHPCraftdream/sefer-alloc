//! Task #332 stage A chunk 2: source-attribution probe — one process-global
//! policy (Always, min 1 MiB, origins Both, unlimited budget). Pins which
//! origin each fresh Large mapping is attributed to, via the per-origin
//! fresh-advice counters:
//! - ordinary allocation => `Alloc`;
//! - in-place Large growth and a large-cache hit => NO advice attempt at all
//!   (a cache miss is a fresh `Alloc` mapping and makes exactly one);
//! - Large realloc move and the move-to-Large realloc leg => `ReallocMove`
//!   (the actual HeapCore `try_promote_to_large` promotion is exercised
//!   separately in `tests/p332a_medium_promotion_reallocmove.rs`);
//!
//! Negative control: if the origin threading reverted (every fresh Large
//! call tagged `Alloc`, or advice issued on cache hits/in-place growth),
//! the per-origin equality assertions below fail with a moved counter, so a
//! packing/propagation/filter regression cannot pass silently.
#![cfg(all(
    target_os = "linux",
    not(miri),
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    not(feature = "exact-span-large")
))]

use std::alloc::Layout;

use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpRuntime;
use sefer_alloc::{AllocCore, LargeCacheConfig, LargeThpMode};

const MIB: usize = 1024 * 1024;

#[test]
fn fresh_large_origins_are_attributed_per_path() {
    let config = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(MIB);
    let mut core = AllocCore::new_with_config(config).expect("primordial bootstrap");
    // Keep the large cache unbounded so the reuse step below is deterministic.
    core.dbg_set_large_cache_budget(None);
    let t = ThpRuntime::dbg_fresh_advice_telemetry();

    // (a) Ordinary allocation => Alloc origin, exactly one advice attempt.
    // The request is 2 MiB: `payload_end = payload_offset + 2 MiB` floors to
    // ONE 2 MiB granule (a 1 MiB request would floor to ZERO and attempt
    // nothing — pinned separately in the payload-budget probe).
    let l1 = Layout::from_size_align(2 * MIB, 8).expect("2 MiB layout");
    let p1 = core.alloc(l1);
    assert!(!p1.is_null());
    let t = {
        let now = ThpRuntime::dbg_fresh_advice_telemetry();
        assert_eq!(now[0][0] - t[0][0], 1, "ordinary alloc: one Alloc attempt");
        assert_eq!(
            now[1][0] - t[1][0],
            0,
            "ordinary alloc: no ReallocMove attempt"
        );
        // The attempt must carry POSITIVE advice bytes: the 2 MiB payload
        // floors to one full granule even after the header offset.
        assert!(
            now[0][1] - t[0][1] >= MIB as u64 * 2,
            "ordinary alloc: positive submitted bytes"
        );
        now
    };

    // (b) In-place Large growth (OPT-G: 2 MiB -> 3 MiB fits: `payload_offset
    // + 3 MiB` stays inside the 4 MiB usable span, while 2 MiB -> 4 MiB would
    // NOT fit because `payload_offset + 4 MiB` overflows the span) => same
    // pointer, NO advice attempt on any origin (in-place growth never calls
    // the fresh advice path).
    let p2 = unsafe { core.realloc(p1, l1, 3 * MIB) };
    assert_eq!(p2.addr(), p1.addr(), "OPT-G growth must stay in place");
    let l2 = Layout::from_size_align(3 * MIB, 8).expect("3 MiB layout");
    let t = {
        let now = ThpRuntime::dbg_fresh_advice_telemetry();
        assert_eq!(now[0][0] - t[0][0], 0, "in-place growth: no Alloc attempt");
        assert_eq!(
            now[1][0] - t[1][0],
            0,
            "in-place growth: no ReallocMove attempt"
        );
        now
    };

    // (c) Large realloc move (3 MiB -> 8 MiB cannot fit the 4 MiB span)
    // => ReallocMove origin, exactly one attempt; Alloc untouched.
    let p3 = unsafe { core.realloc(p2, l2, 8 * MIB) };
    assert!(!p3.is_null());
    assert_ne!(p3.addr(), p2.addr(), "3 MiB -> 8 MiB must move");
    let l8 = Layout::from_size_align(8 * MIB, 8).expect("8 MiB layout");
    let t = {
        let now = ThpRuntime::dbg_fresh_advice_telemetry();
        assert_eq!(
            now[1][0] - t[1][0],
            1,
            "Large realloc move: one ReallocMove attempt"
        );
        assert_eq!(
            now[0][0] - t[0][0],
            0,
            "Large realloc move: no Alloc attempt"
        );
        assert!(
            now[1][1] - t[1][1] >= MIB as u64 * 8,
            "Large realloc move: positive submitted bytes"
        );
        now
    };

    // (d) Large-cache reuse: free the 8 MiB span and allocate 8 MiB again. A
    // cache HIT never reaches the advice path (zero attempts on any origin);
    // a MISS is a fresh `Alloc`-origin mapping (exactly one attempt). Which of
    // the two happens depends on the cache policy of the feature row (under
    // `large-cache-adaptive` slot admission is learned, so the first reuse can
    // miss), so the outcome selects the expected delta and both are pinned: a
    // hit with advice, or a miss attributed to the wrong origin, fails here.
    // A hit consumes a cached span, so the cache's used bytes drop across the
    // allocation (`dbg_large_cache_hits` reads 0 without `alloc-stats`).
    // SAFETY: `p3` holds 8 MiB bytes allocated with `l8`.
    unsafe { core.dealloc(p3, l8) };
    let used_before_reuse = core.dbg_large_cache_used();
    let p4 = core.alloc(l8);
    assert!(!p4.is_null());
    let used_after_reuse = core.dbg_large_cache_used();
    let reuse_hit = used_after_reuse < used_before_reuse;
    let now = ThpRuntime::dbg_fresh_advice_telemetry();
    let fresh = if reuse_hit { 0 } else { 1 };
    assert_eq!(
        now[0][0] - t[0][0],
        fresh,
        "reuse: a hit makes no Alloc attempt, a miss exactly one"
    );
    assert_eq!(now[1][0] - t[1][0], 0, "reuse: no ReallocMove attempt");
    let t = now;

    // (d2) Freshness drain: step (c)'s move leg freed a ~4 MiB usable span
    // that the cache may have retained. A 2 MiB request's usable span
    // best-fits that entry, so this allocation consumes it (a hit, zero
    // attempts) and STAYS LIVE; if the cache did not retain it, the request
    // is a fresh `Alloc`-origin mapping (one attempt). Either way no cached
    // span fits a 2 MiB request afterwards, so the (e) move leg below is a
    // genuinely FRESH mapping (a hit never reaches the advice path and would
    // silently zero the `ReallocMove` delta (e) asserts).
    let used_before_drain = core.dbg_large_cache_used();
    let drain = core.alloc(l1);
    assert!(!drain.is_null());
    let drain_hit = core.dbg_large_cache_used() < used_before_drain;
    let now = ThpRuntime::dbg_fresh_advice_telemetry();
    let fresh = if drain_hit { 0 } else { 1 };
    assert_eq!(
        now[0][0] - t[0][0],
        fresh,
        "drain: a hit makes no Alloc attempt, a miss exactly one"
    );
    assert_eq!(now[1][0] - t[1][0], 0, "drain: no ReallocMove attempt");

    // (e) Move-to-Large realloc (4 KiB small block grown to 2 MiB: above the
    // published 1 MiB minimum so advice is eligible, Large-classified
    // destination): this AllocCore-level path is the MOVE LEG
    // (`alloc_realloc_move` -> `alloc_large` with `ReallocMove`), NOT the
    // HeapCore `try_promote_to_large` promotion (exercised separately, gated
    // by `medium-classes`, in `tests/p332a_medium_promotion_reallocmove.rs`)
    // => ReallocMove origin.
    let ls = Layout::from_size_align(4 * 1024, 8).expect("4 KiB layout");
    let ps = core.alloc(ls);
    assert!(!ps.is_null());
    let t = ThpRuntime::dbg_fresh_advice_telemetry();
    let promoted = unsafe { core.realloc(ps, ls, 2 * MIB) };
    assert!(!promoted.is_null());
    let now = ThpRuntime::dbg_fresh_advice_telemetry();
    assert_eq!(
        now[1][0] - t[1][0],
        1,
        "move-to-Large: one ReallocMove attempt"
    );
    assert_eq!(now[0][0] - t[0][0], 0, "move-to-Large: no Alloc attempt");
    // SAFETY: live allocations with their original layouts (`drain` holds a
    // 2 MiB request's span allocated with `l1` in step (d2)).
    unsafe {
        core.dealloc(p4, l8);
        core.dealloc(
            promoted,
            Layout::from_size_align(2 * MIB, 8).expect("2 MiB layout"),
        );
        core.dealloc(drain, l1);
    }

    // (f) Cross-heap foreign move leg (requires `alloc-global` +
    // `alloc-xthread`): a pointer from another live heap in the same process,
    // realloc'd into a 16 MiB Large destination on a different thread's
    // HeapCore, attributes its fresh mapping to `ReallocMove` on the foreign
    // leg, not `Alloc`. Run inside THIS test so the single process-global
    // tuple scenario stays serialized.
    #[cfg(all(feature = "alloc-global", feature = "alloc-xthread"))]
    {
        use core::alloc::GlobalAlloc;
        use sefer_alloc::SeferAlloc;
        static A: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
        let l8 = Layout::from_size_align(8 * MIB, 8).expect("8 MiB layout");
        // Heap A: allocate an 8 MiB block on this thread; the raw pointer is
        // then MOVED to the worker (realloc consumes it, so the worker owns
        // it fully). The baseline is captured AFTER this allocation and
        // immediately before the spawn, so the worker's deltas measure ONLY
        // the foreign realloc move (the allocation itself is an ordinary
        // Alloc-origin fresh mapping on THIS thread's heap and must not
        // pollute the foreign-leg counters).
        let ptr = unsafe { A.alloc(l8) };
        assert!(!ptr.is_null(), "8 MiB allocation on heap A");
        let before = ThpRuntime::dbg_fresh_advice_telemetry();
        // Heap B: a different thread owns a different HeapCore, so the
        // realloc below takes the foreign move leg. The pointer crosses the
        // thread boundary as `usize` (a raw `*mut u8` is not `Send` on this
        // surface); it is reconstructed on the worker, which then fully owns
        // it (realloc consumes it).
        // `expose_provenance` (not `addr`): the worker rebuilds the pointer
        // with `with_exposed_provenance_mut` and then copies through it.
        let ptr_addr = ptr.expose_provenance();
        std::thread::spawn(move || {
            let l16 = Layout::from_size_align(16 * MIB, 8).expect("16 MiB layout");
            let ptr = std::ptr::with_exposed_provenance_mut::<u8>(ptr_addr);
            let p = unsafe { A.realloc(ptr, l8, 16 * MIB) };
            assert!(!p.is_null(), "foreign realloc move into Large");
            let after = ThpRuntime::dbg_fresh_advice_telemetry();
            assert_eq!(
                after[1][0] - before[1][0],
                1,
                "foreign move: one ReallocMove attempt"
            );
            assert_eq!(
                after[0][0] - before[0][0],
                0,
                "foreign move: no Alloc attempt"
            );
            // SAFETY: `p` holds 16 MiB bytes allocated with `l16`.
            unsafe { A.dealloc(p, l16) };
        })
        .join()
        .expect("worker thread must not panic");
    }
}
