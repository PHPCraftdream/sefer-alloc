#![cfg(all(
    feature = "carve-first",
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "internals",
    feature = "bench-internals"
))]

//! S0 (P621): an owner change on a RECYCLED registry slot (release →
//! re-claim by a different owner) must reset the conditional-carve
//! predictor — the reset lives on the COMMON (re-)claim section of
//! `claim_impl`, next to `invalidate_class_cursors`, so BOTH the
//! fresh-materialisation branch and the recycle-reclaim branch clear the
//! previous owner's per-class streaks.
//!
//! Why the streak is seeded through a dbg forwarder instead of refills: the
//! only production writer of the streak is the conditional-observe refill
//! path (`observe_refill_result`), which requires the Conditional carve-first
//! mode, an all-carve refill (no reusable source), and a nonzero frozen
//! streak hint to be meaningful — pumping a deterministic nonzero streak
//! through real refills would make this test depend on mode dispatch and
//! segment layout rather than the owner-change discipline under test. The
//! sanctioned mechanism is the doc-hidden `bench-internals`-gated pair
//! `dbg_carve_cond_set_streak_for_current_thread` /
//! `dbg_carve_cond_streak_for_current_thread` (plain Relaxed atomic-cell
//! access on the process-static predictor table — no raw pointers, no
//! allocator metadata; the CLAUDE.md `dbg_*` point-2 default gate, no
//! allowlist entry needed). The test therefore reads as: plant a nonzero
//! streak under owner A, release the slot (thread exit), re-claim the SAME
//! slot as owner B, and require the streak to be zero — the re-claim path
//! must call `carve_cond_clear_heap` (cause `OwnerChange`).
//!
//! Without the fix (reset bound only in `bind_slot_counters`, which the
//! recycle branch never calls) the seeded streak leaks into owner B and the
//! final assertion fails.

use std::alloc::GlobalAlloc;

use sefer_alloc::SeferAlloc;

/// This thread's registry slot id (the heap the TLS is bound to).
fn current_heap_id() -> u32 {
    let heap = sefer_alloc::global::tls_heap::current_for_trim().expect("allocation must bind TLS");
    // SAFETY: `heap` is non-null and points to a live `HeapCore` in a slot
    // owned by THIS thread (the `current_for_trim` contract).
    unsafe { (*heap).id() }
}

#[test]
fn p621_recycled_slot_owner_change_resets_cond_predictor() {
    let allocator = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
    // Any valid small class index: the forwarders are class-transparent.
    let class_idx = 0;
    let seeded: u8 = 5;

    let slot_a = std::thread::scope(|scope| {
        let allocator = &allocator;
        let handle = scope.spawn(move || {
            // Bind this thread's TLS heap (one registry slot).
            // SAFETY: valid layout; freed immediately below.
            let layout = std::alloc::Layout::from_size_align(64, 8).unwrap();
            let p = unsafe { allocator.alloc(layout) };
            assert!(!p.is_null(), "owner A's allocation must succeed");
            // SAFETY: the 64-byte block allocated just above.
            unsafe { allocator.dealloc(p, layout) };

            let slot = current_heap_id();
            assert!(
                SeferAlloc::dbg_carve_cond_set_streak_for_current_thread(class_idx, seeded),
                "owner A's heap must be bound for the streak seed",
            );
            assert_eq!(
                SeferAlloc::dbg_carve_cond_streak_for_current_thread(class_idx),
                Some(u32::from(seeded)),
                "the seed must be readable back before release",
            );
            slot
            // Thread exits WITHOUT further claims: its TLS heap is published
            // FREE — the slot becomes recycle-eligible.
        });
        handle.join().expect("owner A must not panic")
    });

    // This thread's next allocation lazily re-claims the SAME slot (the
    // whole-slot recycle branch of `claim_impl` — see
    // tests/b4_class_cursor_heap_slot_reuse.rs for the forcing mechanism).
    // SAFETY: valid layout; freed immediately below.
    let layout = std::alloc::Layout::from_size_align(64, 8).unwrap();
    let p = unsafe { allocator.alloc(layout) };
    assert!(!p.is_null(), "claiming thread's allocation must work");
    // SAFETY: the 64-byte block allocated just above.
    unsafe { allocator.dealloc(p, layout) };

    assert_eq!(
        current_heap_id(),
        slot_a,
        "the claiming thread must re-claim the SAME registry slot owner A \
         released (whole-slot reuse)"
    );
    assert_eq!(
        SeferAlloc::dbg_carve_cond_streak_for_current_thread(class_idx),
        Some(0),
        "the recycle-reclaim owner change must reset the previous owner's \
         conditional-carve predictor streak for class {class_idx}",
    );
}
