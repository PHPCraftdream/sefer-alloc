#![cfg(all(
    feature = "carve-first",
    feature = "internals",
    feature = "bench-internals",
    not(miri)
))]
//! Card 302 — the POSITIVE-PROGRESS rescue-retry arm of the carve-first MAG
//! refill, driven to a REAL outcome through the production `HeapCore::alloc`
//! path on an OWNED `HeapRegistry::dbg_claim_lease` heap.
//!
//! This closes the honest gap documented in
//! `tests/p419_carve_outer_rescue_retry.rs` (child 1): the §1.4 progress arm
//! (`tagged-refill CapacityMiss` → `drain_large_sidecar_ingress_rescue()`
//! progress > 0 → SECOND `rescue_fallback` → the single tagged retry serving
//! nonnull) fires only when pending Large ingress SURVIVES the bounded
//! 4-slot probe (`drain_large_sidecar_ingress_hot_bounded`,
//! `LARGE_HOT_BUDGET == 4`) that runs at the top of the legacy tail while the
//! SegmentTable STAYS saturated at the first tagged refill. That geometry was
//! previously not forceable because the per-heap `large_hot_cursor` at the
//! exhausted miss is an internal artifact of prior Large-miss traffic.
//!
//! Fresh research conclusion implemented here: pending Large blocks can be
//! allocated AFTER the live blockers (so they occupy higher table indices)
//! and can be freed remotely only AFTER the table is saturated (so no probe
//! during saturation ever sees pending ingress and self-heals it). The
//! bounded scan is then made deterministic by the new scalar-only steering
//! hook `HeapCore::dbg_set_large_hot_cursor(0)` (`usize` in, no pointers, no
//! unsafe — see the SAFE_MUTATORS row in
//! `scripts/dbg-hook-reviewed-surface.mjs`): with the cursor at slot 0 the
//! bounded probe inspects exactly the FOUR lowest-index still-live Large
//! blockers (each retires nothing — owner-live blocks have no pending
//! publication), exhausts its budget, and leaves the higher-index pending
//! ingress untouched. The full rescue drain (cursor-independent) then retires
//! the pending set with real progress, freeing table slots, and the one
//! tagged retry succeeds — nonnull, `rescue_fallbacks` delta EXACTLY 2,
//! `rollbacks` delta 0.
//!
//! Geometry driven (all through the owned lease's real `HeapCore::alloc`,
//! process-global carve-first flag published by a cold `SeferAlloc` alloc):
//!
//! 1. Claim a dedicated lease (separate from any TLS heap) and publish
//!    `carve_first == true` via a cold `SeferAlloc` face allocation
//!    (first-config-wins; asserted by `dbg_carve_first_readback`).
//! 2. Allocate `BLOCKERS == 4` live Large blocks (lowest Large slots).
//! 3. Allocate `PENDING_LARGES == 5` live Large blocks (higher slots) —
//!    these become the pending ingress.
//! 4. Saturate the fixed SegmentTable with live Large allocations until
//!    `heap.alloc` returns null (the real Linux/any-OS
//!    `table.register` failure — no fault-injection hook, no Windows-only
//!    lazy-commit hook; the route is genuinely cross-platform).
//! 5. Remote-free the five pending blocks through the `SeferAlloc` face
//!    (cross-thread routing → the lease's sidecars). Table stays saturated.
//! 6. Steer the hot cursor to 0 with the scalar hook, then drive the small
//!    class (`1024 B`) through magazine and bump until the observed event:
//!    a `HeapCore::dbg_large_sidecar_full_rescues()` delta on an allocation
//!    that returns NONNULL.
//!
//! Activation oracle for the event (EXACT deltas over the single event
//! allocation call, snapshotted immediately before it): `attempts == 1`,
//! `issues == 0`, `rescue_fallbacks == 2` (Stage-0 fall-through + the
//! progress rescue), `rollbacks == 0`, full-rescues `== 1`. The `issues`
//! delta is ZERO (not 1): `carve_first_flag::note_issue` fires ONLY in the
//! Stage-0 `CarveFirstOutcome::Served` arms of
//! `crates/core/sefer-registry/src/registry/heap_core/alloc/carve_first.rs`,
//! and this event's Stage-0 outcome is `CapacityMiss` (the §1.4 predicate)
//! BEFORE the legacy rescue retry — the retry itself runs the legacy tail,
//! which never calls `note_issue`. Issued-block bookkeeping: the
//! event's pre-op snapshot (`dbg_take_carve_first_state_snapshot_for_test`)
//! shows the candidate refill started from an EMPTY magazine (refill-miss
//! precondition), the post-event magazine census is positive, every pointer
//! issued across the flood is DISTINCT, and the live Large census
//! (`dbg_active_kind_census`, `(small, large, exact)`) drops by EXACTLY
//! `PENDING_LARGES` (each rescue retirement frees one slot) while the
//! table high-water count stays at its saturated value (it never
//! decreases on unregister). Saturation is zero-trust-pinned:
//! `dbg_table_count as usize == AllocCore::dbg_max_segments()` (the real
//! `MAX_SEGMENTS` capacity) and the saturated `small + large` census sums
//! EXACTLY to that capacity; after the rescue the high-water still equals
//! it. Per-event refill postcondition: `dbg_tcache_count(class_idx) ==
//! dbg_free_park_cap(class_idx) - 1` — entailed by the magazine contract
//! (empty-magazine refill of `FREE_PARK_CAP[c] == refill_n_for_class`
//! blocks, clamped `1..=TCACHE_CAP`, one slot popped by the served alloc).
//! Every
//! user allocation — flood, saturating set, pending set, blockers — is
//! freed before the lease is dropped.
//!
//! Process-global isolation (counters and the first-config-wins flag are
//! process-wide): the child re-executes this binary via
//! `current_exe()` + `--exact` + a mode env var (the established
//! `p419_carve_outer_rescue_retry.rs` pattern); one `#[test]` per file.

use std::alloc::{GlobalAlloc, Layout};
use std::collections::HashSet;
use std::process::Command;
use std::sync::{mpsc, Arc};

use sefer_alloc::registry::{HeapCore, HeapRegistry};
use sefer_alloc::{AllocCore, SeferAlloc, SeferConfig};

const TEST_NAME: &str = "p302_positive_rescue_child";
const MODE_ENV: &str = "P302_ORR_MODE";

/// The flooded small class: 1024 B (same class as the p419 flood).
const CLASS_SIZE: usize = 1024;
const CLASS_ALIGN: usize = 8;
/// Safety cap on the flood; the event is expected within the first handful
/// of allocations after the cursor steering.
const FLOOD_CAP: usize = 60_000;
/// Bounded-probe blockers: exactly `LARGE_HOT_BUDGET` (== 4) live Large
/// blocks at the LOWEST Large table indices, so the cursor-0 bounded scan
/// spends its whole budget on them.
const BLOCKERS: usize = 4;
/// Pending remote Large frees parked in the sidecars at HIGHER indices than
/// every blocker. Five > 4 so the bounded budget can never reach them.
const PENDING_LARGES: usize = 5;
/// Saturating Large size: 256 KiB is Large in every profile while keeping
/// the footprint bounded (same choice as p419 child 1).
const SAT_LARGE_SIZE: usize = 256 * 1024;
const SAT_LARGE_ALIGN: usize = 16;
/// Safety cap on the saturation loop (MAX_SEGMENTS is 4096; slack for the
/// primordial + small segments). A cap hit without saturation fails by
/// design.
const SAT_CAP: usize = 6000;
/// "Each live Large block consumes one SegmentTable slot" is the premise of the
/// saturation. It does not hold when the build changes how a Large block maps
/// to a slot (exact spans, NUMA-eager reservation, reserved capacity): 6000
/// live blocks then never fill the table. Such builds report a SKIP instead of
/// failing, as in `p419_carve_outer_rescue_retry.rs`; every other build still
/// fails when the table does not saturate.
const SATURATION_PREMISE_HOLDS: bool = !cfg!(any(
    feature = "exact-span-large",
    feature = "numa-aware",
    feature = "large-reserved-capacity"
));

/// Channel wrapper for remotely-freed pointers (`*mut u8` is not `Send`;
/// one-time ownership hand-off, receiver frees exactly once — the
/// `tests/p419_carve_outer_rescue_retry.rs` / `tests/race_norecycle.rs`
/// idiom).
struct SendPtr(*mut u8);
// SAFETY: one-time ownership transfer; only the receiver accesses/frees it.
unsafe impl Send for SendPtr {}

/// Remote-free `ptrs` through the `SeferAlloc` face: each cross-thread free
/// takes the real address-keyed routing onto the OWNER heap's sidecar as a
/// pending Large publication (the lease heap is never borrowed remotely).
fn remote_free(alloc: &Arc<SeferAlloc>, ptrs: &[(*mut u8, Layout)]) {
    let (tx, rx) = mpsc::channel::<(SendPtr, Layout)>();
    let (ack_tx, ack_rx) = mpsc::channel::<()>();
    let remote = Arc::clone(alloc);
    std::thread::spawn(move || {
        while let Ok((p, l)) = rx.recv() {
            // SAFETY: freeing through the same face family that allocated,
            // with exactly the allocating layout; remote thread → sidecar.
            unsafe { remote.dealloc(p.0, l) };
        }
        ack_tx.send(()).expect("ack");
    });
    for &(p, l) in ptrs {
        tx.send((SendPtr(p), l)).expect("send pointer");
    }
    drop(tx);
    ack_rx.recv().expect("free ack");
}

fn child_rescue_progress() {
    // 1. Publish the process-global first-config-wins `carve_first == true`
    //    with a cold `SeferAlloc` face allocation (the face's config chain
    //    settles the flag on the cold bind; read back below).
    let alloc = Arc::new(SeferAlloc::with_sefer_config(
        SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(true),
    ));
    let warm_layout = Layout::from_size_align(64, 8).unwrap();
    // SAFETY: sound `GlobalAlloc` face.
    let warm = unsafe { alloc.alloc(warm_layout) };
    assert!(!warm.is_null());
    // SAFETY: live block of exactly `warm_layout`.
    unsafe { alloc.dealloc(warm, warm_layout) };
    assert_eq!(SeferAlloc::dbg_carve_first_readback(), Some(true));

    // 2. A dedicated registry lease: every subsequent allocation below runs
    //    the REAL `HeapCore::alloc` path on THIS owned heap (whose
    //    `large_hot_cursor` the hook steers); its slot is separate from any
    //    TLS heap.
    let mut lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("claim lease");
    let heap = lease.core();

    // (B) Leak-oracle baseline, captured on the FRESH owned heap BEFORE any
    // test allocation: the (small, large, exact) active-kind census of an
    // untouched lease. Post-cleanup trim (below) must return the census to
    // exactly this tuple, proving every test-created live segment and Large
    // mapping was retired through the same production teardown trim the
    // registry itself runs on recycle (`HeapCore::trim_for_recycle`, the
    // `LeaseReleaseGuard`/re-claim primitive in `ownership.rs`).
    let baseline = heap.dbg_active_kind_census();

    let large_layout = Layout::from_size_align(SAT_LARGE_SIZE, SAT_LARGE_ALIGN).unwrap();

    // 3. The four live blockers: the FIRST Large allocations of this heap,
    //    hence the four lowest-index active Large table slots.
    let mut blockers = Vec::new();
    for _ in 0..BLOCKERS {
        let p = heap.alloc(large_layout);
        assert!(!p.is_null(), "blocker allocation failed");
        blockers.push(p);
    }

    // 4. The pending-destined blocks: allocated AFTER the blockers, so their
    //    slots sit at strictly higher indices than the whole bounded budget.
    let mut pending = Vec::new();
    for _ in 0..PENDING_LARGES {
        let p = heap.alloc(large_layout);
        assert!(!p.is_null(), "pending-destined allocation failed");
        pending.push(p);
    }

    // 5. Saturate the fixed SegmentTable with LIVE Large allocations. Each
    //    live Large block consumes one slot; the first null is the REAL
    //    `table.register` failure (no fault hook, no Windows-only lazy-commit
    //    hook — the same cross-platform route p419 child 1 forces).
    let mut sat = Vec::new();
    let mut saturated = false;
    for _ in 0..SAT_CAP {
        let p = heap.alloc(large_layout);
        if p.is_null() {
            saturated = true;
            break;
        }
        sat.push(p);
    }
    if !saturated && !SATURATION_PREMISE_HOLDS {
        for &p in sat.iter().chain(pending.iter()).chain(blockers.iter()) {
            // SAFETY: live allocation of exactly `large_layout` from this heap.
            unsafe { heap.dealloc(p, large_layout) };
        }
        println!("P302_ORR_SKIP mode=rescue_progress reason=large-layout-feature");
        return;
    }
    assert!(
        saturated,
        "the SegmentTable did not saturate within {SAT_CAP} live Large allocations — the register-failure route cannot be forced without real saturation (fail by design)"
    );
    let saturated_table = heap.dbg_table_count();
    // Zero-trust saturation oracle: the high-water table count must EQUAL the
    // real fixed capacity (`AllocCore::dbg_max_segments()` ==
    // `segment_table::MAX_SEGMENTS`, `internals`-gated) — not merely exceed
    // the baseline. The first null comes from the REAL `table.register`
    // failure, so at that moment every one of the MAX_SEGMENTS slots is live.
    let max_segments = AllocCore::dbg_max_segments();
    assert_eq!(
        saturated_table as usize, max_segments,
        "saturated table high-water must EQUAL the real MAX_SEGMENTS capacity ({max_segments}), not merely exceed the baseline"
    );
    // Exact live census at saturation: every table slot holds a live segment,
    // so (small, large) must sum to EXACTLY the capacity (tuple order
    // verified from `active_kind_ops.rs`: (small, large, exact)) and the
    // index must be exact.
    let live_saturated = heap.dbg_active_kind_census();
    assert_eq!(
        live_saturated.0 + live_saturated.1,
        max_segments,
        "at saturation every table slot must hold a live segment: small+large census must equal MAX_SEGMENTS exactly"
    );
    assert!(
        live_saturated.2,
        "the active-kind index census must be exact at saturation"
    );

    // 6. Park the pending ingress: remote-free the five pending blocks ONLY
    //    AFTER saturation, so no probe during saturation ever saw them (the
    //    fresh research conclusion this test implements). The table STAYS
    //    saturated at their pending slots. These addresses are now owned by
    //    the sidecar/rescue path and are NEVER freed again by this test (no
    //    double free); the census assertion below proves the rescue retired
    //    exactly them.
    let pending_with_layout: Vec<(*mut u8, Layout)> =
        pending.iter().map(|&p| (p, large_layout)).collect();
    remote_free(&alloc, &pending_with_layout);
    // The high-water `dbg_table_count` stays EXACTLY at the saturated
    // capacity: pending sidecar publications hold their slots until the
    // owner drains them.
    let parked_table = heap.dbg_table_count();
    // Live Large census BEFORE the pending ingress parks (the saturating
    // set, the blockers and the pending blocks are all still live here).
    // Tuple order verified from `active_kind_ops.rs`: (small, large, exact).
    let live_before = heap.dbg_active_kind_census();
    assert_eq!(
        parked_table, saturated_table,
        "pending sidecar publications must hold their table slots until the owner drains them"
    );

    // 7. Steering, then the flood. The hook under test: scalar-only cursor steering. With the cursor at
    // slot 0 the bounded probe's whole 4-slot budget lands on the four
    // lowest-index live blockers (each retires nothing) and the higher-index
    // pending ingress survives into the full rescue drain.
    heap.dbg_set_large_hot_cursor(0);

    let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let class_idx =
        sefer_alloc::SegmentLayout::class_for(CLASS_SIZE, CLASS_ALIGN).expect("1024 B is a class");

    let mut held = Vec::new();
    let mut seen = HashSet::new();
    let mut event = false;
    for _ in 0..FLOOD_CAP {
        // Per-call snapshot: exact deltas for THIS allocation only.
        let (a0, i0, _b0, r0, rb0, _c0) = SeferAlloc::dbg_carve_first_counters();
        let rescues_before = HeapCore::dbg_large_sidecar_full_rescues();
        let p = heap.alloc(layout);
        let rescues_after = HeapCore::dbg_large_sidecar_full_rescues();
        let (a1, i1, _b1, r1, rb1, _c1) = SeferAlloc::dbg_carve_first_counters();

        if rescues_after > rescues_before {
            // THE activation event: a full rescue drain ran on THIS
            // allocation — and it must have SUCCEEDED (nonnull), because the
            // progress it made freed pending slots for the single tagged
            // retry. Exact per-event deltas (P419 §1.4 shape):
            assert!(
                !p.is_null(),
                "the positive-progress rescue event must serve a nonnull block via the single retry"
            );
            assert_eq!(
                rescues_after - rescues_before,
                1,
                "exactly one full rescue drain on the event"
            );
            assert_eq!(
                a1 - a0,
                1,
                "exactly one carve-first Stage-0 attempt on the event"
            );
            assert_eq!(
                i1 - i0,
                0,
                "issues delta on the event is ZERO: note_issue fires only in the Stage-0 Served arm, and this event's Stage-0 outcome is CapacityMiss before the legacy rescue retry (the legacy tail never calls note_issue)"
            );
            assert_eq!(
                r1 - r0,
                2,
                "the positive-progress arm counts EXACTLY two rescue_fallbacks on the event: the Stage-0 fall-through plus the progress rescue"
            );
            assert_eq!(
                rb1 - rb0,
                0,
                "the positive-progress arm must NOT count a rollback (no no-progress stop, no resource failure)"
            );
            // Pointer uniqueness INCLUDES the event pointer.
            assert!(
                seen.insert(p.addr()),
                "the event pointer must be distinct from every earlier flood pointer"
            );
            // Pre-op snapshot of exactly this candidate refill: the small
            // class reached the refill-miss with an EMPTY magazine (the
            // refill-miss precondition), and after the event the class
            // census is positive — the served batch really parked.
            let snapshot = HeapCore::dbg_take_carve_first_state_snapshot_for_test(class_idx);
            let Some(((_bump, _live, _head, _frontier), mag_before, _depot)) = snapshot else {
                panic!("no carve-first pre-op snapshot recorded for the event refill");
            };
            assert_eq!(
                mag_before, 0,
                "the event refill must start from an empty magazine (a true refill miss)"
            );
            let state_now = heap
                .dbg_carve_first_state_for_test(class_idx)
                .expect("event class must have live segment state");
            assert!(
                state_now.1 > 0,
                "the served batch must park magazine-resident blocks (post-event magazine census positive)"
            );
            event = true;
            // Per-event exact refill BLOCK-COUNT postcondition: the class's
            // magazine (tcache) must now hold EXACTLY park_cap - 1 blocks.
            // This is directly entailed by the allocator's real magazine
            // contract, not an incidental implementation detail:
            // `dbg_free_park_cap(c)` returns `FREE_PARK_CAP[c]`, pinned equal
            // to `refill_n_for_class(block_size(c))` (task #414), and that
            // refill amount is clamped to `1..=TCACHE_CAP` — a refill of an
            // EMPTY magazine (the `mag_before == 0` snapshot asserted above)
            // loads EXACTLY that many blocks and never fewer, and the one
            // `alloc` being observed pops exactly one slot. Hence
            // `dbg_tcache_count(c) == park_cap - 1` for the single returned
            // pointer, exactly.
            let park_cap = heap
                .dbg_free_park_cap(class_idx)
                .expect("1024 B is a small size class with a FREE_PARK_CAP entry");
            assert!(
                park_cap > 0,
                "refill_n_for_class is clamped to 1..=TCACHE_CAP — the cap can never be zero"
            );
            assert_eq!(
                heap.dbg_tcache_count(class_idx),
                (park_cap - 1) as u16,
                "the served refill must leave EXACTLY park_cap - 1 blocks magazine-resident: empty-magazine refill of FREE_PARK_CAP[c] == refill_n_for_class(block) blocks, one popped"
            );
            held.push(p);
            break;
        }

        assert!(
            !p.is_null(),
            "unexpected null BEFORE the rescue event (table must still self-heal through the pending set only)"
        );
        assert!(
            seen.insert(p.addr()),
            "duplicate pointer issued across the flood"
        );
        held.push(p);
    }
    assert!(
        event,
        "no positive-progress rescue event within {FLOOD_CAP} allocations — the cursor-0 bounded scan must leave the pending ingress to the full rescue (fail by design)"
    );
    assert_eq!(
        held.len(),
        seen.len(),
        "every issued pointer — flood AND the event block — is distinct"
    );

    // 8. Census: the full rescue retired the whole pending set, so the live
    //    Large census drops by EXACTLY `PENDING_LARGES` (the blockers and
    //    the saturating set stay live) with the exactness bool still true;
    //    the table count is a HIGH-WATER mark and does NOT decrease on
    //    unregister — it must stay exactly at its saturated value.
    let after_table = heap.dbg_table_count();
    let live_after = heap.dbg_active_kind_census();
    assert_eq!(
        live_after.1,
        live_before.1 - PENDING_LARGES,
        "the rescue drain must retire exactly the {PENDING_LARGES} pending Large publications from the live Large census"
    );
    assert!(
        live_after.2,
        "the active-kind index census must remain exact after the rescue"
    );
    assert_eq!(
        after_table, parked_table,
        "the SegmentTable count is a high-water mark: it must NOT decrease when the rescue unregisters the pending Large slots"
    );
    assert_eq!(
        after_table as usize, max_segments,
        "after the rescue the high-water table count must still EQUAL the saturated MAX_SEGMENTS capacity (unregister never decrements it)"
    );

    // 9. Cleanup: free every user allocation (event + flood + saturating set
    //    + pending slots are already free — the addresses must NOT be
    //    double-freed).
    for &p in &held {
        // SAFETY: live allocation of exactly `layout` from this heap.
        unsafe { heap.dealloc(p, layout) };
    }
    for &p in &sat {
        // SAFETY: live allocation of exactly `large_layout` from this heap.
        unsafe { heap.dealloc(p, large_layout) };
    }
    for &p in &blockers {
        // SAFETY: live allocation of exactly `large_layout` from this heap.
        unsafe { heap.dealloc(p, large_layout) };
    }
    // Post-cleanup recovery: with the table drained, a Large allocation must
    // succeed again (the freed slots recycle).
    let recovered = heap.alloc(large_layout);
    assert!(
        !recovered.is_null(),
        "allocation must recover once every held Large block releases its table slot"
    );
    // SAFETY: live allocation of exactly `large_layout` from this heap.
    unsafe { heap.dealloc(recovered, large_layout) };

    // (B) Active-segment / resource leak oracle. With EVERY test-created
    // allocation freed (flood + event + saturating set + blockers + the
    // recovery probe; the pending sidecar addresses are NEVER double-freed —
    // they were consumed by the rescue), run the heap's OWN production
    // teardown trim (`HeapCore::trim_for_recycle`: flush every tcache class,
    // drain the small-segment pool, evict the large cache, drain the
    // sidecar ingress) and require the active-kind census to be EXACTLY the
    // fresh-lease `baseline` captured at the top — small and large counts
    // equal and the exactness bool still true. Any surviving test-created
    // segment or Large mapping would show up as a census residue; equality
    // with a fresh heap proves zero leak of the heap's own resources.
    heap.trim_for_recycle();
    let post_trim = heap.dbg_active_kind_census();
    assert_eq!(
        post_trim, baseline,
        "after freeing every test allocation and running the production `trim_for_recycle`, the active-kind census must equal the fresh-lease baseline {baseline:?} exactly — a residue would mean a leaked live segment or Large mapping"
    );
    assert!(
        post_trim.2,
        "the active-kind index census must remain exact after the final trim"
    );

    // The lease's Drop publishes LIVE → FREE (recycle).
    drop(lease);
    println!("P302_ORR_OK mode=rescue_progress");
}

#[test]
fn p302_positive_rescue_child() {
    if let Ok(mode) = std::env::var(MODE_ENV) {
        match mode.as_str() {
            "rescue_progress" => child_rescue_progress(),
            other => panic!("unknown child mode {other}"),
        }
        return;
    }

    // Parent: re-exec this same binary as a fresh child process so the
    // process-global carve-first flag/counters start unset (isolation).
    let output = Command::new(std::env::current_exe().unwrap())
        .args(["--exact", TEST_NAME, "--nocapture"])
        .env(MODE_ENV, "rescue_progress")
        .output()
        .expect("spawn child test process");
    let stdout = String::from_utf8_lossy(&output.stdout);
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(
        output.status.success(),
        "child failed (status {:?}):\nstdout:\n{stdout}\nstderr:\n{stderr}",
        output.status.code()
    );
    assert!(
        stdout.contains("P302_ORR_OK mode=rescue_progress")
            || stdout.contains("P302_ORR_SKIP mode=rescue_progress"),
        "child did not report OK:\nstdout:\n{stdout}\nstderr:\n{stderr}"
    );
}
