//! `dense-large-huge` (task #592): a policy published at run time switches the
//! gate off. Its own test binary: the publication is process-wide.
#![cfg(all(
    feature = "alloc-global",
    feature = "dense-large-huge",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    not(miri)
))]

use std::alloc::Layout;

use sefer_alloc::{AllocCore, CachedPayloadDecommit, SeferAlloc};

const BLOCK: usize = 2 * 1024 * 1024 + 512 * 1024;

/// Mutant: the gate reads only the config tuple.
#[test]
fn a_runtime_policy_wins() {
    // The effective policy itself, so only the publication differs.
    SeferAlloc::set_huge_page_policy(SeferAlloc::huge_page_policy().policy()).expect("publish");
    let mut core = AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial");
    for _ in 0..4 {
        let p = core.alloc(Layout::from_size_align(BLOCK, 16).unwrap());
        assert!(!p.is_null());
        // SAFETY: a live block of `BLOCK` bytes.
        unsafe { p.write_bytes(1, BLOCK) };
    }
    let g = core.dbg_dense_large_gate();
    assert_eq!((g.open, g.samples, g.advised_bytes), (false, 0, 0));
}
