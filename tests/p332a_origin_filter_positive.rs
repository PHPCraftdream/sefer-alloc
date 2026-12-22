//! Task #332 stage A chunk 2: origin-filter probe under a POSITIVE mode —
//! one process-global policy (Always, minimum 1 MiB, origins
//! ReallocMoveOnly, extent UsablePrefix, budget 4 MiB). With the Alloc
//! origin DISALLOWED while the mode still offers positive advice: a fresh
//! allocation is filtered before any advice submission, so every
//! positive-attempt and submitted-byte telemetry counter stays at zero, the
//! budget ledger is untouched, and the fresh mapping is NOT pinned `nh`
//! (the filter precedes the Off/min branches and no positive hint is
//! issued). The allowed ReallocMove origin on a realloc move submits real
//! positive bytes (clamped by the 4 MiB budget), proving the filter is
//! origin-specific, not a blanket suppression. Negative control: reverting
//! the filter would let the disallowed Alloc origin submit advice and move
//! the zero assertions below.
//!
//! Best-effort `smaps` `nh` oracle: the whole test is skipped when sysfs
//! reports the active THP mode as explicitly `never` or is unreadable, and
//! `hg` is deliberately NOT asserted on the allowed positive path (the
//! kernel may refuse a hint) — the telemetry counters above are the
//! authoritative pre-outcome submission evidence.
#![cfg(all(
    target_os = "linux",
    not(miri),
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    not(feature = "exact-span-large")
))]

use std::alloc::Layout;

use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpRuntime;
use sefer_alloc::{AllocCore, LargeCacheConfig, LargeThpMode, ThpExtent, ThpOrigins};

const MIB: usize = 1024 * 1024;
const BUDGET: usize = 4 * MIB;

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

/// Every VMA overlapping the exact usable span of `ptr` must NOT carry `nh`
/// (the overlaps must cover the span without gaps; adjacent/split VMAs are
/// valid). Positive-advice hint REFUSAL by the kernel is never checked here:
/// `hg` is not asserted because the kernel may decline the hint.
fn assert_range_no_nh(core: &AllocCore, ptr: *mut u8) {
    let span = core.dbg_span_usable_of(ptr);
    let base = core
        .large_geometry_for_test(ptr)
        .expect("pointer must be a registered Large allocation")
        .2;
    let end = base
        .checked_add(span)
        .expect("Large span end must not overflow");
    let mut covered_until = base;
    let mut overlaps = 0usize;
    for vma in smaps_vmas() {
        let overlap_start = vma.start.max(base);
        let overlap_end = vma.end.min(end);
        if overlap_start >= overlap_end {
            continue;
        }
        assert!(
            overlap_start <= covered_until,
            "VMA gap in Large range {base:#x}..{end:#x}"
        );
        assert!(
            !vma.flags.iter().any(|flag| flag == "nh"),
            "unexpected `nh` pin within Large range {base:#x}..{end:#x}: {vma:?}"
        );
        covered_until = covered_until.max(overlap_end);
        overlaps += 1;
    }
    assert!(
        overlaps > 0,
        "smaps contains no VMA for {base:#x}..{end:#x}"
    );
    assert_eq!(covered_until, end, "smaps VMAs must cover the Large range");
}

#[test]
fn positive_mode_disallowed_alloc_origin_submits_nothing_and_allowed_move_submits() {
    let config = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(MIB)
        .huge_page_origins(ThpOrigins::ReallocMoveOnly)
        .huge_page_extent(ThpExtent::UsablePrefix)
        .huge_page_budget_bytes(BUDGET);
    let mut core = AllocCore::new_with_config(config).expect("primordial bootstrap");
    let resolved = AllocCore::dbg_thp_tuple();
    assert_eq!(resolved.mode, LargeThpMode::Always);
    assert_eq!(resolved.origins, ThpOrigins::ReallocMoveOnly);
    assert_eq!(resolved.extent, ThpExtent::UsablePrefix);

    // (1) Ordinary fresh 2 MiB allocation with the Alloc origin DISALLOWED:
    // the origin filter runs before any advice submission, so NO
    // positive-advice attempt counter moves on ANY origin, NO bytes are
    // submitted, and the budget ledger is untouched. The positive counter
    // records submissions PRE-outcome, so its zero delta is a filter fact,
    // not a kernel-refusal fact.
    let before = ThpRuntime::dbg_fresh_advice_telemetry();
    let l2 = Layout::from_size_align(2 * MIB, 8).expect("2 MiB layout");
    let p = core.alloc(l2);
    assert!(!p.is_null(), "2 MiB Large allocation must succeed");
    let after = ThpRuntime::dbg_fresh_advice_telemetry();
    assert_eq!(
        after[0][0] - before[0][0],
        0,
        "disallowed Alloc origin: no advice attempt (filter is pre-outcome)"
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
        after[1][1] - before[1][1],
        0,
        "no ReallocMove submitted bytes from a plain alloc"
    );
    assert_eq!(
        ThpRuntime::charged_total(),
        0,
        "filtered Alloc origin must not charge the budget"
    );
    assert_eq!(
        ThpRuntime::ledger().used(),
        0,
        "filter short-circuit must not touch the ledger"
    );
    // The denied Alloc mapping is NOT pinned: no positive hint was issued
    // and no negative pin ran either.
    assert_range_no_nh(&core, p);

    // (2) Realloc move 2 MiB → 8 MiB with the ALLOWED ReallocMove origin:
    // positive advice IS attempted and real bytes are submitted (clamped by
    // the 4 MiB budget); the ledger stays within budget.
    let grown = unsafe { core.realloc(p, l2, 8 * MIB) };
    assert!(!grown.is_null(), "2 MiB → 8 MiB realloc move must succeed");
    let l8 = Layout::from_size_align(8 * MIB, 8).expect("8 MiB layout");
    let after_move = ThpRuntime::dbg_fresh_advice_telemetry();
    assert!(
        after_move[1][0] - after[1][0] >= 1,
        "allowed ReallocMove origin: at least one positive advice attempt"
    );
    let submitted = after_move[1][1] - after[1][1];
    assert!(
        submitted > 0,
        "allowed ReallocMove origin: positive advice must submit bytes"
    );
    assert!(
        submitted <= BUDGET as u64,
        "positive submission must respect the 4 MiB budget clamp (got {submitted})"
    );
    assert_eq!(
        after_move[0][0] - after[0][0],
        0,
        "Alloc origin stays disallowed on the move leg too"
    );
    assert_eq!(
        after_move[0][1] - after[0][1],
        0,
        "no Alloc-origin submitted bytes on the move leg"
    );
    assert!(
        ThpRuntime::ledger().used() <= BUDGET,
        "ledger must stay within the 4 MiB budget"
    );
    // The allowed positive path issued a hint; the kernel may refuse it, so
    // only `nh` absence (never `hg`) is asserted on the grown mapping.
    assert_range_no_nh(&core, grown);

    // SAFETY: each pointer holds its layout's bytes and is live.
    unsafe { core.dealloc(grown, l8) };
}
