//! F7 (task #25) — the HARDENED Large-segment kind guard on the OWN-THREAD
//! magazine free path (`HeapCore::dealloc_own_thread_with_base`).
//!
//! ## The hole this guards
//!
//! The own-thread fastbin free path keys entirely off the *layout*: if
//! `SizeClasses::class_for(layout)` returns `Some(c)`, it proceeds straight to
//! the magazine / bitmap M2 oracles WITHOUT ever consulting the segment's
//! `kind`. If a caller frees a pointer that actually lives in a LARGE segment
//! but passes a SMALL layout (a `GlobalAlloc`-contract violation — the real UB
//! is on the caller side), the oracles read the "bitmap"/magazine state out of
//! the bytes of the Large allocation's PAYLOAD. Those bytes can read as
//! "not-in-magazine, not-free" → the block is pushed into the small magazine
//! and a later small alloc hands out an address INSIDE the still-live Large
//! allocation → silent aliasing / double-issue.
//!
//! The substrate path (`AllocCore::dealloc`) routes by segment `kind` FIRST and
//! so degrades to a clean no-op on the same violation. The `hardened` feature
//! restores that symmetry on the magazine path: a `kind_at(base) == Large`
//! check before the oracles turns the mismatched free into a detected no-op.
//!
//! ## Counterfactual (RED without the guard)
//!
//! Comment out the `#[cfg(feature = "hardened")]` Large-kind block in
//! `heap_core/free/dealloc_own_base.rs::dealloc_own_thread_with_base` and re-run under
//! `--features "production hardened"`: `large_ptr_small_layout_free_is_noop`
//! goes RED — the Large payload address is pushed into the small magazine and
//! re-issued by a later small alloc, appearing as a duplicate / an address
//! inside the live Large block. Restoring the guard → GREEN.
//!
//! Gated to `hardened` (which pulls `fastbin`): only that build compiles the
//! guard and the magazine path it defends.
//!
//! ## R22-12 (task #363): `HARDENED_LARGE_NOOP_COUNT` as a stronger oracle
//!
//! Every test below that drives one of these two no-op branches now ALSO
//! asserts that `HeapCore::dbg_hardened_large_noop_count()` advances by
//! exactly 1 across the hazardous free — in addition to (not replacing) the
//! existing `dbg_segment_registered_for` membership check.
//! `dbg_segment_registered_for(x)` == true proves "the segment was not
//! actually freed"; it does NOT prove the defensive
//! no-op branch is what caused that (a segment could stay registered for an
//! unrelated reason if the guard code were deleted entirely and some OTHER
//! path happened not to touch it). The counter proves the no-op branch
//! itself actually executed. Under `!alloc-stats` the counter always reads
//! 0 (the increment is gated), so the delta assertions below are themselves
//! gated to `alloc-stats` — run with `--features "hardened medium-classes
//! alloc-stats"` to exercise them.

#![cfg(all(
    all(feature = "hardened", feature = "alloc-global", feature = "fastbin"),
    feature = "internals"
))]

use std::alloc::Layout;
use std::collections::HashSet;
use std::sync::atomic::{AtomicBool, Ordering};

use sefer_alloc::registry::{bootstrap, HeapCore, HeapRegistry};

static SERIAL: AtomicBool = AtomicBool::new(false);

struct SerialGuard;
impl SerialGuard {
    fn acquire() -> Self {
        while SERIAL
            .compare_exchange(false, true, Ordering::Acquire, Ordering::Relaxed)
            .is_err()
        {
            std::hint::spin_loop();
        }
        SerialGuard
    }
}
impl Drop for SerialGuard {
    fn drop(&mut self) {
        SERIAL.store(false, Ordering::Release);
    }
}

/// Free a LARGE allocation via a SMALL layout on the OWN thread. The hardened
/// Large-kind guard must make it a no-op: the Large payload address must NOT be
/// pushed into the small magazine and re-issued, and the live Large block must
/// stay intact (no aliasing).
#[test]
fn large_ptr_small_layout_free_is_noop() {
    let _g = SerialGuard::acquire();
    let _ = bootstrap::ensure();

    let mut lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("HeapRegistry::claim returned None");
    let heap = lease.core();

    // 2 MiB, align 8 (< SEGMENT) — unambiguously routed to the dedicated
    // Large-segment path (class_for → None) in every feature combination
    // (including `medium-classes`, which raises SMALL_MAX to 1 MiB), yet
    // owned by THIS heap so the own-thread routing (`contains_base`) reaches
    // the magazine free body.
    const LARGE_SIZE: usize = 2 * 1024 * 1024;
    let large_layout = Layout::from_size_align(LARGE_SIZE, 8).unwrap();
    // A small layout whose `class_for` is `Some(c)` — the mismatched size the
    // buggy caller uses to free the Large pointer.
    //
    // Size 64 (block_size 64) is chosen deliberately so this test ISOLATES the
    // F7 Large-kind guard from the sibling interior-pointer guard: the Large
    // payload starts at compile-time allocator `PAGE` (currently 4096), and
    // `PAGE` is `align_up(SegmentHeader, PAGE)` for this align-8 layout. This
    // is NOT OS page alignment. `PAGE` is a whole multiple of the 64 B block
    // size, so the interior-pointer guard's `off % block_size == 0` check
    // PASSES the pointer through — only the F7 kind check stops it. (A block
    // size not dividing PAGE, such as 48, would be caught by that guard first,
    // making this test vacuous for F7.)
    let small_layout = Layout::from_size_align(64, 8).unwrap();

    let large = heap.alloc(large_layout);
    assert!(!large.is_null(), "large alloc returned null");
    // Fill the payload so the oracles, if they (wrongly) ran, would read our
    // pattern out of the payload bytes rather than incidental zeros.
    unsafe { std::ptr::write_bytes(large, 0xCC, LARGE_SIZE) };

    // R22-12 (task #363): snapshot the shared no-op counter BEFORE the
    // hazardous free, so the assertion below is a DELTA (robust to whatever
    // this counter already read from earlier activity in this process/test
    // binary), not an absolute value.
    #[cfg(feature = "alloc-stats")]
    let noop_before = HeapCore::dbg_hardened_large_noop_count();

    // The hazardous own-thread free of the Large pointer with a SMALL layout —
    // must be a NO-OP under the hardened Large-kind guard.
    // SAFETY: `large` is a live Large allocation of this heap; the mismatched
    // layout is the deliberate caller-misuse scenario under test.
    unsafe { heap.dealloc(large, small_layout) };

    // R22-12 (task #363): the no-op counter must have advanced by EXACTLY 1 —
    // proof the defensive no-op branch itself actually ran, not just that the
    // segment happens to still be registered (see this file's module doc for
    // why this is a strictly stronger oracle than the
    // `dbg_segment_registered_for` membership probe alone).
    #[cfg(feature = "alloc-stats")]
    assert_eq!(
        HeapCore::dbg_hardened_large_noop_count(),
        noop_before + 1,
        "HARDENED_LARGE_NOOP_COUNT did not advance by exactly 1 across the \
         mismatched small-layout free — the defensive no-op branch did not \
         fire as expected"
    );

    // The Large payload must be untouched (the free must not have mutated it).
    unsafe {
        assert_eq!(
            large.read(),
            0xCC,
            "Large payload mutated by the mismatched small-layout free"
        );
    }

    // R19-1 (task #337): the payload-byte read above is a non-conclusive
    // UAF-read (freed memory typically still shows stale bytes immediately
    // after release). The REAL "was this segment actually freed" signal is
    // `dbg_segment_registered_for`: it is true iff the segment is still
    // registered in this heap's `SegmentTable`. A defensive no-op MUST
    // leave it registered.
    assert!(
        heap.dbg_segment_registered_for(large),
        "F7 GUARD BROKEN: the mismatched small-layout free actually \
         unregistered/freed the Large segment — it must be a detected no-op"
    );

    // Cold-storm of small allocations: none may alias any byte of the live
    // Large block. If the guard were missing, the Large payload address would
    // have entered the small magazine and been re-issued here.
    const N: usize = 8192;
    let large_lo = large as usize;
    let large_hi = large_lo + LARGE_SIZE;
    let mut issued: Vec<*mut u8> = Vec::with_capacity(N);
    for _ in 0..N {
        let p = heap.alloc(small_layout);
        assert!(!p.is_null(), "cold-storm small alloc returned null");
        let a = p as usize;
        assert!(
            !(large_lo..large_hi).contains(&a),
            "LARGE-KIND GUARD BROKEN: a small alloc was handed an address \
             inside the live Large block — the mismatched free aliased it"
        );
        issued.push(p);
    }
    // Distinctness: no small pointer may repeat (a Large payload re-issue would
    // still be distinct from small blocks, but a general double-issue would
    // surface here as a duplicate).
    let distinct: HashSet<usize> = issued.iter().map(|&p| p as usize).collect();
    assert_eq!(
        distinct.len(),
        issued.len(),
        "DUPLICATE small pointer during the cold-storm"
    );

    // R19-1 (task #337): re-confirm liveness AFTER the cold-storm too — a
    // deferred/lazy free triggered by the storm must not have reclaimed it.
    assert!(
        heap.dbg_segment_registered_for(large),
        "F7 GUARD BROKEN: the Large segment was unregistered/freed sometime \
         during the cold-storm — the mismatched free must be a permanent no-op"
    );

    // The Large block is still ours to free legitimately — heap stays sound.
    assert_eq!(
        unsafe { large.read() },
        0xCC,
        "Large payload corrupted by the cold-storm"
    );
    // SAFETY: `large` is still live and owned by this heap; layout matches.
    unsafe { heap.dealloc(large, large_layout) };
    // SAFETY: each `p` is a live small allocation of this heap.
    for &p in &issued {
        unsafe { heap.dealloc(p, small_layout) };
    }

    // Drop of the lease recycles the slot (LIVE -> FREE, Release).
    drop(lease);
}

// ─────────────────────────────────────────────────────────────────────────
// R19-1 (task #337) — branch (A) coverage.
//
// The tests below exercise branch (A) (the promotion-reachable path),
// gated by a RUNTIME check on `HeapCore::dbg_promotion_compiled()` (R22-9,
// task #360) rather than a hand-written `#[cfg(...)]` mirroring
// `heap_core/free/dealloc.rs`'s `medium_promotion_reachable!` predicate. Originally
// (R19-1/R22-5) these were `#[cfg]`-gated, which meant the test functions
// did not even COMPILE under a feature set where the predicate is false
// (e.g. `--all-features`, where `numa-aware` + `exact-span-large` are both
// on) — the exact CI-coverage gap R22-1/task #352 and review flagged: a
// compile-only regression in these functions could go undetected by any CI
// job that never builds the true-predicate feature combination. Now the
// functions always compile (under whatever base `#![cfg(...)]` this file
// already requires — `hardened`, `alloc-global`, `fastbin`) and each starts
// with `if !HeapCore::dbg_promotion_compiled() { return; }`: under
// `--features "hardened medium-classes"` (predicate true — `exact-span-large`
// is off) the body actually runs; under any config where the predicate is
// false (e.g. bare `--features "hardened"`, or `--all-features`) the test
// runs and trivially passes via the early return instead of being absent
// from the compiled test binary.
// ─────────────────────────────────────────────────────────────────────────

/// R19-1 (task #337), branch (A) sub-scenario (a): a LEGITIMATE promoted-and-
/// grown Large block freed with its MATCHING layout MUST actually free the
/// segment (proves the consistency-check gate does not break the
/// correctness-required path). The promoted block's dealloc layout classifies
/// "small" under `medium-classes` (300 KiB < 1 MiB SMALL_MAX) even though it
/// lives in a Large segment, so this is exactly the case branch (A) exists to
/// route to `self.core.dealloc`.
#[test]
fn promoted_large_matching_free_actually_frees() {
    if !HeapCore::dbg_promotion_compiled() {
        return;
    }

    let _g = SerialGuard::acquire();
    let _ = bootstrap::ensure();

    let mut lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("HeapRegistry::claim returned None");
    let heap = lease.core();

    // Start below the promotion threshold (256 KiB) so the initial alloc is a
    // medium-classified block in a Small segment.
    let medium_layout = Layout::from_size_align(128 * 1024, 8).unwrap();
    // Grow past the threshold (>= 256 KiB) but still under `medium-classes`'
    // SMALL_MAX (1 MiB) so the post-promotion dealloc layout classifies
    // "small" — exercising branch (A)'s "classify-small but live-in-Large"
    // routing.
    const NEW_SIZE: usize = 300 * 1024;

    let medium = heap.alloc(medium_layout);
    assert!(!medium.is_null(), "medium alloc returned null");

    // Growing realloc fires `try_promote_to_large`: allocates a fresh Large
    // segment stamped with `large_size == NEW_SIZE`, copies, frees the old
    // medium block, returns the new Large pointer.
    // SAFETY: `medium` is a live allocation of this heap with `medium_layout`.
    let promoted = unsafe { heap.realloc(medium, medium_layout, NEW_SIZE) };
    assert!(!promoted.is_null(), "promoting realloc returned null");
    assert_ne!(
        promoted, medium,
        "promotion must move the block to a new Large segment"
    );

    let promoted_layout = Layout::from_size_align(NEW_SIZE, 8).unwrap();

    // BEFORE the free: the promoted segment is live and registered.
    assert!(
        heap.dbg_segment_registered_for(promoted),
        "promoted Large segment must be registered before the free"
    );

    // The legitimate matching-layout free — under `hardened` + the fix, the
    // `large_layout_consistent` check passes (large_size == NEW_SIZE) so it
    // reaches `self.core.dealloc`'s Large branch and ACTUALLY frees/
    // unregisters the segment.
    // SAFETY: `promoted` is a live Large allocation of this heap; layout
    // matches (NEW_SIZE, align 8).
    unsafe { heap.dealloc(promoted, promoted_layout) };

    // AFTER the free: the segment really was unregistered. This is the real
    // "was it freed" signal (not a payload-byte read). A no-op here would be a
    // correctness BUG (the promoted block would leak its segment).
    assert!(
        !heap.dbg_segment_registered_for(promoted),
        "promoted Large segment was NOT freed by the matching-layout free — \
         the consistency gate must NOT turn a legitimate free into a no-op"
    );

    // Drop of the lease recycles the slot (LIVE -> FREE, Release).
    drop(lease);
}

/// R19-1 (task #337), branch (A) sub-scenario (b): an ILLEGITIMATE free of a
/// genuine Large pointer (never promoted) with a fabricated small layout MUST
/// be a detected no-op under `hardened` — the actual bug this task fixes.
/// Before the fix, branch (A) unconditionally called `self.core.dealloc`,
/// which freed/unregistered the segment; this test goes RED. After the fix,
/// the `large_layout_consistent` check fails (64 B != 2 MiB) and the free
/// degrades to the same defensive no-op branch (B) uses.
#[test]
fn large_ptr_small_layout_free_is_noop_branch_a() {
    if !HeapCore::dbg_promotion_compiled() {
        return;
    }

    let _g = SerialGuard::acquire();
    let _ = bootstrap::ensure();

    let mut lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("HeapRegistry::claim returned None");
    let heap = lease.core();

    // 2 MiB, align 8: unambiguously Large (> 1 MiB SMALL_MAX under
    // `medium-classes`), so it was NEVER promoted — a genuine Large block.
    const LARGE_SIZE: usize = 2 * 1024 * 1024;
    let large_layout = Layout::from_size_align(LARGE_SIZE, 8).unwrap();
    // A small layout (64 B) whose `class_for` is `Some(c)` — the fabricated
    // mismatched layout the buggy caller uses. 64 B keeps the payload offset
    // page-multiple so the sibling interior-pointer guard does not catch it
    // first (same isolation rationale as the existing branch-B test).
    let small_layout = Layout::from_size_align(64, 8).unwrap();

    let large = heap.alloc(large_layout);
    assert!(!large.is_null(), "large alloc returned null");
    unsafe { std::ptr::write_bytes(large, 0xCC, LARGE_SIZE) };

    // Confirm live before the hazardous free.
    assert!(
        heap.dbg_segment_registered_for(large),
        "Large segment must be registered before the free"
    );

    // R22-12 (task #363): snapshot the shared no-op counter BEFORE the
    // hazardous free (delta assertion — see the module doc).
    #[cfg(feature = "alloc-stats")]
    let noop_before = HeapCore::dbg_hardened_large_noop_count();

    // The ILLEGITIMATE own-thread free of the Large pointer with a SMALL
    // layout — under `hardened` + branch (A) this MUST be a detected no-op,
    // NOT a real free (the bug being fixed).
    // SAFETY: `large` is a live Large allocation of this heap; the mismatched
    // layout is the deliberate caller-misuse scenario under test.
    unsafe { heap.dealloc(large, small_layout) };

    // R22-12 (task #363): the no-op counter must have advanced by EXACTLY 1
    // — proof branch (A)'s mismatch case itself fired, not just that the
    // segment happens to still be registered.
    #[cfg(feature = "alloc-stats")]
    assert_eq!(
        HeapCore::dbg_hardened_large_noop_count(),
        noop_before + 1,
        "HARDENED_LARGE_NOOP_COUNT did not advance by exactly 1 across \
         branch (A)'s mismatched small-layout free — the defensive no-op \
         branch did not fire as expected"
    );

    // The REAL oracle (R19-1): the segment must STILL be registered. Before
    // the fix it was unregistered — branch (A) had actually freed it via
    // `self.core.dealloc` (the Large arm unconditionally `unregister`s).
    assert!(
        heap.dbg_segment_registered_for(large),
        "BRANCH (A) BUG: the mismatched small-layout free actually \
         unregistered/freed the Large segment — under `hardened` it must be \
         a detected no-op (task #337)"
    );

    // Cold-storm of small allocations: none may alias the live Large block,
    // and the Large segment must stay registered throughout.
    const N: usize = 8192;
    let large_lo = large as usize;
    let large_hi = large_lo + LARGE_SIZE;
    let mut issued: Vec<*mut u8> = Vec::with_capacity(N);
    for _ in 0..N {
        let p = heap.alloc(small_layout);
        assert!(!p.is_null(), "cold-storm small alloc returned null");
        let a = p as usize;
        assert!(
            !(large_lo..large_hi).contains(&a),
            "LARGE-KIND GUARD BROKEN: a small alloc was handed an address \
             inside the live Large block — the mismatched free aliased it"
        );
        issued.push(p);
    }
    let distinct: HashSet<usize> = issued.iter().map(|&p| p as usize).collect();
    assert_eq!(
        distinct.len(),
        issued.len(),
        "DUPLICATE small pointer during the cold-storm"
    );
    // Re-confirm liveness after the storm.
    assert!(
        heap.dbg_segment_registered_for(large),
        "Large segment was unregistered/freed during the cold-storm — the \
         mismatched free must be a permanent no-op"
    );

    // The Large block is still ours to free legitimately — heap stays sound.
    // SAFETY: `large` is live and owned by this heap; layout matches.
    unsafe { heap.dealloc(large, large_layout) };
    assert!(
        !heap.dbg_segment_registered_for(large),
        "Large segment must be unregistered after the legitimate matching free"
    );
    // SAFETY: each `p` is a live small allocation of this heap.
    for &p in &issued {
        unsafe { heap.dealloc(p, small_layout) };
    }

    // Drop of the lease recycles the slot (LIVE -> FREE, Release).
    drop(lease);
}

/// R22-5 (task #356), branch (A) sub-scenario (c): a promoted Large block
/// freed with the SAME size but a DIFFERENT align than it was allocated with
/// must be a detected no-op — `large_layout_consistent` now checks
/// `layout.align()` against `SegmentHeader::large_align_at(base)` in
/// addition to size, closing the gap where a fabricated free with the right
/// size but wrong align previously passed branch (A)'s consistency gate
/// (`SegmentHeader::large_align_at` did not exist before this task; the
/// check compared size only). `try_promote_to_large`
/// (`heap_core/free/realloc.rs:540`) preserves the ORIGINAL layout's align
/// (`self.core.alloc_large(new_size, old_layout.align())`), so the promoted
/// segment's `large_align` is exactly the align the block was allocated
/// with — a free carrying the SAME size but a DIFFERENT align is,
/// unambiguously, not the layout this block was allocated with.
///
/// Counterfactual: before this task, `large_layout_consistent` compared only
/// `layout.size().max(MIN_BLOCK)` against `large_size_at(base)` — the align
/// mismatch below would NOT have been detected, `self.core.dealloc` would
/// have run, and `dbg_segment_registered_for` would read false (segment
/// actually freed) instead of the still-registered membership this test
/// asserts.
#[test]
fn promoted_large_same_size_wrong_align_free_is_noop_branch_a() {
    if !HeapCore::dbg_promotion_compiled() {
        return;
    }

    let _g = SerialGuard::acquire();
    let _ = bootstrap::ensure();

    let mut lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("HeapRegistry::claim returned None");
    let heap = lease.core();

    // Same shape as `promoted_large_matching_free_actually_frees`: start
    // below the promotion threshold (256 KiB) so the initial alloc lands in
    // a Small segment, align 8.
    let medium_layout = Layout::from_size_align(128 * 1024, 8).unwrap();
    // Grow past the threshold (>= 256 KiB) but still under `medium-classes`'
    // SMALL_MAX (1 MiB) so the post-promotion dealloc layout classifies
    // "small" — exercising branch (A)'s "classify-small but live-in-Large"
    // routing, same as the sibling test.
    const NEW_SIZE: usize = 300 * 1024;

    let medium = heap.alloc(medium_layout);
    assert!(!medium.is_null(), "medium alloc returned null");

    // Growing realloc fires `try_promote_to_large`, preserving the ORIGINAL
    // layout's align (8) — `self.core.alloc_large(new_size,
    // old_layout.align())`.
    // SAFETY: `medium` is a live allocation of this heap with `medium_layout`.
    let promoted = unsafe { heap.realloc(medium, medium_layout, NEW_SIZE) };
    assert!(!promoted.is_null(), "promoting realloc returned null");
    assert_ne!(
        promoted, medium,
        "promotion must move the block to a new Large segment"
    );

    // Fabricated free: SAME size (NEW_SIZE) as the real occupant, but a
    // DIFFERENT align (64 instead of 8) — a `GlobalAlloc` contract violation
    // this task's align check must now catch.
    let wrong_align_layout = Layout::from_size_align(NEW_SIZE, 64).unwrap();

    assert!(
        heap.dbg_segment_registered_for(promoted),
        "promoted Large segment must be registered before the free"
    );

    // R22-12 (task #363): snapshot the shared no-op counter BEFORE the
    // hazardous free (delta assertion — see the module doc).
    #[cfg(feature = "alloc-stats")]
    let noop_before = HeapCore::dbg_hardened_large_noop_count();

    // SAFETY: `promoted` is a live Large allocation of this heap; the
    // wrong-align layout is the deliberate caller-misuse scenario under test.
    unsafe { heap.dealloc(promoted, wrong_align_layout) };

    // R22-12 (task #363): the no-op counter must have advanced by EXACTLY 1
    // — proof branch (A)'s mismatch case (this time via the align check,
    // not the size check) itself fired.
    #[cfg(feature = "alloc-stats")]
    assert_eq!(
        HeapCore::dbg_hardened_large_noop_count(),
        noop_before + 1,
        "HARDENED_LARGE_NOOP_COUNT did not advance by exactly 1 across the \
         same-size-wrong-align free — the defensive no-op branch did not \
         fire as expected"
    );

    // The REAL oracle: the segment must STILL be registered — a same-size-
    // wrong-align free must be a detected no-op, not a real free.
    assert!(
        heap.dbg_segment_registered_for(promoted),
        "R22-5 ALIGN CHECK BROKEN: a same-size-but-wrong-align free of a \
         promoted Large segment actually unregistered/freed it — \
         `large_layout_consistent` must reject on align mismatch too"
    );

    // The block is still ours to free legitimately with its REAL layout
    // (align 8) — heap stays sound.
    let real_layout = Layout::from_size_align(NEW_SIZE, 8).unwrap();
    // SAFETY: `promoted` is still live and owned by this heap; layout matches.
    unsafe { heap.dealloc(promoted, real_layout) };
    assert!(
        !heap.dbg_segment_registered_for(promoted),
        "promoted Large segment must be unregistered after the legitimate \
         matching-layout free"
    );

    // Drop of the lease recycles the slot (LIVE -> FREE, Release).
    drop(lease);
}
