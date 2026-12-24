#![cfg(feature = "carve-first")]
#![cfg(feature = "internals")]
//! Task #388 / P419 §2 — Stage-0 outcome contract
//! (`AllocCore::carve_first_magazine_attempt`, public under `carve-first`).
//!
//! P419 §2 / task #406 requires the four outcomes to be EXACTLY
//! distinguishable:
//!
//! - `Served(n)` — a non-empty prefix carved and committed (short success).
//! - `CapacityMiss` — the current segment's bump cursor cannot fit even one
//!   block of the class (`aligned_start + block_size > SEGMENT`); the miss is
//!   CLEAN: nothing at all was mutated.
//! - `PreparedCommitMiss` (task #406) — room existed, the carve run
//!   prepared, but the grow-commit / commit-charge step returned `Ok(0)`:
//!   nothing carved, issued or mutated (no block issue-state, class code,
//!   mask, `out` slot, bump, live, head or frontier change; prepared
//!   sidecar leaves retained). Verified against `try_carve_batch`: NOT
//!   universally "nothing mutated" — under `small-segment-lazy-commit` the
//!   conservative `decommitted` flag may clear (`true → false`) BEFORE the
//!   failing `commit_pages`, and the caller's fallback to the ordinary
//!   refill is safe with no rollback.
//! - `ResourceFailure` — room existed, but the carve failed on a resource:
//!   a sidecar `prepare_range` refusal (`Err(())`). A retry is NOT proven
//!   idempotent and must be prevented.
//!
//! Oracles / counterfactuals each test catches:
//!
//! 1. `served_prefix_is_short_success` — a mutant that returns
//!    `CapacityMiss`/`ResourceFailure` when a partial prefix was carved, or
//!    that miscounts the prefix, fails; a mutant that reuses served
//!    addresses or fabricates a full serve from partial room fails. A
//!    GENUINE partial prefix is constructed (room for exactly k blocks,
//!    1 <= k < 16, of a 16-block request must yield `Served(k)`), not
//!    merely a short request.
//! 2. `capacity_miss_is_clean_and_repeatable` — a mutant that mutates
//!    bump/live/page-map state (or double-counts live blocks) on a capacity
//!    miss, or that reports `ResourceFailure` for a clean full-segment miss,
//!    fails: the same probe repeated at the exhausted cursor yields
//!    `CapacityMiss` again and a SMALLER class still carves from the
//!    untouched cursor region.
//! 3. `commit_charge_failure_is_prepared_commit_miss_not_capacity_miss`
//!    (feature `lazy-commit-fault-injection`, genuine lazy leg) — at the SAME
//!    bump position, an unarmed crossing of the committed frontier carves
//!    (`Served`), while an armed commit-charge failure returns
//!    `PreparedCommitMiss` (task #406). A mutant that collapses the commit
//!    miss into a capacity miss (the P336 prototype bug P419 §2 calls out)
//!    fails.
//!
//! SEAM NOTE: the root shim (`src/alloc_core/mod.rs`) does not forward
//! `CarveFirstOutcome` / `StateByte` / `size_classes`, so these tests name
//! them through `sefer_alloc_core` (a direct dependency enabled by
//! `alloc-core`, implied by `carve-first`) — its public API, no source
//! widened. The `AllocCore` type is the same public type the root crate
//! re-exports, so `carve_first_magazine_attempt` (a `pub unsafe fn` on it
//! under `carve-first`) is callable.
//!
//! DOCUMENTED GAP (not widened here): the "no retry after `ResourceFailure`"
//! enforcement lives in the `pub(super)` HeapCore outer helper
//! (`refill_magazine_slow_carve_first`), unreachable from `tests/` without a
//! new public seam. The substrate-level distinctness asserted here is the
//! contract the outer helper dispatches on; the outer no-retry itself is
//! covered indirectly via the bench counters in
//! `p419_carve_outer_rescue_retry.rs`. Likewise a sidecar `prepare_range`
//! mid-range refusal has no public fault seam; the retained-leaf consequence
//! is covered in `p419_carve_sidecar_prepare_retry.rs`.

use std::alloc::Layout;

use sefer_alloc_core::alloc_core::size_classes::SizeClasses;
use sefer_alloc_core::alloc_core::state_byte::StateByte;
use sefer_alloc_core::alloc_core::CarveFirstOutcome;
use sefer_alloc_core::alloc_core::{AllocCore, SegmentLayout};

/// A mid small class: big enough for a meaningful run, comfortably Small.
const CLASS_SIZE: usize = 4096;
const CLASS_ALIGN: usize = 8;
/// A much smaller class: proves a clean miss consumed nothing.
const TINY_SIZE: usize = 64;
/// A class whose block size does not divide the 4 MiB segment (6144 = 6 KiB): the exhausted
/// cursor leaves a NON-ZERO tail, so "a smaller class still carves" is a real check. A
/// power-of-two class (4096) tiles the segment exactly and leaves a tail of zero bytes.
const ODD_SIZE: usize = 6144;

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

/// The probe is LIVE-issue in these tests: every served slot is handed
/// straight to the test as a unique live block, freed with the class's
/// exact block layout.
fn block_layout(class_idx: usize) -> Layout {
    Layout::from_size_align(SizeClasses::block_size(class_idx), CLASS_ALIGN).unwrap()
}

/// Drive a fresh core's current segment to the capacity-miss point for
/// `class_idx` by carving full runs until the probe says full. Returns the
/// carved blocks (still live) so the segment stays pinned.
fn carve_until_capacity_miss(core: &mut AllocCore, class_idx: usize) -> Vec<*mut u8> {
    let mut carved = Vec::new();
    for _ in 0..8192 {
        let (outcome, got) = probe(core, class_idx, 64);
        match outcome {
            CarveFirstOutcome::Served(n) => {
                assert!(n > 0, "Served must carry a non-empty prefix");
                carved.extend(got);
            }
            CarveFirstOutcome::CapacityMiss => return carved,
            CarveFirstOutcome::PreparedCommitMiss | CarveFirstOutcome::ResourceFailure => {
                panic!("unexpected commit/prepare failure on an unarmed carve")
            }
        }
    }
    panic!("segment never reported a capacity miss after 8192 runs");
}

#[test]
fn served_prefix_is_short_success() {
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let mut core = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("standalone primordial reservation");

    // Plenty of room in a fresh segment: the full requested run carves.
    let (outcome, got) = probe(&mut core, class_idx, 16);
    assert_eq!(outcome, CarveFirstOutcome::Served(16));
    assert_eq!(got.len(), 16);
    for (i, &p) in got.iter().enumerate() {
        assert!(!p.is_null(), "served slot {i} is null");
        // SAFETY: `p` is a live, exclusively-owned LIVE-issued block of the
        // class's exact block size; write/read stays in bounds.
        unsafe { p.write(0xA5) };
    }
    for (i, &p) in got.iter().enumerate() {
        // SAFETY: as above, still live and owned.
        unsafe { assert_eq!(p.read(), 0xA5, "slot {i} lost its write") };
    }
    // All served addresses distinct — a mutant that hands out one block
    // twice fails here.
    for (i, &a) in got.iter().enumerate() {
        for &b in &got[i + 1..] {
            assert_ne!(a, b);
        }
    }
    // A genuine PARTIAL prefix (P419 §2 prefix handling): position the bump
    // cursor so room remains for k blocks with 1 <= k < 16, then a 16-block
    // request must return `Served(k)` — a short success, never a failure and
    // never a phantom full serve.
    //
    // Deterministic positioning: every carve of this class is block-aligned
    // (the carve run starts at `align_up(bump, block)` and strides by
    // `block`), so after a 1-block carve served `p`, the next aligned start
    // is exactly `p + block` and the remaining room in blocks is
    // `(SEGMENT - ((p % SEGMENT) + block)) / block`. Each 1-block carve
    // decrements that room by exactly 1, so polling from a fresh segment
    // (room >= 16 — the full-16 serve above proves it) passes through
    // room == 15 and can never jump past the 1..=15 window to a clean miss.
    let block = SizeClasses::block_size(class_idx);
    let mut singles = Vec::new();
    let room_blocks = loop {
        let (outcome, got) = probe(&mut core, class_idx, 1);
        assert_eq!(outcome, CarveFirstOutcome::Served(1));
        singles.push(got[0]);
        let next_start = got[0] as usize % SegmentLayout::SEGMENT + block;
        let room = (SegmentLayout::SEGMENT - next_start) / block;
        if room < 16 {
            break room;
        }
    };
    assert!(
        (1..16).contains(&room_blocks),
        "positioning must land in the true-partial window 1..=15, got {room_blocks}"
    );
    let (outcome, partial) = probe(&mut core, class_idx, 16);
    assert_eq!(
        outcome,
        CarveFirstOutcome::Served(room_blocks),
        "with room for exactly {room_blocks} of 16 requested blocks, the attempt must serve the partial prefix (short success), not fail and not fabricate 16"
    );
    assert_eq!(partial.len(), room_blocks);
    // Observed postcondition for the partial serve: the k served blocks are
    // the next k contiguous ones at the cursor, distinct, and writable.
    for (k, &p) in partial.iter().enumerate() {
        assert!(!p.is_null());
        assert_ne!(
            p,
            singles.last().copied().unwrap(),
            "partial serve reused the cursor block"
        );
        for &q in &partial[..k] {
            assert_ne!(p, q);
        }
        // SAFETY: live LIVE-issued block of the class's exact block size.
        unsafe { p.write(0x5A) };
    }
    // The segment cursor is now exhausted for this class: a repeated probe
    // is a clean CapacityMiss — the partial prefix consumed exactly its own
    // k blocks, no more.
    let (outcome, _) = probe(&mut core, class_idx, 16);
    assert_eq!(outcome, CarveFirstOutcome::CapacityMiss);

    let layout = block_layout(class_idx);
    // SAFETY: every recorded pointer is a live LIVE-issued block of exactly
    // this layout, freed exactly once here.
    for &p in &got {
        unsafe { core.dealloc(p, layout) };
    }
    for &p in &singles {
        // SAFETY: live LIVE-issued block of exactly this layout.
        unsafe { core.dealloc(p, layout) };
    }
    for &p in &partial {
        // SAFETY: live LIVE-issued block of exactly this layout.
        unsafe { core.dealloc(p, layout) };
    }
}

#[test]
fn capacity_miss_is_clean_and_repeatable() {
    let class_idx = SizeClasses::class_for(ODD_SIZE, CLASS_ALIGN).unwrap();
    let tiny_idx = SizeClasses::class_for(TINY_SIZE, CLASS_ALIGN).unwrap();
    let mut core = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("standalone primordial reservation");

    let carved = carve_until_capacity_miss(&mut core, class_idx);
    assert!(!carved.is_empty());

    // The clean-miss counterfactual: the EXHAUSTED cursor reports
    // `CapacityMiss` again (nothing was consumed by the first miss), and the
    // tiny class still carves from the SAME untouched cursor region — a
    // mutant that advanced the bump, marked pages or counted a block on the
    // miss would either flip the repeat to `ResourceFailure` or corrupt the
    // tiny carve.
    let (again, _) = probe(&mut core, class_idx, 64);
    assert_eq!(again, CarveFirstOutcome::CapacityMiss);
    // Exact tail arithmetic: the bump sits right after the highest carved block, and the
    // tail is what remains of the segment. The smaller class must carve exactly what the
    // tail holds (at most the 4 requested), proving the miss consumed nothing.
    let big_block = SizeClasses::block_size(class_idx);
    let tiny_block = SizeClasses::block_size(tiny_idx);
    let highest = carved
        .iter()
        .map(|&p| p as usize % SegmentLayout::SEGMENT)
        .max()
        .unwrap();
    let tail = SegmentLayout::SEGMENT - (highest + big_block);
    let fits = tail / tiny_block;
    assert!(
        fits >= 4,
        "premise: the exhausted {big_block}-byte cursor must leave room for 4 blocks of {tiny_block} bytes (tail {tail} bytes)"
    );
    let (tiny_outcome, tiny) = probe(&mut core, tiny_idx, 4);
    assert_eq!(
        tiny_outcome,
        CarveFirstOutcome::Served(4),
        "a clean capacity miss for one class must leave room carveable for a smaller class (tail {tail} bytes)"
    );
    for &p in &tiny {
        for &q in &carved {
            assert_ne!(p, q, "tiny carve reused an already-served block");
        }
    }

    // SAFETY: all pointers are live LIVE-issued blocks of their class's
    // exact block layout, each freed exactly once.
    let tiny_layout = block_layout(tiny_idx);
    for &p in &tiny {
        unsafe { core.dealloc(p, tiny_layout) };
    }
    let big_layout = block_layout(class_idx);
    for &p in &carved {
        unsafe { core.dealloc(p, big_layout) };
    }
}

/// Distinguish a commit-charge `PreparedCommitMiss` from a capacity miss at
/// the same bump position (P419 §2 outcome exactness, task #406).
///
/// PLATFORM / COMMIT-FAILURE LEG: this test is gated `windows`, NOT
/// `numa-aware`, NOT `miri`, and the fault hook injects failures ONLY into
/// the LAZY backend's `commit_pages` growth path — the eager `try_recommit`
/// path is never faulted here. On the eager path the frontier is already
/// `SEGMENT` and commit_pages is never called from carve, so the leg
/// early-returns by the cfg below. Requires the TEST-ONLY
/// `lazy-commit-fault-injection` fixture feature (R2-19).
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
/// BODY ONLY (not a `#[test]`): the `dbg_arm_commit_fail` hook is
/// PROCESS-WIDE (aligned_vmem fault injection), so the armed body must run
/// ALONE in a fresh child process — see the `#[test]` wrapper below.
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
fn commit_charge_failure_is_prepared_commit_miss_not_capacity_miss_child_body() {
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let block = SizeClasses::block_size(class_idx);

    // Fresh non-primordial segment: the primordial segment starts fully
    // committed; past it, lazy segments commit incrementally.
    let mut core = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("standalone primordial reservation");
    let mut pin = core.alloc(Layout::from_size_align(16, 8).unwrap());
    assert!(!pin.is_null());
    let mut guard = 0;
    while core.dbg_committed_payload_end_for(pin).unwrap() == SegmentLayout::SEGMENT {
        let next = core.alloc(Layout::from_size_align(16, 8).unwrap());
        assert!(!next.is_null());
        pin = next;
        guard += 1;
        assert!(guard < 200_000, "never left the primordial segment");
    }

    // Position the bump cursor just before the committed frontier by
    // carving single blocks (task #406 deterministic test geometry).
    //
    // Arithmetic: segments are SEGMENT-aligned, so `pin as usize % SEGMENT`
    // is the segment-relative offset of the last carved block and
    // `rel_bump = pin % SEGMENT + block` is where the NEXT carve would
    // start. `gap = frontier - rel_bump` is the committed room past that
    // start. A single carve can never itself cross the frontier here: the
    // loop only carves while `gap >= 64 * block >= block`, so the carve's
    // end (`rel_bump + block`) stays at or before the frontier and no grow
    // commit is triggered during positioning. We stop at the first state
    // where a 64-block run would have to cross (`gap < 64 * block`) while
    // still fitting the segment's capacity (so it is not a capacity miss)
    // — exactly the geometry that forces `commit_pages` on the next run.
    const RUN_BLOCKS: usize = 64;
    loop {
        let frontier = core.dbg_committed_payload_end_for(pin).unwrap();
        let rel_bump = pin as usize % SegmentLayout::SEGMENT + block;
        let gap = frontier.saturating_sub(rel_bump);
        assert!(guard < 200_000, "frontier never approached");
        if gap < RUN_BLOCKS * block {
            break;
        }
        let (_, got) = probe(&mut core, class_idx, 1);
        assert_eq!(got.len(), 1);
        pin = got[0];
        guard += 1;
    }
    // Fault geometry asserts: the next 64-block run starts strictly inside
    // the committed range and ends strictly past it (commit_pages must run)
    // while fitting the segment (never a capacity miss).
    let frontier_before = core.dbg_committed_payload_end_for(pin).unwrap();
    let bump_before = pin as usize % SegmentLayout::SEGMENT + block;
    assert!(
        frontier_before.saturating_sub(bump_before) < RUN_BLOCKS * block,
        "positioning must leave the fault run crossing the frontier (gap {} < {})",
        frontier_before.saturating_sub(bump_before),
        RUN_BLOCKS * block
    );
    assert!(
        bump_before + RUN_BLOCKS * block <= SegmentLayout::SEGMENT,
        "the fault run must still fit the segment (no capacity miss)"
    );

    // CONTROL (unarmed): a run crossing the frontier grows/commits and
    // SUCCEEDS — `Served`, not any failure.
    let (control, got) = probe(&mut core, class_idx, 64);
    assert_eq!(
        control,
        CarveFirstOutcome::Served(64),
        "unarmed frontier crossing must carve (grow commit succeeds)"
    );
    assert_eq!(got.len(), 64);

    // The successful control itself extended the committed frontier by a
    // grow chunk, so the previous geometry is stale. Re-seek the NEW
    // frontier from the last control block with the same single-probe
    // positioning (a single carve here again never crosses: it only runs
    // while `gap >= 64 * block`), then assert the fault geometry before
    // arming — otherwise the armed run could sit inside the freshly
    // committed bytes and never invoke `commit_pages`.
    pin = *got.last().unwrap();
    loop {
        let frontier = core.dbg_committed_payload_end_for(pin).unwrap();
        let rel_bump = pin as usize % SegmentLayout::SEGMENT + block;
        let gap = frontier.saturating_sub(rel_bump);
        assert!(guard < 200_000, "second frontier never approached");
        if gap < RUN_BLOCKS * block {
            break;
        }
        let (_, got) = probe(&mut core, class_idx, 1);
        assert_eq!(got.len(), 1);
        pin = got[0];
        guard += 1;
    }
    let frontier_before = core.dbg_committed_payload_end_for(pin).unwrap();
    let bump_before = pin as usize % SegmentLayout::SEGMENT + block;
    assert!(
        frontier_before.saturating_sub(bump_before) < RUN_BLOCKS * block,
        "the armed run must cross the current committed frontier"
    );
    assert!(
        bump_before + RUN_BLOCKS * block <= SegmentLayout::SEGMENT,
        "the armed run must still fit the segment (no capacity miss)"
    );

    // FAULT (armed): the very next commit charge fails. The re-positioning
    // above proved room exists AND that this run must cross the current
    // committed frontier, so `Ok(0)` here is a commit-charge `PreparedCommitMiss` (task #406) — never
    // `CapacityMiss`, never `ResourceFailure` (an `Err(())` prepare refusal
    // would be), and never a phantom success.
    core.dbg_arm_commit_fail(1);
    let (faulted, _none) = probe(&mut core, class_idx, 64);
    assert_eq!(
        faulted,
        CarveFirstOutcome::PreparedCommitMiss,
        "armed commit-charge failure with room present must classify as PreparedCommitMiss (task #406), not CapacityMiss and not ResourceFailure"
    );

    // Recovery sanity: with the one-shot hook discharged, carving works again.
    let (recovered, _) = probe(&mut core, class_idx, 1);
    assert_eq!(recovered, CarveFirstOutcome::Served(1));
}

/// Process-isolation wrapper (task #406 audit, mirroring
/// `p419_carve_sidecar_prepare_retry.rs`): the `dbg_arm_commit_fail` hook is
/// PROCESS-WIDE (aligned_vmem fault injection), so the armed body above must
/// run ALONE in a fresh child process — this wrapper re-executes this same
/// test binary with `--exact` + the mode env var, and the child (env match)
/// runs the body directly — no recursive spawning, no cross-test hook races
/// when libtest runs Windows commit-miss wrappers concurrently. The parent
/// prints the verified marker itself (child stdout is captured) so the CI
/// log can grep it.
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
#[test]
fn commit_charge_failure_is_prepared_commit_miss_not_capacity_miss() {
    const TEST_NAME: &str = "commit_charge_failure_is_prepared_commit_miss_not_capacity_miss";
    const MODE_ENV: &str = "P419_CRC_MODE";
    const MODE: &str = "commit_charge_failure";
    const MARKER: &str = "P419_CRC_OK mode=commit_charge_failure";
    if std::env::var(MODE_ENV).as_deref() == Ok(MODE) {
        commit_charge_failure_is_prepared_commit_miss_not_capacity_miss_child_body();
        println!("P419_CRC_OK mode=commit_charge_failure");
        return;
    }
    let output = std::process::Command::new(std::env::current_exe().unwrap())
        .args(["--exact", TEST_NAME, "--nocapture"])
        .env(MODE_ENV, MODE)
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
    println!("P419_CRC_OK mode=commit_charge_failure");
}
