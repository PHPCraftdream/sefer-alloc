//! Task #395 (P423) acceptance: the FRESH `AdviceEvent` recorded by
//! `advise_fresh_large` must carry the EFFECTIVE per-origin minimum in its
//! `VALUE` word and the correct `threshold_eligible()` bit, per origin.
//!
//! Counterfactual (old source): on the pre-fix source this file FAILS because
//! the ReallocMove FRESH event records `VALUE = 8 MiB` (the shared
//! `tuple.min_bytes`) and `threshold_eligible() == false` in BOTH move cases
//! (knob-enabled and knob-less); the old advice attempt itself still happens
//! for the knob-enabled move (case A counter delta >= 1 already held).
//!
//! `AdviceCapture` and the global tuple publication are both one-shot,
//! process-global, so the three scenarios run as isolated children of this
//! integration-test binary (established `current_exe` + `--exact` + env-case
//! pattern, as in tests/j13b_advice_capture_native.rs): each child publishes
//! at most one config and runs one capture. `AdviceCapture::begin_native()`
//! is called before the relevant allocation and the FRESH event matching the
//! requested 4 MiB is snapshotted.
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

use aligned_vmem::{AdviceCapture as Capture, AdviceEvent as Event};

const MIB: usize = 1024 * 1024;
const ENV: &str = "P423_FRESH_EFFECTIVE_THRESHOLD_CASE";
const NAME: &str = "p423_fresh_event_effective_threshold";
const DEFAULT_MIN: usize = 8 * MIB;
const REALLOC_MIN: usize = MIB;
const DST: usize = 4 * MIB;
const SRC: usize = 64 * 1024;

#[test]
fn p423_fresh_event_effective_threshold() {
    let case = match std::env::var(ENV) {
        Ok(case) => case,
        Err(std::env::VarError::NotPresent) => {
            for case in ["move-knob", "fresh-alloc-knob", "move-no-knob"] {
                let status = std::process::Command::new(std::env::current_exe().expect("exe"))
                    .args(["--exact", NAME, "--nocapture"])
                    .env(ENV, case)
                    .status()
                    .expect("isolated child");
                assert!(status.success(), "child failed: {case}");
            }
            return;
        }
        Err(std::env::VarError::NotUnicode(_)) => panic!("case is not UTF-8"),
    };
    match case.as_str() {
        "move-knob" => move_knob(),
        "fresh-alloc-knob" => fresh_alloc_knob(),
        "move-no-knob" => move_no_knob(),
        _ => panic!("unknown case {case}"),
    }
}

fn fresh_matching(requested: usize) -> Event {
    let snapshot = Capture::snapshot().expect("closed capture");
    let mut found = None;
    for event in &snapshot.records {
        if event.kind() == Event::FRESH
            && usize::try_from(event.words()[Event::REQUESTED])
                .expect("REQUESTED should fit in usize")
                == requested
        {
            assert!(
                found.is_none(),
                "multiple FRESH events for {requested} bytes"
            );
            found = Some(*event);
        }
    }
    found.expect("FRESH event for the requested size")
}

fn publish_knob() {
    let first_cfg = sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_realloc_min_bytes(REALLOC_MIN);
    drop(sefer_alloc::AllocCore::new_with_config(first_cfg).expect("bootstrap"));
}

static A: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);

fn move_knob() {
    use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpRuntime;
    publish_knob();
    Capture::begin_native().expect("capture");
    let l_src = Layout::from_size_align(SRC, 8).expect("src layout");
    // SAFETY: `A` is the process global allocator; layout is valid.
    let small = unsafe { A.alloc(l_src) };
    assert!(!small.is_null());
    let before = ThpRuntime::dbg_fresh_advice_telemetry();
    // SAFETY: `A` is the process global allocator; layout is valid.
    let moved = unsafe { A.realloc(small, l_src, DST) };
    assert!(!moved.is_null());
    assert_ne!(moved.addr(), small.addr(), "real Small → Large move");
    let after = ThpRuntime::dbg_fresh_advice_telemetry();
    let event = fresh_matching(DST);
    assert_eq!(
        usize::try_from(event.words()[Event::VALUE]).expect("VALUE should fit in usize"),
        REALLOC_MIN
    );
    assert!(
        event.threshold_eligible(),
        "requested 4 MiB >= 1 MiB effective ReallocMove minimum: below-threshold bit is false"
    );
    assert!(
        after[1][0] - before[1][0] >= 1,
        "ReallocMove attempt occurred"
    );
    // SAFETY: pointer is live with exactly its layout's bytes.
    unsafe {
        A.dealloc(moved, Layout::from_size_align(DST, 8).expect("dst layout"));
    }
}

fn fresh_alloc_knob() {
    use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpRuntime;
    publish_knob();
    Capture::begin_native().expect("capture");
    let l = Layout::from_size_align(DST, 8).expect("layout");
    let before = ThpRuntime::dbg_fresh_advice_telemetry();
    // SAFETY: `A` is the process global allocator; layout is valid.
    let ptr = unsafe { A.alloc(l) };
    assert!(!ptr.is_null());
    let after = ThpRuntime::dbg_fresh_advice_telemetry();
    let event = fresh_matching(DST);
    assert_eq!(
        usize::try_from(event.words()[Event::VALUE]).expect("VALUE should fit in usize"),
        DEFAULT_MIN
    );
    assert!(!event.threshold_eligible());
    assert_eq!(after[0][0] - before[0][0], 0, "no Alloc attempt");
    assert_eq!(after[1][0] - before[1][0], 0, "no ReallocMove attempt");
    // SAFETY: pointer is live with exactly its layout's bytes.
    unsafe { A.dealloc(ptr, l) };
}

fn move_no_knob() {
    use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpRuntime;
    Capture::begin_native().expect("capture");
    let l_src = Layout::from_size_align(SRC, 8).expect("src layout");
    // SAFETY: `A` is the process global allocator; layout is valid.
    let small = unsafe { A.alloc(l_src) };
    assert!(!small.is_null());
    let before = ThpRuntime::dbg_fresh_advice_telemetry();
    // SAFETY: `A` is the process global allocator; layout is valid.
    let moved = unsafe { A.realloc(small, l_src, DST) };
    assert!(!moved.is_null());
    assert_ne!(moved.addr(), small.addr(), "real Small → Large move");
    let after = ThpRuntime::dbg_fresh_advice_telemetry();
    let event = fresh_matching(DST);
    assert_eq!(
        usize::try_from(event.words()[Event::VALUE]).expect("VALUE should fit in usize"),
        DEFAULT_MIN
    );
    assert!(!event.threshold_eligible());
    assert_eq!(after[1][0] - before[1][0], 0, "no ReallocMove attempt");
    assert_eq!(after[0][0] - before[0][0], 0, "no Alloc attempt");
    // SAFETY: pointer is live with exactly its layout's bytes.
    unsafe {
        A.dealloc(moved, Layout::from_size_align(DST, 8).expect("dst layout"));
    }
}
