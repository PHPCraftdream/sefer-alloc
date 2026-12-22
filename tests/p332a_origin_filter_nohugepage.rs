//! Task #332 stage A chunk 2: origin-filter probe — one process-global
//! policy (Off, origins ReallocMoveOnly). With the Alloc origin DISALLOWED:
//! a fresh allocation attempts neither advice nor the Off-mode NOHUGEPAGE
//! origin still takes the Off-mode pin on a realloc move — when the kernel
//! accepts MADV_NOHUGEPAGE (`nh` present) — proving the filter is
//! origin-specific, not a blanket suppression. The NOHUGEPAGE pin is
//! best effort: kernel refusal (`nh` absent) is an accepted outcome for the
//! allowed leg and must not fail the test or be conflated with a budget
//! mutation; the ledger/charged checks below cover the latter. An
//! independent same-process CONTROL (a fresh aligned-vmem reservation on
//! which `try_disable_transparent_huge_pages()` is actually called, its own
//! `smaps` VmFlags checked) decides whether MADV_NOHUGEPAGE genuinely works
//! in this process: when it does, the allowed leg MUST show `nh` (a refusal
//! there is a regression); when the control is refused, the allowed leg's
//! `nh` check is explicitly reported as skipped. The
//! negative control is strict in both directions: reverting the filter (or
//! its packing) would let the disallowed Alloc origin reach the Off pin —
//! the `nh`-absence assertion on the Alloc mapping fails — and applying
//! NOHUGEPAGE to the disallowed origin fails the same assertion.
// `medium-classes` adds an EXACT 1 MiB size class: the (1) step below
// allocates 1 MiB and observes its Large mapping, which requires the
// request to be Large-classified, so this file must be compiled out
// under `medium-classes` (which transitively excludes the 1.25/1.5/1.75
// MiB `medium-classes-wide` extras too — they imply `medium-classes`).
#![cfg(all(
    target_os = "linux",
    not(miri),
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    not(feature = "medium-classes")
))]

use std::alloc::Layout;

use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpRuntime;
use sefer_alloc::{AllocCore, LargeCacheConfig, LargeThpMode, ThpOrigins};

const MIB: usize = 1024 * 1024;

#[derive(Debug)]
struct Vma {
    start: usize,
    end: usize,
    flags: Vec<String>,
}

// Host independence (review correction): no early return on the sysfs THP
// mode. `MADV_NOHUGEPAGE` / `MADV_HUGEPAGE` set VM flags whatever the global
// mode, and the counters and ledger assertions below are pure
// allocator-internal facts, so they run on every Linux host. Only the
// `/proc/self/smaps` VMA oracle needs the proc filesystem (an environment
// failure, not a skip).

fn smaps_vmas() -> Vec<Vma> {
    let text = std::fs::read_to_string("/proc/self/smaps")
        .expect("/proc/self/smaps must be readable for the Linux THP origin-filter oracle");
    let mut result = Vec::new();
    let mut current: Option<(usize, usize)> = None;
    for line in text.lines() {
        let first = line.split_whitespace().next().unwrap_or("");
        if let Some((start, end)) = first.split_once('-').and_then(|(start, end)| {
            Some((
                usize::from_str_radix(start, 16).ok()?,
                usize::from_str_radix(end, 16).ok()?,
            ))
        }) {
            current = Some((start, end));
        } else if let Some(flags) = line.strip_prefix("VmFlags:") {
            let (start, end) = current.take().expect("VmFlags must follow a VMA header");
            result.push(Vma {
                start,
                end,
                flags: flags.split_whitespace().map(str::to_owned).collect(),
            });
        }
    }
    result.sort_by_key(|vma| vma.start);
    result
}

/// Whether ANY overlapping smaps VMA in `[base, base + span)` carries `nh`
/// (mixed states are a bug). Generic range form, shared by the allocator
/// observations and the independent aligned-vmem control below.
fn range_nh_state(base: usize, span: usize) -> bool {
    let end = base
        .checked_add(span)
        .expect("observed range end must not overflow");
    let mut covered_until = base;
    let mut overlaps = 0usize;
    let mut observed: Option<bool> = None;
    for vma in smaps_vmas() {
        let overlap_start = vma.start.max(base);
        let overlap_end = vma.end.min(end);
        if overlap_start >= overlap_end {
            continue;
        }
        assert!(
            overlap_start <= covered_until,
            "VMA gap in range {base:#x}..{end:#x}"
        );
        let has_nh = vma.flags.iter().any(|flag| flag == "nh");
        match observed {
            Some(prev) => assert_eq!(
                prev, has_nh,
                "mixed `nh` policy within range {base:#x}..{end:#x}: {vma:?}"
            ),
            None => observed = Some(has_nh),
        }
        covered_until = covered_until.max(overlap_end);
        overlaps += 1;
    }
    assert!(
        overlaps > 0,
        "smaps contains no VMA for {base:#x}..{end:#x}"
    );
    assert_eq!(covered_until, end, "smaps VMAs must cover the range");
    observed.expect("at least one overlapping VMA checked above")
}

/// Whether the Off-mode `MADV_NOHUGEPAGE` pin was applied to the exact
/// usable span of `ptr` (delegates to [`range_nh_state`]).
fn observe_range_nh(core: &AllocCore, ptr: *mut u8) -> bool {
    let span = core.dbg_span_usable_of(ptr);
    let base = core
        .large_geometry_for_test(ptr)
        .expect("pointer must be a registered Large allocation")
        .2;
    range_nh_state(base, span)
}

/// Outcome of the allowed ReallocMove leg's Off-mode NOHUGEPAGE attempt,
/// kept as a named enum so the assertion covers both real outcomes
/// explicitly instead of being a vacuous boolean tautology.
#[derive(Debug, PartialEq, Eq)]
enum NohugepageOutcome {
    /// Kernel accepted `MADV_NOHUGEPAGE`: every overlapping VMA carries `nh`.
    Supported,
    /// Kernel refused the best-effort advice: no overlapping VMA carries `nh`.
    Refused,
}

#[test]
fn disallowed_alloc_origin_attempts_nothing_and_pins_nothing() {
    let config = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Off)
        .huge_page_origins(ThpOrigins::ReallocMoveOnly);
    let mut core = AllocCore::new_with_config(config).expect("primordial bootstrap");
    let resolved = AllocCore::dbg_thp_tuple();
    assert_eq!(resolved.mode, LargeThpMode::Off);
    assert_eq!(resolved.origins, ThpOrigins::ReallocMoveOnly);

    // (1) Fresh Alloc-origin allocation with Alloc DISALLOWED: the filter
    // returns before the Off-mode NOHUGEPAGE branch, so the mapping is NOT
    // pinned and no advice counter moves.
    let before = ThpRuntime::dbg_fresh_advice_telemetry();
    let l1 = Layout::from_size_align(MIB, 8).expect("1 MiB layout");
    let p = core.alloc(l1);
    assert!(!p.is_null());
    let after = ThpRuntime::dbg_fresh_advice_telemetry();
    assert_eq!(
        after[0][0] - before[0][0],
        0,
        "disallowed Alloc origin: no advice attempt"
    );
    assert_eq!(
        after[0][1] - before[0][1],
        0,
        "disallowed Alloc origin: no submitted bytes"
    );
    assert_eq!(
        after[1][0] - before[1][0],
        0,
        "no ReallocMove attempt from a plain alloc"
    );
    assert_eq!(
        ThpRuntime::ledger().used(),
        0,
        "filter short-circuit must not touch the budget"
    );
    // Negative control: the disallowed Alloc mapping must definitely NOT
    // carry `nh`. With a SUPPORTED control (below) this is positive
    // evidence; without one it still rejects filter/policy mutants that
    // would pin the disallowed origin.
    assert!(
        !observe_range_nh(&core, p),
        "disallowed Alloc origin must have `nh` absent"
    );

    // (1b) Independent same-process control (task #332 stage A review
    // correction D): create ANOTHER fresh mapping via the existing safe
    // aligned-vmem API and actually call the SAME
    // `Reservation::try_disable_transparent_huge_pages()` the allocator's
    // Off-mode pin uses, then check the control's own `smaps` VmFlags. This
    // gives the allowed leg's `nh` observation an in-process ground truth:
    // if the control's call is accepted AND its VMA carries `nh`,
    // MADV_NOHUGEPAGE demonstrably works in this process and the allowed
    // mapping MUST be pinned; if the call is refused, the `nh` requirement
    // on the allowed leg is explicitly reported as skipped (kernel refusal),
    // never silently passed.
    const CONTROL_SPAN: usize = 2 * MIB;
    let control =
        aligned_vmem::reserve_aligned(CONTROL_SPAN, CONTROL_SPAN).expect("control reservation");
    let control_call_ok = control.try_disable_transparent_huge_pages().is_ok();
    let control_supported =
        control_call_ok && range_nh_state(control.as_ptr().addr(), control.len());
    if control_call_ok && !control_supported {
        panic!("control: MADV_NOHUGEPAGE call accepted but the control VMA does not carry `nh`");
    }

    // (2) Realloc move with the ALLOWED ReallocMove origin: the Off-mode pin
    // still applies to the fresh destination mapping — the filter is
    // origin-specific, and the pin is not a budget mutation.
    let grown = unsafe { core.realloc(p, l1, 8 * MIB) };
    assert!(!grown.is_null());
    let l8 = Layout::from_size_align(8 * MIB, 8).expect("8 MiB layout");
    // Best effort: acceptance (`nh` present) and kernel refusal (`nh`
    // absent) are both valid outcomes; neither is a budget mutation (the
    // charged/ledger assertions below still hold in both branches).
    let outcome = if observe_range_nh(&core, grown) {
        NohugepageOutcome::Supported
    } else {
        NohugepageOutcome::Refused
    };
    match (control_supported, outcome) {
        // The control proves MADV_NOHUGEPAGE works in this process: the
        // allowed ReallocMove mapping MUST carry `nh`.
        (true, NohugepageOutcome::Supported) => {
            eprintln!("[allowed ReallocMove leg: Off-mode NOHUGEPAGE supported (`nh` present), independently control-confirmed]");
        }
        (true, refused @ NohugepageOutcome::Refused) => {
            panic!(
                "allowed ReallocMove leg must be pinned (`nh` present) — the same-process \
                 control proves MADV_NOHUGEPAGE works, so {refused:?} is a filter/pin regression"
            );
        }
        // The control's call was refused: MADV_NOHUGEPAGE is genuinely
        // unavailable here, so the allowed leg's `nh` check is explicitly
        // reported as skipped — NOT silently passed.
        (false, outcome) => {
            eprintln!(
                "[allowed ReallocMove leg: nh check SKIPPED — control reservation refused \
                 MADV_NOHUGEPAGE (call ok: {control_call_ok}); observed {outcome:?} is \
                 best-effort, not evidence]"
            );
        }
    }
    let after_move = ThpRuntime::dbg_fresh_advice_telemetry();
    // Off mode never issues positive advice for ANY origin.
    assert_eq!(
        after_move[1][0] - after[1][0],
        0,
        "Off mode: no positive ReallocMove attempt"
    );
    assert_eq!(
        after_move[0][0], after[0][0],
        "Off mode: no positive Alloc attempt"
    );
    assert_eq!(
        ThpRuntime::charged_total(),
        0,
        "Off mode never charges the budget"
    );
    assert_eq!(
        ThpRuntime::ledger().used(),
        0,
        "pin (supported or refused) must not be a budget mutation"
    );

    // SAFETY: each pointer holds its layout's bytes and is live.
    unsafe { core.dealloc(grown, l8) };
}
