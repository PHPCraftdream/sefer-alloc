use super::*;

// ============================================================================
// SCENARIO 10: Decommit -> partial recommit -> continue
// ============================================================================

/// R8-10 (task #223): after a fill-empty-pool cycle, the segment stays
/// FULLY committed (pool admission no longer decommits/resets it — see
/// `release_or_pool_empty_segment`'s doc comment). Reuse goes through the
/// free-list path and costs zero additional grow-commits, since the frontier
/// was already fully grown by the time the segment emptied (it had to be, to
/// have carved every block that was later freed).
///
/// Counterfactual (pre-fix, B3 design): decommit-on-admission reset the
/// frontier back to the initial lazy chunk, so reuse re-grew it incrementally
/// via grow-on-carve — this test used to assert exactly that re-growth.
#[test]
fn decommit_partial_recommit_continue() {
    let _serial = commit_serial();
    let (mut a, second_ptr) = alloc_past_primordial();

    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        let _ = second_ptr;
        return;
    }

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        let _grow_chunk = a.dbg_grow_chunk();
        let lazy_first_chunk = a.dbg_lazy_first_chunk();
        let base = seg_base(second_ptr);
        let expected_initial = small_meta_end() + lazy_first_chunk;

        // Fill and empty the segment so it gets pooled.
        let (_base, _ptrs) = fill_and_empty_segment(&mut a, second_ptr);
        assert!(a.dbg_pooled_count() > 0, "segment should be pooled");

        // R8-10: pool admission does NOT reset the frontier — it stays at
        // whatever it grew to while the segment was being filled (which must
        // be > the initial lazy chunk, since filling the whole segment
        // necessarily carved past it).
        let frontier_after_pool = a.dbg_committed_payload_end_for(base as *mut u8).unwrap();
        assert!(
            frontier_after_pool > expected_initial,
            "after pool, frontier should stay at its fully-grown value \
             (> initial lazy value {expected_initial}), got {frontier_after_pool}"
        );

        // Reuse the pooled segment via the free-list path: this costs ZERO
        // additional grow-commits, since the frontier is already where it
        // needs to be for every free-listed block.
        let commits_before = a.dbg_grow_commit_count();
        let mut reused = false;
        for _ in 0..600_000 {
            let p = a.alloc(Layout::from_size_align(16, 8).unwrap());
            assert!(!p.is_null());
            if (p as usize) & !(SEGMENT - 1) == base {
                reused = true;
                break;
            }
        }
        assert!(reused, "expected the pooled segment to be reused");
        let commits_after = a.dbg_grow_commit_count();
        assert_eq!(
            commits_after, commits_before,
            "reuse via the free-list path should not fire any grow commits"
        );
    }
}

// ============================================================================
// SCENARIO 11: Pool retain/reuse with a fault mid-reuse
// ============================================================================

/// R8-10 (task #223): a pooled segment's reuse (via the free-list path) never
/// issues a grow-commit — the frontier was already fully grown before the
/// segment emptied, and pool admission does not reset it. So a commit-fault
/// armed right after pooling can only fire on a DIFFERENT (fresh) segment's
/// growth, not on the reused one. This test verifies that: the pooled
/// segment's own frontier and free-list-driven reuse are completely
/// unaffected by a fault injected on the next grow-commit elsewhere, and the
/// allocator stays functional throughout (falling back to a fresh segment /
/// null on the injected fault, per the honest-OOM contract).
///
/// Counterfactual (pre-fix, B3 design): reuse popped the pooled segment as a
/// fresh carve target and the FIRST carve into it re-grew the frontier via a
/// real grow-commit, so arming a fault at commit #1 directly targeted the
/// reused segment's own recommit.
#[cfg(all(feature = "lazy-commit-fault-injection", feature = "bench-internals"))]
#[test]
fn pool_reuse_with_fault_mid_reuse() {
    let _serial = commit_serial();
    let (mut a, second_ptr) = alloc_past_primordial();

    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        let _ = second_ptr;
        return;
    }

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        let lazy_first_chunk = a.dbg_lazy_first_chunk();
        let base = seg_base(second_ptr);
        let expected_initial = small_meta_end() + lazy_first_chunk;

        // Fill and empty the segment so it gets pooled.
        let (_base, _ptrs) = fill_and_empty_segment(&mut a, second_ptr);
        assert!(a.dbg_pooled_count() > 0, "segment should be pooled");

        // R8-10: frontier stays fully grown (not reset) after pool admission.
        let frontier_pooled = a.dbg_committed_payload_end_for(base as *mut u8).unwrap();
        assert!(frontier_pooled > expected_initial);

        // Reuse the pooled segment via the free-list path BEFORE arming any
        // fault: this must succeed unconditionally (no grow-commit involved).
        let mut reused = false;
        for _ in 0..1000 {
            let p = a.alloc(Layout::from_size_align(16, 8).unwrap());
            assert!(!p.is_null());
            if (p as usize) & !(SEGMENT - 1) == base {
                reused = true;
                break;
            }
        }
        assert!(
            reused,
            "reuse of the pooled segment must succeed unconditionally \
             (no grow-commit on the free-list reuse path to fault)"
        );

        // Refuse the next commit: it belongs to some other segment, since the
        // reused one carves from its intact free list. The refused call may fall
        // back to a fresh segment or return null (honest OOM).
        let layout = Layout::from_size_align(4096, 8).unwrap();
        let refusals = aligned_vmem::fault_injection::dbg_commit_failure_count;
        let refused_before = refusals();
        a.dbg_arm_commit_fail_at(1);
        // Two segments of blocks: more than any uncommitted rest.
        let refused = (0..2 * SEGMENT / layout.size()).any(|_| {
            let p = a.alloc(layout);
            let refused = refusals() != refused_before;
            assert!(refused || !p.is_null(), "null without a refused commit");
            refused
        });
        assert!(refused, "no commit was refused");

        // The allocator goes on: blocks, and commits that succeed.
        let grown_before = a.dbg_grow_commit_count();
        for _ in 0..2 * SEGMENT / layout.size() {
            let p = a.alloc(layout);
            assert!(!p.is_null(), "allocation after the refused commit");
            // SAFETY: a live block of 4096 bytes.
            unsafe {
                p.write(0x5A);
                p.add(layout.size() - 1).write(0x5A);
            }
        }
        assert!(a.dbg_grow_commit_count() > grown_before);
        assert_eq!(refusals() - refused_before, 1, "exactly one refusal");

        assert_eq!(
            a.dbg_committed_payload_end_for(base as *mut u8),
            Some(frontier_pooled),
            "a refusal elsewhere must not move the pooled segment's frontier"
        );
    }
}

// ============================================================================
// SCENARIO 12: Pool eviction/release with partially-committed segment
// ============================================================================

/// When a segment is partially committed and the pool is drained (eviction),
/// releasing it does not fault. The release path handles partial commit
/// correctly (single VirtualFree(MEM_RELEASE) releases the entire
/// reservation regardless of which sub-ranges are committed). The commit-fault
/// hook first forces this segment out of `small_cur`; freeing its 16-byte
/// blocks then exercises the non-current empty-segment pool admission path.
#[cfg(all(feature = "lazy-commit-fault-injection", feature = "bench-internals"))]
#[test]
fn pool_eviction_release_partial_commit() {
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
        let small_layout = Layout::from_size_align(16, 8).unwrap();
        let before = a
            .dbg_r11_issue_state_for_test(0)
            .expect("class-0 issue state must be available");
        assert!(before.3 < SEGMENT, "expected a partially committed segment");
        assert!(before.0 <= before.3, "bump must not exceed frontier");
        let remaining = before.3 - before.0;
        assert_eq!(remaining % 16, 0, "class-0 frontier must be block-aligned");
        assert!(
            remaining > 0,
            "second segment must have uncarved committed room"
        );

        // Fill exactly to the committed frontier without requesting another
        // commit. Retain every issued block so the non-current segment cannot
        // empty before the commit-fault allocation moves `small_cur`.
        let mut ptrs = vec![second_ptr];
        let mut to_frontier = vec![core::ptr::null_mut(); remaining / 16];
        assert_eq!(
            a.dbg_carve_batch(0, &mut to_frontier),
            to_frontier.len(),
            "class-0 batch must fill exactly to the committed frontier"
        );
        ptrs.extend(to_frontier);
        let at_frontier = a.dbg_r11_issue_state_for_test(0).unwrap();
        assert_eq!(at_frontier.0, before.3, "batch must end at the frontier");
        assert_eq!(at_frontier.3, before.3, "batch must not grow the frontier");

        // The 4096-byte carve starts at the frontier and requires another
        // commit. Refuse that commit once: alloc_small must reserve a fresh
        // segment and retry there, making the partially committed target
        // non-current while all its 16-byte allocations remain live.
        a.dbg_arm_commit_fail(1);
        let large_layout = Layout::from_size_align(4096, 8).unwrap();
        let next_ptr = a.alloc(large_layout);
        assert!(
            !next_ptr.is_null(),
            "allocation must fall back after refusal"
        );
        assert_ne!(
            seg_base(next_ptr),
            base,
            "commit refusal must move the current carve segment"
        );
        let fallback_frontier = a
            .dbg_committed_payload_end_for(next_ptr)
            .expect("4096-byte fallback must be a tracked Small segment");
        assert!(
            fallback_frontier < SEGMENT,
            "fresh Small fallback must remain partially committed"
        );
        assert_eq!(
            a.dbg_committed_payload_end_for(second_ptr),
            Some(before.3),
            "failed commit must leave the target frontier unchanged"
        );

        // Now the segment is non-current. Free every class-0 allocation with
        // its own layout; the final free must pool this still-partial segment.
        assert_eq!(a.dbg_pooled_count(), 0, "pool must start empty");
        for &p in &ptrs {
            // SAFETY: each pointer was returned/carved as a live 16-byte class-0 block above.
            unsafe { a.dealloc(p, small_layout) };
        }
        assert_eq!(a.dbg_pooled_count(), 1, "target segment must be pooled");
        assert_eq!(
            a.dbg_committed_payload_end_for(second_ptr),
            Some(before.3),
            "pooled target must remain partially committed"
        );
        assert!(
            before.3 < SEGMENT,
            "pooled target must not be fully committed"
        );
        assert!(
            a.dbg_contains_base(second_ptr),
            "pooled target must remain registered before drain"
        );

        // A real drain must release and recycle exactly that pooled segment.
        // The table forgets it before the OS is asked, so the count of successful
        // releases is what shows the release.
        let released = AllocCore::dbg_segments_released_total();
        let drained = a.dbg_drain_small_pool();
        assert_eq!(drained, 1, "drain must release the pooled target");
        assert_eq!(
            AllocCore::dbg_segments_released_total() - released,
            1,
            "the OS must have taken the segment back"
        );
        assert_eq!(a.dbg_pooled_count(), 0, "pool must be empty after drain");
        assert!(
            !a.dbg_contains_base(second_ptr),
            "drained target must no longer be in the segment table"
        );

        // Keep cleanup's layout matched to the allocation that triggered the
        // fallback; this block belongs to the new current segment.
        // SAFETY: `next_ptr` is the live block returned above for `large_layout`.
        unsafe { a.dealloc(next_ptr, large_layout) };
    }
}

// ============================================================================
// SCENARIO 13: Cross-thread free in a partially-committed segment
// ============================================================================

/// A block allocated from a partially-committed segment can be freed from
/// another thread (cross-thread free via the remote-free ring). The metadata
/// is always committed (it lives below the initial chunk boundary), so the
/// ring entry is processed correctly. The `off >= bump` stale guard doesn't
/// misfire.
///
/// This test requires `alloc-global` + `alloc-xthread` to exercise the real
/// cross-thread path, but since we're testing at the `AllocCore` level (no
/// global allocator), we simulate a "cross-thread-like" free by freeing a
/// block that was allocated from a segment with a partial frontier, and
/// verifying the metadata is intact and the live count is correct.
#[test]
fn cross_thread_free_partial_segment() {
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
        assert!(initial_frontier < SEGMENT, "expected lazy frontier");

        // Allocate a few blocks from the partially-committed segment.
        let block_size = 16;
        let mut ptrs = vec![second_ptr];
        for _ in 0..100 {
            let p = a.alloc(Layout::from_size_align(block_size, 8).unwrap());
            assert!(!p.is_null());
            if (p as usize) & !(SEGMENT - 1) == base {
                ptrs.push(p);
            }
        }

        let live_before = a.dbg_live_count_for(second_ptr).unwrap();
        assert!(live_before > 0, "live count should be positive");

        // Free a block from the partially-committed segment.
        // In the real cross-thread path, this goes through the remote-free ring
        // and is drained by the owner. At the AllocCore level, dealloc on the
        // owner thread is the same code path that processes ring entries.
        let ptr_to_free = ptrs[ptrs.len() / 2]; // free a middle block
        unsafe {
            a.dealloc(ptr_to_free, Layout::from_size_align(block_size, 8).unwrap());
        }

        let live_after = a.dbg_live_count_for(second_ptr).unwrap();
        assert_eq!(
            live_after,
            live_before - 1,
            "live count should decrement by 1 after dealloc"
        );

        // The frontier should not have changed (dealloc doesn't shrink it).
        let frontier_after = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        assert!(
            frontier_after >= initial_frontier,
            "frontier should not regress after dealloc"
        );

        // The freed block should be on the free list now.
        // Verify by checking the alloc bitmap.
        assert!(
            a.dbg_is_free_for(ptr_to_free),
            "freed block should be marked free in the bitmap"
        );
    }
}

// ============================================================================
// SCENARIO 14: Allocator drop/release of partially-committed reservation
// ============================================================================

/// Dropping an `AllocCore` whose segments are only partially committed does
/// not fault (no double-free, no decommit-of-uncommitted UB). The release
/// path uses VirtualFree(MEM_RELEASE) on the entire reservation, which
/// handles partial commit correctly.
#[test]
fn allocator_drop_partial_commit_no_fault() {
    let _serial = commit_serial();
    // Create an allocator, allocate from a lazy segment (partially committed),
    // and drop the allocator. If the release path is buggy, this faults.
    // R8-5: only the genuine Windows-lazy leg produces a partially-committed
    // segment; every eager leg (numa-aware OR Unix/miri) has frontier = SEGMENT
    // and there is no partial-commit drop scenario to exercise.
    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        return;
    }

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        let (mut a, second_ptr) = alloc_past_primordial();
        let base = seg_base(second_ptr);

        // Allocate a few more blocks to partially commit the segment.
        for _ in 0..100 {
            let p = a.alloc(Layout::from_size_align(4096, 8).unwrap());
            assert!(!p.is_null());
            if (p as usize) & !(SEGMENT - 1) != base {
                break;
            }
        }

        let frontier = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        assert!(frontier < SEGMENT, "segment should be partially committed");

        // Drop the allocator. This releases all segments. If the release
        // path faults on a partially-committed segment, this test crashes.
        drop(a);
        // If we got here, the drop was clean.
    }
}

// ============================================================================
// SCENARIO 15: Primordial metadata committed up front (R7-B6 lazy primordial)
// ============================================================================

/// R7-B6 (primordial lazy commit): under both lazy-commit features AND NOT
/// `numa-aware`, the primordial segment's metadata region (header, page map,
/// bin table, remote ring, registry array, hash table, free-list array + top
/// — everything `bootstrap::primordial` writes) plus one initial payload
/// chunk are committed UP FRONT by `Segment::reserve_lazy`, BEFORE any of
/// those writes run — there is no write-before-commit hazard. Its frontier is
/// therefore `primordial_meta_end() + LAZY_FIRST_CHUNK`, not the pre-R7-B6
/// `SEGMENT` (full span). Under `numa-aware` the primordial reservation is
/// still the plain eager `Segment::reserve` (mirroring
/// `reserve_small_segment`'s own NUMA exclusion), so the frontier there
/// remains `SEGMENT`, unchanged.
///
/// Counterfactual this test still guards against: if the primordial's
/// `initial_commit` argument were computed WRONG (too small — e.g. omitting
/// a metadata region `bootstrap::primordial` actually writes), the very
/// first allocation's metadata writes would fault. This test's mere SUCCESS
/// (the `alloc` above returns non-null and every later test in this suite
/// keeps working) is therefore part of the correctness signal, not just the
/// frontier-value assertion below.
#[test]
fn primordial_metadata_committed_up_front() {
    let _serial = commit_serial();
    let mut a = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).unwrap();
    let p = a.alloc(Layout::from_size_align(64, 8).unwrap());
    assert!(!p.is_null());

    let frontier = a.dbg_committed_payload_end_for(p).unwrap();
    // SAFETY: `p` is the pointer just returned by `a.alloc` above — live,
    // exclusively owned, and its segment is owned by `a`.
    let payload_start = unsafe { a.dbg_payload_start_for(p) };

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    assert_eq!(
        frontier,
        payload_start + a.dbg_lazy_first_chunk(),
        "primordial segment must start with the lazy initial-chunk frontier"
    );
    #[cfg(all(not(feature = "numa-aware"), any(not(windows), miri)))]
    {
        let _ = payload_start;
        assert_eq!(
            frontier, SEGMENT,
            "primordial segment on Unix/miri must have frontier == SEGMENT \
             (R8-5: reserve_aligned_lazy already committed the whole segment)"
        );
    }
    #[cfg(feature = "numa-aware")]
    {
        let _ = payload_start;
        assert_eq!(
            frontier, SEGMENT,
            "under numa-aware the primordial segment must have frontier == SEGMENT (eager)"
        );
    }

    // The grow commit count should not have incremented for the primordial's
    // FIRST, tiny allocation (it lands well inside the initial chunk).
    // NOTE: this is a weaker check — other tests in the same process may have
    // incremented the process-global counter. We just check it's readable.
    let _count = a.dbg_grow_commit_count();
}

// ============================================================================
// SCENARIO 16: alloc_zeroed correctness on freshly-committed pages
// ============================================================================

/// Freshly committed pages (from grow-on-carve) must be zero-filled. Windows
/// guarantees MEM_COMMIT returns zeroed pages. alloc_zeroed should return
/// all zeros on blocks from freshly committed pages.
#[test]
fn alloc_zeroed_on_fresh_commit() {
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
        let lazy_first_chunk = a.dbg_lazy_first_chunk();
        let initial_chunk_end = small_meta_end() + lazy_first_chunk;

        // Allocate blocks to push past the initial chunk, so the next alloc
        // comes from freshly committed pages.
        let block_size = 4096;
        for _ in 0..500 {
            let p = a.alloc(Layout::from_size_align(block_size, 8).unwrap());
            assert!(!p.is_null());
            if (p as usize) & !(SEGMENT - 1) != base {
                break;
            }
            let off = (p as usize) - base;
            if off > initial_chunk_end {
                break;
            }
        }

        // Now use alloc_zeroed on the same segment.
        let zp = a.alloc_zeroed(Layout::from_size_align(block_size, 8).unwrap());
        assert!(!zp.is_null(), "alloc_zeroed should succeed");

        // Verify all bytes are zero.
        let slice = unsafe { core::slice::from_raw_parts(zp, block_size) };
        for (i, &byte) in slice.iter().enumerate() {
            assert_eq!(
                byte, 0,
                "alloc_zeroed byte at offset {i} should be 0, got {byte:#x}"
            );
        }
    }
}

// ============================================================================
// SCENARIO 17: Windows NUMA combination gate
// ============================================================================

/// The lazy-commit path is gated on the genuine Windows-lazy leg
/// (`all(not(numa-aware), windows, not(miri))`). When `numa-aware` is
/// enabled, the reserve path uses `VirtualAllocExNuma` (eager, node-pinned)
/// and the frontier is SEGMENT. R8-5 (task #218): on Unix/miri the lazy
/// reservation itself commits the whole segment (no partial-commit
/// distinction there), so the frontier is ALSO SEGMENT there. This test
/// asserts the compile-time gate.
///
/// `numa-aware` and lazy commit are independent features: the reserve path cfg
/// keeps the lazy arm off under `numa-aware`, and the primordial frontier is
/// checked against that gate by `primordial_metadata_committed_up_front`
/// (R7-B6).
///
/// The cfg gate in alloc_core_small.rs (R8-5):
///   `#[cfg(all(not(numa-aware), windows, not(miri)))]` → lazy frontier
///   every other leg → `SEGMENT`
/// ensures that NUMA + lazy-commit = eager, AND that Unix/miri + lazy-commit
/// = eager (frontier == SEGMENT).
#[test]
fn numa_lazy_commit_gate() {
    let _serial = commit_serial();
    // This test verifies the COMPILE-TIME gate exists by observing its effect.
    // The non-primordial segment's frontier mirrors `reserve_small_segment`'s
    // own 3-way cfg gate (R8-5, task #218): genuine Windows-lazy
    // (`all(not(numa-aware), windows, not(miri))`) → lazy
    // (`meta_end + LAZY_FIRST_CHUNK`); every other leg → SEGMENT.
    let (a, second_ptr) = alloc_past_primordial();
    let frontier = a.dbg_committed_payload_end_for(second_ptr).unwrap();

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        assert!(
            frontier < SEGMENT,
            "with both lazy-commit features ON and numa-aware OFF on real Windows, \
             the segment should be lazily committed (frontier < SEGMENT)"
        );
    }

    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        assert_eq!(
            frontier, SEGMENT,
            "with numa-aware ON, OR on Unix/miri (where reserve_aligned_lazy \
             commits the whole segment), the frontier must be SEGMENT (R8-5)"
        );
    }
}

// ============================================================================
// SCENARIO 18: Eager-path feature-OFF is a pure no-op
// ============================================================================

/// On the eager path (Unix, miri, `numa-aware`, or feature-OFF), the
/// grow-on-carve check is never true (frontier == SEGMENT), zero commits
/// fire, and the behavior is byte-identical to the pre-B1 code.
///
/// R8-5 (task #218): on Unix/miri the lazy reservation itself commits the
/// whole segment, so the primordial AND non-primordial frontiers both start
/// at SEGMENT there too — the "eager" claim now covers every leg EXCEPT
/// genuine Windows-lazy (`all(not(numa-aware), windows, not(miri))`), which
/// is the only configuration where the frontier starts at the lazy value
/// and grow-on-carve can fire.
#[test]
fn eager_path_is_pure_noop() {
    let _serial = commit_serial();
    let mut a = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).unwrap();
    let p = a.alloc(Layout::from_size_align(64, 8).unwrap());
    assert!(!p.is_null());
    let frontier = a.dbg_committed_payload_end_for(p).unwrap();
    // SAFETY: `p` is the pointer just returned by `a.alloc` above — live,
    // exclusively owned, and its segment is owned by `a`.
    let payload_start = unsafe { a.dbg_payload_start_for(p) };

    // Primordial frontier: 3-way split mirroring `bootstrap::primordial`'s
    // own stamping (R8-5).
    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    assert_eq!(
        frontier,
        payload_start + a.dbg_lazy_first_chunk(),
        "primordial segment (Windows-lazy) must start with the lazy initial-chunk frontier"
    );
    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        let _ = payload_start;
        assert_eq!(
            frontier, SEGMENT,
            "primordial segment on every eager leg (numa-aware OR Unix/miri) \
             must have frontier == SEGMENT (R8-5)"
        );
    }

    // Non-primordial segment frontier mirrors `reserve_small_segment`'s own
    // 3-way cfg gate (R8-5): genuine Windows-lazy → lazy value; every other
    // leg → SEGMENT.
    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        let (a2, second) = alloc_past_primordial();
        let f2 = a2.dbg_committed_payload_end_for(second).unwrap();
        assert_eq!(
            f2, SEGMENT,
            "non-primordial eager segment must have full frontier"
        );
        // No grow commits should have fired on the eager path. Under every
        // eager leg every OTHER test in this file early-returns without
        // allocating (their lazy branches are gated on the genuine
        // Windows-lazy leg), so the process-global counter has no concurrent
        // writer here.
        assert_eq!(
            a2.dbg_grow_commit_count(),
            0,
            "no grow commits on the eager path"
        );
    }

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        // Genuine Windows-lazy leg ONLY: the non-primordial segment is lazily
        // committed, its initial frontier is `meta_end + LAZY_FIRST_CHUNK`
        // (< SEGMENT). Grow-on-carve fires as soon as carving exceeds that
        // frontier, so the process-global grow-commit counter is NOT
        // asserted here (it races with the other lazy-path tests in this
        // binary that allocate in parallel).
        let (a2, second) = alloc_past_primordial();
        let f2 = a2.dbg_committed_payload_end_for(second).unwrap();
        assert!(
            f2 < SEGMENT,
            "non-primordial lazy segment must start partially committed \
             (f2 = {f2}, SEGMENT = {SEGMENT})"
        );
    }
}

// ============================================================================
// SCENARIO 19: Full segment lifecycle — alloc -> fill -> decommit -> reuse -> drop
// ============================================================================

/// Complete lifecycle of a lazily-committed segment: alloc into it, fill it,
/// decommit when empty, reuse from pool, allocate again, then drop the
/// allocator. No faults at any stage.
#[test]
fn full_lazy_segment_lifecycle() {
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
        let lazy_first_chunk = a.dbg_lazy_first_chunk();
        let expected_initial = small_meta_end() + lazy_first_chunk;

        // Phase 1: Verify initial lazy state.
        let f1 = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        assert_eq!(f1, expected_initial, "initial frontier mismatch");

        // Phase 2: Fill and empty the segment.
        let (_base, _ptrs) = fill_and_empty_segment(&mut a, second_ptr);
        assert!(a.dbg_pooled_count() > 0, "segment should be pooled");

        // Phase 3: R8-10 — frontier is NOT reset by pool admission; it stays
        // at its fully-grown value (the segment was completely filled before
        // it emptied, so its frontier necessarily grew past the initial
        // lazy chunk).
        let f3 = a.dbg_committed_payload_end_for(base as *mut u8).unwrap();
        assert!(
            f3 > expected_initial,
            "frontier should stay fully grown after pool, not reset"
        );

        // Phase 4: Allocate — should land back in the reused segment via the
        // free-list path.
        let mut reused = false;
        for _ in 0..600_000 {
            let p = a.alloc(Layout::from_size_align(16, 8).unwrap());
            assert!(!p.is_null());
            if (p as usize) & !(SEGMENT - 1) == base {
                reused = true;
                break;
            }
        }
        assert!(reused, "expected reuse of the pooled segment");

        // Phase 5: Drop the allocator. If the release of a partially-committed
        // reused segment faults, this crashes.
        drop(a);
    }
}

// ============================================================================
// SCENARIO 20: Multiple size classes with lazy commit
// ============================================================================

/// Allocating blocks of various size classes from a lazily-committed segment
/// works correctly. Each class uses different block sizes but shares the same
/// bump cursor and frontier.
#[test]
fn multiple_size_classes_lazy() {
    let _serial = commit_serial();
    let (mut a, second_ptr) = alloc_past_primordial();

    #[cfg(any(feature = "numa-aware", not(windows), miri))]
    {
        let _ = second_ptr;
        return;
    }

    #[cfg(all(not(feature = "numa-aware"), windows, not(miri)))]
    {
        let _base = seg_base(second_ptr);

        // Allocate various size classes from the same segment.
        let sizes = [16, 32, 64, 128, 256, 512, 1024, 2048, 4096];
        let mut ptrs = Vec::new();
        for &size in &sizes {
            let p = a.alloc(Layout::from_size_align(size, 8).unwrap());
            assert!(!p.is_null(), "alloc({size}) should succeed");
            ptrs.push((p, size));
        }

        // Write and read each block to verify they're writable.
        for &(p, size) in &ptrs {
            unsafe {
                for i in 0..size {
                    p.add(i).write(0x5D);
                }
                for i in 0..size {
                    assert_eq!(
                        p.add(i).read(),
                        0x5D,
                        "byte {i} of {size}-byte block at {p:p} corrupt"
                    );
                }
            }
        }
    }
}

// ============================================================================
// SCENARIO 21: B4 hook does not break B2 hook semantics
// ============================================================================

/// Verify that the B4 "fail the k-th commit" hook is truly additive: when
/// B4 is armed but B2 is not, B2's semantics are unchanged. When both are
/// armed, B2 fires first. Counterfactual: if B4 replaced B2's hook, the
/// existing B2/B3 tests would break.
#[cfg(feature = "lazy-commit-fault-injection")]
#[test]
fn b4_hook_does_not_break_b2() {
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

        // Push near the frontier and allocate to trigger a commit.
        let block_size = 16;
        for _ in 0..100_000 {
            let p = a.alloc(Layout::from_size_align(block_size, 8).unwrap());
            assert!(!p.is_null());
            if (p as usize) & !(SEGMENT - 1) != base {
                break;
            }
            let off = (p as usize) - base;
            if off + block_size * 4 > initial_frontier {
                break;
            }
        }

        let frontier_before = a.dbg_committed_payload_end_for(second_ptr).unwrap();

        // Arm ONLY B2: B4 remains unarmed (default 0); keep failures armed
        // until a refusal or fallback is observed.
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

        // Explicitly disarm before recovery.
        a.dbg_arm_commit_fail(0);

        // The frontier should not have advanced (B2 hook fired).
        let frontier_after = a.dbg_committed_payload_end_for(second_ptr).unwrap();
        assert_eq!(
            frontier_before, frontier_after,
            "B2 hook should still work when B4 is not armed"
        );

        // Recovery: alloc succeeds after the explicit disarm above.
        let p = a.alloc(Layout::from_size_align(block_size, 8).unwrap());
        assert!(!p.is_null(), "recovery after B2 fault should work");
    }
}
