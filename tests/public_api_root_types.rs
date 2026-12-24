//! Types returned by public methods are nameable at the crate root.
#![cfg(all(feature = "alloc-core", feature = "alloc-decommit"))]

use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, ThpTuple};

#[test]
fn resolved_thp_tuple_has_a_root_name() {
    let tuple: ThpTuple = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
        .huge_page_budget_bytes(4096)
        .resolved_thp_tuple();
    let mut expected = ThpTuple::DEFAULT;
    expected.budget_bytes = 4096;
    assert_eq!(tuple, expected);
}
