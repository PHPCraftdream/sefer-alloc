//! P693 (task #693): `LargeCacheConfig::primordial_huge_page(true)` advises
//! the PRIMORDIAL small segment at bootstrap — the TH-1 advice the ordinary
//! small segments already get, which the primordial (not being an ordinary
//! reservation) never receives. The assertion is the advice-attempt counter
//! (`AllocCore::dbg_thp_hinted_primordial_segments`), not timing and not
//! kernel acceptance: without the bootstrap advice call (or with the
//! publication not reaching the first reservation) the counter stays at its
//! before-value and this test fails. `huge_page_after_segments(0)` disables
//! the ordinary TH-1 hint for the whole process, so any counter movement can
//! only come from the primordial path — and the TH-1 counter must stay zero.
//! The counters are process-global: ONE test in this binary.
#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "internals",
    not(feature = "numa-aware"),
    not(miri)
))]

use core::alloc::Layout;
use sefer_alloc::alloc_core::AllocCore;
use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig};

#[test]
fn opted_in_primordial_is_advised_at_bootstrap() {
    let cfg = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
        .huge_page_after_segments(0)
        .primordial_huge_page(true);
    let before = AllocCore::dbg_thp_hinted_primordial_segments();
    let mut ac = AllocCore::new_with_config(cfg).expect("primordial");
    assert_eq!(
        AllocCore::dbg_thp_hinted_primordial_segments(),
        before + 1,
        "the opted-in primordial reservation must be advised at bootstrap, \
         before the first header write"
    );
    // The advice was issued BEFORE any block exists: carving payload blocks
    // from that primordial must not re-advise (one attempt per reservation).
    let l = Layout::from_size_align(1024, 8).unwrap();
    let p = ac.alloc(l);
    assert!(!p.is_null());
    assert_eq!(
        AllocCore::dbg_thp_hinted_primordial_segments(),
        before + 1,
        "payload carves must not re-advise the primordial"
    );
    // The primordial advice must not leak into TH-1's ORDINARY-segment
    // counter (and `.huge_page_after_segments(0)` hints no ordinary segment;
    // the blocks above carve from the primordial, so none was reserved).
    assert_eq!(
        AllocCore::dbg_thp_hinted_small_segments(),
        0,
        "the primordial advice must stay out of the TH-1 ordinary counter"
    );
    // SAFETY: `p` holds 1024 bytes from `ac` and is freed exactly once.
    unsafe { ac.dealloc(p, l) };
}
