//! Linux best-effort test for a refused `MADV_NOHUGEPAGE` attempt.
#![cfg(all(
    target_os = "linux",
    not(miri),
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    feature = "lazy-commit-fault-injection",
    not(feature = "numa-aware")
))]

use std::alloc::Layout;

use sefer_alloc::{AllocCore, LargeCacheConfig, LargeThpMode};

const MIB: usize = 1024 * 1024;

#[derive(Debug)]
struct Vma {
    start: usize,
    end: usize,
    flags: Vec<String>,
}

struct ResetAdviceFault;

impl Drop for ResetAdviceFault {
    fn drop(&mut self) {
        aligned_vmem::fault_injection::arm_fail_next_advise_range(0);
    }
}

fn smaps_vmas() -> Vec<Vma> {
    let text = std::fs::read_to_string("/proc/self/smaps")
        .expect("/proc/self/smaps must be readable for the fault-injection oracle");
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
            let (start, end) = current.take().expect("VmFlags must follow VMA header");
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

fn assert_exact_range_nh(core: &AllocCore, ptr: *mut u8, expected_nh: bool) {
    let (_, _, base, offset, _) = core
        .large_geometry_for_test(ptr)
        .expect("pointer must be a registered Large allocation");
    assert_eq!(ptr.addr(), base + offset);
    let span = core.dbg_span_usable_of(ptr);
    let end = base.checked_add(span).expect("usable span end");
    let mut covered_until = base;
    let mut overlaps = 0usize;
    for vma in smaps_vmas() {
        let lo = vma.start.max(base);
        let hi = vma.end.min(end);
        if lo >= hi {
            continue;
        }
        assert!(
            lo <= covered_until,
            "smaps gap before {lo:#x} in {base:#x}..{end:#x}"
        );
        assert_eq!(
            vma.flags.iter().any(|flag| flag == "nh"),
            expected_nh,
            "wrong `nh` for exact usable-range overlap {lo:#x}..{hi:#x}: {vma:?}"
        );
        covered_until = covered_until.max(hi);
        overlaps += 1;
    }
    assert!(overlaps > 0, "no smaps VMA covers {base:#x}..{end:#x}");
    assert_eq!(
        covered_until, end,
        "smaps must cover exact usable range {base:#x}..{end:#x}"
    );
}

#[test]
fn refused_nohugepage_is_best_effort_and_does_not_change_accounting() {
    let config = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(8 * MIB);
    let mut core = AllocCore::new_with_config(config).expect("primordial bootstrap");
    core.dbg_set_large_cache_budget(Some(0));
    assert_eq!(AllocCore::dbg_thp_tuple().mode, LargeThpMode::Always);
    assert_eq!(AllocCore::dbg_thp_tuple().min_bytes, 8 * MIB);
    assert_eq!(core.dbg_large_cache_budget(), Some(0));
    let _reset = ResetAdviceFault;

    let layout = Layout::from_size_align(3 * MIB, 8).expect("3 MiB layout");
    let advised_before = AllocCore::dbg_thp_advised_bytes_total();
    let charged_before = AllocCore::dbg_thp_charged_total();
    let returned_before = AllocCore::dbg_thp_returned_total();
    let ledger_before = AllocCore::dbg_thp_ledger_used();
    aligned_vmem::fault_injection::arm_fail_next_advise_range(1);
    let refused = core.alloc(layout);
    assert!(
        !refused.is_null(),
        "advice refusal must not fail allocation"
    );
    assert_eq!(core.large_thp_charge_for_test(refused), Some(0));
    assert_eq!(AllocCore::dbg_thp_advised_bytes_total(), advised_before);
    assert_eq!(AllocCore::dbg_thp_charged_total(), charged_before);
    assert_eq!(AllocCore::dbg_thp_returned_total(), returned_before);
    assert_eq!(AllocCore::dbg_thp_ledger_used(), ledger_before);
    assert_exact_range_nh(&core, refused, false);

    let accepted = core.alloc(layout);
    assert!(!accepted.is_null());
    assert_eq!(core.large_thp_charge_for_test(accepted), Some(0));
    assert_eq!(AllocCore::dbg_thp_advised_bytes_total(), advised_before);
    assert_eq!(AllocCore::dbg_thp_charged_total(), charged_before);
    assert_eq!(AllocCore::dbg_thp_returned_total(), returned_before);
    assert_eq!(AllocCore::dbg_thp_ledger_used(), ledger_before);
    assert_exact_range_nh(&core, accepted, true);

    // SAFETY: both allocations are live with their original layouts.
    unsafe {
        core.dealloc(accepted, layout);
        core.dealloc(refused, layout);
    }
}
