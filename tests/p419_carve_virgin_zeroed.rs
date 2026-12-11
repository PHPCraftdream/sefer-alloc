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
//!   clear a reused mask) is caught.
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
    let mut core = AllocCore::new().expect("standalone primordial reservation");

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
    let mut core = AllocCore::new().expect("standalone primordial reservation");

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
            CarveFirstOutcome::ResourceFailure => panic!("unexpected resource failure"),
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
    let mut core = AllocCore::new().expect("standalone primordial reservation");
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

    let alloc = SeferAlloc::with_sefer_config(SeferConfig::new().carve_first(true));

    let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let len = layout.size();

    // 0. FIRST allocation on this allocator/thread: a genuinely virgin
    //    alloc_zeroed block (may legitimately skip the zero pass) — this must
    //    precede any same-heap allocation that would dirty virgin state.
    //    The allocation is also the COLD BIND: `SeferAlloc::with_sefer_config`
    //    is a `const fn` constructor (src/global/sefer_alloc/core.rs:357) that
    //    publishes NOTHING; the process readback is settled only by the
    //    winning initializer inside the fallback chain during this allocation
    //    (crates/core/sefer-registry/src/fallback.rs:329 / :990, reached via
    //    `with_heap_config_carve` from the bind path). Asserting the readback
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
