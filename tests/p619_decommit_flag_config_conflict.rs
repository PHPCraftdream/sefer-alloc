//! P619 test 4: first claim wins for the new flag and a differing later
//! publication increments config_conflicts_total(); an identical value does not.
#![cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals"
))]

use sefer_alloc::registry::{bootstrap, config_conflicts_total, HeapRegistry};
use sefer_alloc::LargeCacheConfig;

#[test]
fn decommit_flag_first_wins_and_conflicts_are_counted() {
    let _ = bootstrap::ensure();
    let first = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .decommit_cached_payload(true);
    let mut lease = HeapRegistry::dbg_claim_lease_with_config(first).expect("claim");
    let slot = lease.slot_index();
    assert!(lease.core().dbg_decommit_cached_payload());
    drop(lease);
    let conflicts = config_conflicts_total();
    let mut same = HeapRegistry::dbg_claim_lease_with_config(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .decommit_cached_payload(true),
    )
    .expect("claim same");
    assert_eq!(same.slot_index(), slot, "recycled slot is reused");
    assert!(same.core().dbg_decommit_cached_payload());
    assert_eq!(
        config_conflicts_total(),
        conflicts,
        "identical value adds no conflict"
    );
    drop(same);
    let conflicts = config_conflicts_total();
    let mut diff = HeapRegistry::dbg_claim_lease_with_config(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .decommit_cached_payload(false),
    )
    .expect("claim diff");
    assert_eq!(diff.slot_index(), slot, "recycled slot is reused");
    assert!(
        diff.core().dbg_decommit_cached_payload(),
        "first claim wins"
    );
    assert_eq!(
        config_conflicts_total(),
        conflicts + 1,
        "differing value counted once"
    );
    drop(diff);
}
