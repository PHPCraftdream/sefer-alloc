//! `dense-large-huge` (task #592): every explicit huge-page setting switches
//! the gate off. Its own test binary: such a config is published process-wide.
#![cfg(all(
    feature = "alloc-global",
    feature = "dense-large-huge",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    not(miri)
))]

use std::alloc::Layout;

use sefer_alloc::{
    AllocCore, CachedPayloadDecommit, LargeCacheConfig, LargeThpMode, ThpExtent, ThpOrigins,
};

const BLOCK: usize = 2 * 1024 * 1024 + 512 * 1024;

fn judge(config: LargeCacheConfig) {
    let mut core = AllocCore::new_with_config(config).expect("primordial");
    for _ in 0..4 {
        let p = core.alloc(Layout::from_size_align(BLOCK, 16).unwrap());
        assert!(!p.is_null());
        // SAFETY: a live block of `BLOCK` bytes.
        unsafe { p.write_bytes(1, BLOCK) };
    }
    let g = core.dbg_dense_large_gate();
    assert_eq!(
        (g.eligible, g.open, g.samples, g.advised_bytes),
        (false, false, 0, 0),
        "{config:?}"
    );
}

/// Mutant: the gate overrides an explicit setting. The values are the defaults
/// where the knob has one, so only the fact of setting it switches the gate off.
#[test]
fn explicit_settings_win() {
    let base = || LargeCacheConfig::new(CachedPayloadDecommit::Keep);
    judge(base().huge_page_mode(LargeThpMode::Always));
    judge(base().huge_page_block_min_bytes(8 << 20));
    judge(base().huge_page_budget_bytes(0));
    judge(base().huge_page_extent(ThpExtent::PayloadPrefix));
    judge(base().huge_page_origins(ThpOrigins::Both));
    judge(base().huge_page_realloc_min_bytes(8 << 20));
}
