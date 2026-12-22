//! Task #332 stage A (review correction C): the large-sidecar ingress drain
//! on a Large-classified own realloc move leg.
//!
//! The OLD own move routed the Large-classified destination through
//! `HeapCore::alloc`, whose Large leg ran a terminal large-sidecar-ingress
//! drain AFTER the realloc's early A1 sweep. Task #332 routes the Large
//! move destination through `alloc_large_move_leg`, which bypasses
//! `HeapCore::alloc`, so `realloc_move_leg_large_drain` (free/dealloc.rs)
//! reproduces that drain with the same predicate and bounded/full policy.
//!
//! Attribution split (review correction C, two independent observers):
//! every realloc whose destination classifies Large first runs the A1 FULL
//! sweep (`drain_large_sidecar_ingress`, free/realloc.rs) under the SAME
//! `class_for(...).is_none()` predicate and `alloc-xthread` cfg as the
//! move-leg helper, BEFORE it. Both sweeps bump the single shared
//! `LARGE_SIDECAR_SLOT_INSPECTIONS` counter, so that delta is their SUM and
//! cannot attribute anything to the move-leg helper alone.
//!
//!   - ENTRY counter (negative control): the test-only
//!     `HeapCore::dbg_realloc_move_leg_large_drain_calls()` counter — one
//!     Relaxed fetch_add at ENTRY to `realloc_move_leg_large_drain`
//!     (free/dealloc.rs), read-only and never gating behavior — proves the
//!     helper call site EXISTS and is INVOKED exactly once per
//!     Large-classified own realloc move leg. Without it this test would
//!     pass if the call site were removed (A1 alone retires the victim).
//!   - SIDECAR outcome: the shared `LARGE_SIDECAR_SLOT_INSPECTIONS` delta
//!     plus the bounded retirement of the published victim proves the
//!     Large-destination drain machinery fires and retires. The entry
//!     counter does NOT independently prove that the helper retires a
//!     publication A1 already consumed — the two drains run the same
//!     predicate back to back, so the victim's retirement is attributable
//!     to the A1 full sweep; only the helper's invocation is attributable
//!     to the entry counter.
//!
//! A1 is a full sweep over every active Large route slot, so the per-leg
//! sidecar delta is also NOT bounded by `LARGE_HOT_BUDGET`; only `d > 0`
//! and the bounded retirement of the victim are asserted. The bounded
//! cursor sweep itself stays pinned by
//! `tests/r6_t10_large_sweep_invariant.rs`.
//!
//! Isolation: the move SOURCE is a SMALL block, so the setup alloc (a Small
//! `HeapCore::alloc`) never touches the Large drain machinery — the
//! destination routes through `alloc_large_move_leg`. Every
//! `LARGE_SIDECAR_SLOT_INSPECTIONS` delta observed here comes from the
//! realloc's own Large-destination drains (A1 plus the entry-counted
//! move-leg helper).
//!
//! Observer: `HeapCore::dbg_large_sidecar_slot_inspections()` (the same
//! counter `tests/r6_t10_large_sweep_invariant.rs` uses) for the sidecar
//! outcome, plus the entry counter
//! `HeapCore::dbg_realloc_move_leg_large_drain_calls()` for the negative
//! control. A Small-classified
//! realloc move leg must produce a delta of 0 (no drain — matching old
//! behavior, where `HeapCore::alloc`'s Small arm never drained).
//!
//! Feature set mirrors `r6_t10` (`production` supplies
//! `alloc-global`/`alloc-xthread`; `alloc-decommit` hosts the large cache
//! and sidecar; `fastbin` selects the bounded cursor sweep; `internals` +
//! `bench-internals` gate the `dbg_*` hooks).
#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "alloc-decommit",
    feature = "fastbin",
    feature = "internals",
    feature = "bench-internals"
))]
#![allow(unused_unsafe)] // The RoutePin API is becoming unsafe in the parent branch.

use core::alloc::Layout;

use sefer_alloc::registry::segment_route::{RouteDirectory, RouteKind};
use sefer_alloc::registry::{HeapCore, HeapRegistry};
use sefer_alloc::SegmentLayout;

// Tests share the process-wide route directory and allocator; a block freed
// by one test can be reissued to another at the same address. Serialize them.
static SERIAL: std::sync::Mutex<()> = std::sync::Mutex::new(());

#[test]
fn p332a_own_realloc_large_move_leg_drains_and_retires() {
    let _guard = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);

    let mut lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("claim heap");
    let heap = lease.core();

    // size_b: exactly SEGMENT bytes -> 2*SEGMENT span,
    let size_b = Layout::from_size_align(SegmentLayout::SEGMENT, SegmentLayout::PAGE).unwrap();
    // The move-leg DESTINATION layout keeps the SOURCE's align (realloc
    // preserves `old_layout.align()`); the size classifies Large either way.
    let moved = Layout::from_size_align(SegmentLayout::SEGMENT, 8).unwrap();

    // K live Large routes so the ingress holds other active slots alongside
    // the published victim.
    const K: usize = 24;
    let mut live = Vec::with_capacity(K);
    for _ in 0..K {
        let ptr = heap.alloc(size_b);
        assert!(!ptr.is_null());
        live.push(ptr);
    }

    // Publish one live block from another thread (terminal large-sidecar
    // ingress entry). Raw pointers are not Send: hand over the exposed
    // address (pattern of `tests/regression_xthread_large_free_no_leak.rs`).
    let victim = live[K - 1];
    let address = victim.expose_provenance();
    std::thread::scope(|scope| {
        scope.spawn(move || {
            let ptr = std::ptr::with_exposed_provenance_mut::<u8>(address);
            let pin = RouteDirectory::global().lookup(ptr).expect("issued route");
            assert_eq!(pin.kind(), RouteKind::Large);
            // SAFETY: victim is one live Large allocation issued by the
            // owning thread; this call is its only ownership transfer and no
            // local dealloc runs for it afterward.
            assert!(unsafe { pin.publish_large() });
        });
    });

    // Each move leg: SMALL source (never drains) -> Large-classified
    // destination. The in-place attempt must fail (a Small-segment block can
    // never grow into a Large span), so EVERY iteration below is a
    // Large-classified realloc move leg. Its observed drain delta is the SUM
    // of the A1 full sweep and the move-leg helper's drain — the entry
    // counter below attributes the helper's invocation; the module doc has
    // the full attribution split.
    let small = Layout::from_size_align(64, 8).unwrap();
    // The A1 sweep is FULL, so one Large-classified move leg always retires
    // the published victim; two iterations are ample slack.
    let max_iters = 2;
    let mut iters = 0u64;
    while RouteDirectory::global().lookup(victim).is_some() {
        assert!(
            iters < max_iters,
            "published Large not retired within {max_iters} Large-classified \
             realloc move legs (the A1 full sweep must retire it on the first)"
        );
        let before = HeapCore::dbg_large_sidecar_slot_inspections();
        let before_calls = HeapCore::dbg_realloc_move_leg_large_drain_calls();

        let p = heap.alloc(small);
        assert!(!p.is_null(), "setup: small allocation failed");
        // SAFETY: `p` is a live 64-byte allocation; the new size classifies
        // Large, forcing the move leg (in-place cannot apply).
        let q = unsafe { heap.realloc(p, small, moved.size()) };
        assert!(!q.is_null(), "Large-classified realloc move leg OOMed");
        // SAFETY: `q` is a live allocation with exactly `moved`'s layout
        // (realloc's new layout preserves the source's align); freed once.
        unsafe { heap.dealloc(q, moved) };

        let d = HeapCore::dbg_large_sidecar_slot_inspections().saturating_sub(before);
        // NEGATIVE CONTROL: the move-leg helper's own ENTRY counter must
        // advance by EXACTLY ONE per Large-classified own realloc move leg —
        // this is the only observation that fails if the
        // `realloc_move_leg_large_drain` call site is removed (the shared
        // sidecar counter below still moves via the A1 sweep). It proves the
        // helper is INVOKED, not that it retires a publication A1 already
        // consumed (see the module doc).
        let calls = HeapCore::dbg_realloc_move_leg_large_drain_calls().saturating_sub(before_calls);
        assert_eq!(
            calls, 1,
            "Large-classified own realloc move leg must invoke \
             realloc_move_leg_large_drain exactly once"
        );
        // The Large-destination drain (A1 full sweep, plus the move-leg
        // helper's own drain — indistinguishable through this shared
        // counter; see the module doc) must FIRE.
        assert!(
            d > 0,
            "Large-classified realloc move leg ran no sidecar drain"
        );
        // NOTE: no `d <= LARGE_HOT_BUDGET` bound is asserted here: the
        // observable delta is dominated by the A1 FULL sweep (every active
        // Large route slot), not by the move-leg helper's bounded probe — see
        // the module doc.
        iters += 1;
    }

    // Cleanup: free the remaining live blocks.
    for ptr in live.into_iter().take(K - 1) {
        // SAFETY: each is a live size_b allocation issued above and never
        // transferred (victim was, and is retired via the sidecar drain).
        unsafe { heap.dealloc(ptr, size_b) };
    }
}

#[test]
fn p332a_own_realloc_small_move_leg_runs_no_large_drain() {
    let _guard = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);

    let mut lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("claim heap");
    let heap = lease.core();

    // Small -> Small realloc move: the old `self.alloc(new_layout)` route
    // never drained on the Small arm, and neither may the new route.
    let small_a = Layout::from_size_align(64, 8).unwrap();
    let small_b = Layout::from_size_align(128, 8).unwrap();
    let p = heap.alloc(small_a);
    assert!(!p.is_null());
    let before = HeapCore::dbg_large_sidecar_slot_inspections();
    let before_calls = HeapCore::dbg_realloc_move_leg_large_drain_calls();
    // SAFETY: `p` is a live 64-byte allocation with a matching layout.
    let q = unsafe { heap.realloc(p, small_a, small_b.size()) };
    assert!(!q.is_null());
    let d = HeapCore::dbg_large_sidecar_slot_inspections().saturating_sub(before);
    assert_eq!(
        d, 0,
        "Small-classified realloc move leg must not drain the large sidecar"
    );
    // Small->Small move legs classify the destination Small, so the
    // `class_for(...).is_none()` predicate fails and the move-leg drain
    // helper must not have been invoked at all.
    let calls = HeapCore::dbg_realloc_move_leg_large_drain_calls().saturating_sub(before_calls);
    assert_eq!(
        calls, 0,
        "Small-classified realloc move leg must not invoke the Large drain helper"
    );
    // SAFETY: `q` is a live 128-byte allocation returned by the realloc.
    unsafe { heap.dealloc(q, small_b) };
}
