#![cfg(all(
    feature = "large-dense-levers",
    feature = "bench-internals",
    feature = "internals",
    not(feature = "carve-first"),
    not(feature = "numa-aware"),
    not(feature = "exact-span-large"),
    not(miri)
))]
//! Task #427 (P481) — Handle A (`prefault_fresh_large`) scope test: enabling
//! the handle settles the process-level switch; every ELIGIBLE fresh
//! ordinary Large reservation then attempts exactly one
//! `MADV_POPULATE_WRITE` prefault (`P481_PREFAULT_ATTEMPTS`), every
//! kernel-accepted populate counts an activation (`P481_PREFAULT_ACTIVATIONS`
//! — the P429 oracle's successful == eligible population) and every
//! kernel/platform refusal counts a refusal (`P481_PREFAULT_REFUSALS`) and
//! is SILENTLY absorbed (the unsupported/error-fallback contract: on a
//! pre-5.14 kernel the unknown advice is `EINVAL`, on non-Linux CI runners
//! the backend is unsupported, and BOTH must leave the allocation contract,
//! data integrity and THP/cache/free behavior untouched). The OFF twin is
//! pinned by `tests/p481_dense_defaults_off.rs` in a separate process.
//!
//! ONE `#[test]` per file (process-global atomics require serialization).

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{SeferAlloc, SeferDenseConfig};

/// One fresh Large reservation of `size` bytes: write a byte pattern into
/// the first and last bytes, verify it reads back, then free. Succeeding at
/// all proves the allocation contract survived any prefault refusal; the
/// distinct size forces a FRESH reservation (not a cache hit).
fn fresh_large(alloc: &SeferAlloc, size: usize, tag: u8) {
    let layout = Layout::from_size_align(size, 8).unwrap();
    // SAFETY: `SeferAlloc` is a sound `GlobalAlloc` face; the block is freed
    // below with the matching layout on the same instance's dealloc route.
    let p = unsafe { alloc.alloc(layout) };
    assert!(
        !p.is_null(),
        "{size}-byte fresh Large allocation must succeed"
    );
    unsafe {
        *p = tag;
        *p.add(size - 1) = tag.wrapping_add(1);
    }
    // SAFETY: same allocation as above, still live.
    let first = unsafe { *p };
    // SAFETY: same allocation as above, still live.
    let last = unsafe { *p.add(size - 1) };
    assert_eq!(
        first, tag,
        "payload first byte must retain the written pattern"
    );
    assert_eq!(
        last,
        tag.wrapping_add(1),
        "payload last byte must retain the written pattern"
    );
    // SAFETY: `p` came from `alloc.alloc` with exactly this layout.
    unsafe { alloc.dealloc(p, layout) };
}

#[test]
fn p481_prefault_enable_attempt_and_silent_fallback() {
    // 1. Enable ONLY Handle A and settle it with one cold bind. (This is
    //    the process's FIRST materialization, so the explicit config wins
    //    the first-config race; readback resolves true.)
    let alloc = SeferAlloc::with_dense_config(
        SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).prefault_fresh_large(true),
    );
    fresh_large(&alloc, 9 << 20, 0x01);
    assert!(
        SeferAlloc::dbg_large_dense_readback().0,
        "the first config's prefault_fresh_large=true must settle the resolved readback"
    );
    assert_eq!(
        SeferAlloc::dbg_large_dense_publication().0,
        Some(true),
        "the explicit config's publication must be distinguishable from unset"
    );

    let (t0, act0, ref0, _h0, _d0, _c0) = SeferAlloc::dbg_large_dense_counters();

    // 2. Three FRESH ordinary Large reservations (distinct sizes chosen so
    //    no cached span can serve the next one even at the cache's 2x
    //    size-ratio bound — 12 → 28 → 60 → 124 MiB usable spans, each more
    //    than 2x the previous — so each allocation is genuinely fresh, an
    //    `Alloc`-origin reservation, never a cache hit and never a
    //    `ReallocMove` destination). Each payload is page-multiple-large,
    //    so every reservation is an ELIGIBLE non-empty prefault call.
    const FRESH: usize = 3;
    fresh_large(&alloc, 28 << 20, 0x5A);
    fresh_large(&alloc, 60 << 20, 0x5B);
    fresh_large(&alloc, 124 << 20, 0x5C);

    let (t1, act1, ref1, _, _, _) = SeferAlloc::dbg_large_dense_counters();
    assert_eq!(
        t1 - t0,
        FRESH as u64,
        "every fresh ordinary Large reservation must attempt exactly one \
         eligible prefault"
    );
    // Count the SUCCESSFUL population separately (the P429 oracle reads
    // activations on its own): on a supported >= 5.14 Linux kernel every
    // eligible attempt activates; on an unsupported backend or an
    // EINVAL (pre-5.14) kernel every attempt refuses — one process shows
    // exactly one homogeneous outcome, and the two counters always
    // partition the attempts.
    let successes = act1 - act0;
    let refusals = ref1 - ref0;
    assert_eq!(
        successes + refusals,
        t1 - t0,
        "activations (kernel-accepted) plus refusals must exactly partition \
         the attempts"
    );
    assert!(
        successes == t1 - t0 || refusals == t1 - t0,
        "the kernel behavior is homogeneous within one process: either every \
         attempt succeeds ({successes} activations) or every attempt is \
         refused ({refusals} refusals) — never a mix"
    );
    assert!(
        refusals <= t1 - t0,
        "refusals are a subset of attempts (each refusal is also an attempt)"
    );

    // 3. The silent-fallback contract: step 2 already proved the
    //    allocations succeeded with intact payload regardless of the
    //    refusal count — on an unsupported platform (non-Linux CI runner,
    //    miri, mock backend) or a pre-5.14 kernel (EINVAL) EVERY attempt is
    //    a refusal and the allocations still behave normally; on a
    //    >= 5.14 Linux kernel every attempt is an activation (the P429
    //    oracle: successful == eligible, refusals == 0). Either way the
    //    THP policy, cache and free behavior are untouched (the 28 MiB
    //    span freed in step 2 is deposited into the cache and its
    //    cache-hit reuse below never attempts a prefault).
    fresh_large(&alloc, 28 << 20, 0x77);
}
