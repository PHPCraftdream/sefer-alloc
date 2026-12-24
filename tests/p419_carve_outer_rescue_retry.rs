#![cfg(feature = "carve-first")]
#![cfg(feature = "bench-internals")]
//! Task #388 / P419 §2 — outer rescue/retry protocol of the carve-first MAG
//! refill, driven to REAL outcomes through the production `GlobalAlloc`
//! face and pinned by the cumulative bench diagnostics.
//!
//! Current Stage-0/outer implementation predicates (verified against
//! `crates/core/sefer-registry/src/registry/heap_core/alloc/carve_first.rs`
//! and the selection sites in `alloc/hot.rs`):
//!
//! - `refill_magazine_slow` selects `refill_magazine_slow_carve_first` only
//!   when the settled flag is true; the probe classifies the carve.
//! - A Stage-0 `CapacityMiss` FALLS THROUGH to the legacy tail and counts
//!   `note_rescue_fallback` IMMEDIATELY (a capacity miss routed to the
//!   legacy refill); `rescue_fallbacks` therefore counts BOTH the
//!   fall-through itself AND an actual progress-gated rescue: inside the
//!   legacy tail, a tagged-refill `CapacityMiss` with rescue-drain progress
//!   `> 0` counts a SECOND `rescue_fallback` and fires the single tagged
//!   retry; progress == 0 counts `note_rollback` and returns null. That
//!   progress == 0 rollback arm is reachable ONLY through a failed
//!   small-segment RESERVATION (reserve exhaustion / table / OOM) — a
//!   capacity-miss route per the exact Stage-0 definition. Child 1 below
//!   forces it for real by saturating the fixed SegmentTable with LIVE
//!   Large allocations (no reserve-failure fault hook exists in
//!   aligned_vmem's `fault_injection`; see the honest-gap note on why the
//!   PROGRESS arm with pending ingress is not exercised here).
//! - A `ResourceFailure` counts `note_rollback` and returns null with NO
//!   rescue_fallback and NO retry, but its trigger set is outcome-source-
//!   specific. At Stage-0 it is a sidecar-prepare `Err(())` refusal with
//!   room present ONLY. Inside the tagged legacy loop it is ANY terminal
//!   tagged-refill resource failure: a sidecar `Err(())` refusal, or a
//!   room-present commit/recommit `Ok(0)` after the room check, which the
//!   tagged loop (`alloc_core_small_refill_impl.rs:330-347,400-418`)
//!   labels `ResourceFailure` — NOT `PreparedCommitMiss`. Task #406: a
//!   bare commit-charge `Ok(0)` with room present is classified as
//!   `PreparedCommitMiss` by the STAGE-0 probe only; it rides the SAME
//!   single fallback counter and legacy tail as a clean `CapacityMiss`
//!   (one `note_rescue_fallback`, then the legacy refill; inside the
//!   legacy tail the tagged wrapper never generates a `PreparedCommitMiss`
//!   — the defensive match arm remains for future/source changes).
//!   A failed RESERVE is CapacityMiss (rescue-eligible), never a resource
//!   failure.
//!
//! Both mode children re-exec this same binary (`current_exe()`,
//! `--exact`, mode env var — the established
//! `regression_freelist_next_validation.rs` pattern); each is a fresh
//! process with the flag settled ON.
//!
//! 1. `reserve_fail_rollback` child: saturates the fixed SegmentTable
//!    (`MAX_SEGMENTS == 4096`, `crates/core/sefer-segment/src/segment/
//!    segment_table/impl_group/table_constants.rs`) with LIVE Large
//!    allocations — each live Large block consumes one slot — so the next
//!    small-segment RESERVATION fails at `table.register` (the OS
//!    reservation itself succeeds and is released again,
//!    `reserve_small_segment_impl`'s register-failure arm). This is the
//!    ONLY production-behavior forcing of the reserve-failure route: there
//!    is NO reserve-failure fault hook (aligned_vmem's `fault_injection`
//!    covers commit/decommit/release/advise/residency only), and OS-refusal
//!    fabrication is out of scope. The child parks NO ingress, floods the
//!    small class, and enforces the no-progress rollback arm: Stage-0
//!    `CapacityMiss` → fall-through (#1) → legacy tail → tagged refill
//!    reserve fails → CapacityMiss → rescue drain returns 0 → `note_
//!    rollback` → null. Deltas for the null event: exactly +1
//!    `rescue_fallbacks`, exactly +1 `rollbacks`; allocation recovers once
//!    the saturating Large blocks are released (their slots recycle).
//!
//!    HONEST GAP (scope statement — see also the DOCUMENTED GAP below): the
//!    §1.4 PROGRESS arm (tagged-refill
//!    `CapacityMiss` → `drain_large_sidecar_ingress_rescue() > 0` →
//!    rescue_fallback #2 → single retry, delta(rescue_fallbacks) == 2) is
//!    NOT exercised by this test, but it IS statically reachable: it fires
//!    when the first tagged refill hits a
//!    `CapacityMiss` (reserve failure) while pending ingress SURVIVES the
//!    bounded probe that runs at the TOP of the legacy tail
//!    (`drain_large_sidecar_ingress_hot_bounded`, LARGE_HOT_BUDGET == 4
//!    slots inspected per call from a persistent per-heap cursor,
//!    `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/sidecar_drain.rs:611`).
//!    A retirement frees its table slot
//!    (`retire_large_route` → `reclaim_large_segment`, sidecar_drain.rs:300),
//!    so a reserve failure at the first tagged refill requires the table to
//!    STILL be saturated at that point — i.e. every pending ingress either
//!    lies OUTSIDE the 4-slot cursor window or was not yet parked. The
//!    rescue drain is a FULL scan (`drain_large_sidecar_ingress`,
//!    sidecar_drain.rs:571), so such a survivor is retired there with
//!    progress > 0 and the arm fires. This file cannot FORCE that geometry
//!    deterministically through the production face (the cursor position at
//!    the first exhausted miss is an internal artifact of prior Large-miss
//!    traffic, and re-steering it would need a new seam), so the delta == 2
//!    progress arm is simply not exercised here, even though its static
//!    reachability is established.
//! 2. `capacity_no_ingress` child: same flood with NO pending ingress and an
//!    unsaturated table: every fresh-segment reservation
//!    SUCCEEDS, so the exhausted-cursor miss falls through to the legacy
//!    refill (rescue_fallback per exhausted miss) and the refill serves from
//!    the fresh segment — NO progress rescue, NO rollback, and NO user-
//!    visible null over the whole flood. The child asserts every allocation
//!    is non-null, that rollbacks NEVER move, and that at least one
//!    capacity-miss fall-through was counted, then releases the held blocks.
//! 3. `resource_no_retry` child (feature `lazy-commit-fault-injection`,
//!    genuine lazy leg): after a real exhausted-cursor fall-through
//!    establishes a fresh LAZY segment, arm the commit-failure hook
//!    (process-wide `AllocCore::dbg_arm_commit_fail`, MANY failures): the
//!    next carve grow-commit fails → Stage-0 `PreparedCommitMiss` (task
//!    #406) → ONE rescue_fallback (the Stage-0 fall-through) → the legacy
//!    tail's tagged refill re-attempts the grow commit, fails again →
//!    `ResourceFailure` (the room-present stop the tagged loop labels
//!    `ResourceFailure`, not `PreparedCommitMiss`) → null. EVERY armed null
//!    therefore costs exactly +1 `rescue_fallbacks` AND +1 `rollbacks` — and
//!    NEVER the
//!    delta == 2 progress-rescue shape — and allocation recovers once the
//!    hook discharges.
//! 4. `commit_miss_free_before_bump` child (task #406, same cfg): REAL
//!    free-before-bump oracle — with known remote-freed small blocks parked
//!    in ingress and a ONE-SHOT commit failure armed, the failing refill
//!    yields one of the remote-freed addresses with EXACT deltas
//!    attempts/issues/blocks/rescue_fallbacks/rollbacks == 1/0/0/1/0
//!    (Stage-0 `PreparedCommitMiss` → one fallback → the legacy refill
//!    serves the whole batch from the free drain — no second commit, no
//!    rollback, no loop). The FULL-WANT oracle: every address served until
//!    ALL known remote-freed addresses have appeared is a known freed
//!    address (free-before-bump covers the whole want, refills included,
//!    while freed stock remains).
//! 5. `commit_miss_no_free_two_failures` child (task #406, same cfg):
//!    negative control — NO freed stock and TWO armed grow-commit
//!    failures: Stage-0 `PreparedCommitMiss` → one tail transition (ONE
//!    rescue_fallback) → the legacy tail's free drain/scan finds nothing
//!    and its carve consumes the second failure → `ResourceFailure` (the
//!    tagged loop's room-present stop) → the existing `ResourceFailure` arm
//!    nulls it → exactly ONE null, then recovery with NO further rollbacks
//!    (no loop).
//!
//! DOCUMENTED GAP: the per-call "exactly one retry" is enforced inside the
//! `pub(super)` legacy tail; it is observed here through the exact counter
//! deltas per event (1 rescue_fallback + 1 rollback on the saturated
//! reserve-failure rollback arm; 0 rescue_fallbacks + 1 rollback on the
//! resource arm), plus every allocation surviving on the unsaturated arms
//! — the observable consequences of predicates (a)–(d). The delta == 2
//! PROGRESS-rescue arm is NOT exercised by this file, but it IS statically
//! reachable (see the honest-gap note on child 1: it fires only when a
//! pending ingress survives the bounded 4-slot probe into the full rescue
//! drain while the table stays saturated at the first tagged refill — a
//! geometry this test cannot force deterministically through the production
//! face). The virgin sibling
//! (`refill_magazine_slow_carve_first_virgin`) is not separately driven;
//! it shares the same outer protocol.
//!
//! ONE `#[test]` per file: the counters are cumulative process-wide; each
//! child is its own fresh process.

use std::alloc::{GlobalAlloc, Layout};
use std::process::Command;
use std::sync::{mpsc, Arc};

use sefer_alloc::{SeferAlloc, SeferConfig};

const TEST_NAME: &str = "p419_outer_rescue_retry_child";
const MODE_ENV: &str = "P419_ORR_MODE";

/// The flooded small class: 1024 B blocks → 4096 blocks per 4 MiB segment,
/// so the exhausted-cursor event arrives within tens of thousands of
/// allocations and a few MiB of retained memory.
const CLASS_SIZE: usize = 1024;
const CLASS_ALIGN: usize = 8;
/// Safety cap on the flood: far more than one segment holds of this class.
const FLOOD_CAP: usize = 60_000;
/// Remote large blocks: 512 KiB is Large in every profile (SMALL_MAX is
/// ~253 KiB by default). EIGHT are parked remote: the legacy tail's bounded
/// Large-only probe drains at most a few per miss, so enough pending
/// ingress SURVIVES for the rescue drain's progress to be real (> 0).
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    feature = "internals",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
const LARGE_SIZE: usize = 512 * 1024;
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    feature = "internals",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
const PENDING_LARGES: usize = 8;

/// Channel wrapper for remotely-freed pointers. `*mut u8` is not `Send`;
/// the sender fully owns every block (allocated through this same face,
/// never aliased), the channel transfer is the one-time ownership hand-off
/// and the receiver deallocates each exactly once — no references or bytes
/// cross the channel (same idiom as
/// `tests/batch_large_deferred_reclaim.rs` / `tests/race_norecycle.rs`).
struct SendPtr(*mut u8);
// SAFETY: one-time ownership transfer; only the receiver accesses/frees it.
unsafe impl Send for SendPtr {}

// Only the cfg-gated `resource_no_retry` child parks ingress now (child 1's
// rollback arm must run with a FULLY drained ingress); allow the unused
// warning in builds without the fault-injection feature.
// `Arc<SeferAlloc>` cloned into the spawned reaper thread is sound:
// `SeferAlloc` holds only plain config data (`LargeCacheConfig` + the
// `carve_first` bool), and `unsafe impl GlobalAlloc for SeferAlloc`
// (src/global/sefer_alloc/global_alloc.rs) requires `Send + Sync` of the
// type — the installed-static idiom in `tests/global_alloc_mt.rs` relies
// on the same bounds.
#[allow(dead_code)]
fn remote_free(alloc: &Arc<SeferAlloc>, ptrs: &[(*mut u8, Layout)]) {
    let (tx, rx) = mpsc::channel::<(SendPtr, Layout)>();
    let (ack_tx, ack_rx) = mpsc::channel::<()>();
    let remote = Arc::clone(alloc);
    std::thread::spawn(move || {
        while let Ok((p, l)) = rx.recv() {
            // SAFETY: freeing through the same face that allocated, with
            // exactly the allocating layout; remote thread → sidecar ingress.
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

/// Saturating Large size: 256 KiB is Large in every profile (SMALL_MAX is
/// ~253 KiB by default) while keeping the saturation footprint bounded
/// (~4096 slots × ~512 KiB span ≈ 2 GiB VA / ~1 GiB commit).
const SAT_LARGE_SIZE: usize = 256 * 1024;
const SAT_LARGE_ALIGN: usize = 16;
/// Safety cap on the saturation loop: MAX_SEGMENTS is 4096; a little slack
/// for the primordial + small segments. If the cap is hit without a null,
/// the table did NOT saturate — the child fails honestly.
const SAT_CAP: usize = 6000;
/// "Each live Large block consumes one SegmentTable slot" is the premise of the saturation
/// child. It does not hold when the build changes how a Large block maps to a slot (exact
/// spans, NUMA-eager reservation, reserved capacity): 6000 live blocks then never fill the
/// table. In such builds the child reports a SKIP (stdout) instead of failing; in every
/// other build (the dedicated check-matrix row) a missing saturation still fails by design.
const SATURATION_PREMISE_HOLDS: bool = !cfg!(any(
    feature = "exact-span-large",
    feature = "numa-aware",
    feature = "large-reserved-capacity"
));

fn child_reserve_fail_rollback() {
    let alloc = Arc::new(SeferAlloc::with_sefer_config(
        SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(true),
    ));

    // NO pending ingress anywhere in this child: with ingress present the
    // bounded probe would retire a Large and free its table slot BEFORE the
    // first tagged refill, self-healing the saturation (see module doc).
    // Saturate the fixed SegmentTable with LIVE Large blocks. Every live
    // Large allocation consumes one slot; when the table is full the next
    // Large alloc returns null (its register fails).
    let sat_layout = Layout::from_size_align(SAT_LARGE_SIZE, SAT_LARGE_ALIGN).unwrap();
    let mut sat = Vec::new();
    let mut saturated = false;
    for _ in 0..SAT_CAP {
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(sat_layout) };
        if p.is_null() {
            saturated = true;
            break;
        }
        sat.push(p);
    }
    if !saturated && !SATURATION_PREMISE_HOLDS {
        for &p in &sat {
            // SAFETY: live allocation of exactly `sat_layout`.
            unsafe { alloc.dealloc(p, sat_layout) };
        }
        println!("P419_ORR_SKIP mode=reserve_fail_rollback reason=large-layout-feature");
        return;
    }
    assert!(
        saturated,
        "reserve_fail_rollback: the SegmentTable did not saturate within {SAT_CAP} live Large allocations — the reserve-failure route cannot be forced without real saturation (fail by design)"
    );
    // A successful allocation above has bound the allocator; validate the
    // intended selected config before the saturated-small refill scenario.
    assert_eq!(SeferAlloc::dbg_carve_first_readback(), Some(true));
    let (_a0, _i0, _b0, r0, rb0, _c0) = SeferAlloc::dbg_carve_first_counters();

    // Flood one small class. While the current segment still has bump room
    // every refill SERVES. At the FIRST exhausted-cursor miss after
    // saturation: Stage-0 CapacityMiss → fall-through #1 → legacy tail →
    // tagged refill's `reserve_small_segment` fails at register (table
    // full; the OS reservation is released again) → CapacityMiss → rescue
    // drain 0 (no ingress) → rollback → null.
    let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let mut held = Vec::new();
    let mut saw_null = false;
    for i in 0..FLOOD_CAP {
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(layout) };
        if p.is_null() {
            saw_null = true;
            // Exactly one exhausted-cursor event produced this null:
            // the Stage-0 fall-through (rescue_fallback #1) plus the
            // no-progress rollback. NO second rescue_fallback (progress
            // was 0), NO retry.
            let (_a, _i, _b, r1, rb1, _c) = SeferAlloc::dbg_carve_first_counters();
            assert_eq!(
                r1 - r0,
                1,
                "reserve_fail_rollback: the saturated reserve-failure miss must count exactly the Stage-0 fall-through and NOT a progress rescue (got {r1} - {r0})"
            );
            assert_eq!(
                rb1 - rb0,
                1,
                "reserve_fail_rollback: the null must come from the no-progress rollback arm (got rollbacks {rb1} - {rb0})"
            );
            break;
        }
        held.push(p);
        let _ = i;
    }
    assert!(
        saw_null,
        "reserve_fail_rollback: no null within {FLOOD_CAP} allocations of a saturated table — the exhausted-cursor refill must fail its reservation and roll back (fail by design)"
    );

    // Release the saturating Large blocks: each free recycles its table
    // slot, so the small-segment reservation succeeds again.
    for &p in &sat {
        // SAFETY: live allocation of exactly `sat_layout`.
        unsafe { alloc.dealloc(p, sat_layout) };
    }
    let mut recovered = false;
    for _ in 0..FLOOD_CAP {
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(layout) };
        if !p.is_null() {
            recovered = true;
            // SAFETY: live block of exactly `layout`.
            unsafe { alloc.dealloc(p, layout) };
            break;
        }
    }
    assert!(
        recovered,
        "reserve_fail_rollback: allocation must recover once the saturating Large blocks release their table slots"
    );

    // SAFETY: every held block is a live allocation of exactly `layout`.
    for &p in &held {
        unsafe { alloc.dealloc(p, layout) };
    }
    println!("P419_ORR_OK mode=reserve_fail_rollback");
}

fn child_capacity_no_ingress() {
    let alloc = Arc::new(SeferAlloc::with_sefer_config(
        SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(true),
    ));
    let (_a0, _i0, _b0, r0, rb0, _c0) = SeferAlloc::dbg_carve_first_counters();

    // NO pending ingress. Under realistic memory availability the
    // exhausted-cursor miss falls through to the legacy refill
    // (`rescue_fallback` per exhausted miss) and the refill's fresh-segment
    // reservation SUCCEEDS, so the refill serves a full batch: NO progress
    // rescue, NO rollback, NO user-visible null over the whole flood.
    let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
    // Natural-path discriminator: the whole flood must be CapacityMiss
    // routed — the commit hook must inject NOTHING anywhere in it.
    #[cfg(feature = "lazy-commit-fault-injection")]
    let hook0 = aligned_vmem::fault_injection::dbg_commit_failure_count();
    let mut held = Vec::new();
    for i in 0..FLOOD_CAP {
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(layout) };
        assert!(
            !p.is_null(),
            "capacity_no_ingress: allocation {i} returned null — with no pending ingress and realistic fresh-segment reservations, the exhausted-cursor miss must fall through to the legacy refill and serve from a fresh segment (no rollback, no impossible null)"
        );
        held.push(p);
    }
    let (_a, _i, _b, r1, rb1, _c) = SeferAlloc::dbg_carve_first_counters();
    assert_eq!(
        rb1, rb0,
        "capacity_no_ingress: a successful fresh-segment reservation must NOT count a rollback (the no-progress rollback arm requires a reserve failure, which cannot be forced here)"
    );
    assert!(
        r1 > r0,
        "capacity_no_ingress: the exhausted-cursor capacity miss must have fallen through to the legacy refill at least once (rescue_fallback counted)"
    );
    #[cfg(feature = "lazy-commit-fault-injection")]
    assert_eq!(
        aligned_vmem::fault_injection::dbg_commit_failure_count(),
        hook0,
        "capacity_no_ingress: the natural CapacityMiss fall-throughs must inject ZERO commit-failure hook hits (distinguishes CapacityMiss from PreparedCommitMiss)"
    );

    // Release: every held block is a live allocation of exactly `layout`;
    // handing them back exercises the free-list/magazine return path.
    for &p in &held {
        unsafe { alloc.dealloc(p, layout) };
    }
    // SAFETY: sound `GlobalAlloc` face.
    let again = unsafe { alloc.alloc(layout) };
    assert!(
        !again.is_null(),
        "capacity_no_ingress: allocation must keep working after the flood is released"
    );
    // SAFETY: live block of exactly `layout`.
    unsafe { alloc.dealloc(again, layout) };
    println!("P419_ORR_OK mode=capacity_no_ingress");
}

/// Task #406 carve-first PRE-OP state observer module (`#[path]`-included;
/// see the module doc in
/// `p419_carve_outer_rescue_retry/carve_state_obs.rs`). The gating cfg that
/// used to sit on the nested `mod b4_obs` moved here unchanged; the module
/// was split out purely to keep this direct test target under the
/// 1000-line structure cap.
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    feature = "internals",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
#[path = "p419_carve_outer_rescue_retry/carve_state_obs.rs"]
mod b4_obs;

/// Task #406 commit-miss oracle child bodies (`#[path]`-included; see the
/// module doc in
/// `p419_carve_outer_rescue_retry/commit_miss_children.rs`). The
/// CI-sentinel marker printlns stay at their DIRECT test-target sites:
/// `run_child` calls these bodies and then prints the mode marker itself.
/// Gated like every item inside (windows-only fault legs), so no other
/// platform compiles an empty module with an unused import.
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    feature = "internals",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
#[path = "p419_carve_outer_rescue_retry/commit_miss_children.rs"]
mod commit_miss_children;

#[cfg(all(
    feature = "lazy-commit-fault-injection",
    feature = "internals",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
fn child_resource_no_retry() {
    use sefer_alloc::AllocCore;
    use sefer_alloc_core::alloc_core::size_classes::SizeClasses;

    let alloc = Arc::new(SeferAlloc::with_sefer_config(
        SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(true),
    ));
    let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let large_layout = Layout::from_size_align(LARGE_SIZE, 1 << 16).unwrap();
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();

    // Phase 1: drive ONE real exhausted-cursor fall-through whose legacy
    // refill RESERVES a fresh (lazy-frontier) segment. Note: the counter
    // that moves here is `rescue_fallbacks` via the Stage-0 fall-through
    // (NOT the delta == 2 progress rescue — see the module-doc honest gap).
    let mut larges = Vec::new();
    for _ in 0..PENDING_LARGES {
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(large_layout) };
        assert!(!p.is_null());
        larges.push((p, large_layout));
    }
    remote_free(&alloc, &larges);

    let (_a0, _i0, _b0, r_before, _rb0, _c0) = SeferAlloc::dbg_carve_first_counters();
    // Natural-path discriminator: CapacityMiss injects NOTHING.
    let hook_natural0 = aligned_vmem::fault_injection::dbg_commit_failure_count();
    let mut held = Vec::new();
    let mut rescued = false;
    for i in 0..FLOOD_CAP {
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(layout) };
        assert!(
            !p.is_null(),
            "resource: unexpected null before arming (iteration {i})"
        );
        held.push(p);
        let (_a, _i, _b, r1, _rb1, _c) = SeferAlloc::dbg_carve_first_counters();
        if r1 > r_before {
            rescued = true;
            assert_eq!(
                aligned_vmem::fault_injection::dbg_commit_failure_count() - hook_natural0,
                0,
                "resource: the natural exhausted-cursor fallback op must be a CapacityMiss — the commit hook must inject NOTHING into it"
            );
            // The rescued op's candidate-refill PRE-OP snapshot (recorded at
            // Stage-0 entry of exactly that refill; read consumed here).
            // Phase 1 is a NATURAL Stage-0 CapacityMiss at segment end, so
            // the NATURAL capacity-miss precondition applies — NOT the
            // faultable crossing precondition (bump+want <= segment is
            // exactly what fails at segment end).
            let pre = b4_obs::carve_state(class_idx);
            b4_obs::assert_natural_capacity_miss_preconditions(
                pre,
                "resource: the natural CapacityMiss fallback candidate",
            );
            break;
        }
    }
    assert!(
        rescued,
        "resource: no exhausted-cursor fall-through (fresh lazy segment) observed before arming; the commit-failure window would not be exercised"
    );
    let (_a1, _i1, _b1, r1, rb1, _c1) = SeferAlloc::dbg_carve_first_counters();

    // Phase 2: arm the process-wide commit-failure hook (the B2 injector
    // fails the next 64 commit_pages calls, then discharges). The fresh
    // segment established by the fall-through refill has a lazy frontier,
    // so the very next carve beyond it grow-commits. Task #406: the STAGE-0
    // carve's failed grow commit classifies `PreparedCommitMiss` → ONE
    // rescue_fallback (the fall-through) → the legacy tail's tagged refill
    // re-attempts the same grow commit, fails AGAIN → `ResourceFailure` —
    // the room-present stop the tagged loop labels ResourceFailure (NOT
    // `PreparedCommitMiss`; only the Stage-0 probe classifies that) — its
    // existing ResourceFailure arm → final stop/rollback → null. Each
    // armed null costs exactly +1
    // rescue_fallback +
    // +1 rollback — never the delta == 2 progress-rescue shape, never a
    // §1.4 retry.
    {
        // Any `AllocCore` reaches the same process-wide fault hook.
        let arm_core =
            AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("arming core");
        arm_core.dbg_arm_commit_fail(64);
    }

    let mut saw_null = false;
    let mut nulls = 0u64;
    let mut recovered = false;
    let hook_armed0 = aligned_vmem::fault_injection::dbg_commit_failure_count();
    for _ in 0..FLOOD_CAP {
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(layout) };
        let (_a, _i, _b, r2, rb2, _c) = SeferAlloc::dbg_carve_first_counters();
        if p.is_null() {
            saw_null = true;
            nulls += 1;
            // Task #406: every armed null = the Stage-0 PreparedCommitMiss
            // fall-through (exactly ONE rescue_fallback) plus the legacy
            // tail's ResourceFailure rollback (exactly ONE rollback) —
            // and NEVER the delta == 2 progress-rescue shape.
            assert_eq!(
                r2 - r1,
                nulls,
                "resource: each armed null must cost exactly ONE Stage-0 fallback (got {r2} - {r1} after {nulls} nulls)"
            );
            assert_eq!(
                rb2 - rb1,
                nulls,
                "resource: each armed null must come from exactly ONE rollback (got {rb2} - {rb1} after {nulls} nulls)"
            );
            // Each armed null costs exactly TWO hook-injected commit
            // failures (Stage-0 PreparedCommitMiss + legacy-tail
            // re-attempt) — never a CapacityMiss (zero injections).
            assert_eq!(
                aligned_vmem::fault_injection::dbg_commit_failure_count() - hook_armed0,
                2 * nulls,
                "resource: each armed null must cost exactly TWO hook-injected commit failures (Stage-0 PreparedCommitMiss + legacy-tail re-attempt), never a CapacityMiss reserve failure"
            );
            // The armed null's candidate-refill PRE-OP snapshot (Stage-0
            // entry of exactly that refill; read consumed here).
            let pre = b4_obs::carve_state(class_idx);
            b4_obs::assert_faultable_preconditions(pre, "resource: the armed faultable candidate");
            continue;
        }
        if saw_null {
            // The one-shot hook discharged: allocation recovers.
            recovered = true;
            held.push(p);
            break;
        }
        held.push(p);
    }
    assert!(
        saw_null,
        "resource: the armed commit-charge failure must surface as a failed allocation (rollback, no retry)"
    );
    assert!(
        recovered,
        "resource: allocation must recover once the one-shot fault hook discharges"
    );

    // SAFETY: each held block is a live allocation of exactly `layout`.
    for &p in &held {
        unsafe { alloc.dealloc(p, layout) };
    }
    println!("P419_ORR_OK mode=resource_no_retry");
}

fn run_child(mode: &str) {
    match mode {
        "reserve_fail_rollback" => child_reserve_fail_rollback(),
        "capacity_no_ingress" => child_capacity_no_ingress(),
        #[cfg(all(
            feature = "lazy-commit-fault-injection",
            feature = "internals",
            not(feature = "numa-aware"),
            windows,
            not(miri)
        ))]
        "resource_no_retry" => child_resource_no_retry(),
        #[cfg(all(
            feature = "lazy-commit-fault-injection",
            feature = "internals",
            not(feature = "numa-aware"),
            windows,
            not(miri)
        ))]
        "commit_miss_free_before_bump" => {
            assert!(
                commit_miss_children::child_commit_miss_free_before_bump(),
                "free-before-bump commit-miss oracle did not run to completion"
            );
            println!("P419_ORR_OK mode=commit_miss_free_before_bump");
        }
        #[cfg(all(
            feature = "lazy-commit-fault-injection",
            feature = "internals",
            not(feature = "numa-aware"),
            windows,
            not(miri)
        ))]
        "commit_miss_no_free_two_failures" => {
            assert!(
                commit_miss_children::child_commit_miss_no_free_two_failures(),
                "two-failure commit-miss oracle did not run to completion"
            );
            println!("P419_ORR_OK mode=commit_miss_no_free_two_failures");
        }
        other => panic!("unknown or unavailable child mode {other}"),
    }
}

#[test]
fn p419_outer_rescue_retry_child() {
    if let Ok(mode) = std::env::var(MODE_ENV) {
        run_child(&mode);
        return;
    }

    // `mut` is consumed by the cfg-gated `resource_no_retry` push below.
    #[allow(unused_mut)]
    let mut modes = vec!["reserve_fail_rollback", "capacity_no_ingress"];
    #[cfg(all(
        feature = "lazy-commit-fault-injection",
        feature = "internals",
        not(feature = "numa-aware"),
        windows,
        not(miri)
    ))]
    {
        modes.push("resource_no_retry");
        modes.push("commit_miss_free_before_bump");
        modes.push("commit_miss_no_free_two_failures");
    }

    for mode in modes {
        let output = Command::new(std::env::current_exe().unwrap())
            .args(["--exact", TEST_NAME, "--nocapture"])
            .env(MODE_ENV, mode)
            .output()
            .expect("spawn child test process");
        let stdout = String::from_utf8_lossy(&output.stdout);
        let stderr = String::from_utf8_lossy(&output.stderr);
        assert!(
            output.status.success(),
            "{mode} child failed (status {:?}):\nstdout:\n{stdout}\nstderr:\n{stderr}",
            output.status.code()
        );
        assert!(
            stdout.contains(&format!("P419_ORR_OK mode={mode}"))
                || stdout.contains(&format!("P419_ORR_SKIP mode={mode}")),
            "{mode} child did not report OK:\nstdout:\n{stdout}\nstderr:\n{stderr}"
        );
    }
}
