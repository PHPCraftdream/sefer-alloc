//! Constructor OOM leaves materialised slots available for later claims.
#![cfg(all(
    feature = "alloc-global",
    feature = "internals",
    feature = "bench-internals"
))]

use sefer_alloc::registry::bootstrap::{self, MAX_HEAPS};
use sefer_alloc::registry::heap_registry::{
    dbg_claim_then_simulate_oom, dbg_slot_initialised, HeapRegistry,
};
use sefer_alloc::registry::heap_slot::SlotState;

struct OomReset;

impl Drop for OomReset {
    fn drop(&mut self) {
        bootstrap::dbg_set_inject_chunk_oom(false);
    }
}

#[test]
fn chunk_oom_retries_materialised_uninitialised_free() {
    let old = dbg_claim_then_simulate_oom().expect("first failed constructor");
    let latest = dbg_claim_then_simulate_oom().expect("second failed constructor");
    assert_eq!((old, latest), (0, 1));
    assert_eq!(
        bootstrap::ensure().dbg_slot_state(old as usize),
        SlotState::Free as u8
    );
    assert_eq!(
        bootstrap::ensure().dbg_slot_state(latest as usize),
        SlotState::Free as u8
    );
    assert!(!dbg_slot_initialised(old));
    assert!(!dbg_slot_initialised(latest));

    // R6-T03: the constructor-OOM slots are published into the advisory FREE
    // bitmap, and `reuse_hint` stays at the no-hint sentinel — an OOM slot
    // must not evict ready FREE heaps from the hint.
    assert_eq!(HeapRegistry::dbg_free_slot_hint_popcount(), 2);
    assert_eq!(HeapRegistry::dbg_reuse_hint(), MAX_HEAPS as u32);

    // Keep only `latest` discoverable so the claim below still takes it;
    // `old` stays FREE + uninitialised for the recovery scan at the end.
    HeapRegistry::dbg_forget_free_slot_hint(old as usize);

    let mut held = Vec::with_capacity(64);
    let mut latest_lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("claim latest slot");
    assert_eq!(latest_lease.core().id(), latest);
    assert_eq!(latest_lease.generation(), 2);
    held.push(latest_lease);
    // The bitmap finds old first; `old`'s advisory bit was already dropped
    // above to force the documented chunk-OOM recovery scan (slot state stays
    // FREE).

    for expected in 2..64 {
        let mut lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
            .expect("claim fresh slot");
        assert_eq!(lease.core().id(), expected);
        held.push(lease);
    }
    assert_eq!(bootstrap::count_for_test(), 64);
    assert!(!bootstrap::ensure().dbg_chunk_is_materialised(1));

    let _reset = OomReset;
    bootstrap::dbg_set_inject_chunk_oom(true);
    let mut recovered = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("recover old constructor slot");
    assert_eq!(recovered.core().id(), old);
    assert_eq!(recovered.generation(), 2);
    assert!(dbg_slot_initialised(old));
    assert_eq!(bootstrap::count_for_test(), 65);
    assert!(!bootstrap::ensure().dbg_chunk_is_materialised(1));

    bootstrap::dbg_set_inject_chunk_oom(false);
    let mut retried = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("retry minted chunk index");
    assert_eq!(retried.core().id(), 64);
    assert_eq!(bootstrap::count_for_test(), 65);
    drop(retried);
    drop(recovered);
    drop(held);
}
