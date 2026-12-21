#![cfg(all(feature = "alloc-global", feature = "bench-internals"))]
//! Task #366: realloc observability regression test.
//!
//! One focused test over the documented `SeferAlloc::dbg_realloc_counters`
//! positional order (see `src/global/sefer_alloc/maintenance/realloc_diag.rs`), driving
//! the `GlobalAlloc::realloc` face directly (no `#[global_allocator]`
//! install — the alloc face works uninstalled, as
//! `tests/regression_realloc_xthread_stamp.rs` already relies on) and
//! checking a known sequence:
//!
//! 1. alloc 17 B (small class 32) → realloc to 24 B: SAME class → OPT-F
//!    in-place success. NOT a move; bytes unchanged.
//! 2. realloc 24 → 31 B: still class 32 → in-place again.
//! 3. realloc 31 → `SMALL_MAX + 4096` (> `SMALL_MAX`): Large-classified
//!    destination → a genuine Small→Large relocation (in-place attempt
//!    declines, promotion/move leg succeeds with `ReservationOrigin::
//!    ReallocMove`). Bytes += `min(31, L1)` = 31 (the promotion copies
//!    `old_layout.size()` = 31 too, so the sum is feature-set-stable).
//! 4. realloc `L1` → 4097 B (class 6144): Large→Small move leg. Bytes +=
//!    `min(L1, 4097)` = 4097.
//!
//! Hand-computed move-byte total: 31 + 4097 = 4128. Every step is isolated
//! by a before/after snapshot of the process-wide counters.

use sefer_alloc::SeferAlloc;
use sefer_alloc::SegmentLayout;
use std::alloc::{GlobalAlloc, Layout};

const L1: usize = SegmentLayout::SMALL_MAX + 4096;
/// Hand-computed: step 3 copies `min(31, L1)` = 31; step 4 copies
/// `min(L1, 4097)` = 4097; the in-place steps copy nothing.
const EXPECTED_MOVE_BYTES: u64 = 31 + 4097;

#[test]
fn p392_realloc_counters_inplace_and_moves_are_classified() {
    let a = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
    let snap = || SeferAlloc::dbg_realloc_counters();
    let before = snap();

    // ── step 0: allocate the 17-byte seed block ──────────────────────────
    let l17 = Layout::from_size_align(17, 1).unwrap();
    // SAFETY: a valid nonzero layout; the returned block is freed at the end
    // of this test through its final (re)allocations.
    let mut ptr = unsafe { a.alloc(l17) };
    assert!(!ptr.is_null());

    // ── steps 1+2: same-class growth is IN-PLACE, not a move ────────────
    // SAFETY: `ptr` is a live 17-byte block from this allocator; `realloc`
    // receives its exact layout pair and frees the old block on success.
    let p1 = unsafe { a.realloc(ptr, l17, 24) };
    assert!(!p1.is_null());
    ptr = p1;
    // SAFETY: as above, for the 24-byte block.
    let p2 = unsafe { a.realloc(ptr, Layout::from_size_align(24, 1).unwrap(), 31) };
    assert!(!p2.is_null());
    ptr = p2;

    let after_inplace = snap();
    assert_eq!(
        after_inplace[0] - before[0],
        2,
        "two realloc calls must be counted"
    );
    assert_eq!(
        after_inplace[1] - before[1],
        2,
        "same-class growth must be counted as in-place success"
    );
    assert_eq!(
        after_inplace[2] - before[2],
        0,
        "in-place growth must NOT be counted as a Small-destination move"
    );
    assert_eq!(after_inplace[3] - before[3], 0);
    assert_eq!(after_inplace[4] - before[4], 0);
    assert_eq!(after_inplace[6] - before[6], 0);
    assert_eq!(after_inplace[7] - before[7], 0);
    assert_eq!(
        after_inplace[5] - before[5],
        0,
        "in-place growth must copy nothing"
    );

    // ── step 3: Small→Large relocation IS a move ─────────────────────────
    // SAFETY: as above, for the 31-byte block.
    let p3 = unsafe { a.realloc(ptr, Layout::from_size_align(31, 1).unwrap(), L1) };
    assert!(!p3.is_null());
    ptr = p3;

    let after_large = snap();
    assert_eq!(after_large[0] - before[0], 3);
    assert_eq!(
        after_large[1] - before[1],
        2,
        "the relocation must not count as in-place"
    );
    assert_eq!(after_large[2] - before[2], 0);
    assert_eq!(
        after_large[3] - before[3],
        1,
        "Small→Large relocation must be a ReallocMove-origin Large-destination move"
    );
    assert_eq!(
        after_large[4] - before[4],
        0,
        "no Alloc-origin Large move on the ordinary path"
    );
    assert_eq!(
        after_large[5] - before[5],
        31,
        "relocation must copy min(31, L1) = 31 bytes"
    );
    assert_eq!(
        after_large[6] - before[6],
        1,
        "the relocation is ReallocMove-origin across destination classes"
    );
    assert_eq!(after_large[7] - before[7], 0);

    // ── step 4: Large→Small relocation IS a move ─────────────────────────
    // SAFETY: as above, for the L1-byte block.
    let p4 = unsafe { a.realloc(ptr, Layout::from_size_align(L1, 1).unwrap(), 4097) };
    assert!(!p4.is_null());
    ptr = p4;

    let after = snap();
    assert_eq!(after[0] - before[0], 4);
    assert_eq!(after[1] - before[1], 2);
    assert_eq!(
        after[2] - before[2],
        1,
        "Large→Small relocation must be a Small-destination move"
    );
    assert_eq!(after[3] - before[3], 1);
    assert_eq!(after[4] - before[4], 0);
    assert_eq!(
        after[6] - before[6],
        2,
        "both moves are ReallocMove-origin; Small/ReallocMove = 2 - 1 = 1"
    );
    assert_eq!(after[7] - before[7], 0);
    assert_eq!(
        after[5] - before[5],
        EXPECTED_MOVE_BYTES,
        "hand-computed sum of min(old, new) over the successful moves"
    );

    // SAFETY: `ptr` is the live 4097-byte block with this exact layout; not
    // freed anywhere else.
    unsafe { a.dealloc(ptr, Layout::from_size_align(4097, 1).unwrap()) };
}
