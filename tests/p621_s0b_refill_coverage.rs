#![cfg(all(
    feature = "carve-first",
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "fastbin",
    feature = "internals",
    feature = "bench-internals"
))]

//! S0b (P621): coverage of the now-implemented conditional-carve
//! OBSERVE + WOULD-ACCEPT/WOULD-REJECT verdict machinery on the cold
//! magazine refill-miss route. In `Conditional` mode EVERY cold MAG
//! refill miss counts one `CARVE_COND_ELIGIBLE_MISSES`, records exactly
//! one verdict (taken from the streak BEFORE the refill: `streak >= L0`
//! accepts, provisional `L0 = 4`, P622 §3.1-b) and exactly one cell of
//! the 3x66 `CARVE_COND_STREAK_HIST` histogram (row 0 = actual REUSE,
//! row 1 = actual ALL-CARVE, row 2 = UNCLASSIFIED/OOM/fallback-heap;
//! column = pre-refill streak length capped at 65). In `Unconditional`
//! and `Off` modes the eligible counter still counts every miss, but NO
//! verdicts, histogram cells, or predictor writes occur (the refill-path
//! `note_reset` is Conditional-gated).
//!
//! `carve_first` mode is a process-level FIRST-CONFIG-WINS switch, so
//! one mode per process. This file runs all three modes as child
//! processes re-exec'ing this same test binary via
//! `std::process::Command::current_exe()` with `--exact <test>
//! --nocapture` and a mode env var (the established
//! `tests/p419_carve_free_before_bump.rs` /
//! `tests/p419_carve_outer_rescue_retry.rs` pattern). Each child starts
//! with an empty fresh allocator.
//!
//! Counterfactuals pinned:
//! - a mutant that records the verdict AFTER `observe_refill_result`
//!   (observe-then-verdict order) fails child scenario (b): the seeded
//!   `L0` streak is reset by the reuse observe before the verdict, so it
//!   would record `would_reject` instead of `would_accept`;
//! - a mutant that omits verdicts/histogram on the OUTER depot-reload
//!   branch of `refill_magazine_miss` fails scenario (c)'s deltas;
//! - a mutant that only counts eligible inside `refill_magazine_slow`
//!   misses the outer depot-reload branch and fails (c)'s eligible delta;
//! - a mutant that writes verdicts/histogram in Off or Unconditional
//!   mode fails children (2)/(3);
//! - a placeholder `L0 = 0` or a hardcoded wrong `L0` fails the parent's
//!   (4) readback assertion.
//!
//! ONE `#[test]` per file: the counters are cumulative process-wide
//! absolutes; each child is its own fresh process.

use std::alloc::{GlobalAlloc, Layout};
use std::process::Command;
use std::sync::{mpsc, Arc};

use sefer_alloc::{CarveFirstMode, SeferAlloc, SeferCarveConfig};
use sefer_alloc_core::alloc_core::size_classes::SizeClasses;

const TEST_NAME: &str = "p621_s0b_refill_coverage";
const MODE_ENV: &str = "P621_S0B_MODE";

/// One small class: 64 B blocks with 8 B alignment (class 3; the depot
/// floor has `DEPOT_K[3] = 8`, `FREE_PARK_CAP[3] = 16`).
const CLASS_SIZE: usize = 64;
const CLASS_ALIGN: usize = 8;

static COND_CFG: SeferCarveConfig = SeferCarveConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
    .carve_first_mode(CarveFirstMode::Conditional);
static UNCOND_CFG: SeferCarveConfig =
    SeferCarveConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .carve_first_mode(CarveFirstMode::Unconditional);

/// Channel wrapper for the victim pointer handed to the remote-free
/// thread. `*mut u8` is not `Send`; the sender fully owns the block
/// (allocated through this same face, never aliased), the channel
/// transfer is the one-time ownership hand-off, and the receiver
/// deallocates it exactly once — no references or bytes cross the
/// channel (same idiom as `tests/p419_carve_free_before_bump.rs`).
struct SendPtr(*mut u8);
// SAFETY: one-time ownership transfer; only the receiver accesses/frees it.
unsafe impl Send for SendPtr {}

/// Conditional child (mode `conditional`): scenario (a) general traffic,
/// (b) verdict-before-streak-update determinism, (c) outer depot-reload
/// branch, (d) process-wide invariants.
fn run_conditional_child() {
    // (a) General traffic on a spawned thread: enough small allocations
    // that the magazine fast path misses many times; every cold refill
    // miss counts one eligible miss and one verdict/histogram cell.
    let cond = SeferAlloc::with_carve_config(&COND_CFG);
    let h = std::thread::spawn(move || {
        let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
        let mut keep: Vec<*mut u8> = Vec::with_capacity(4096);
        for _ in 0..4096 {
            // SAFETY: sound `GlobalAlloc` face; freed below on this thread.
            let p = unsafe { cond.alloc(layout) };
            assert!(!p.is_null(), "conditional-mode allocation must succeed");
            keep.push(p);
        }
        for p in keep {
            // SAFETY: freed with exactly the allocation layout.
            unsafe { cond.dealloc(p, layout) };
        }
    });
    h.join()
        .expect("conditional-mode traffic thread must not panic");

    // (b) Verdict-before-streak-update deterministic scenario on its own
    // fresh thread (own heap).
    let hb = std::thread::spawn(|| {
        let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();
        let seeded: u8 = u8::try_from(SeferAlloc::dbg_carve_cond_streak_l0()).unwrap();
        let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
        let alloc = Arc::new(SeferAlloc::with_carve_config(&COND_CFG));

        // Allocate a victim on this thread: binds TLS; the magazine has
        // ~15 blocks left, so the wave below refills quickly.
        // SAFETY: sound `GlobalAlloc` face.
        let victim = unsafe { alloc.alloc(layout) };
        assert!(!victim.is_null(), "victim allocation must succeed");

        // Free the victim from ANOTHER thread: a cross-thread (remote)
        // free lands in the sidecar discovery path, so the next refill's
        // discovery consumes it and the refill is classified REUSE.
        let (tx, rx) = mpsc::channel::<SendPtr>();
        let (ack_tx, ack_rx) = mpsc::channel::<()>();
        let remote = Arc::clone(&alloc);
        std::thread::spawn(move || {
            let v = rx.recv().expect("victim pointer").0;
            // SAFETY: freeing the victim with exactly its layout through
            // the same face that allocated it.
            unsafe { remote.dealloc(v, layout) };
            ack_tx.send(()).expect("ack");
        });
        tx.send(SendPtr(victim)).expect("send victim");
        ack_rx.recv().expect("free ack");
        drop(tx);

        // Seed this thread's heap streak for the class to L0.
        assert!(
            SeferAlloc::dbg_carve_cond_set_streak_for_current_thread(class_idx, seeded),
            "the heap must be bound for the streak seed"
        );
        assert_eq!(
            SeferAlloc::dbg_carve_cond_streak_for_current_thread(class_idx),
            Some(u32::from(seeded)),
            "the seed must be readable back before the refill"
        );

        let (e0, _ac0, _re0, _rs0, wa0, wr0) = SeferAlloc::dbg_carve_cond_counters();
        let h0 = SeferAlloc::dbg_carve_cond_hist_snapshot();

        // Allocate one at a time until the eligible counter moves (the
        // first cold MAG refill miss), then stop immediately.
        let mut wave: Vec<*mut u8> = Vec::new();
        let mut got_eligible = false;
        for _ in 0..256 {
            // SAFETY: sound `GlobalAlloc` face; freed below exactly once.
            let p = unsafe { alloc.alloc(layout) };
            assert!(!p.is_null(), "wave allocation must succeed");
            wave.push(p);
            let (e1, _a1, _r1, _s1, _wa1, _wr1) = SeferAlloc::dbg_carve_cond_counters();
            if e1 > e0 {
                got_eligible = true;
                break;
            }
        }
        assert!(
            got_eligible,
            "a cold MAG refill miss must occur within 256 allocations"
        );
        let (e1, _ac1, _re1, _rs1, wa1, wr1) = SeferAlloc::dbg_carve_cond_counters();
        assert_eq!(
            e1 - e0,
            1,
            "exactly one new eligible miss (we stopped at the first)"
        );
        assert_eq!(
            wa1 - wa0,
            1,
            "the verdict is taken from the streak BEFORE the refill: a \
             seeded streak >= L0 on a first reuse refill must be \
             would-accept (observe-then-verdict order would reset the \
             streak first and record would-reject)"
        );
        assert_eq!(wr1 - wr0, 0, "no would-reject may be recorded");

        // Histogram diff: EXACTLY one cell — row 0 (actual REUSE),
        // column = seeded streak length.
        let h1 = SeferAlloc::dbg_carve_cond_hist_snapshot();
        let cell = usize::from(seeded); // row 0 starts at flat index 0, column = seeded streak
        let mut diffs = Vec::new();
        for (i, (&a, &b)) in h1.iter().zip(h0.iter()).enumerate() {
            if a != b {
                diffs.push((i, b, a));
            }
        }
        assert_eq!(
            diffs,
            vec![(cell, h0[cell], h0[cell] + 1)],
            "exactly one histogram cell must move: row 0 (REUSE) at column \
             = seeded streak {seeded}"
        );

        // The reuse observe reset cleared the streak after the verdict.
        assert_eq!(
            SeferAlloc::dbg_carve_cond_streak_for_current_thread(class_idx),
            Some(0),
            "observe_refill_result resets the streak on a reuse refill"
        );

        // Free all wave pointers exactly once (the reused victim pointer
        // is now one of the live wave blocks).
        // SAFETY: each pointer is a live block of exactly `layout`.
        for p in wave {
            unsafe { alloc.dealloc(p, layout) };
        }
    });
    hb.join()
        .expect("verdict-order scenario thread must not panic");

    // (c) Outer depot-reload branch scenario on its own fresh thread.
    let hc = std::thread::spawn(|| {
        let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();
        let seeded: u8 = u8::try_from(SeferAlloc::dbg_carve_cond_streak_l0()).unwrap();
        let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
        let alloc = Arc::new(SeferAlloc::with_carve_config(&COND_CFG));

        // Allocate 17 blocks of 64/8: two refills; the magazine ends with
        // count 15.
        let mut first: Vec<*mut u8> = Vec::with_capacity(17);
        for _ in 0..17 {
            // SAFETY: sound `GlobalAlloc` face.
            let p = unsafe { alloc.alloc(layout) };
            assert!(!p.is_null(), "first wave allocation must succeed");
            first.push(p);
        }
        // Free all 17: fills the magazine to 16, then one full magazine
        // parks into the depot floor (count 1), then 15 more frees
        // refill the magazine to 16.
        // SAFETY: each pointer is a live block of exactly `layout`.
        for p in first {
            unsafe { alloc.dealloc(p, layout) };
        }

        // Allocate 16 blocks to drain the magazine (all hits).
        let mut drained: Vec<*mut u8> = Vec::with_capacity(16);
        for _ in 0..16 {
            // SAFETY: sound `GlobalAlloc` face.
            let p = unsafe { alloc.alloc(layout) };
            assert!(!p.is_null(), "drain allocation must succeed");
            drained.push(p);
        }

        // Seed the streak and capture baselines.
        assert!(
            SeferAlloc::dbg_carve_cond_set_streak_for_current_thread(class_idx, seeded),
            "the heap must be bound for the streak seed"
        );
        let (e0, _ac0, _re0, s0, wa0, wr0) = SeferAlloc::dbg_carve_cond_counters();
        let h0 = SeferAlloc::dbg_carve_cond_hist_snapshot();

        // ONE more allocation: the magazine is empty, so this takes the
        // OUTER `refill_magazine_miss` depot-reload branch.
        // SAFETY: sound `GlobalAlloc` face.
        let extra = unsafe { alloc.alloc(layout) };
        assert!(!extra.is_null(), "outer-branch allocation must succeed");

        let (e1, _ac1, _re1, s1, wa1, wr1) = SeferAlloc::dbg_carve_cond_counters();
        assert_eq!(
            e1 - e0,
            1,
            "outer depot-reload branch counts one eligible miss"
        );
        assert_eq!(wa1 - wa0, 1, "seeded streak >= L0 must record would-accept");
        assert_eq!(wr1 - wr0, 0, "no would-reject may be recorded");
        assert!(
            s1 > s0,
            "the conditional note_reset cleared the seeded streak on the \
             outer depot reload (streak_resets moved)"
        );
        let h1 = SeferAlloc::dbg_carve_cond_hist_snapshot();
        let cell = usize::from(seeded); // row 0 starts at flat index 0, column = seeded streak
        let mut diffs = Vec::new();
        for (i, (&a, &b)) in h1.iter().zip(h0.iter()).enumerate() {
            if a != b {
                diffs.push((i, b, a));
            }
        }
        assert_eq!(
            diffs,
            vec![(cell, h0[cell], h0[cell] + 1)],
            "exactly one histogram cell must move on the outer branch: row 0 \
             (REUSE) at column = seeded streak {seeded}"
        );
        assert_eq!(
            SeferAlloc::dbg_carve_cond_streak_for_current_thread(class_idx),
            Some(0),
            "the streak is reset after the outer depot-reload refill"
        );

        // Free the extra block and the 16 drained blocks (the first 17
        // were already freed — do not double-free).
        // SAFETY: each pointer is a live block of exactly `layout`.
        unsafe { alloc.dealloc(extra, layout) };
        for p in drained {
            unsafe { alloc.dealloc(p, layout) };
        }
    });
    hc.join()
        .expect("outer depot-reload scenario thread must not panic");

    // (d) Process-wide invariant over all scenarios above (no earlier
    // allocations happened in this child).
    let (eligible, _all_carve, _reuse, _resets, wa, wr) = SeferAlloc::dbg_carve_cond_counters();
    let hist = SeferAlloc::dbg_carve_cond_hist_snapshot();
    assert!(eligible > 0, "eligible misses must have been counted");
    assert_eq!(
        wa + wr,
        eligible,
        "would_accept + would_reject must equal eligible_misses"
    );
    assert_eq!(
        hist.iter().sum::<u64>(),
        eligible,
        "sum of all 3x66 histogram cells must equal eligible_misses"
    );
    assert!(hist[0..66].iter().sum::<u64>() > 0, "REUSE row populated");
    assert!(
        hist[66..132].iter().sum::<u64>() > 0,
        "ALL_CARVE row populated"
    );
    println!("P621_S0B_OK mode=conditional");
}

/// Unconditional child (mode `unconditional`): the shared eligible
/// denominator exists, but no verdicts, histogram cells, or resets.
fn run_unconditional_child() {
    let (e0, _a0, _r0, s0, wa0, wr0) = SeferAlloc::dbg_carve_cond_counters();
    let h0 = SeferAlloc::dbg_carve_cond_hist_snapshot();

    let alloc = SeferAlloc::with_carve_config(&UNCOND_CFG);
    let h = std::thread::spawn(move || {
        let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
        let mut keep: Vec<*mut u8> = Vec::with_capacity(4096);
        for _ in 0..4096 {
            // SAFETY: sound `GlobalAlloc` face; freed below on this thread.
            let p = unsafe { alloc.alloc(layout) };
            assert!(!p.is_null(), "unconditional-mode allocation must succeed");
            keep.push(p);
        }
        for p in keep {
            // SAFETY: freed with exactly the allocation layout.
            unsafe { alloc.dealloc(p, layout) };
        }
    });
    h.join()
        .expect("unconditional-mode traffic thread must not panic");

    let (e1, _a1, _r1, s1, wa1, wr1) = SeferAlloc::dbg_carve_cond_counters();
    let h1 = SeferAlloc::dbg_carve_cond_hist_snapshot();
    assert!(
        e1 > e0,
        "the shared eligible denominator exists in Unconditional mode"
    );
    assert_eq!(
        wa1 - wa0,
        0,
        "no verdicts may be recorded in Unconditional mode"
    );
    assert_eq!(
        wr1 - wr0,
        0,
        "no verdicts may be recorded in Unconditional mode"
    );
    assert!(
        h1.iter().zip(h0.iter()).all(|(&a, &b)| a == b),
        "no histogram writes may occur in Unconditional mode"
    );
    assert_eq!(
        s1 - s0,
        0,
        "no conditional note_reset may run in Unconditional mode"
    );
    println!("P621_S0B_OK mode=unconditional");
}

/// Off child (mode `off`): eligible still counts, everything else stays
/// untouched — including the seeded streak (Off refill paths do not
/// reset/write the predictor; `note_reset` is Conditional-gated).
fn run_off_child() {
    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();

    // Default Off config; does not publish at construction. One
    // allocation on THIS thread binds TLS and settles Off — and this
    // thread never binds a second heap afterwards.
    let alloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
    // SAFETY: sound `GlobalAlloc` face; freed with the traffic below.
    let first = unsafe { alloc.alloc(layout) };
    assert!(!first.is_null(), "off-mode allocation must succeed");

    let seeded: u8 = 5;
    assert!(
        SeferAlloc::dbg_carve_cond_set_streak_for_current_thread(class_idx, seeded),
        "the heap must be bound for the streak seed"
    );
    assert_eq!(
        SeferAlloc::dbg_carve_cond_streak_for_current_thread(class_idx),
        Some(u32::from(seeded)),
        "the seed must be readable back before the traffic"
    );

    let (e0, _a0, _r0, s0, wa0, wr0) = SeferAlloc::dbg_carve_cond_counters();
    let h0 = SeferAlloc::dbg_carve_cond_hist_snapshot();

    let mut keep: Vec<*mut u8> = Vec::with_capacity(4096);
    keep.push(first);
    for _ in 0..4096 {
        // SAFETY: sound `GlobalAlloc` face; freed below exactly once.
        let p = unsafe { alloc.alloc(layout) };
        assert!(!p.is_null(), "off-mode allocation must succeed");
        keep.push(p);
    }
    // SAFETY: each pointer is a live block of exactly `layout`.
    for p in keep {
        unsafe { alloc.dealloc(p, layout) };
    }

    let (e1, _a1, _r1, s1, wa1, wr1) = SeferAlloc::dbg_carve_cond_counters();
    let h1 = SeferAlloc::dbg_carve_cond_hist_snapshot();
    assert!(
        e1 > e0,
        "eligible still counts every refill miss in Off mode"
    );
    assert_eq!(wa1 - wa0, 0, "no verdicts may be recorded in Off mode");
    assert_eq!(wr1 - wr0, 0, "no verdicts may be recorded in Off mode");
    assert_eq!(
        s1 - s0,
        0,
        "note_reset is Conditional-gated: no resets in Off mode"
    );
    assert_eq!(
        h1, h0,
        "no histogram writes may occur in Off mode (element-by-element)"
    );
    assert_eq!(
        SeferAlloc::dbg_carve_cond_streak_for_current_thread(class_idx),
        Some(u32::from(seeded)),
        "Off refill paths must not reset or write the predictor streak"
    );
    println!("P621_S0B_OK mode=off");
}

fn run_child(mode: &str) {
    match mode {
        "conditional" => run_conditional_child(),
        "unconditional" => run_unconditional_child(),
        "off" => run_off_child(),
        other => panic!("unknown child mode {other}"),
    }
}

#[test]
fn p621_s0b_refill_coverage() {
    // (4) L0 readable: the provisional constant (P622 §3.1-b).
    let l0 = SeferAlloc::dbg_carve_cond_streak_l0();
    assert!(l0 > 0, "the streak hint L0 must be nonzero");
    assert_eq!(l0, 4, "provisional constant L0 = 4 (P622 §3.1-b)");

    // Child dispatch: the re-exec'd binary runs only this test (--exact);
    // a mode env var selects the child body (fresh process per mode,
    // because the carve-first mode is first-config-wins).
    if let Ok(mode) = std::env::var(MODE_ENV) {
        run_child(&mode);
        return;
    }

    // Parent: invoke ALL child modes, assert exit success and the child
    // OK marker.
    for mode in ["conditional", "unconditional", "off"] {
        let output = Command::new(std::env::current_exe().unwrap())
            .args(["--exact", TEST_NAME, "--nocapture"])
            .env(MODE_ENV, mode)
            .output()
            .expect("spawn child test process");
        let stdout = String::from_utf8_lossy(&output.stdout);
        let stderr = String::from_utf8_lossy(&output.stderr);
        assert!(
            output.status.success(),
            "{mode} child failed (status {:?}):\nstdout:\n{stdout}\nstderr:\n{stderr}",
            output.status.code()
        );
        assert!(
            stdout.contains(&format!("P621_S0B_OK mode={mode}")),
            "{mode} child did not report OK:\nstdout:\n{stdout}\nstderr:\n{stderr}"
        );
    }
}
