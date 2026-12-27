//! P693 (task #693): the primordial THP flag is process-wide, FIRST CONFIG
//! WINS — the same publication discipline as `huge_page_after_segments`
//! (the first heap materialised publishes the resolved value, the default
//! included; a later differing value is ignored). The assertion is the
//! advice-attempt counter across three fresh materialisations in publication
//! order off → on → on: a last-wins mutant advises the third primordial and
//! fails, an always-advise mutant fails too, and a missing publication keeps
//! the counter at zero (which the `..._hint.rs` sibling catches). The
//! counters are process-global: ONE test in this binary.
#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "internals",
    not(feature = "numa-aware"),
    not(miri)
))]

use sefer_alloc::alloc_core::AllocCore;
use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig};

#[test]
fn first_published_config_wins() {
    // 1. The first materialisation publishes the resolved default (false).
    let _off = AllocCore::new_with_config(
        LargeCacheConfig::new(CachedPayloadDecommit::Keep).huge_page_after_segments(0),
    )
    .expect("primordial");
    // 2. A later opt-in is ignored for the whole process ...
    let _ignored = AllocCore::new_with_config(
        LargeCacheConfig::new(CachedPayloadDecommit::Keep)
            .huge_page_after_segments(0)
            .primordial_huge_page(true),
    )
    .expect("primordial");
    // 3. ... and so is a re-publication of it: the third fresh primordial
    //    must still be unadvised.
    let _third = AllocCore::new_with_config(
        LargeCacheConfig::new(CachedPayloadDecommit::Keep)
            .huge_page_after_segments(0)
            .primordial_huge_page(true),
    )
    .expect("primordial");
    assert_eq!(
        AllocCore::dbg_thp_hinted_primordial_segments(),
        0,
        "first config wins: the default (false) published by the first \
         materialisation must keep every later primordial unadvised"
    );
}
