//! P693 (task #693): the primordial THP advice is OFF by default — the
//! `production` behaviour is unchanged when no config opts in. The assertion
//! is the advice-attempt counter: an unconditional advice call (or a default
//! that resolved to `true`) moves it and fails this test, so reverting the
//! opt-in default to "always advise" is caught without any timing or kernel
//! dependence. The counters are process-global: ONE test in this binary.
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
fn default_config_never_advises_the_primordial() {
    let cfg = LargeCacheConfig::new(CachedPayloadDecommit::Keep).huge_page_after_segments(0);
    let before = AllocCore::dbg_thp_hinted_primordial_segments();
    let _ac = AllocCore::new_with_config(cfg).expect("primordial");
    assert_eq!(
        AllocCore::dbg_thp_hinted_primordial_segments(),
        before,
        "the default (off) must keep the primordial on 4 KiB pages: no advice \
         attempt may happen without the explicit opt-in"
    );
}
