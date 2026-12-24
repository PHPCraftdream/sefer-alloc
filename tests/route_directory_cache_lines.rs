//! The route directory keeps its 64 shard locks and the incarnation counter on
//! separate cache lines.
#![cfg(all(feature = "alloc-global", feature = "internals"))]

use sefer_alloc::registry::segment_route::RouteDirectory;

#[test]
fn shard_locks_and_counter_have_own_lines() {
    assert_eq!(core::mem::align_of::<RouteDirectory>(), 64);
    assert!(core::mem::size_of::<RouteDirectory>() >= 65 * 64);
}
