#![cfg(all(
    feature = "carve-first",
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "fastbin",
    feature = "internals",
    feature = "bench-internals"
))]

//! S0 (P621): in `Conditional` mode real allocation traffic through the
//! cold magazine refill-miss route must move the OBSERVE counters —
//! `CARVE_COND_ELIGIBLE_MISSES` and `CARVE_COND_ALL_CARVE_REFILLS` grow
//! nonzero (the `saw_reuse` classifier genuinely runs on the ordinary
//! refill). With S0b live, EVERY eligible miss now also records exactly
//! one would-accept/would-reject verdict (from the streak BEFORE the
//! refill; provisional `L0 = 4`) and one 3x66 histogram cell: a fresh
//! all-carve streak reaches `streak >= L0` quickly, so `would_accept`
//! moves too. The invariant pinned here is one verdict per eligible
//! miss: `(wa1 - wa0) + (wr1 - wr0) == eligible1 - eligible0`.
//!
//! ONE `#[test]` per file: the counters are process-global absolutes.

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{CarveFirstMode, SeferAlloc, SeferCarveConfig};

static COND_CFG: SeferCarveConfig = SeferCarveConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
    .carve_first_mode(CarveFirstMode::Conditional);

#[test]
fn p621_conditional_observe_counters_move_with_one_verdict_each() {
    let (eligible0, _all0, _reuse0, _resets0, wa0, wr0) = SeferAlloc::dbg_carve_cond_counters();

    let cond = SeferAlloc::with_carve_config(&COND_CFG);
    // Traffic on a fresh thread: a cold TLS bind plus enough small
    // allocations that the magazine fast path misses at least once and the
    // cold refill-miss route (`refill_magazine_slow`) runs under the
    // Conditional dispatch — every entrant there counts one eligible miss,
    // and an all-carve refill (fresh bump segments, no reusable source in a
    // fresh heap) counts an all-carve refill observation.
    let h = std::thread::spawn(move || {
        let layout = Layout::from_size_align(64, 8).unwrap();
        let mut keep: Vec<*mut u8> = Vec::with_capacity(4096);
        for _ in 0..16384 {
            // SAFETY: `SeferAlloc` is a sound `GlobalAlloc` face; the layout
            // is valid; every block is freed before the thread exits.
            let p = unsafe { cond.alloc(layout) };
            assert!(!p.is_null(), "conditional-mode allocation must succeed");
            keep.push(p);
        }
        for p in keep {
            // SAFETY: freed with exactly the allocation layout.
            unsafe { cond.dealloc(p, layout) };
        }
    });
    h.join()
        .expect("conditional-mode traffic thread must not panic");

    let (eligible1, all1, _reuse1, _resets1, wa1, wr1) = SeferAlloc::dbg_carve_cond_counters();
    assert!(
        eligible1 > eligible0,
        "cold MAG refill misses under Conditional must count eligible misses \
         (was {eligible0}, now {eligible1})"
    );
    assert!(
        all1 > 0,
        "at least one refill must be classified all-carve (fresh-heap bumps, \
         no reusable source): the classifier genuinely ran"
    );
    assert_eq!(
        (wa1 - wa0) + (wr1 - wr0),
        eligible1 - eligible0,
        "every eligible miss in Conditional mode must record exactly one \
         verdict (S0b): would_accept + would_reject deltas == eligible delta"
    );
    assert!(
        wa1 > wa0,
        "with the provisional L0 = 4 a fresh all-carve streak reaches \
         would-accept, so the accept verdict counter must move"
    );
}
