//! Task #406 commit-miss oracle children (`commit_miss_free_before_bump`,
//! `commit_miss_no_free_two_failures`), split out of
//! `tests/p419_carve_outer_rescue_retry.rs` via a `#[path]`-included module
//! so the parent integration test target stays under the 1000-line
//! structure cap (same pattern as `p419_carve_sidecar_prepare_retry`).
//!
//! The CI-sentinel marker printlns (`P419_ORR_OK mode=...`) stay at their
//! DIRECT test-target sites: the parent's `run_child` dispatch calls these
//! `pub(super)` bodies, asserts the returned completion flag (the CI-sentinel
//! resolver needs a live assert before each marker) and then prints the mode
//! marker itself, so the harness-observed stdout is unchanged. The bodies
//! below are the oracle logic (final marker println removed and a `true`
//! completion flag returned after every in-body assert passed; everything
//! else VERBATIM). `use super::*` reaches the parent's private imports, root
//! constants and the `b4_obs` observer module (pure-move support shim);
//! crate-level cfg (`carve-first`, `internals`) is inherited from the
//! parent file's inner attributes and the per-item gates below are carried
//! unchanged.

use super::*;

/// Task #406 — REAL free-before-bump commit-miss oracle (positive control).
///
/// With known remote-freed small blocks parked in ingress and a ONE-SHOT
/// grow-commit failure armed, the next refill-miss must classify Stage-0
/// `PreparedCommitMiss`, count exactly ONE rescue_fallback (the Stage-0
/// fall-through), ZERO rollbacks, ZERO issues and ZERO blocks, and the
/// fallback legacy refill must then serve the whole batch from the FREE
/// DRAIN — the allocation yields one of the known remote-freed addresses
/// (free-before-bump: the fallback never re-attempts the failed bump
/// carve, so no second commit, no rollback, no loop). The stock is set to
/// EXACTLY ONE want (16 = FREE_PARK_CAP), so the single miss fallback
/// refills by draining the ENTIRE known set: the hit serves the batch's
/// first slot and the 15 subsequent magazine pops consume the remaining 15
/// known addresses; afterwards no stock remains and later allocations may
/// fresh-carve.
///
/// PLATFORM / COMMIT-FAILURE LEG: gated `windows`, NOT `numa-aware`, NOT
/// `miri`; the fault hook injects failures ONLY into the lazy backend's
/// `commit_pages` growth path, never the eager `try_recommit` path.
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    feature = "internals",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
pub(super) fn child_commit_miss_free_before_bump() -> bool {
    use sefer_alloc_core::alloc_core::size_classes::SizeClasses;

    let alloc = Arc::new(SeferAlloc::with_sefer_config(
        SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(true),
    ));
    let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let large_layout = Layout::from_size_align(LARGE_SIZE, 1 << 16).unwrap();
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();

    // Bind with a live Large allocation (settles the carve_first readback).
    let large = unsafe { alloc.alloc(large_layout) };
    assert!(!large.is_null(), "cold-bind Large allocation must succeed");
    assert_eq!(SeferAlloc::dbg_carve_first_readback(), Some(true));

    // Build known remote-freed stock: EXACTLY ONE full refill want of the
    // small class (FREE_PARK_CAP = 16 blocks, the 16-block magazine cap),
    // freed from a REMOTE thread so the
    // blocks publish into the sidecar ingress the legacy refill's
    // discovery consumes — the free-before-bump stock. No small
    // allocation runs between the frees and the armed window, so the
    // ingress is still pending when the armed refill fires.
    const REMOTE_FREED: usize = 16; // exactly one want: FREE_PARK_CAP / 16-block magazine cap
    let mut stock = Vec::new();
    for _ in 0..REMOTE_FREED {
        let p = unsafe { alloc.alloc(layout) };
        assert!(!p.is_null());
        stock.push(p);
    }
    let freed: Vec<(SendPtr, Layout)> = stock.iter().map(|&p| (SendPtr(p), layout)).collect();
    {
        let remote = Arc::clone(&alloc);
        let (tx, rx) = mpsc::channel::<(SendPtr, Layout)>();
        let (ack_tx, ack_rx) = mpsc::channel::<()>();
        std::thread::spawn(move || {
            while let Ok((p, l)) = rx.recv() {
                // SAFETY: freeing through the same face that allocated,
                // with exactly the allocating layout; remote thread →
                // sidecar ingress.
                unsafe { remote.dealloc(p.0, l) };
            }
            ack_tx.send(()).expect("ack");
        });
        for f in freed {
            tx.send(f).expect("send pointer");
        }
        drop(tx);
        ack_rx.recv().expect("free ack");
    }
    let known_freed: Vec<usize> = stock.iter().map(|&p| p.addr()).collect();
    // `stock` pointers are now owned by the allocator (freed remotely);
    // only their ADDRESSES are compared below — never dereferenced.

    // Arm exactly ONE grow-commit failure: the next Stage-0 carve that
    // crosses the committed frontier fails AFTER its prepare.
    {
        use sefer_alloc::AllocCore;
        let arm_core =
            AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("arming core");
        arm_core.dbg_arm_commit_fail(1);
    }

    // Allocate until the commit-miss fallback event surfaces: the served
    // block must be one of the known remote-freed addresses, with the
    // exact counter deltas 1/0/0/1/0 (attempts / issues / blocks /
    // rescue_fallbacks / rollbacks) attributable to that single refill
    // (deltas are taken against the snapshot immediately before each
    // allocation).
    let mut hit = false;
    // Every block served BEFORE the qualifying event is live-owned and must
    // be freed once at cleanup (stock addresses that return early are
    // re-owned by the caller too).
    let mut served_pre_hit: Vec<(*mut u8, Layout)> = Vec::new();
    // Observer snapshot: the hook injection count is the EVENT
    // discriminator. `rescue_fallbacks` alone cannot distinguish the
    // qualifying PreparedCommitMiss from a natural Stage-0 CapacityMiss
    // fall-through — BOTH count the same r counter — but only a
    // PreparedCommitMiss injects a commit-failure hook hit.
    // s1 refill events, snapshotted immediately AFTER the qualifying
    // operation: the fallback IS expected to raise it (the tagged legacy
    // refill runs), so the assertion is no further growth on follow-ups.
    let mut s1_after_hit = 0u64;
    for i in 0..FLOOD_CAP {
        let (a_prev, i_prev, b_prev, r_prev, rb_prev, _c) = SeferAlloc::dbg_carve_first_counters();
        let hook_prev = aligned_vmem::fault_injection::dbg_commit_failure_count();
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(layout) };
        assert!(
            !p.is_null(),
            "commit_miss_free_before_bump: allocation {i} returned null — the fallback must serve from the free drain, never roll back"
        );
        let (a1, i1, b1, r1, rb1, _c) = SeferAlloc::dbg_carve_first_counters();
        let hook_delta = aligned_vmem::fault_injection::dbg_commit_failure_count() - hook_prev;
        if hook_delta == 0 {
            // NOT the armed event: either an ordinary serve or a natural
            // Stage-0 CapacityMiss fall-through (an r-delta op counts the
            // SAME rescue_fallback counter as the qualifying event but
            // injects NOTHING). Skipped, never asserted. The returned
            // address is live-owned either way — track it, and retire it
            // from the expected set if it is a known stock address.
            served_pre_hit.push((p, layout));
            continue;
        }
        // The qualifying event: the ONE armed hook injection identifies the
        // PreparedCommitMiss op. Assert its exact shape for THIS single
        // refill.
        assert_eq!(
            hook_delta, 1,
            "commit_miss_free_before_bump: the qualifying op must inject EXACTLY ONE hook commit failure (PreparedCommitMiss), got {hook_delta}"
        );
        assert_eq!(
            r1 - r_prev,
            1,
            "the commit-miss op must count exactly ONE rescue_fallback (the Stage-0 fall-through)"
        );
        assert_eq!(
            a1 - a_prev,
            1,
            "exactly ONE carve-first attempt must be counted for the commit-miss refill"
        );
        assert_eq!(
            i1 - i_prev,
            0,
            "a Stage-0 commit miss must count ZERO issues"
        );
        assert_eq!(
            b1 - b_prev,
            0,
            "a Stage-0 commit miss must count ZERO blocks-before-first-discovery"
        );
        assert_eq!(
            rb1 - rb_prev,
            0,
            "the free-before-bump fallback must NOT roll back"
        );
        // The event op's candidate-refill PRE-OP snapshot (recorded at
        // Stage-0 entry of exactly that refill; read consumed here).
        let pre = b4_obs::carve_state(class_idx);
        b4_obs::assert_faultable_preconditions(
            pre,
            "commit_miss_free_before_bump: the faultable candidate",
        );
        assert!(
            known_freed.contains(&p.addr()),
            "the commit-miss fallback must serve one of the known remote-freed addresses (free-before-bump), got {p:?}"
        );
        // Snapshot s1 refill events immediately AFTER the successful legacy
        // fallback operation: the tagged legacy refill legitimately raises
        // the counter, so growth here is EXPECTED — the oracle is that
        // follow-up magazine pops add nothing further (asserted below).
        s1_after_hit = sefer_alloc::registry::heap_core::HeapCore::dbg_s1_refill_events();
        hit = true;
        served_pre_hit.push((p, layout));
        break;
    }
    assert!(
        hit,
        "commit_miss_free_before_bump: no Stage-0 commit-miss fallback observed after arming"
    );

    // Task #406 FULL-WANT oracle: the fallback refill's WHOLE want (one
    // full refill batch) drained from the known free set. The hit block is
    // the batch's first served slot; the rest of the batch is parked in the
    // magazine, so the immediately following serves must be the remaining
    // known remote-freed addresses — and NO unknown (fresh-carve) address
    // may appear before EVERY known freed address has been served: the
    // ordinary free-before-bump drain (free lists + ingress discovery
    // before any bump carve) must cover the full want, refills included,
    // while freed stock remains.
    let mut unserved: std::collections::HashSet<usize> = known_freed.iter().copied().collect();
    // Any known stock address already served before the qualifying event is
    // retired here: it was re-owned and is freed via `served_pre_hit`.
    for &(p, _) in &served_pre_hit {
        let a = p.addr();
        if known_freed.contains(&a) {
            assert!(
                unserved.remove(&a),
                "a known stock address was served twice before the qualifying event: {p:?}"
            );
        }
    }
    let mut served_after_hit: Vec<*mut u8> = Vec::new();
    let mut guard = 0usize;
    while !unserved.is_empty() {
        // Post-hit magazine pops must consume parked slots WITHOUT any
        // legacy substrate refill: the s1 counter was snapshotted AFTER the
        // successful legacy fallback refill (which legitimately raised it),
        // and each follow-up pop must add NOTHING further.
        let s1_pre_pop = sefer_alloc::registry::heap_core::HeapCore::dbg_s1_refill_events();
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(layout) };
        assert_eq!(
            sefer_alloc::registry::heap_core::HeapCore::dbg_s1_refill_events(),
            s1_pre_pop,
            "post-hit magazine pop must NOT run a legacy substrate refill (s1 refill event counter must stay put)"
        );
        assert!(!p.is_null(), "post-hit drain allocation failed");
        let a = p.addr();
        assert!(
            known_freed.contains(&a),
            "while known remote-freed stock remains, no fresh-carve address may be served (free-before-bump must cover the whole want); got {p:?}"
        );
        assert!(
            unserved.remove(&a),
            "each known freed address must be served exactly once; {p:?} repeated or unexpected"
        );
        served_after_hit.push(p);
        guard += 1;
        assert!(
            guard < 100_000,
            "the known freed set was never fully drained"
        );
    }

    assert_eq!(
        unserved.len(),
        0,
        "all {REMOTE_FREED} known remote-freed addresses must be drained"
    );
    // The s1 refill-event counter snapshotted immediately AFTER the
    // successful legacy fallback refill must show NO further growth across
    // every follow-up magazine pop above (each pop was also asserted
    // individually) — the batch was served parked, not re-refilled.
    assert_eq!(
        sefer_alloc::registry::heap_core::HeapCore::dbg_s1_refill_events(),
        s1_after_hit,
        "follow-up magazine pops after the fallback refill must not grow the s1 refill-event counter"
    );

    // No loop: the one-shot hook is discharged, so further allocations
    // succeed with no additional rollback.
    let rb_after = SeferAlloc::dbg_carve_first_counters().4;
    for _ in 0..64 {
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(layout) };
        assert!(!p.is_null());
        served_after_hit.push(p);
    }
    assert_eq!(
        SeferAlloc::dbg_carve_first_counters().4,
        rb_after,
        "no rollback may appear after the successful fallback refill (no loop)"
    );

    // SAFETY: every drained block is a live allocation of exactly `layout`.
    for &p in &served_after_hit {
        unsafe { alloc.dealloc(p, layout) };
    }
    // SAFETY: every pre-hit block is a live allocation of exactly `layout`.
    for &(p, l) in &served_pre_hit {
        unsafe { alloc.dealloc(p, l) };
    }
    // SAFETY: `large` is a live allocation of exactly `large_layout`.
    unsafe { alloc.dealloc(large, large_layout) };
    true
}

/// Task #406 — negative control: NO freed stock + TWO armed grow-commit
/// failures. Shape: Stage-0 `PreparedCommitMiss` → exactly ONE tail
/// transition (ONE rescue_fallback) → the legacy tail runs its UNCHANGED
/// free-before-bump order — the bounded Large drain, then the tagged free
/// drain/scan, which finds NOTHING (no free of this class exists) — and
/// then re-attempts the bump carve, whose grow commit consumes the SECOND
/// armed failure → `ResourceFailure` (the room-present stop the tagged
/// loop labels `ResourceFailure`, NOT `PreparedCommitMiss`) → its existing
/// `ResourceFailure` arm is the final stop/rollback (`note_rollback` →
/// null).
/// The fault countdown is process-wide, so exactly these two armed failures
/// fire. Exactly ONE null; after discharge the next allocation succeeds and
/// NO further rollback appears (final rollback, null, no loop).
///
/// PLATFORM / COMMIT-FAILURE LEG: gated `windows`, NOT `numa-aware`, NOT
/// `miri`; the fault hook injects failures ONLY into the lazy backend's
/// `commit_pages` growth path, never the eager `try_recommit` path.
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    feature = "internals",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
pub(super) fn child_commit_miss_no_free_two_failures() -> bool {
    let alloc = Arc::new(SeferAlloc::with_sefer_config(
        SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(true),
    ));
    let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let large_layout = Layout::from_size_align(LARGE_SIZE, 1 << 16).unwrap();

    let large = unsafe { alloc.alloc(large_layout) };
    assert!(!large.is_null());
    assert_eq!(SeferAlloc::dbg_carve_first_readback(), Some(true));

    // NO free of the small class anywhere in this child: the free lists
    // and ingress stay empty, so the legacy tail after the Stage-0 commit
    // miss can only re-attempt the bump carve.
    let mut held = Vec::new();
    let mut flood = Vec::new();
    for i in 0..FLOOD_CAP {
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(layout) };
        assert!(!p.is_null(), "flood {i} failed");
        flood.push(p);
    }

    // Arm TWO grow-commit failures: one for the Stage-0 carve, one for the
    // legacy tail's re-attempt at the same bump.
    {
        use sefer_alloc::AllocCore;
        let arm_core =
            AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("arming core");
        arm_core.dbg_arm_commit_fail(2);
    }

    // Loop until the single null, then recovery. Deltas are attributed
    // per-refill via the immediately-preceding snapshot. The hook
    // injection count is also pinned: EXACTLY the TWO armed failures must
    // fire (Stage-0 PreparedCommitMiss + the tagged re-attempt), never one
    // and never a third.
    let hook0 = aligned_vmem::fault_injection::dbg_commit_failure_count();
    let mut saw_null = false;
    let mut recovered = false;
    let mut tail_transitions = 0u64;
    let mut rollbacks = 0u64;
    for i in 0..2 * FLOOD_CAP {
        let (_a_prev, _i_prev, _b_prev, r_prev, rb_prev, _c) =
            SeferAlloc::dbg_carve_first_counters();
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(layout) };
        let (_a1, _i, _b, r1, rb1, _c) = SeferAlloc::dbg_carve_first_counters();
        if p.is_null() {
            assert!(!saw_null, "exactly ONE null is allowed — no loop");
            saw_null = true;
            tail_transitions += r1 - r_prev;
            rollbacks += rb1 - rb_prev;
            assert_eq!(
                tail_transitions, 1,
                "the null must follow exactly ONE Stage-0 fallback / tail transition"
            );
            assert_eq!(
                rollbacks, 1,
                "the null must come from exactly ONE final rollback"
            );
            assert_eq!(
                aligned_vmem::fault_injection::dbg_commit_failure_count() - hook0,
                2,
                "the null must consume EXACTLY the TWO armed hook commit failures (Stage-0 PreparedCommitMiss + tagged re-attempt), distinguishing it from a CapacityMiss (0 injections) or a partial discharge"
            );
            continue;
        }
        if saw_null {
            recovered = true;
            held.push(p);
            let (_a, _i2, _b2, _r2, rb2, _c2) = SeferAlloc::dbg_carve_first_counters();
            assert_eq!(
                rb2, rb1,
                "no rollback may follow the recovery allocation (no loop)"
            );
            break;
        }
        flood.push(p);
        let _ = i;
    }
    assert!(
        saw_null,
        "the two armed grow-commit failures must surface as one null"
    );
    assert!(
        recovered,
        "allocation must recover once the hook discharges"
    );

    // SAFETY: every held/flooded block is a live allocation of exactly
    // `layout`; the large block of exactly `large_layout`. Freed once.
    for &p in &held {
        unsafe { alloc.dealloc(p, layout) };
    }
    for &p in &flood {
        unsafe { alloc.dealloc(p, layout) };
    }
    unsafe { alloc.dealloc(large, large_layout) };
    true
}
