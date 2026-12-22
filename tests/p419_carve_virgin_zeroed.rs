#![cfg(feature = "carve-first")]
#![cfg(feature = "virgin-zero-skip")]
#![cfg(feature = "bench-internals")]
//! Task #388 / P419 §1 — virgin masks and `alloc_zeroed` dirty reuse through
//! the carve-first Stage-0 probe.
//!
//! P419 §1 invariants pinned here:
//!
//! - Fresh carve monotonic virgin slots: on a fresh (payload_virgin)
//!   segment, a `Served(n)` probe sets exactly bits `0..n` in the caller's
//!   virgin mask (R2-15: the mask is CLEARED by the probe before any early
//!   return; only virgin slots below the served prefix may be set).
//! - CapacityMiss is clean: a probe that misses on capacity leaves the mask
//!   at 0 — a mutant that sets mask bits on a failed carve (or fails to
//!   clear a reused mask) is caught. The same holds for a
//!   `PreparedCommitMiss` (task #406): a grow-commit failure after the room
//!   check mutates NO issued state — no block issue state, no `out` slot,
//!   no caller virgin mask, no committed-frontier or bump/live/head/class-code
//!   change — and must leave the mask at 0. Under
//!   `small-segment-lazy-commit` the conservative segment `decommitted`
//!   flag may nevertheless clear (`true → false`) before the failing
//!   `commit_pages` (the caller's fallback to the ordinary refill is safe
//!   with no rollback), so "mutates nothing" is NOT claimed universally.
//! - Magazine slot virgin-mask handling: `alloc_zeroed` may skip the zero
//!   pass only for genuinely virgin carved blocks and MUST zero every
//!   reused (free-list-served) block. Dirty-reuse counterfactual: carve a
//!   block, write a nonzero pattern through it, free it, then
//!   `alloc_zeroed` the same class — the returned block must be ALL zero.
//!   A mutant that trusts the mask for a reused block leaks the stale
//!   pattern (information disclosure) and fails the full-buffer readback.
//!
//! SEAM NOTE: `CarveFirstOutcome` / `StateByte` / `SizeClasses` are named
//! through `sefer_alloc_core` (direct dependency enabled by `alloc-core`,
//! implied by `carve-first`) because the root shim does not forward them;
//! no source is widened.
//!
//! Under Miri the mask is never claimed virgin (`cfg!(not(miri))` in the
//! probe), so the fresh-carve mask assertion accepts 0 on the miri leg
//! while the dirty-reuse zeroing assertion holds on every leg.
//!
//! The final test exercises the SAME dirty-reuse zeroing discipline through
//! the process-global MAG path (`SeferAlloc` itself, not the standalone
//! `AllocCore`): refill-driven magazine carving must zero every reused
//! block it serves to `alloc_zeroed`, never just the standalone core.
//! That test additionally requires the public shim (`alloc-global`, which
//! `carve-first` implies).

use std::alloc::Layout;

use sefer_alloc_core::alloc_core::size_classes::SizeClasses;
use sefer_alloc_core::alloc_core::state_byte::StateByte;
use sefer_alloc_core::alloc_core::AllocCore;
use sefer_alloc_core::alloc_core::CarveFirstOutcome;

const CLASS_SIZE: usize = 4096;
const CLASS_ALIGN: usize = 8;

/// One Stage-0 probe with a caller-owned virgin mask; returns the outcome,
/// the served pointers, and the mask the probe left behind.
fn probe_virgin(
    core: &mut AllocCore,
    class_idx: usize,
    len: usize,
) -> (CarveFirstOutcome, Vec<*mut u8>, u16) {
    let mut out = vec![core::ptr::null_mut(); len];
    let mut mask: u16 = u16::MAX; // deliberately poisoned: the probe must clear it
                                  // SAFETY: the test's LIVE arm of the attempt's `# Safety` contract:
                                  // `out` is fresh unwritten scratch, `class_idx` is a valid class index,
                                  // and every served slot is handed straight to the test as a unique live
                                  // LIVE-issued block (freed exactly once with the exact class layout).
    let outcome = unsafe {
        core.carve_first_magazine_attempt(class_idx, &mut out, StateByte::LIVE, Some(&mut mask))
    };
    let n = match outcome {
        CarveFirstOutcome::Served(n) => n,
        _ => 0,
    };
    (outcome, out[..n].to_vec(), mask)
}

/// Low `n` bits of the u16 virgin mask; saturates at `u16::MAX` because the
/// mask is only 16 bits wide — a probe whose served prefix fills the mask
/// leaves `u16::MAX`, and `(1 << n) - 1` must never be computed for n >= 16.
fn low_bits(n: usize) -> u16 {
    let width = n.min(u16::BITS as usize);
    if width == u16::BITS as usize {
        u16::MAX
    } else {
        ((1u32 << width) - 1) as u16
    }
}

fn block_layout(class_idx: usize) -> Layout {
    Layout::from_size_align(SizeClasses::block_size(class_idx), CLASS_ALIGN).unwrap()
}

/// Read EVERY byte of `[ptr, ptr+len)`; returns the offset of the first
/// nonzero byte, or `None` if all zero (full-buffer check, not a spot check).
fn first_nonzero(ptr: *mut u8, len: usize) -> Option<usize> {
    // SAFETY: live exclusive block of at least `len` bytes.
    let bytes = unsafe { core::slice::from_raw_parts(ptr, len) };
    bytes.iter().position(|&b| b != 0)
}

#[test]
fn virgin_mask_marks_only_the_served_fresh_prefix() {
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let mut core = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("standalone primordial reservation");

    // Fresh segment: the served run is monotonically virgin, so exactly the
    // low `n` bits are set (under Miri the mask stays 0 by contract).
    let (outcome, served, mask) = probe_virgin(&mut core, class_idx, 12);
    assert_eq!(outcome, CarveFirstOutcome::Served(12));
    assert_eq!(served.len(), 12);
    if cfg!(miri) {
        assert_eq!(mask, 0, "miri never claims virgin slots");
    } else {
        assert_eq!(
            mask,
            low_bits(12),
            "a Served(12) probe on a virgin segment must set exactly bits 0..12 (and clear poison)"
        );
    }

    // A partial short success (n=3) marks only its own three bits.
    let (outcome, served3, mask3) = probe_virgin(&mut core, class_idx, 3);
    assert_eq!(outcome, CarveFirstOutcome::Served(3));
    if !cfg!(miri) {
        assert_eq!(mask3, low_bits(3));
    } else {
        assert_eq!(mask3, 0);
    }
    let layout = block_layout(class_idx);
    // SAFETY: all served blocks are live LIVE-issued, freed exactly once.
    for &p in &served {
        unsafe { core.dealloc(p, layout) };
    }
    for &p in &served3 {
        unsafe { core.dealloc(p, layout) };
    }
}

#[test]
fn capacity_miss_leaves_virgin_mask_zero() {
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let mut core = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("standalone primordial reservation");

    // Drive the current segment to a clean capacity miss, carrying a fresh
    // mask on every probe: the failing probe must leave the mask at 0.
    let mut pinned = Vec::new();
    let mut miss_mask = None;
    for _ in 0..8192 {
        // At most 16 slots per probe: the u16 virgin mask cannot represent a
        // longer served run (the attempt fatals beyond `u16::BITS`), and
        // repeated 16-slot probes still reach the capacity miss.
        let (outcome, got, mask) = probe_virgin(&mut core, class_idx, 16);
        match outcome {
            CarveFirstOutcome::Served(_) => pinned.extend(got),
            CarveFirstOutcome::CapacityMiss => {
                miss_mask = Some(mask);
                break;
            }
            CarveFirstOutcome::PreparedCommitMiss | CarveFirstOutcome::ResourceFailure => {
                panic!("unexpected commit/prepare failure on an unarmed carve")
            }
        }
    }
    assert_eq!(
        miss_mask,
        Some(0),
        "a clean capacity miss must clear the virgin mask (R2-15) — no bits below a nonexistent prefix"
    );

    let layout = block_layout(class_idx);
    // SAFETY: live LIVE-issued blocks, freed exactly once.
    for &p in &pinned {
        unsafe { core.dealloc(p, layout) };
    }
}

#[test]
fn alloc_zeroed_zeroes_reused_dirty_blocks() {
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let mut core = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("standalone primordial reservation");
    let layout = block_layout(class_idx);
    let len = layout.size();

    // 1. Carve a genuinely virgin block via the Stage-0 probe (LIVE issue).
    let (outcome, served, _mask) = probe_virgin(&mut core, class_idx, 1);
    assert_eq!(outcome, CarveFirstOutcome::Served(1));
    let virgin = served[0];

    // 2. Dirty it with a distinctive nonzero pattern, then free it: from now
    //    on it is a REUSED block, never virgin again (bump-carve monotonicity
    //    is per-block; the freed block re-enters via the free list).
    // SAFETY: `virgin` is a live exclusive block of exactly `len` bytes.
    unsafe {
        for i in 0..len {
            virgin.add(i).write(0x7B);
        }
    }
    // SAFETY: live LIVE-issued block with exactly this layout.
    unsafe { core.dealloc(virgin, layout) };

    // 3. alloc_zeroed the same class: the first re-served block must be the
    //    dirty one (free-before-bump OFF-path discipline at the scalar level)
    //    and MUST be explicitly zeroed — the zero-skip is allowed only for
    //    freshly carved runs, never for free-list reuse.
    let z = core.alloc_zeroed(layout);
    assert_eq!(
        z, virgin,
        "the reused (dirty) block must be re-served first"
    );
    assert_eq!(
        first_nonzero(z, len),
        None,
        "alloc_zeroed on a REUSED block must zero every byte: a stale pattern here is an information-disclosure bug"
    );

    // 4. And a freshly carved alloc_zeroed block is (trivially) zero too —
    //    virgin blocks on a fresh segment were never served before.
    let z2 = core.alloc_zeroed(layout);
    assert!(!z2.is_null());
    assert_ne!(z2, z);
    assert_eq!(first_nonzero(z2, len), None);

    // SAFETY: live blocks of exactly `layout`, freed once each.
    unsafe { core.dealloc(z, layout) };
    unsafe { core.dealloc(z2, layout) };
}

/// The MAG path counterpart of `alloc_zeroed_zeroes_reused_dirty_blocks`:
/// the same dirty-reuse counterfactual driven through the process-global
/// `SeferAlloc` (refill-driven magazine carving), not the standalone core.
/// The zero-skip must only trust virgin masks on the MAG path too — a
/// mutant that zeroes only in `AllocCore::alloc_zeroed` fails here.
#[cfg(all(feature = "alloc-global", feature = "bench-internals"))]
#[test]
fn sefer_alloc_zeroed_zeroes_reused_dirty_blocks_mag_path() {
    use sefer_alloc::{SeferAlloc, SeferConfig};
    use std::alloc::GlobalAlloc;

    let alloc = SeferAlloc::with_sefer_config(
        SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(true),
    );

    let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let len = layout.size();

    // 0. FIRST allocation on this allocator/thread: a genuinely virgin
    //    alloc_zeroed block (may legitimately skip the zero pass) — this must
    //    precede any same-heap allocation that would dirty virgin state.
    //    The allocation is also the COLD BIND: `SeferAlloc::with_sefer_config`
    //    is a `const fn` constructor (src/global/sefer_alloc/core.rs:357) that
    //    publishes NOTHING; the process readback is settled only by the
    //    winning initializer inside the fallback chain during this allocation
    //    (crates/core/sefer-registry/src/fallback/fallback_carve.rs:28-47,
    //    `with_heap_config_carve`, reached from the bind path). Asserting the readback
    //    BEFORE any allocation would observe the unset sentinel `None`.
    let virgin = unsafe { alloc.alloc_zeroed(layout) };
    assert!(!virgin.is_null(), "MAG-path alloc_zeroed must succeed");
    assert_eq!(
        SeferAlloc::dbg_carve_first_readback(),
        Some(true),
        "carve_first(true) must settle the process readback via the real cold bind (the constructor alone does not publish)"
    );

    // 0b. Snapshot the process-global carve-first counters AFTER the cold
    //    bind: the whole MAG oracle below (the dirty-reuse zeroing and the
    //    refill-traffic deltas) is then attributable to traffic this test
    //    itself drove.
    let (a0, i0, b0, _r0, _rb0, _c0) = SeferAlloc::dbg_carve_first_counters();

    // 2. Dirty it, then free it: it is now a REUSED block.
    // SAFETY: live exclusive block of exactly `len` bytes.
    unsafe {
        for i in 0..len {
            virgin.add(i).write(0x7B);
        }
    }
    // SAFETY: live block with exactly this layout.
    unsafe { alloc.dealloc(virgin, layout) };

    // 3. Re-alloc_zeroed through the global allocator: whatever block the
    //    MAG path serves must be ALL zero (the served block must be the
    //    dirty one first, and it must be explicitly zeroed).
    let z = unsafe { alloc.alloc_zeroed(layout) };
    assert!(!z.is_null());
    assert_eq!(
        z, virgin,
        "the reused (dirty) block must be re-served first through the MAG path"
    );
    assert_eq!(
        first_nonzero(z, len),
        None,
        "MAG-path alloc_zeroed on a REUSED block must zero every byte: a stale pattern here is an information-disclosure bug"
    );
    // SAFETY: live block with exactly this layout.
    unsafe { alloc.dealloc(z, layout) };

    // 4. Prove the OPTED-IN carve-first MAG refill path was actually selected
    //    during refill-miss traffic: the attempt diagnostic must increment
    //    (the flag was consulted), the issue diagnostic must increment
    //    (refill-carved blocks were issued), and the
    //    blocks-before-first-discovery diagnostic must increment (the issued
    //    blocks were counted in the pre-discovery carve arm) — all three as
    //    UNCONDITIONAL positive deltas against the pre-traffic snapshot, so
    //    the block oracle cannot be skipped by a baseline coincidence.
    let mut keep = Vec::new();
    for k in 0..4096u64 {
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(layout) };
        assert!(!p.is_null(), "refill traffic allocation {k} must succeed");
        keep.push((p, layout));
    }
    // SAFETY: freed exactly once with the same layout.
    for &(p, l) in &keep {
        unsafe { alloc.dealloc(p, l) };
    }
    let (a1, i1, b1, _r1, _rb1, _c1) = SeferAlloc::dbg_carve_first_counters();
    assert!(
        a1 > a0,
        "refill-miss traffic must consult the settled carve_first flag (attempt delta)"
    );
    assert!(
        i1 > i0,
        "refill-miss traffic must issue carve-first-refilled blocks (issue delta)"
    );
    assert!(
        b1 > b0,
        "refill-miss traffic must count carve-first-issued blocks BEFORE first discovery (blocks-before-first-discovery delta); a capacity-miss-only window would leave this oracle skipped, so the issue and block deltas together pin the Served arm"
    );
}

/// TEST-ONLY observer helpers for the commit-miss child body below (same gates).
#[cfg(all(
    feature = "alloc-global",
    feature = "internals",
    feature = "lazy-commit-fault-injection",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
mod b4_obs {
    /// Small-segment capacity (`os::SEGMENT`).
    pub(super) const SEGMENT_BYTES: usize = 1 << 22;
    /// The 1024 B child class and one full refill `want`
    /// (FREE_PARK_CAP = refill_n_for_class(1024) = 16 blocks).
    const CLASS_1024: usize = 1024;
    pub(super) const WANT_BYTES: usize = 16 * CLASS_1024;
    /// OBSERVER PREMISE: `SeferAlloc::dbg_current_carve_first_state_for_test`
    /// serves the thread-local PRE-OP snapshot that `HeapCore` records from
    /// its owned `&mut self` immediately at Stage-0 entry of the carve-first
    /// candidate refill (safe protocol: no heap-pointer dereference, no
    /// `unsafe`); reading it AFTER an allocation call returns
    /// `Some(((bump, live, head, frontier), magazine_count, depot_len))` —
    /// the state of EXACTLY that call's candidate refill before it mutated
    /// anything (a class-matching read consumes the snapshot).
    /// unwrapped here to the `(bump, frontier, magazine, depot)` shape the
    /// precondition asserts need.
    pub(super) fn carve_state(class_idx: usize) -> (usize, usize, usize, usize) {
        let ((bump, _live, _head, frontier), magazine, depot) =
            sefer_alloc::SeferAlloc::dbg_current_carve_first_state_for_test(class_idx)
                .expect("candidate-refill pre-op snapshot: carve-first state observer");
        (bump, frontier, magazine as usize, depot)
    }
    /// Direct preconditions of a FAULTABLE candidate allocation: empty MAG
    /// and depot; want crosses the frontier but fits the segment.
    pub(super) fn assert_faultable_preconditions(
        (bump, frontier, magazine, depot): (usize, usize, usize, usize),
        ctx: &str,
    ) {
        assert!(magazine == 0 && depot == 0, "{ctx}: MAG magazine AND per-class depot must be EMPTY before a faultable candidate allocation (got magazine {magazine}, depot {depot}; a nonempty magazine would pop without any refill)");
        assert!(bump + WANT_BYTES > frontier, "{ctx}: bump {bump} + want {WANT_BYTES} must EXCEED the committed frontier {frontier} (the refill must have to cross it)");
        assert!(bump + WANT_BYTES <= SEGMENT_BYTES, "{ctx}: bump {bump} + want {WANT_BYTES} must still fit the segment capacity {SEGMENT_BYTES}");
    }
}

/// Task #406 — zeroed-virgin MAG oracle for the commit-miss fallback, with a
/// DIRTY remote-freed stock (the required repeated zeroed/virgin fallback
/// consequence): with `carve_first(true)` published through the production
/// `SeferAlloc` face, a held stock of `FREE_PARK_CAP` (16) known dirty 1024 B
/// blocks (every byte 0xA5) is freed REMOTELY (cross-thread, channel + ack,
/// no owner allocation between the free and the fault); a ONE-SHOT Stage-0
/// grow-commit failure is then armed so the FIRST frontier-crossing commit
/// fails, classifying `PreparedCommitMiss` and counting exactly ONE fallback
/// (rescue_fallbacks delta 1) with ZERO rollbacks, ZERO Stage-0 issues/blocks,
/// and exactly one Stage-0 attempt — and the qualifying operation must serve
/// one of the known remote-freed dirty blocks, FULLY ZERO (`alloc_zeroed` may
/// never trust a mask on a reused block, even through the fallback).
///
/// GEOMETRY (honest): the commit-fail hook fires only when a carve crosses a
/// frontier, and an ordinary capacity-miss fallthrough (r delta 0) or a fresh
/// (non-stock) serve may occur BEFORE the remote stock is drained. The loop
/// therefore accepts only a QUALIFYING event, discriminated by the hook
/// injection delta == 1 (NOT the rescue_fallback delta alone: a natural
/// CapacityMiss counts the same r counter with ZERO injections): returned
/// address ∈ the known
/// freed stock AND per-operation deltas exactly (1, 0, 0, 1, 0) — attempts,
/// issues, blocks_before_first_discovery, rescue_fallbacks, rollbacks — in
/// the same operation; an unrelated capacity miss is skipped, never asserted.
/// After the event the drain continues until ALL 16 known dirty addresses
/// (including retained magazine slots popped from the parked batch) have
/// returned exactly once and fully zero; a NEW carve address while freed
/// stock remains is a failure. The first operation after a full refill
/// returns one magazine slot; the next 15 pop the parked batch — all dirty
/// known addresses, all zeroed.
///
/// PLATFORM / COMMIT-FAILURE LEG: gated `windows`, NOT `numa-aware`, NOT
/// `miri`; the fault hook injects failures ONLY into the lazy backend's
/// `commit_pages` growth path, never the eager `try_recommit` path.
/// BODY ONLY (not a `#[test]`): the `dbg_arm_commit_fail` hook is
/// PROCESS-WIDE (aligned_vmem fault injection), so the armed body must run
/// ALONE in a fresh child process — see the `#[test]` wrapper below.
/// (`internals` gates the `HeapCore` observer re-export; it is in the test
/// target's required-features, so no leg is skipped by it.)
#[cfg(all(
    feature = "alloc-global",
    feature = "internals",
    feature = "lazy-commit-fault-injection",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
fn mag_commit_miss_fallback_serves_zeroed_virgin_blocks_child_body() {
    use std::alloc::GlobalAlloc;
    use std::collections::HashSet;
    use std::sync::mpsc;
    use std::sync::Arc;

    use sefer_alloc::{SeferAlloc, SeferConfig};

    /// The 1024 B class: `FREE_PARK_CAP[c] == refill_n_for_class(1024) == 16`,
    /// so one `want` of 16 is exactly one full refill batch — no extra refill
    /// is needed to drain the freed stock.
    const CLASS_SIZE: usize = 1024;
    const CLASS_ALIGN: usize = 8;
    /// Well past one 1024 B refill batch (16 blocks) so both the pre-flood
    /// steady state and the post-arm fallback event are reachable within cap.
    const FLOOD_CAP: usize = 60_000;
    /// `want` = `FREE_PARK_CAP` for this class (one full refill batch).
    const WANT: usize = 16;
    /// Post-event drain cap: the parked batch plus generous slack.
    const DRAIN_CAP: usize = 4096;

    /// One-time ownership transfer of a raw block pointer into the remote
    /// free thread; only that thread touches the pointer until it is freed.
    struct SendPtr(*mut u8);
    unsafe impl Send for SendPtr {}

    let alloc = Arc::new(SeferAlloc::with_sefer_config(
        SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(true),
    ));
    let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let len = layout.size();
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();

    // Cold bind via alloc_zeroed (the constructor publishes nothing; the
    // readback settles on the first real allocation).
    let first = unsafe { alloc.alloc_zeroed(layout) };
    assert!(!first.is_null(), "cold-bind alloc_zeroed must succeed");
    assert_eq!(SeferAlloc::dbg_carve_first_readback(), Some(true));

    // Owner-live blocks: held from BEFORE the fault through cleanup, freed
    // exactly once each at the end.
    let mut held: Vec<(*mut u8, Layout)> = Vec::new();
    held.push((first, layout));

    // Pre-flood: consume a large held flood of alloc_zeroed blocks so the
    // magazine/bump state is driven deep (the next frontier crossing is then
    // reachable quickly after arming); every flood block stays LIVE and is
    // verified fully zero — none of it may return a dirty block.
    for k in 0..FLOOD_CAP {
        let p = unsafe { alloc.alloc_zeroed(layout) };
        assert!(!p.is_null(), "flood alloc_zeroed {k} failed");
        assert_eq!(
            first_nonzero(p, len),
            None,
            "flood alloc_zeroed block {k} must be fully zero"
        );
        held.push((p, layout));
    }

    // Known dirty stock: WANT live blocks of the current class, every byte
    // filled with 0xA5. These are the addresses whose remote-freed, fully
    // zeroed return the oracle pins.
    let mut stock: Vec<*mut u8> = Vec::new();
    for k in 0..WANT {
        let p = unsafe { alloc.alloc(layout) };
        assert!(!p.is_null(), "stock alloc {k} failed");
        // SAFETY: live exclusive block of exactly `len` bytes.
        unsafe {
            for i in 0..len {
                p.add(i).write(0xA5u8);
            }
        }
        stock.push(p);
    }
    let stock_set: HashSet<usize> = stock.iter().map(|&p| p as usize).collect();

    // Remote free of exactly ONE `want` (WANT = FREE_PARK_CAP) via a channel,
    // with an ack: the frees happen on ANOTHER thread (remote frees — none of
    // the stock addresses lands in the owner thread's magazine directly), and
    // the owner performs NO allocation between the remote free and the fault.
    let (tx, rx) = mpsc::channel::<SendPtr>();
    let (ack_tx, ack_rx) = mpsc::channel::<()>();
    let remote = Arc::clone(&alloc);
    let remote_layout = layout;
    let remote_thread = std::thread::spawn(move || {
        for _ in 0..WANT {
            let p = rx.recv().expect("stock pointer").0;
            // SAFETY: freeing a live owner-allocated block with exactly its
            // layout through the same face that allocated it; this thread
            // does not own it, so every free is a remote free.
            unsafe { remote.dealloc(p, remote_layout) };
        }
        ack_tx.send(()).expect("ack");
    });
    for &p in &stock {
        tx.send(SendPtr(p)).expect("send stock pointer");
    }
    drop(tx);
    ack_rx.recv().expect("remote free ack");
    // Join BEFORE arming: the remote thread's parked state must be settled
    // (published back / flushed on thread exit) before any owner traffic.
    remote_thread.join().expect("remote free thread");

    // Arm a ONE-SHOT grow-commit failure: the FIRST Stage-0 carve that
    // crosses the committed frontier fails AFTER prepare, classifying
    // PreparedCommitMiss and falling through to the legacy refill tail.
    {
        use sefer_alloc::AllocCore;
        let arm_core =
            AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("arming core");
        arm_core.dbg_arm_commit_fail(1);
    }

    // Continue owner alloc_zeroed traffic. Geometry: the fault fires only on
    // a frontier crossing, so earlier operations may be ordinary capacity
    // misses or fresh serves. A QUALIFYING event requires BOTH the returned
    // address to be one of the known remote-freed dirty stock addresses AND
    // the per-operation deltas to be exactly (attempts, issues,
    // blocks_before_first_discovery, rescue_fallbacks, rollbacks) =
    // (1, 0, 0, 1, 0) in the SAME operation. Unrelated capacity misses are
    // skipped, never accepted.
    // Observer baselines: the hook injection count is the EVENT
    // discriminator, and the s1 refill-event counter is snapshotted
    // immediately AFTER the qualifying op (it is EXPECTED to increase
    // there: the tagged legacy refill runs — asserted below to stay put
    // afterwards, not at the hit).
    let mut s1_after_hit = 0u64;
    let mut returned_stock: Vec<(*mut u8, Layout)> = Vec::new();
    let mut seen: HashSet<usize> = HashSet::new();
    let mut event_seen = false;
    for _ in 0..FLOOD_CAP {
        let (a_prev, i_prev, b_prev, r_prev, rb_prev, _c) = SeferAlloc::dbg_carve_first_counters();
        let hook_prev = aligned_vmem::fault_injection::dbg_commit_failure_count();
        let p = unsafe { alloc.alloc_zeroed(layout) };
        assert!(!p.is_null(), "post-arm alloc_zeroed must not fail");
        assert_eq!(
            first_nonzero(p, len),
            None,
            "alloc_zeroed over remote-freed DIRTY stock must zero EVERY byte: a stale 0xA5 here is an information-disclosure bug"
        );
        let (a1, i1, b1, r1, rb1, _c) = SeferAlloc::dbg_carve_first_counters();
        let is_stock = stock_set.contains(&(p as usize));
        if is_stock {
            assert!(
                seen.insert(p as usize),
                "a known dirty stock address returned twice before the drain completed"
            );
            returned_stock.push((p, layout));
        } else {
            held.push((p, layout));
        }
        let hook_now = aligned_vmem::fault_injection::dbg_commit_failure_count();
        let hook_delta = hook_now - hook_prev;
        // EVENT DISCRIMINATOR: the hook injection delta, NOT the
        // rescue_fallback delta — a natural Stage-0 CapacityMiss increments
        // the SAME r counter with ZERO injections, so an r-delta-only
        // branch would misclassify it as the qualifying event. Only an op
        // with EXACTLY ONE injected failure is the PreparedCommitMiss
        // fallback; r-delta ops with hook delta 0 continue (their stock
        // serves are already tracked above).
        if hook_delta == 0 {
            continue;
        }
        // The qualifying event: one Stage-0 attempt, zero issues, zero
        // blocks, exactly ONE rescue_fallback, zero rollback, and the
        // served address must be from the known remote-freed dirty stock.
        assert_eq!(
            hook_delta, 1,
            "the qualifying op must inject EXACTLY ONE hook commit failure (PreparedCommitMiss), got {hook_delta}"
        );
        assert_eq!(
            r1 - r_prev,
            1,
            "fallback op: exactly one rescue_fallback (the Stage-0 fall-through)"
        );
        assert_eq!(
            a1 - a_prev,
            1,
            "fallback op: exactly one carve-first attempt"
        );
        assert_eq!(i1 - i_prev, 0, "fallback op: zero Stage-0 issues");
        assert_eq!(
            b1 - b_prev,
            0,
            "fallback op: zero blocks_before_first_discovery"
        );
        assert_eq!(rb1 - rb_prev, 0, "fallback op: zero rollbacks");
        // The event op's candidate-refill PRE-OP snapshot (recorded at
        // Stage-0 entry of exactly that refill; read consumed here).
        let pre = b4_obs::carve_state(class_idx);
        b4_obs::assert_faultable_preconditions(pre, "zeroed-virgin commit-miss fallback candidate");
        // Snapshot the s1 refill-event counter immediately AFTER the
        // successful legacy fallback operation: the tagged legacy refill
        // legitimately raises it, so growth here is expected — the oracle
        // is that the follow-up magazine pops below add nothing further.
        s1_after_hit = sefer_alloc::registry::heap_core::HeapCore::dbg_s1_refill_events();
        assert!(
            is_stock,
            "the commit-miss fallback op must serve a known remote-freed DIRTY block, not a fresh carve"
        );
        event_seen = true;
        break;
    }
    assert!(
        event_seen,
        "no qualifying Stage-0 commit-miss fallback (counter deltas + known-dirty-stock serve) observed after arming"
    );
    // The qualifying fallback DID run the tagged legacy refill, so the s1
    // counter moved at the hit itself — that is expected, not asserted to
    // stay put. What IS asserted: no further growth on each follow-up
    // magazine pop below (compared against `s1_after_hit`).

    // Drain: allocate until EXACTLY all WANT known dirty addresses have
    // returned (the qualifying serve already returned one; the next WANT-1
    // requests pop the parked magazine batch / retained slots). Each must be
    // fully zero and appear exactly once; a NEW carve address while freed
    // stock remains is a failure (the fallback refill must drain the freed
    // stock before carving fresh).
    for k in 0..DRAIN_CAP {
        if seen.len() == WANT {
            break;
        }
        // Post-hit magazine pops must consume parked slots WITHOUT any
        // legacy substrate refill: no growth since the post-fallback
        // snapshot `s1_after_hit` (also asserted per-pop).
        let s1_pre_pop = sefer_alloc::registry::heap_core::HeapCore::dbg_s1_refill_events();
        let p = unsafe { alloc.alloc_zeroed(layout) };
        assert_eq!(sefer_alloc::registry::heap_core::HeapCore::dbg_s1_refill_events(), s1_pre_pop,
            "post-hit magazine pop must NOT run a legacy substrate refill (s1 refill event counter must stay put)");
        assert!(!p.is_null(), "drain alloc_zeroed {k} failed");
        assert_eq!(
            first_nonzero(p, len),
            None,
            "drain alloc_zeroed block {k} must be fully zero"
        );
        if stock_set.contains(&(p as usize)) {
            assert!(
                seen.insert(p as usize),
                "known dirty stock address {k} returned more than once during the drain"
            );
            returned_stock.push((p, layout));
        } else {
            assert!(
                seen.len() == WANT,
                "new carve address while freed stock remains ({}/{} drained): the fallback refill must not carve past the freed stock",
                seen.len(),
                WANT
            );
            held.push((p, layout));
        }
    }
    assert_eq!(
        seen.len(),
        WANT,
        "all {WANT} known remote-freed dirty addresses must return fully zeroed through alloc_zeroed"
    );
    // No growth of the s1 refill-event counter beyond the post-fallback
    // snapshot across the whole drain: every serve was a parked magazine
    // pop, never a new legacy refill.
    assert_eq!(
        sefer_alloc::registry::heap_core::HeapCore::dbg_s1_refill_events(),
        s1_after_hit,
        "follow-up magazine pops after the fallback refill must not grow the s1 refill-event counter"
    );

    // Task #406 full-held oracle: EVERY owner-live block held from before the
    // fault through the whole drain is re-verified fully zero while still
    // held — the fallback must never have dirtied any live stock.
    for (k, &(p, l)) in held.iter().enumerate() {
        debug_assert_eq!(l, layout);
        assert_eq!(
            first_nonzero(p, len),
            None,
            "held block {k} (from before or after the commit-miss fallback) must still be fully zero"
        );
    }

    // Cleanup, exactly once, no double frees: owner-held blocks are live and
    // freed once; stock addresses that RETURNED are live again and freed
    // once; stock addresses that did NOT return were already freed remotely
    // and are never touched again.
    for &(p, l) in &held {
        unsafe { alloc.dealloc(p, l) };
    }
    for &(p, l) in &returned_stock {
        unsafe { alloc.dealloc(p, l) };
    }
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
    feature = "alloc-global",
    feature = "internals",
    feature = "lazy-commit-fault-injection",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
#[test]
fn mag_commit_miss_fallback_serves_zeroed_virgin_blocks() {
    const TEST_NAME: &str = "mag_commit_miss_fallback_serves_zeroed_virgin_blocks";
    const MODE_ENV: &str = "P419_CVZ_MODE";
    const MODE: &str = "mag_commit_miss_fallback";
    const MARKER: &str = "P419_CVZ_OK mode=mag_commit_miss_fallback";
    if std::env::var(MODE_ENV).as_deref() == Ok(MODE) {
        mag_commit_miss_fallback_serves_zeroed_virgin_blocks_child_body();
        println!("P419_CVZ_OK mode=mag_commit_miss_fallback");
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
    println!("P419_CVZ_OK mode=mag_commit_miss_fallback");
}
