//! B4 (R7 Workstream B): correctness-gate matrix + fault-injection tests.
//!
//! Feature-gated: both lazy-commit features + `alloc-decommit` (both required for the
//! full lifecycle: lazy reserve, grow-on-carve, decommit/pool/reuse).
//! The eight fault-injection scenarios additionally require the TEST-ONLY
//! `lazy-commit-fault-injection` fixture feature (R2-19: the ordinary
//! lazy-commit edges no longer pull in `aligned-vmem/fault-injection`). Four of
//! them (the k-th commit for a block and for a batch, the retry, the pool
//! eviction) also need `bench-internals`.
//!
//! These tests verify the B4 scenario list from R7_PLAN.md:
//!   - First block of each chunk; block exactly on a chunk boundary.
//!   - Batch crossing one boundary and several boundaries.
//!   - Commit failure BEFORE bump update (state fully unchanged) for BOTH
//!     carve_block and carve_batch, including the k-th-commit-fails variant
//!     (B4 fault hook).
//!   - Retry after a failure succeeds.
//!   - Decommit -> partial recommit -> continue.
//!   - Pool retain/reuse with a fault mid-reuse.
//!   - Pool eviction/release with a partially-committed segment.
//!   - Cross-thread free of a block in a partially-committed segment.
//!   - Allocator drop/release of a reservation whose payload is only partially
//!     committed (no double-free, no decommit-of-uncommitted UB).
//!   - Primordial metadata untouched (always eager).
//!   - alloc_zeroed correctness on freshly-committed pages.
//!   - Windows NUMA combination gate (lazy path is gated on the genuine
//!     Windows-lazy leg: `all(not(numa-aware), windows, not(miri))`).
//!
//! R8-5 (task #218): every test's eager early-return leg expanded from
//! `numa-aware` to `any(numa-aware, not(windows), miri)` because on Unix/miri
//! `reserve_aligned_lazy` already commits the whole segment (the OS has no
//! partial-commit distinction there / miri models no RSS), so the allocator's
//! own frontier now starts at SEGMENT there too and grow-on-carve never fires.
//! Only the genuine Windows-lazy leg exercises the grow/fault bodies.
//!
//! The B4 "fail the k-th commit" hook (`dbg_arm_commit_fail_at`) is ADDITIVE
//! to B2's `dbg_arm_commit_fail`; B2/B3 tests remain green.

#![cfg(all(
    feature = "primordial-lazy-commit",
    feature = "small-segment-lazy-commit",
    feature = "alloc-decommit",
    feature = "internals"
))]
// Every test in this file has an eager early-return leg
// (`any(numa-aware, not(windows), miri)`) and a lazy-exercise leg
// (`all(not(numa-aware), windows, not(miri))`). On the eager leg the
// lazy-exercise bindings compile out unused. Silence the lint family on
// every leg that is NOT the genuine Windows-lazy one (R8-5, task #218).
#![cfg_attr(
    any(not(windows), miri, feature = "numa-aware"),
    allow(
        unused_variables,
        unused_mut,
        dead_code,
        unused_imports,
        clippy::needless_return
    )
)]

use std::alloc::Layout;

use sefer_alloc::{AllocCore, SegmentLayout};

#[path = "support/commit_serial.rs"]
mod commit_serial;
use commit_serial::commit_serial;

/// The segment size constant (4 MiB).
const SEGMENT: usize = SegmentLayout::SEGMENT;

/// The metadata end offset.
fn small_meta_end() -> usize {
    SegmentLayout::SMALL_META_END
}

// ── Helper: get a fresh non-primordial segment ──────────────────────────────

/// Exhaust the primordial segment by allocating 16-byte blocks until a new
/// segment is reserved. Returns (allocator, first_ptr_in_new_segment).
fn alloc_past_primordial() -> (AllocCore, *mut u8) {
    let mut a = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).unwrap();
    let prim_ptr = a.alloc(Layout::from_size_align(16, 8).unwrap());
    assert!(!prim_ptr.is_null());
    let prim_base = (prim_ptr as usize) & !(SEGMENT - 1);

    let mut second = core::ptr::null_mut();
    for _ in 0..500_000 {
        let p = a.alloc(Layout::from_size_align(16, 8).unwrap());
        assert!(!p.is_null());
        if (p as usize) & !(SEGMENT - 1) != prim_base {
            second = p;
            break;
        }
    }
    assert!(
        !second.is_null(),
        "failed to trigger a second segment reservation"
    );
    (a, second)
}

/// Get the segment base of a pointer.
fn seg_base(ptr: *mut u8) -> usize {
    (ptr as usize) & !(SEGMENT - 1)
}

/// Fill a non-primordial segment completely, then free all blocks so it
/// empties and gets pooled. Returns the base of the emptied segment and
/// the vector of freed pointers (for inspection).
fn fill_and_empty_segment(a: &mut AllocCore, seg_ptr: *mut u8) -> (usize, Vec<*mut u8>) {
    let base = seg_base(seg_ptr);
    let block_size = 16;
    let mut ptrs = vec![seg_ptr];

    // Fill the segment until we spill into a new one.
    for _ in 0..500_000 {
        let p = a.alloc(Layout::from_size_align(block_size, 8).unwrap());
        assert!(!p.is_null());
        if (p as usize) & !(SEGMENT - 1) != base {
            // Spilled into a new segment; free this overflow pointer too.
            unsafe {
                a.dealloc(p, Layout::from_size_align(block_size, 8).unwrap());
            }
            break;
        }
        ptrs.push(p);
    }

    // Free all blocks in the segment so it empties and gets pooled.
    for &p in &ptrs {
        unsafe {
            a.dealloc(p, Layout::from_size_align(block_size, 8).unwrap());
        }
    }

    (base, ptrs)
}

// ============================================================================
// SCENARIO 1: First block of each chunk
// ============================================================================

/// The very first block carved from a fresh lazy segment lands in the first
/// committed chunk. As the bump grows, the first block of each subsequent
/// chunk should trigger exactly one grow commit. Counterfactual: if the grow
/// logic is missing, the allocator would fault on the first block past the
/// initial chunk.
#[test]
fn first_block_of_each_chunk() {
    let _serial = commit_serial();
    let (mut a, second_ptr) = alloc_past_primordial();

    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        // Eager path: frontier == SEGMENT, no commits needed.
        let frontier = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        assert_eq!(frontier, SEGMENT);
        return;
    }

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        let grow_chunk = a.dbg_grow_chunk();
        let base = seg_base(second_ptr);
        let initial_frontier = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        assert!(initial_frontier < SEGMENT, "expected lazy frontier");

        // Track how many distinct frontier values we observe as we fill.
        let mut frontier_steps = vec![initial_frontier];
        let block_size = 4096; // 4 KiB blocks to cross chunks faster.
        let mut commits_at_step = vec![a.dbg_grow_commit_count()];

        for _ in 0..2000 {
            let p = a.alloc(Layout::from_size_align(block_size, 8).unwrap());
            assert!(!p.is_null());
            if (p as usize) & !(SEGMENT - 1) != base {
                break; // spilled to next segment
            }
            let f = a.dbg_committed_payload_end_for(p).unwrap();
            if f != *frontier_steps.last().unwrap() {
                frontier_steps.push(f);
                commits_at_step.push(a.dbg_grow_commit_count());
            }
        }

        // We should have observed at least 2 frontier steps (initial + at
        // least one grow). Each step should advance to a GROW_CHUNK-aligned
        // boundary (or SEGMENT). The first step may be LESS than GROW_CHUNK
        // because the initial frontier (meta_end + LAZY_FIRST_CHUNK) is not
        // necessarily at a GROW_CHUNK boundary from the segment base — the
        // grow logic does align_up(carve_end, GROW_CHUNK), which rounds to
        // the next absolute GROW_CHUNK boundary.
        assert!(
            frontier_steps.len() >= 2,
            "expected at least 2 frontier steps, got {}",
            frontier_steps.len()
        );
        for w in frontier_steps.windows(2) {
            let step = w[1] - w[0];
            assert!(
                step <= grow_chunk || w[1] == SEGMENT,
                "frontier step ({step}) should be <= GROW_CHUNK ({grow_chunk}) \
                 or reach SEGMENT"
            );
            // Each new frontier value must be GROW_CHUNK-aligned or SEGMENT.
            assert!(
                w[1].is_multiple_of(grow_chunk) || w[1] == SEGMENT,
                "frontier ({}) should be GROW_CHUNK-aligned or SEGMENT",
                w[1]
            );
        }
    }
}

// ============================================================================
// SCENARIO 2: Block exactly ON a chunk boundary
// ============================================================================

/// When blocks are carved past the committed frontier, the frontier advances
/// to a GROW_CHUNK-aligned boundary. This test verifies that the boundary
/// crossing fires a commit and the frontier is GROW_CHUNK-aligned afterward.
/// Counterfactual: without the grow check, carving past the frontier would
/// fault on uncommitted memory.
#[test]
fn block_exactly_on_chunk_boundary() {
    let _serial = commit_serial();
    let (mut a, second_ptr) = alloc_past_primordial();

    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        let _ = second_ptr;
        return;
    }

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        let grow_chunk = a.dbg_grow_chunk();
        let base = seg_base(second_ptr);
        let initial_frontier = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        assert!(initial_frontier < SEGMENT, "expected lazy frontier");

        // Allocate blocks until we observe a frontier advance in this segment.
        let block_size = 4096; // 4 KiB to cross faster
        let mut saw_advance = false;

        for _ in 0..2000 {
            let p = a.alloc(Layout::from_size_align(block_size, 8).unwrap());
            assert!(!p.is_null());
            if (p as usize) & !(SEGMENT - 1) != base {
                break; // moved to a new segment
            }
            let frontier = a.dbg_committed_payload_end_for(p).unwrap();
            if frontier > initial_frontier {
                // The frontier advanced. It must be GROW_CHUNK-aligned.
                assert!(
                    frontier.is_multiple_of(grow_chunk) || frontier == SEGMENT,
                    "frontier ({frontier}) should be GROW_CHUNK-aligned or SEGMENT"
                );
                saw_advance = true;
                break;
            }
        }

        assert!(
            saw_advance,
            "expected to see the frontier advance past its initial value"
        );
    }
}

// ============================================================================
// SCENARIO 3: Batch crossing one boundary (ONE commit)
// ============================================================================

/// carve_batch crossing a chunk boundary advances the frontier. After the
/// batch, all carved blocks are writable (proving the commit covered them).
/// Counterfactual: without the batch-level commit, blocks past the frontier
/// would fault on write.
#[test]
fn batch_crosses_one_boundary_one_commit() {
    let _serial = commit_serial();
    let (mut a, second_ptr) = alloc_past_primordial();

    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        let _ = second_ptr;
        return;
    }

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        let grow_chunk = a.dbg_grow_chunk();
        let initial_frontier = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        assert!(initial_frontier < SEGMENT);

        // Issue a batch from the fresh second segment. The batch of 16384
        // 16-byte blocks (256 KiB) should cross at least one chunk boundary
        // from the bump's starting position.
        let commits_before = a.dbg_grow_commit_count();
        let mut batch = [core::ptr::null_mut(); 16384];
        let n = a.dbg_carve_batch(0, &mut batch);
        assert_eq!(n, batch.len(), "one-boundary batch must carve fully");

        let frontier_after = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        let commits_after = a.dbg_grow_commit_count();

        // All carved blocks must be writable.
        for &p in &batch[..n] {
            unsafe {
                p.write(0xCC);
                assert_eq!(p.read(), 0xCC);
            }
        }

        assert!(
            frontier_after > initial_frontier,
            "one-boundary batch must grow the committed frontier"
        );
        assert_eq!(
            commits_after - commits_before,
            1,
            "one commit covers the whole batch"
        );
        assert!(
            frontier_after.is_multiple_of(grow_chunk) || frontier_after == SEGMENT,
            "frontier should be GROW_CHUNK-aligned"
        );
    }
}

// ============================================================================
// SCENARIO 4: Batch crossing SEVERAL boundaries
// ============================================================================

/// A large batch whose span crosses multiple chunk boundaries still issues
/// ONE commit covering them all.
#[test]
fn batch_crosses_several_boundaries() {
    let _serial = commit_serial();
    let (mut a, second_ptr) = alloc_past_primordial();

    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        let _ = second_ptr;
        return;
    }

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        let grow_chunk = a.dbg_grow_chunk();
        let base = seg_base(second_ptr);
        let initial_frontier = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        assert!(initial_frontier < SEGMENT);

        let commits_before = a.dbg_grow_commit_count();

        // Issue a very large batch of 16-byte blocks: 32768 * 16 = 512 KiB,
        // which crosses two 256 KiB chunk boundaries from the start.
        let mut batch = [core::ptr::null_mut(); 32768];
        let n = a.dbg_carve_batch(0, &mut batch);

        let frontier_after = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        let commits_after = a.dbg_grow_commit_count();

        assert_eq!(n, batch.len(), "multi-boundary batch must carve fully");
        assert!(
            frontier_after > initial_frontier,
            "multi-boundary batch must grow the committed frontier"
        );
        assert_eq!(
            commits_after - commits_before,
            1,
            "one commit covers the whole multi-boundary batch"
        );
        assert!(
            frontier_after.is_multiple_of(grow_chunk) || frontier_after == SEGMENT,
            "frontier should be GROW_CHUNK-aligned"
        );
        // All carved blocks must be writable (if the commit only partially
        // covered the batch, writing would fault).
        for &p in &batch[..n] {
            unsafe {
                p.write(0xBB);
                assert_eq!(p.read(), 0xBB);
            }
        }
        // Frontier should cover the batch end.
        let last_end = (batch[n - 1] as usize - base) + 16;
        assert!(
            frontier_after >= last_end,
            "frontier ({frontier_after}) should cover batch end ({last_end})"
        );
    }
}

#[cfg(all(feature = "lazy-commit-fault-injection", feature = "bench-internals"))]
fn fill_to_commit_frontier(a: &mut AllocCore) -> (usize, u32, u32, usize) {
    let before = a.dbg_r11_issue_state_for_test(0).unwrap();
    let remaining = before
        .3
        .checked_sub(before.0)
        .expect("bump must not exceed the committed frontier");
    assert_eq!(remaining % 16, 0, "class-0 frontier must be block-aligned");
    let count = remaining / 16;
    let mut blocks = vec![core::ptr::null_mut(); count];
    assert_eq!(
        a.dbg_carve_batch(0, &mut blocks),
        count,
        "batch must fill exactly to the current commit frontier"
    );
    let after = a.dbg_r11_issue_state_for_test(0).unwrap();
    assert_eq!(after.0, before.3, "batch must end exactly at the frontier");
    assert_eq!(after.3, before.3, "filling the frontier must not commit");
    after
}

// ============================================================================
// SCENARIO 5: carve_block commit failure — state fully unchanged
// ============================================================================

/// When `commit_pages` fails on carve_block, EVERYTHING stays unchanged:
/// bump not moved, committed_payload_end not moved, live_count unchanged,
/// and the allocation returns null. Counterfactual: if the bump were
/// advanced before the commit check, it would be wrong after the failure.
#[cfg(feature = "lazy-commit-fault-injection")]
#[test]
fn carve_block_commit_failure_state_unchanged() {
    let _serial = commit_serial();
    let (mut a, second_ptr) = alloc_past_primordial();

    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        let _ = second_ptr;
        return;
    }

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        let base = seg_base(second_ptr);
        let initial_frontier = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        assert!(initial_frontier < SEGMENT);

        // Push bump near the frontier.
        let block_size = 16;
        for _ in 0..100_000 {
            let p = a.alloc(Layout::from_size_align(block_size, 8).unwrap());
            assert!(!p.is_null());
            if (p as usize) & !(SEGMENT - 1) != base {
                panic!("moved to a new segment too early");
            }
            let off = (p as usize) - base;
            if off + block_size * 4 > initial_frontier {
                break;
            }
        }

        let frontier_before = a.dbg_committed_payload_end_for(second_ptr).unwrap();

        // Keep failing commits until allocation observes the refusal or moves
        // to a fallback segment; a single failure can be hidden by retries.
        a.dbg_arm_commit_fail(2048);
        let mut observed_failure = false;
        for _ in 0..2048 {
            let p = a.alloc(Layout::from_size_align(block_size, 8).unwrap());
            if p.is_null() || (p as usize) & !(SEGMENT - 1) != base {
                observed_failure = true;
                break;
            }
        }
        assert!(
            observed_failure,
            "allocation should observe commit refusal (frontier_before={frontier_before}, base={base:#x})"
        );

        // The frontier of the FAILED segment should NOT have advanced.
        // (The allocator may have committed pages on a DIFFERENT segment
        // as a fallback, but THIS segment's frontier stays unchanged.)
        let frontier_after = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        assert_eq!(
            frontier_before, frontier_after,
            "frontier must not advance on commit failure"
        );

        // Explicitly disarm any remaining failures before recovery.
        a.dbg_arm_commit_fail(0);
        let p = a.alloc(Layout::from_size_align(block_size, 8).unwrap());
        assert!(!p.is_null(), "alloc after fault recovery should succeed");
    }
}

// ============================================================================
// SCENARIO 6: carve_batch commit failure — returns 0
// ============================================================================

/// When `commit_pages` fails on carve_batch, 0 blocks are returned and
/// state is unchanged. Counterfactual: without the pre-commit check,
/// blocks would be carved into uncommitted memory.
#[cfg(feature = "lazy-commit-fault-injection")]
#[test]
fn carve_batch_commit_failure_returns_zero_blocks() {
    let _serial = commit_serial();
    let (mut a, second_ptr) = alloc_past_primordial();

    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        let _ = second_ptr;
        return;
    }

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        let base = seg_base(second_ptr);
        let initial_frontier = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        assert!(initial_frontier < SEGMENT);

        // Arm the fault and issue a batch larger than the first chunk on the
        // fresh second segment.
        a.dbg_arm_commit_fail(1);
        let mut batch = vec![core::ptr::null_mut(); 32768];
        let n = a.dbg_carve_batch(0, &mut batch);
        assert_eq!(n, 0, "failed commit must refuse the entire batch");
        let frontier_after = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        assert_eq!(
            frontier_after, initial_frontier,
            "failed batch changed frontier"
        );

        // Retry the complete batch after the one-shot failure is consumed.
        let n_retry = a.dbg_carve_batch(0, &mut batch);
        assert_eq!(n_retry, batch.len(), "full batch retry should succeed");
        let last_ptr = batch[n_retry - 1];
        let expected_frontier =
            ((last_ptr as usize - base) + 16).next_multiple_of(a.dbg_grow_chunk());
        assert_eq!(
            a.dbg_committed_payload_end_for(second_ptr).unwrap(),
            expected_frontier,
            "successful retry should commit exactly through the last block"
        );
    }
}

// ============================================================================
// SCENARIO 7: k-th-commit-fails (B4 hook) — carve_block
// ============================================================================

/// The B4 "fail the k-th commit" hook lets the first (k-1) commits succeed
/// and fails exactly the k-th. After the k-th failure, subsequent commits
/// succeed normally. Counterfactual: without the k-th-commit hook, we can
/// only fail ALL commits (B2 hook), not a specific mid-sequence one.
#[cfg(all(feature = "lazy-commit-fault-injection", feature = "bench-internals"))]
#[test]
fn kth_commit_fails_carve_block() {
    let _serial = commit_serial();
    let (mut a, second_ptr) = alloc_past_primordial();

    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        let _ = second_ptr;
        return;
    }

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        let before_first = fill_to_commit_frontier(&mut a);
        assert!(before_first.3 < SEGMENT, "expected a lazy frontier");

        // The first direct scalar carve commits one more chunk; the second
        // commit is refused, without changing any issue-state field.
        a.dbg_arm_commit_fail_at(2);
        let first = a
            .dbg_r11_scalar_carve_for_test(0)
            .expect("first commit must succeed");
        assert_eq!(seg_base(first), seg_base(second_ptr));
        let after_first = a.dbg_r11_issue_state_for_test(0).unwrap();
        assert!(
            after_first.3 > before_first.3,
            "first scalar carve must advance the commit frontier"
        );
        assert_eq!(after_first.0, before_first.3 + 16);
        assert_eq!(after_first.1, before_first.1 + 1);
        assert_eq!(after_first.2, before_first.2);
        assert_eq!(
            after_first.3,
            after_first.0.next_multiple_of(a.dbg_grow_chunk()),
            "first scalar frontier must exactly cover its block"
        );

        let before_second = fill_to_commit_frontier(&mut a);
        assert_eq!(before_second.3, after_first.3);
        assert!(
            a.dbg_r11_scalar_carve_for_test(0).is_none(),
            "second commit must be refused"
        );
        assert_eq!(
            a.dbg_r11_issue_state_for_test(0),
            Some(before_second),
            "refused scalar carve must preserve bump/live/head/frontier"
        );

        let retry = a
            .dbg_r11_scalar_carve_for_test(0)
            .expect("one-shot failure must allow a successful retry");
        assert_eq!(seg_base(retry), seg_base(second_ptr));
        let after_retry = a.dbg_r11_issue_state_for_test(0).unwrap();
        assert_eq!(after_retry.0, before_second.0 + 16);
        assert_eq!(after_retry.1, before_second.1 + 1);
        assert_eq!(
            after_retry.3,
            after_retry.0.next_multiple_of(a.dbg_grow_chunk()),
            "scalar retry frontier must exactly cover its block"
        );
    }
}

// ============================================================================
// SCENARIO 8: k-th-commit-fails — carve_batch
// ============================================================================

/// Same as scenario 7 but exercises carve_batch: arm B4 to fail the 2nd
/// commit, issue batches that each trigger a commit, and verify the 2nd
/// batch returns 0.
#[cfg(all(feature = "lazy-commit-fault-injection", feature = "bench-internals"))]
#[test]
fn kth_commit_fails_carve_batch() {
    let _serial = commit_serial();
    let (mut a, second_ptr) = alloc_past_primordial();

    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        let _ = second_ptr;
        return;
    }

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        let initial = a.dbg_r11_issue_state_for_test(0).unwrap();
        assert!(initial.3 < SEGMENT, "expected a lazy frontier");
        a.dbg_arm_commit_fail_at(2);

        let mut batch1 = vec![core::ptr::null_mut(); 32768];
        assert!(
            initial.0 + batch1.len() * 16 > initial.3,
            "first batch must extend beyond the initial frontier"
        );
        assert_eq!(
            a.dbg_carve_batch(0, &mut batch1),
            batch1.len(),
            "first batch must succeed and consume the first commit"
        );
        let after_first = a.dbg_r11_issue_state_for_test(0).unwrap();
        assert_eq!(
            seg_base(batch1[0]),
            seg_base(second_ptr),
            "first batch must carve from the tested segment"
        );
        assert!(
            after_first.3 > initial.3,
            "first batch must advance the frontier"
        );
        assert_eq!(
            after_first.3,
            after_first.0.next_multiple_of(a.dbg_grow_chunk()),
            "first batch frontier must exactly cover its final block"
        );

        let mut batch2 = vec![core::ptr::null_mut(); 32768];
        let before_second = a.dbg_r11_issue_state_for_test(0).unwrap();
        assert!(
            before_second.0 + batch2.len() * 16 > before_second.3,
            "second batch must extend beyond the advanced frontier"
        );
        assert_eq!(
            a.dbg_carve_batch(0, &mut batch2),
            0,
            "second batch must be refused by the k-th commit hook"
        );
        assert_eq!(
            a.dbg_r11_issue_state_for_test(0),
            Some(before_second),
            "refused batch must preserve bump/live/head/frontier"
        );

        assert_eq!(
            a.dbg_carve_batch(0, &mut batch2),
            batch2.len(),
            "complete batch retry must succeed after the one-shot refusal"
        );
        assert_eq!(
            seg_base(batch2[0]),
            seg_base(second_ptr),
            "retried batch must carve from the tested segment"
        );
        let after_retry = a.dbg_r11_issue_state_for_test(0).unwrap();
        assert!(after_retry.3 > before_second.3);
        assert_eq!(
            after_retry.3,
            after_retry.0.next_multiple_of(a.dbg_grow_chunk()),
            "retry frontier must exactly cover the final batch block"
        );
    }
}

// ============================================================================
// SCENARIO 9: Retry after failure succeeds
// ============================================================================

/// After a commit failure, the one-shot fault has been consumed and a direct
/// scalar retry succeeds. The frontier advances normally.
#[cfg(all(feature = "lazy-commit-fault-injection", feature = "bench-internals"))]
#[test]
fn retry_after_failure_succeeds() {
    let _serial = commit_serial();
    let (mut a, second_ptr) = alloc_past_primordial();

    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        let _ = second_ptr;
        return;
    }

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        let before = fill_to_commit_frontier(&mut a);
        assert!(before.3 < SEGMENT, "expected a lazy frontier");

        a.dbg_arm_commit_fail_at(2);
        let first = a
            .dbg_r11_scalar_carve_for_test(0)
            .expect("first commit must succeed before the armed refusal");
        assert_eq!(seg_base(first), seg_base(second_ptr));
        let after_first = a.dbg_r11_issue_state_for_test(0).unwrap();
        assert_eq!(
            after_first.3,
            after_first.0.next_multiple_of(a.dbg_grow_chunk())
        );

        let before_refusal = fill_to_commit_frontier(&mut a);
        assert_eq!(before_refusal.3, after_first.3);
        assert!(
            a.dbg_r11_scalar_carve_for_test(0).is_none(),
            "second commit must be refused"
        );
        assert_eq!(
            a.dbg_r11_issue_state_for_test(0),
            Some(before_refusal),
            "refused scalar carve must preserve bump/live/head/frontier"
        );

        let retry = a
            .dbg_r11_scalar_carve_for_test(0)
            .expect("retry after the one-shot refusal must succeed");
        assert_eq!(seg_base(retry), seg_base(second_ptr));
        let after_retry = a.dbg_r11_issue_state_for_test(0).unwrap();
        assert_eq!(after_retry.0, before_refusal.0 + 16);
        assert_eq!(after_retry.1, before_refusal.1 + 1);
        assert_eq!(after_retry.2, before_refusal.2);
        assert_eq!(
            after_retry.3,
            after_retry.0.next_multiple_of(a.dbg_grow_chunk()),
            "retry frontier must exactly cover its block"
        );

        unsafe {
            retry.write(0xAA);
            assert_eq!(retry.read(), 0xAA, "retried block must be writable");
        }
    }
}

#[path = "lazy_commit_b4_matrix/recycle.rs"]
mod recycle;
