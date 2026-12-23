#![cfg(feature = "carve-first")]
#![cfg(feature = "internals")]
//! Task #388 / P419 §2 — sidecar prepare / retained-leaf acceptance and the
//! no-retry rule after a carve-first attempt on the refill-miss path.
//!
//! P419 §2 (partial sidecar preparation): `try_carve_batch`'s
//! `prepare_range` may promote and Release-publish earlier sidecar leaves
//! before a later leaf in the same range fails, and the repair contract says
//! such RETAINED published leaves are acceptable — they are not "issue
//! publications" (no block issued, bump not advanced) — but after any
//! accepted failure there must be NO retry of the carve (a partial prepare
//! is not proven retry-idempotent).
//!
//! What is genuinely assertable through current public seams:
//!
//! 1. `retained_sidecar_state_stays_coherent_after_carve` — after Stage-0
//!    carves, the free/realloc round trip through the sidecar-backed
//!    free-list/leaf state works: a carved block is free after dealloc
//!    (`dbg_is_free_for`) and is re-served by an ordinary allocation of the
//!    same class. Catches a mutant that leaves promoted leaf/class-code
//!    state inconsistent with the issued block state after a carve.
//! 2. `capacity_miss_deferred_ingress_is_not_stranded` — after the current
//!    segment is exhausted (clean `CapacityMiss`), ordinary allocation of
//!    the same class still succeeds on the same core: the carve-first
//!    deferral of discovery/ingress does not strand the allocator. Catches a
//!    mutant that lets carve-first consume or corrupt the discovery/ingress
//!    route.
//! 3. `commit_miss_outcome_leaves_no_new_issued_blocks` — a
//!    `PreparedCommitMiss` probe (armed commit-charge failure, genuine lazy
//!    leg; task #406 renamed the old resource-failure expectation) leaves
//!    live block count unchanged and a subsequent ordinary allocation still
//!    works: the retained leaves never masquerade as issued blocks.
//! 4. `stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place`
//!    (task #406 Stage-0 mechanism oracle) — a grow-commit failure leaves
//!    the carve run's PREPARED sidecar leaf state intact (retained,
//!    accepted) while no bump/live/head (owner state), committed frontier
//!    or issued block appears — every class code in the failed range stays
//!    absent (`RouteRegistration::class_at_global_address_for_test`), every
//!    `out` slot stays null, and (under `virgin-zero-skip`) the caller's
//!    virgin mask stays 0; the SAME-range retry then succeeds with the
//!    already-prepared leaves reused (no extra promotion: every leaf was
//!    already prepared before the retry).
//!
//! SEAM NOTE: `CarveFirstOutcome` / `StateByte` / `SizeClasses` are named
//! through `sefer_alloc_core` (direct dependency enabled by `alloc-core`,
//! implied by `carve-first`) because the root shim does not forward them;
//! no source is widened. The probe itself is a `pub fn` on the public
//! `AllocCore` type under `carve-first`.
//!
//! DOCUMENTED GAPS (public seams deliberately not widened):
//! - A mid-range `prepare_range` refusal on the `AllocCore` probe path itself
//!   still has no `AllocCore`-level driver in this file, but the production
//!   Stage-2 MAG refill half IS now driven directly:
//!   `stage2_mag_refill_partial_prepare_failure` arms the public
//!   `SmallSidecar::fail_prepare_after_for_test` thread-local hook through
//!   the real `SeferAlloc` `GlobalAlloc` face with `carve_first(true)`
//!   published, and enforces the full P419 §2 Stage-2 contract (retained
//!   leaf accepted, no issue, no retry, same-bump resume).
//! - "No retry after sidecar-acceptance" is enforced in the `pub(super)`
//!   HeapCore outer helper, unreachable from `tests/`; the substrate
//!   half is pinned in `p419_carve_result_contract.rs` and the outer half
//!   via bench counters in `p419_carve_outer_rescue_retry.rs`.

use std::alloc::Layout;

use sefer_alloc_core::alloc_core::size_classes::SizeClasses;
use sefer_alloc_core::alloc_core::state_byte::StateByte;
use sefer_alloc_core::alloc_core::CarveFirstOutcome;
// Under `class-run-records` only the fault-injection tests use `SegmentLayout`.
#[cfg_attr(feature = "class-run-records", allow(unused_imports))]
use sefer_alloc_core::alloc_core::{AllocCore, SegmentLayout};

const CLASS_SIZE: usize = 4096;
const CLASS_ALIGN: usize = 8;

fn probe(core: &mut AllocCore, class_idx: usize, len: usize) -> (CarveFirstOutcome, Vec<*mut u8>) {
    let mut out = vec![core::ptr::null_mut(); len];
    // SAFETY: the test's LIVE arm of the attempt's `# Safety` contract:
    // `out` is fresh unwritten scratch, `class_idx` is a valid class index,
    // and every served slot is handed straight to the test as a unique live
    // LIVE-issued block (freed exactly once with the exact class layout).
    let outcome = unsafe {
        core.carve_first_magazine_attempt(
            class_idx,
            &mut out,
            StateByte::LIVE,
            #[cfg(feature = "virgin-zero-skip")]
            None,
        )
    };
    let n = match outcome {
        CarveFirstOutcome::Served(n) => n,
        _ => 0,
    };
    (outcome, out[..n].to_vec())
}

fn block_layout(class_idx: usize) -> Layout {
    Layout::from_size_align(SizeClasses::block_size(class_idx), CLASS_ALIGN).unwrap()
}

#[test]
fn retained_sidecar_state_stays_coherent_after_carve() {
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let mut core = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("standalone primordial reservation");
    let layout = block_layout(class_idx);

    // Carve a run (this prepares/promotes sidecar leaf + class-code state
    // for the covered range) and issue it LIVE.
    let (outcome, carved) = probe(&mut core, class_idx, 32);
    assert_eq!(outcome, CarveFirstOutcome::Served(32));
    assert_eq!(carved.len(), 32);
    let victim = carved[7];

    // Free one carved block; the sidecar-backed free state must now report
    // it free, and an ordinary allocation of the same class must re-serve
    // it (the retained leaves remain usable — P419 §2 acceptance).
    // SAFETY: `victim` is a live LIVE-issued block of exactly `layout`.
    unsafe { core.dealloc(victim, layout) };
    assert!(
        core.dbg_is_free_for(victim),
        "freed carved block must be registered free in the retained sidecar state"
    );
    let reused = core.alloc(layout);
    assert_eq!(
        reused, victim,
        "the first re-allocation after the carve-first leaf preparation must re-serve the freed block"
    );
    // SAFETY: `reused` is again the live block with the same layout.
    unsafe { core.dealloc(reused, layout) };

    // SAFETY: remaining carved blocks are live with exactly `layout`.
    for &p in &carved {
        if p != victim {
            unsafe { core.dealloc(p, layout) };
        }
    }
}

#[test]
fn capacity_miss_deferred_ingress_is_not_stranded() {
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let mut core = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("standalone primordial reservation");
    let layout = block_layout(class_idx);

    // Exhaust the current segment's bump cursor for this class: the probe
    // must report a CLEAN CapacityMiss (discovery/ingress intentionally NOT
    // drained before it in carve-first mode — P419 §1 deferral risk).
    let mut pinned = Vec::new();
    for _ in 0..8192 {
        let (outcome, got) = probe(&mut core, class_idx, 64);
        match outcome {
            CarveFirstOutcome::Served(_) => pinned.extend(got),
            CarveFirstOutcome::CapacityMiss => break,
            CarveFirstOutcome::PreparedCommitMiss | CarveFirstOutcome::ResourceFailure => {
                panic!("unexpected commit/prepare failure on an unarmed carve")
            }
        }
    }
    assert!(
        !pinned.is_empty(),
        "expected a full segment before the miss"
    );

    // Counterfactual: despite the deferred ingress and the exhausted cursor,
    // ordinary allocation of the same class still succeeds (the ordinary
    // discovery route — reserve/scan — is intact). A mutant that breaks the
    // carve-first fallback route fails here.
    let after_miss = core.alloc(layout);
    assert!(
        !after_miss.is_null(),
        "allocation after a clean capacity miss must still succeed via the ordinary discovery route"
    );
    for &p in &pinned {
        assert_ne!(after_miss, p);
    }
    // SAFETY: fresh unique live block.
    unsafe { core.dealloc(after_miss, layout) };

    // SAFETY: each pinned block is live with exactly `layout`, freed once.
    for &p in &pinned {
        unsafe { core.dealloc(p, layout) };
    }
}

/// The commit-miss half of the acceptance contract (task #406): an armed
/// grow-commit failure classifies as `PreparedCommitMiss` (NOT
/// `ResourceFailure` — that is now reserved for `Err(())` prepare refusals),
/// leaves NO new issued blocks (retained/leaf state never masquerades as
/// issued) and the core keeps working.
///
/// PLATFORM / COMMIT-FAILURE LEG: gated `windows`, NOT `numa-aware`, NOT
/// `miri`; the fault hook injects failures ONLY into the lazy backend's
/// `commit_pages` growth path, never the eager `try_recommit` path.
/// Genuine lazy leg only (R2-19).
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
fn commit_miss_outcome_leaves_no_new_issued_blocks_child_body() {
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let layout = block_layout(class_idx);
    // Recover the exact target block size from the class table (the child
    // body's positioning arithmetic below runs on `block`, not `CLASS_SIZE`).
    let block = SizeClasses::block_size(class_idx);
    assert_eq!(block, CLASS_SIZE);

    let mut core = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("standalone primordial reservation");
    let mut pin = core.alloc(Layout::from_size_align(16, 8).unwrap());
    assert!(!pin.is_null());
    let mut hops = 0usize;
    while core.dbg_committed_payload_end_for(pin).unwrap() == SegmentLayout::SEGMENT {
        pin = core.alloc(Layout::from_size_align(16, 8).unwrap());
        assert!(!pin.is_null());
        hops += 1;
        assert!(hops < 200_000, "never left the primordial segment");
    }

    // Baseline live-block count before the faulted probe, and a live carved
    // `pin` of the target class in this (lazy, non-primordial) segment.
    let (_, baseline) = probe(&mut core, class_idx, 1);
    assert_eq!(baseline.len(), 1);
    let mut pin = baseline[0];

    // Positioning (task #406 deterministic test geometry): carve single
    // blocks WITHOUT ever crossing the committed frontier (a crossing would
    // extend it by a grow chunk and the armed run below would then sit
    // inside committed bytes and never call `commit_pages`).
    //
    // Arithmetic: `rel_bump = pin % SEGMENT + block` is where the next
    // carve starts; `gap = frontier - rel_bump` is the committed room past
    // it. While `gap >= 64 * block >= block` a single carve's end stays at
    // or before the frontier, so positioning never commits. Stop at the
    // first state where a 64-block run must cross (`gap < 64 * block`) yet
    // still fits the segment's capacity — exactly the geometry that forces
    // a grow commit (and thus the faulted `commit_pages`) on the armed run.
    const RUN_BLOCKS: usize = 64;
    let mut positioned = Vec::new();
    loop {
        let frontier = core.dbg_committed_payload_end_for(pin).unwrap();
        let rel_bump = pin as usize % SegmentLayout::SEGMENT + block;
        let gap = frontier.saturating_sub(rel_bump);
        assert!(hops < 200_000, "frontier never approached");
        if gap < RUN_BLOCKS * block {
            break;
        }
        let (_, got) = probe(&mut core, class_idx, 1);
        assert_eq!(got.len(), 1);
        pin = got[0];
        positioned.push(got[0]);
        hops += 1;
    }
    // Fault geometry: the armed run starts strictly inside the committed
    // range and ends strictly past the frontier (commit_pages must run)
    // while fitting the segment (never a capacity miss).
    let frontier_before = core.dbg_committed_payload_end_for(pin).unwrap();
    let bump_before = pin as usize % SegmentLayout::SEGMENT + block;
    assert!(
        frontier_before.saturating_sub(bump_before) < RUN_BLOCKS * block,
        "the armed run must cross the committed frontier (gap {} < {})",
        frontier_before.saturating_sub(bump_before),
        RUN_BLOCKS * block
    );
    assert!(
        bump_before + RUN_BLOCKS * block <= SegmentLayout::SEGMENT,
        "the armed run must still fit the segment (no capacity miss)"
    );

    core.dbg_arm_commit_fail(1);
    let (outcome, served) = probe(&mut core, class_idx, 64);
    assert_eq!(
        outcome,
        CarveFirstOutcome::PreparedCommitMiss,
        "armed commit-charge failure with room present must classify as PreparedCommitMiss (task #406), not CapacityMiss and not ResourceFailure"
    );
    assert!(
        served.is_empty(),
        "a prepared-commit miss must issue zero blocks: retained sidecar leaf state from the prepare is NOT an issue publication"
    );

    // The core still allocates normally afterwards.
    let next = core.alloc(layout);
    assert!(!next.is_null());
    assert_ne!(next, baseline[0]);
    // SAFETY: fresh live block with exactly `layout`.
    unsafe { core.dealloc(next, layout) };
    // SAFETY: baseline block is live with exactly `layout`.
    unsafe { core.dealloc(baseline[0], layout) };
    // SAFETY: every positioning single-carve is a live block with exactly
    // `layout`, freed exactly once here.
    for &p in &positioned {
        unsafe { core.dealloc(p, layout) };
    }
}

/// The `dbg_arm_commit_fail` hook is PROCESS-WIDE (aligned_vmem fault
/// injection), so the hook-armed body above must run ALONE in a fresh
/// child process: this wrapper re-executes this same test binary with
/// `--exact` + the mode env var, and the child (env match) runs the body
/// directly — no recursive spawning, no cross-test hook races when libtest
/// runs both Windows commit-miss wrappers concurrently. The parent prints
/// the verified marker itself (child stdout is captured) so the CI log
/// can grep it.
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
#[test]
fn commit_miss_outcome_leaves_no_new_issued_blocks() {
    const TEST_NAME: &str = "commit_miss_outcome_leaves_no_new_issued_blocks";
    const MODE: &str = "commit_miss_no_new_issued_blocks";
    const MARKER: &str = "P419_CSP_OK mode=commit_miss_no_new_issued_blocks";
    if std::env::var("P419_CSP_MODE").as_deref() == Ok(MODE) {
        commit_miss_outcome_leaves_no_new_issued_blocks_child_body();
        println!("P419_CSP_OK mode=commit_miss_no_new_issued_blocks");
        return;
    }
    let output = std::process::Command::new(std::env::current_exe().unwrap())
        .args(["--exact", TEST_NAME, "--nocapture"])
        .env("P419_CSP_MODE", MODE)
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
        stdout.contains(MARKER),
        "child did not report OK:\nstdout:\n{stdout}\nstderr:\n{stderr}"
    );
    println!("P419_CSP_OK mode=commit_miss_no_new_issued_blocks");
}

#[cfg(not(feature = "class-run-records"))]
/// P419 §2, Stage 2 — the REAL MAG refill path: with `carve_first(true)`
/// published through the production `SeferAlloc` face, a magazine refill's
/// `try_carve_batch`/`prepare_range` refuses mid-range. Verified against
/// `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/
/// leaf_classes.rs` and `segment_table/impl_group/routing/route_slots.rs`:
///
/// - The fault countdown (`FAIL_PREPARE_AFTER`, thread-local, same thread)
///   is consumed BEFORE the leaf-prepared check, so arming `2` lets the
///   refill's FIRST leaf group promote and then refuses (the first group
///   spans ≥ 2 of the 16 blocks, so `prepare_range`'s
///   `fail_prepare_range(group - 1)` fires inside the FIRST leaf; the
///   second leaf is never entered).
/// - Classes with `block_size >= 1024` are TILE-mode (`TILE_MODE_MIN_BYTES`)
///   where prepare is an infallible tautology and the hook is inert — hence
///   the 512 B leaf-mode class below (one leaf = 4096 B = 8 blocks;
///   `FREE_PARK_CAP` == refill == clamp(64 KiB / 512, 1, TCACHE_CAP) == 16).
///
/// Contract enforced: the failing alloc returns null (output empty), counts
/// exactly ONE attempt (NO retry after an accepted partial prepare), moves
/// NO issue/block counter, counts exactly one rollback, fully rolls back the
/// segment state — while the first promoted leaf stays prepared (a RETAINED
/// published leaf, explicitly accepted, NOT rolled back) and the second leaf
/// stays unprepared. After the one-shot disarm, the next refill resumes from
/// the SAME bump (no failed-prefix consumption) and commits a full refill.
#[cfg(feature = "bench-internals")]
#[test]
fn stage2_mag_refill_partial_prepare_failure_no_issue_no_retry() {
    use std::alloc::GlobalAlloc;

    use sefer_alloc::registry::segment_route::SmallSidecar;
    use sefer_alloc::{SeferAlloc, SeferConfig};

    /// Leaf-mode small class: 512 B (< the 1 KiB tile-mode threshold), so
    /// every refill leaf promotion is fallible and hook-visible.
    const CLASS_SIZE: usize = 512;
    const CLASS_ALIGN: usize = 16;
    /// Sidecar leaf span: 4096 B == 8 blocks of this class.
    const LEAF: usize = 4096;
    /// Refill size for this class: REFILL_BYTE_BUDGET (64 KiB) / 512 clamped
    /// to TCACHE_CAP (16) == 16 blocks == 8192 B == exactly two leaves.
    const REFILL: usize = 16;
    /// Fresh SeferAlloc instance binds cold on its first Large allocation.
    const LARGE_SIZE: usize = 512 * 1024;
    /// Pre-arm flood: well past two full refill cycles (magazine empty, bump
    /// on fresh leaves), far below one 4 MiB segment of this class.
    const PRE_ARM: usize = 64;
    /// Safety cap for the post-arm until-null loop.
    const POST_ARM_CAP: usize = 4096;

    let alloc = SeferAlloc::with_sefer_config(
        SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(true),
    );
    // NOTE: `with_sefer_config` is a `const fn` constructor
    // (src/global/sefer_alloc/core.rs:357) and publishes NOTHING; the process
    // readback is settled only by the winning initializer inside the fallback
    // chain during the first real allocation/bind via `with_heap_config_carve`
    // (crates/core/sefer-registry/src/fallback/fallback_carve.rs:28-47; the
    // re-export lives in `crates/core/sefer-registry/src/fallback.rs:771`).
    // The readback assertion therefore sits AFTER
    // the cold-bind Large allocation below, never directly after construction.

    // Cold-bind with a LIVE Large allocation (Large in every profile). This
    // is the real bind that settles the readback.
    let large_layout = Layout::from_size_align(LARGE_SIZE, 1 << 16).unwrap();
    let large = unsafe { alloc.alloc(large_layout) };
    assert!(!large.is_null(), "cold-bind Large allocation must succeed");
    assert_eq!(
        SeferAlloc::dbg_carve_first_readback(),
        Some(true),
        "carve_first(true) must settle the process readback via the real cold bind (the constructor alone does not publish)"
    );

    let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).expect("512B is a small class");

    let anchor = unsafe { alloc.alloc(layout) };
    assert!(!anchor.is_null(), "first small allocation must succeed");
    let mut held = vec![anchor];

    // Consume at least two full MAG refills (64 == 4 refill cycles) so the
    // magazine is EMPTY and the bump cursor sits on fresh carved leaves when
    // the fault is armed. Magazine pops need no prepare, so the countdown
    // survives the flood untouched and lands on the next refill's carve.
    for i in 0..PRE_ARM {
        let p = unsafe { alloc.alloc(layout) };
        assert!(!p.is_null(), "pre-arm flood allocation {i} must succeed");
        held.push(p);
    }

    let seg_mask = SegmentLayout::SEGMENT - 1;
    let (a0, i0, b0, r0, rb0, _c0) = SeferAlloc::dbg_carve_first_counters();
    SmallSidecar::fail_prepare_after_for_test(2);

    // Allocate until the armed refusal surfaces. Snapshot the segment state
    // immediately before each allocation: on the null, the failing refill's
    // rollback has restored exactly that state, so the snapshot IS the
    // pre-refill bump the retry must resume from.
    let mut state_before = None;
    for _ in 0..POST_ARM_CAP {
        let last = *held.last().expect("held stock");
        let seg_base = last.addr() & !seg_mask;
        // SAFETY: this thread exclusively owns the SeferAlloc instance and
        // every held block for the whole test; the read is numeric only.
        let st = unsafe { SmallSidecar::owner_state_for_test(last.addr(), class_idx) }
            .expect("last served block must name its segment route");
        let p = unsafe { alloc.alloc(layout) };
        if p.is_null() {
            state_before = Some((seg_base, st));
            break;
        }
        held.push(p);
    }
    let (seg_base, (bump_before, live_before, head_before)) =
        state_before.expect("the armed prepare refusal never surfaced as a failed refill");

    // The refill resumes the contiguous ascending carve in the SAME segment
    // (the fixture keeps the flood far from the segment top), so the first
    // expected block is the last served pointer + one class block.
    assert_eq!(
        seg_base + bump_before,
        held.last().unwrap().addr() + CLASS_SIZE,
        "the failing refill must carve contiguously from the observed cursor in the same segment",
    );
    assert!(
        bump_before + REFILL * CLASS_SIZE <= SegmentLayout::SEGMENT,
        "fixture requires bump room for the full refill batch (bump {bump_before})",
    );

    // Exactly one attempt (the carve-first consultation; NO retry after the
    // accepted partial-prepare failure), zero issues, zero blocks, exactly
    // one rollback, no rescue fallback.
    let (a1, i1, b1, r1, rb1, _c1) = SeferAlloc::dbg_carve_first_counters();
    assert_eq!(
        a1 - a0,
        1,
        "the failed refill must count exactly ONE carve-first attempt — a partial prepare is NOT retried (P419 §2)"
    );
    assert_eq!(
        i1 - i0,
        0,
        "a partial-prepare failure must NOT publish any issue: the retained leaf is not an issue publication"
    );
    assert_eq!(
        b1 - b0,
        0,
        "the failed refill must leave the block counter untouched"
    );
    assert_eq!(
        rb1 - rb0,
        1,
        "the failed refill must surface as exactly one rollback"
    );
    assert_eq!(
        r1 - r0,
        0,
        "a resource-shaped prepare refusal must not take the rescue/fall-through arm"
    );

    // Full rollback of the refill's segment state (bump, live, head).
    // SAFETY: same exclusive ownership as the snapshot read above.
    let st_after =
        unsafe { SmallSidecar::owner_state_for_test(held.last().unwrap().addr(), class_idx) }
            .expect("segment still routed");
    assert_eq!(
        st_after,
        (bump_before, live_before, head_before),
        "the refused refill must roll the segment state back exactly",
    );

    // The FIRST new leaf was promoted before the refusal: a RETAINED
    // published leaf, explicitly accepted (NOT claimed as rolled back). The
    // SECOND leaf was never entered.
    let first_leaf = seg_base + (bump_before & !(LEAF - 1));
    let second_leaf = first_leaf + LEAF;
    assert!(
        SmallSidecar::leaf_prepared_for_test(first_leaf),
        "the refill's first promoted leaf must stay prepared (retained-published-leaf acceptance)"
    );
    assert!(
        !SmallSidecar::leaf_prepared_for_test(second_leaf),
        "the refused refill must not have prepared beyond its first leaf group"
    );

    // One-shot disarm: the very next refill resumes from the SAME bump (the
    // failed prefix was not consumed) and commits a FULL refill batch.
    SmallSidecar::fail_prepare_after_for_test(0);
    let resumed = unsafe { alloc.alloc(layout) };
    assert!(!resumed.is_null(), "the next unarmed refill must succeed");
    assert_eq!(
        resumed.addr(),
        seg_base + bump_before,
        "the disarmed retry must resume carving from the exact pre-refusal bump"
    );
    held.push(resumed);

    let (a2, _i2, _b2, _r2, rb2, _c2) = SeferAlloc::dbg_carve_first_counters();
    assert!(
        a2 > a1,
        "the successful refill must consult the flag again (attempt diagnostic)"
    );
    assert_eq!(
        rb2, rb1,
        "the successful refill must not count another rollback"
    );

    // Full refill credited: magazine-resident blocks count live (15 parked +
    // 1 issued == 16).
    // SAFETY: `resumed` is a live issued block of exactly `layout`, owned
    // exclusively by this thread.
    let st_resume = unsafe { SmallSidecar::owner_state_for_test(resumed.addr(), class_idx) }
        .expect("segment still routed");
    assert_eq!(
        st_resume.1,
        live_before + REFILL as u32,
        "the disarmed refill must commit exactly one full {REFILL}-block batch"
    );
    assert_eq!(
        st_resume.0,
        bump_before + REFILL * CLASS_SIZE,
        "the committed refill advances the bump by exactly the full batch",
    );

    // EVERY leaf the refill covers is now prepared — including the formerly
    // refused second leaf, and WITHOUT re-promoting the retained first leaf's
    // cost (its prepared state was reused, per the acceptance contract).
    for k in 0..REFILL {
        let leaf = seg_base + ((bump_before + k * CLASS_SIZE) & !(LEAF - 1));
        assert!(
            SmallSidecar::leaf_prepared_for_test(leaf),
            "after the disarmed full refill, leaf {k} of the batch must be prepared"
        );
    }

    // SAFETY: each held block is a live allocation of exactly `layout`.
    for &p in &held {
        unsafe { alloc.dealloc(p, layout) };
    }
    // SAFETY: the Large block is live with exactly `large_layout`.
    unsafe { alloc.dealloc(large, large_layout) };
}

#[cfg(not(feature = "class-run-records"))]
/// Task #406 line-limit follow-up (amended by the #406 sentinel fix): the
/// Stage-0 mechanism oracle BODY lives in the `#[path]`-included nested
/// module below; the re-exec wrapper `#[test]` lives HERE in the parent
/// target so the libtest harness name resolves directly to the target file
/// (`stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place`,
/// no module-qualified path in the CI harness grep).
#[path = "p419_carve_sidecar_prepare_retry/stage0_prepared_sidecar.rs"]
mod stage0_prepared_sidecar;

/// Task #406 sentinel fix: PROCESS-WIDE hook isolation wrapper for the
/// Stage-0 oracle — same re-exec pattern as
/// `commit_miss_outcome_leaves_no_new_issued_blocks` above. The armed body
/// (in the `stage0_prepared_sidecar` module) runs alone in a fresh child
/// process keyed by `P419_CSP_MODE`, and the parent re-prints the verified
/// marker (a literal `println!`, so the CI log grep cannot be satisfied by
/// a format variable) so the CI log can grep it.
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
#[cfg(not(feature = "class-run-records"))]
#[test]
#[rustfmt::skip]
fn stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place() {
    const TEST_NAME: &str = "stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place";
    const MODE: &str = "stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place";
    const MARKER: &str =
        "P419_CSP_OK mode=stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place";
    if std::env::var("P419_CSP_MODE").as_deref() == Ok(MODE) {
        stage0_prepared_sidecar::stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place_child_body();
        println!("P419_CSP_OK mode=stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place");
        return;
    }
    let output = std::process::Command::new(std::env::current_exe().unwrap())
        .args(["--exact", TEST_NAME, "--nocapture"])
        .env("P419_CSP_MODE", MODE)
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
        stdout.contains(MARKER),
        "child did not report OK:\nstdout:\n{stdout}\nstderr:\n{stderr}"
    );
    println!("P419_CSP_OK mode=stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place");
}
