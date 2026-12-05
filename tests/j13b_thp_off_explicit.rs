//! J13b: an explicit `Off` (with a budget set) publishes a tuple but
//! advises nothing and leaves the ledger untouched. On Linux the fresh Large
//! mapping is also checked for `nh` across its exact usable range. One scenario
//! per binary.

#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]

use std::alloc::Layout;

use sefer_alloc::{AllocCore, LargeCacheConfig, LargeThpMode, SegmentLayout};

const MIB: usize = 1024 * 1024;

#[cfg(all(target_os = "linux", not(miri)))]
#[derive(Debug)]
struct VmaEntry {
    start: usize,
    end: usize,
    flags: Vec<String>,
}

#[cfg(all(target_os = "linux", not(miri)))]
fn read_vmas() -> Vec<VmaEntry> {
    let text = std::fs::read_to_string("/proc/self/smaps")
        .expect("/proc/self/smaps must be readable for the explicit Off oracle");
    let mut current = None;
    let mut result = Vec::new();
    for line in text.lines() {
        let first = line.split_whitespace().next().unwrap_or("");
        if let Some((lo, hi)) = first.split_once('-').and_then(|(lo, hi)| {
            Some((
                usize::from_str_radix(lo, 16).ok()?,
                usize::from_str_radix(hi, 16).ok()?,
            ))
        }) {
            current = Some((lo, hi));
        } else if let Some(flags) = line.strip_prefix("VmFlags:") {
            let (start, end) = current.take().expect("VmFlags must follow VMA header");
            result.push(VmaEntry {
                start,
                end,
                flags: flags.split_whitespace().map(str::to_owned).collect(),
            });
        }
    }
    result
}

#[cfg(all(target_os = "linux", not(miri)))]
fn assert_exact_large_range_nh(core: &AllocCore, ptr: *mut u8, expected_nh: bool) {
    let (_, _, base, offset, _) = core.large_geometry_for_test(ptr).expect("Large geometry");
    assert_eq!(ptr.addr(), base + offset);
    let end = base
        .checked_add(core.dbg_span_usable_of(ptr))
        .expect("Large usable range end");
    let mut covered_until = base;
    let mut overlaps = 0;
    for vma in read_vmas() {
        let lo = vma.start.max(base);
        let hi = vma.end.min(end);
        if lo < hi {
            assert!(lo <= covered_until, "smaps VMA gap before {lo:#x}");
            assert_eq!(
                vma.flags.iter().any(|flag| flag == "nh"),
                expected_nh,
                "wrong explicit Off `nh` policy for VMA overlap {lo:#x}..{hi:#x}: {:?}",
                vma.flags
            );
            covered_until = covered_until.max(hi);
            overlaps += 1;
        }
    }
    assert!(overlaps > 0, "no smaps VMA covers {base:#x}..{end:#x}");
    assert_eq!(
        covered_until, end,
        "smaps must cover all {base:#x}..{end:#x}"
    );
}

#[test]
fn explicit_off_with_budget_never_advises_or_charges() {
    let cfg = LargeCacheConfig::new()
        .huge_page_mode(LargeThpMode::Off)
        .huge_page_block_min_bytes(0)
        .huge_page_budget_bytes(8 * MIB);
    let mut core = AllocCore::new_with_config(cfg).expect("primordial bootstrap");
    core.dbg_set_large_cache_budget(None);

    let tuple = AllocCore::dbg_thp_tuple();
    assert_eq!(tuple.mode, LargeThpMode::Off);
    assert_eq!(tuple.min_bytes, 0);
    assert_eq!(tuple.budget_bytes, 8 * MIB);

    let advised_before = AllocCore::dbg_thp_advised_bytes_total();
    let charged_before = AllocCore::dbg_thp_charged_total();
    let returned_before = AllocCore::dbg_thp_returned_total();
    let ledger_before = AllocCore::dbg_thp_ledger_used();
    let layout = Layout::from_size_align(16 * MIB, 8).unwrap();
    let p = core.alloc(layout);
    assert!(!p.is_null());
    assert_eq!(core.large_thp_charge_for_test(p), Some(0));
    assert_eq!(AllocCore::dbg_thp_advised_bytes_total(), advised_before);
    assert_eq!(AllocCore::dbg_thp_charged_total(), charged_before);
    assert_eq!(AllocCore::dbg_thp_returned_total(), returned_before);
    assert_eq!(AllocCore::dbg_thp_ledger_used(), ledger_before);
    #[cfg(all(target_os = "linux", not(miri)))]
    assert_exact_large_range_nh(&core, p, true);

    let aligned_layout = Layout::from_size_align(3 * MIB, SegmentLayout::SEGMENT)
        .expect("below-minimum SEGMENT-aligned layout");
    let aligned_advised_before = AllocCore::dbg_thp_advised_bytes_total();
    let aligned_charged_before = AllocCore::dbg_thp_charged_total();
    let aligned_returned_before = AllocCore::dbg_thp_returned_total();
    let aligned_ledger_before = AllocCore::dbg_thp_ledger_used();
    let aligned = core.alloc(aligned_layout);
    assert!(!aligned.is_null());
    assert_eq!(aligned.addr() % SegmentLayout::SEGMENT, 0);
    assert_eq!(
        core.dbg_reserved_capacity_of(aligned),
        core.dbg_span_usable_of(aligned)
    );
    assert_eq!(core.large_thp_charge_for_test(aligned), Some(0));
    assert_eq!(
        AllocCore::dbg_thp_advised_bytes_total(),
        aligned_advised_before
    );
    assert_eq!(AllocCore::dbg_thp_charged_total(), aligned_charged_before);
    assert_eq!(AllocCore::dbg_thp_returned_total(), aligned_returned_before);
    assert_eq!(AllocCore::dbg_thp_ledger_used(), aligned_ledger_before);
    #[cfg(all(target_os = "linux", not(miri)))]
    assert_exact_large_range_nh(&core, aligned, false);
    // SAFETY: `aligned` is live with its original layout.
    unsafe { core.dealloc(aligned, aligned_layout) };

    // SAFETY: `p` is live with its original layout.
    unsafe { core.dealloc(p, layout) };
    drop(core);
    assert_eq!(AllocCore::dbg_thp_returned_total(), returned_before);
    assert_eq!(AllocCore::dbg_thp_ledger_used(), ledger_before);
}
