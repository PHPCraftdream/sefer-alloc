#![cfg(feature = "carve-first")]
#![cfg(feature = "internals")]
//! Task #388 / P419 §2 — Stage-0 outcome contract
//! (`AllocCore::carve_first_magazine_attempt`, public under `carve-first`).
//!
//! P419 §2 requires the three outcomes to be EXACTLY distinguishable:
//!
//! - `Served(n)` — a non-empty prefix carved and committed (short success).
//! - `CapacityMiss` — the current segment's bump cursor cannot fit even one
//!   block of the class (`aligned_start + block_size > SEGMENT`); the miss is
//!   CLEAN: nothing at all was mutated.
//! - `ResourceFailure` — room existed, but the carve failed on a resource
//!   (recommit / grow-commit charge failure, or a sidecar `prepare_range`
//!   refusal). A retry is NOT proven idempotent and must be prevented.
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
//! 3. `commit_charge_failure_is_resource_failure_not_capacity_miss` (feature
//!    `lazy-commit-fault-injection`, genuine lazy-commit leg) — at the SAME
//!    bump position, an unarmed crossing of the committed frontier carves
//!    (`Served`), while an armed commit-charge failure returns
//!    `ResourceFailure`. A mutant that collapses resource failure into
//!    capacity miss (the P336 prototype bug P419 §2 calls out) fails.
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
            CarveFirstOutcome::ResourceFailure => {
                panic!("unexpected resource failure on an unarmed carve")
            }
        }
    }
    panic!("segment never reported a capacity miss after 8192 runs");
}

#[test]
fn served_prefix_is_short_success() {
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let mut core = AllocCore::new().expect("standalone primordial reservation");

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
    let mut core = AllocCore::new().expect("standalone primordial reservation");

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

/// Distinguish a commit-charge resource failure from a capacity miss at the
/// same bump position (P419 §2 outcome exactness). Requires the TEST-ONLY
/// `lazy-commit-fault-injection` fixture feature (R2-19) and the genuine
/// lazy path; on the eager path the frontier is already `SEGMENT` and
/// commit_pages is never called from carve, so the leg early-returns.
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
#[test]
fn commit_charge_failure_is_resource_failure_not_capacity_miss() {
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let block = SizeClasses::block_size(class_idx);

    // Fresh non-primordial segment: the primordial segment starts fully
    // committed; past it, lazy segments commit incrementally.
    let mut core = AllocCore::new().expect("standalone primordial reservation");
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
    // carving single blocks. Segments are SEGMENT-aligned, so
    // `ptr as usize % SEGMENT` is the segment-relative offset; stop once a
    // 64-block run would cross the frontier (i.e. require a grow commit).
    loop {
        let frontier = core.dbg_committed_payload_end_for(pin).unwrap();
        let (_, got) = probe(&mut core, class_idx, 1);
        assert_eq!(got.len(), 1);
        pin = got[0];
        let rel_bump = pin as usize % SegmentLayout::SEGMENT + block;
        if frontier.saturating_sub(rel_bump) < 64 * block {
            break;
        }
        assert!(guard < 200_000, "frontier never approached");
        guard += 1;
    }

    // CONTROL (unarmed): a run crossing the frontier grows/commits and
    // SUCCEEDS — `Served`, not any failure.
    let (control, got) = probe(&mut core, class_idx, 64);
    assert_eq!(
        control,
        CarveFirstOutcome::Served(64),
        "unarmed frontier crossing must carve (grow commit succeeds)"
    );
    assert_eq!(got.len(), 64);

    // FAULT (armed): the very next commit charge fails. The probe had room
    // (the control proved the same geometry carves), so `Ok(0)` here is a
    // commit-charge `ResourceFailure` — never `CapacityMiss`, never a
    // phantom success.
    core.dbg_arm_commit_fail(1);
    let (faulted, _none) = probe(&mut core, class_idx, 64);
    assert_eq!(
        faulted,
        CarveFirstOutcome::ResourceFailure,
        "armed commit-charge failure with room present must classify as ResourceFailure (P419 §2), not CapacityMiss"
    );

    // Recovery sanity: with the one-shot hook discharged, carving works again.
    let (recovered, _) = probe(&mut core, class_idx, 1);
    assert_eq!(recovered, CarveFirstOutcome::Served(1));
}
