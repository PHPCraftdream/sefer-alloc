//! Task #364 (P410) acceptance, companion binary to
//! tests/p410_realloc_move_thp_min.rs: the THRESHOLD-ABOVE side of the NEW
//! ReallocMove-only advice knob `LargeCacheConfig::huge_page_realloc_min_bytes(usize)`,
//! isolated in its own integration-test process.
//!
//! One test, one process-global policy: this file is a separate
//! integration-test binary, and its single `#[test]` publishes the one tuple
//! before any allocation. The first (and only) published config sets ONLY the
//! new knob, raised ABOVE the request size
//! (`huge_page_realloc_min_bytes(8 MiB)`), and NO origin filter — origins stay
//! at the `ThpTuple::DEFAULT` value (`Both`). A REAL Small → Large 4 MiB
//! realloc then runs through the public realloc path: its 4 MiB ReallocMove
//! destination is strictly BELOW the 8 MiB knob, so the advice attempt for
//! `ReallocMove` must be ZERO and submitted bytes ZERO. NO fresh-Alloc 4 MiB
//! control is used here — an ordinary 4 MiB Alloc is also below the untouched
//! default Alloc gate and would be indistinguishable from the ReallocMove
//! zeros, so it can only confound; the sibling binary
//! tests/p410_realloc_move_thp_min.rs already covers the below-threshold Alloc
//! negative control and the at/above-threshold positive move. Only
//! fresh-advice telemetry counters (`dbg_fresh_advice_telemetry()`) are used.
//!
//! Kernel acceptance is deliberately NOT asserted: the telemetry counters
//! record attempts BEFORE the madvise outcome, so only attempt-count facts
//! are checked here.
#![cfg(all(
    target_os = "linux",
    not(miri),
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-global",
    not(feature = "numa-aware"),
    not(feature = "exact-span-large")
))]

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::alloc_core::policy::large_thp_runtime::{ThpRuntime, ThpTuple};
use sefer_alloc::{AllocCore, LargeCacheConfig, SeferAlloc};

const MIB: usize = 1024 * 1024;
/// The new knob's published value, raised strictly ABOVE the realloc request:
/// a 4 MiB ReallocMove destination falls BELOW this gate and must attempt
/// no advice.
const REALLOC_MOVE_MIN: usize = 8 * MIB;
/// The realloc grows a Small block to a 4 MiB Large destination — strictly
/// below the 8 MiB ReallocMove threshold.
const MOVE_DST: usize = 4 * MIB;
const MOVE_SRC: usize = 64 * 1024;

#[test]
fn realloc_move_above_threshold_attempts_no_advice() {
    // (1) Fresh process: pre-publication reads use the shipped default tuple
    // and the default config resolves EXACTLY to that tuple — the new knob
    // adds no deviation when unset.
    assert_eq!(AllocCore::dbg_thp_tuple(), ThpTuple::DEFAULT);
    assert_eq!(AllocCore::dbg_thp_tuple_conflicts(), 0);
    assert_eq!(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).dbg_resolved_thp_tuple(),
        ThpTuple::DEFAULT,
        "default config must resolve to the tuple default"
    );

    // (2) Explicit FIRST publication: the config sets ONLY the new knob,
    // raised above the request size — no mode, no origin filter, no extent,
    // no budget — so the published tuple must equal that config's own
    // resolution (first-config-wins, zero conflicts). Dropping the bootstrap
    // core leaves the tuple published process-wide.
    let first_cfg = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_realloc_min_bytes(REALLOC_MOVE_MIN);
    let resolved = first_cfg.dbg_resolved_thp_tuple();
    drop(AllocCore::new_with_config(first_cfg).expect("primordial bootstrap"));
    assert_eq!(
        AllocCore::dbg_thp_tuple(),
        resolved,
        "first publication must publish the knob-only config's resolved tuple"
    );
    assert_eq!(
        AllocCore::dbg_thp_tuple_conflicts(),
        0,
        "the first (and only) publication must not count conflicts"
    );

    static A: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);

    // (3) Positive-path realloc, negative outcome: a REAL realloc growing a
    // Small 64 KiB block to a 4 MiB LARGE destination (public realloc path;
    // Small → Large move, a new mapping — asserted by pointer identity).
    // Requested size 4 MiB is strictly BELOW the 8 MiB ReallocMove threshold,
    // so the destination carving MUST attempt NO advice on either origin
    // (fresh-advice telemetry counters, counted pre-outcome) and submit no
    // bytes. No fresh-Alloc 4 MiB control is included: it would also be
    // below the untouched 8 MiB default Alloc gate, so its zero deltas cannot
    // add information and only confound the reading of this binary's result
    // (the below-threshold Alloc negative control lives in
    // tests/p410_realloc_move_thp_min.rs).
    let l_src = Layout::from_size_align(MOVE_SRC, 8).expect("64 KiB layout");
    let before = ThpRuntime::dbg_fresh_advice_telemetry();
    // SAFETY: `A` is the process global allocator; layout is valid.
    let small = unsafe { A.alloc(l_src) };
    assert!(!small.is_null(), "64 KiB source allocation");
    // SAFETY: `A` is the process global allocator; layout is valid.
    let moved = unsafe { A.realloc(small, l_src, MOVE_DST) };
    assert!(!moved.is_null(), "64 KiB → 4 MiB realloc must succeed");
    assert_ne!(
        moved.addr(),
        small.addr(),
        "Small → 4 MiB Large destination must be a real move (new mapping)"
    );
    let after_move = ThpRuntime::dbg_fresh_advice_telemetry();
    assert_eq!(
        after_move[1][0] - before[1][0],
        0,
        "ReallocMove destination 4 MiB < 8 MiB knob: zero advice attempts"
    );
    assert_eq!(
        after_move[1][1] - before[1][1],
        0,
        "ReallocMove below threshold: zero submitted bytes"
    );
    assert_eq!(
        after_move[0][0] - before[0][0],
        0,
        "the move leg must carry no Alloc-origin attempt (P410 knob is ReallocMove-only)"
    );
    assert_eq!(
        after_move[0][1] - before[0][1],
        0,
        "no Alloc-origin submitted bytes on the move leg"
    );

    // SAFETY: each pointer is live with exactly its layout's bytes.
    unsafe {
        A.dealloc(
            moved,
            Layout::from_size_align(MOVE_DST, 8).expect("4 MiB layout"),
        );
    }
}
