//! Linux activation oracle for Large `MADV_NOHUGEPAGE` policy. This inspects
//! the exact allocator geometry from `/proc/self/smaps`, not AdviceCapture.
//! A positive cache hit may inherit a mapping without `nh`; hit-counter deltas
//! below prove that the cache path was actually exercised.
#![cfg(all(
    target_os = "linux",
    not(miri),
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "alloc-stats",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]

use std::alloc::Layout;

use sefer_alloc::{AllocCore, LargeCacheConfig, LargeThpMode, SegmentLayout};

const MIB: usize = 1024 * 1024;
const MINIMUM: usize = 8 * MIB;

#[derive(Debug)]
struct Vma {
    start: usize,
    end: usize,
    flags: Vec<String>,
}

fn skip_if_thp_never_or_unreadable() -> bool {
    let enabled = match std::fs::read_to_string("/sys/kernel/mm/transparent_hugepage/enabled") {
        Ok(enabled) => enabled,
        Err(error) => {
            eprintln!("[nh oracle skipped: cannot read transparent_hugepage/enabled: {error}]");
            return true;
        }
    };
    let selected = enabled
        .split_whitespace()
        .find(|mode| mode.starts_with('['));
    if selected == Some("[never]") {
        eprintln!("[nh oracle skipped: active THP mode is explicitly never]");
        return true;
    }
    false
}

fn smaps_vmas() -> Vec<Vma> {
    let text = std::fs::read_to_string("/proc/self/smaps")
        .expect("/proc/self/smaps must be readable for the Linux THP activation oracle");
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

/// Check every VMA intersecting the exact usable Large span, and prove there
/// is no gap between the first and last byte. Adjacent or split VMAs are valid.
fn assert_range_nh(core: &AllocCore, ptr: *mut u8, expected: bool) {
    let span = core.dbg_span_usable_of(ptr);
    assert_range_flags(core, ptr, span, expected, None);
}

fn assert_range_flags(
    core: &AllocCore,
    ptr: *mut u8,
    span: usize,
    expected_nh: bool,
    expected_hg: Option<bool>,
) {
    let (_, _, base, payload_offset, _) = core
        .large_geometry_for_test(ptr)
        .expect("pointer must be a registered Large allocation");
    assert_eq!(ptr.addr(), base + payload_offset);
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
            "VMA gap in exact Large range {base:#x}..{end:#x}; previous coverage ends at {covered_until:#x}, next VMA is {vma:?}"
        );
        let has_nh = vma.flags.iter().any(|flag| flag == "nh");
        let has_hg = vma.flags.iter().any(|flag| flag == "hg");
        assert_eq!(
            has_nh, expected_nh,
            "wrong VmFlags `nh` policy for overlap {overlap_start:#x}..{overlap_end:#x} within Large range {base:#x}..{end:#x}: {vma:?}"
        );
        if let Some(expected_hg) = expected_hg {
            assert_eq!(
                has_hg, expected_hg,
                "wrong VmFlags `hg` policy for overlap {overlap_start:#x}..{overlap_end:#x} within Large range {base:#x}..{end:#x}: {vma:?}"
            );
        }
        covered_until = covered_until.max(overlap_end);
        overlaps += 1;
    }
    assert!(
        overlaps > 0,
        "smaps contains no VMA for {base:#x}..{end:#x}"
    );
    assert_eq!(
        covered_until, end,
        "smaps VMAs must continuously cover exact Large range {base:#x}..{end:#x}"
    );
}

fn rounded_large_span(hdr_aligned: usize, request_size: usize) -> usize {
    let needed = hdr_aligned.checked_add(request_size).expect("span input");
    #[cfg(feature = "exact-span-large")]
    let quantum = aligned_vmem::page_size();
    #[cfg(not(feature = "exact-span-large"))]
    let quantum = SegmentLayout::SEGMENT;
    needed
        .div_ceil(quantum)
        .checked_mul(quantum)
        .expect("rounded span")
}

#[test]
fn large_thp_nohugepage_cache_safe_policy() {
    if skip_if_thp_never_or_unreadable() {
        return;
    }
    let page = aligned_vmem::page_size();
    // Only the exact-span + reserved-capacity CI feature row sets the threshold
    // just above 15 MiB while remaining inside the 16 MiB reservation.
    let min_eligible_request = if cfg!(all(
        feature = "exact-span-large",
        feature = "large-reserved-capacity"
    )) {
        15 * MIB + page / 2
    } else {
        MINIMUM + page / 2
    };
    let config = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(min_eligible_request);
    let mut core = AllocCore::new_with_config(config).expect("primordial bootstrap");
    // Keep the large cache unbounded through the later deposit/reuse scenarios.
    core.dbg_set_large_cache_budget(None);
    assert_eq!(AllocCore::dbg_thp_tuple().mode, LargeThpMode::Always);
    assert_eq!(AllocCore::dbg_thp_tuple().min_bytes, min_eligible_request);
    #[cfg(all(feature = "exact-span-large", feature = "large-reserved-capacity"))]
    {
        let two_mib = Layout::from_size_align(2 * MIB, 2 * MIB).expect("aligned 2 MiB layout");
        let fresh = core.alloc(two_mib);
        assert!(!fresh.is_null());
        let before = core
            .large_geometry_for_test(fresh)
            .expect("fresh reserved Large");
        assert_eq!(before.3, 2 * MIB);
        assert_eq!(core.dbg_span_usable_of(fresh), 4 * MIB);
        assert!(before.4 >= 16 * MIB);
        assert_eq!(before.4, 16 * MIB);
        assert_range_nh(&core, fresh, false);
        let hits_before = core.dbg_large_cache_hits();
        // SAFETY: `fresh` is live with its original 2 MiB layout.
        unsafe { core.dealloc(fresh, two_mib) };

        let three_mib = Layout::from_size_align(3 * MIB, 8).expect("3 MiB layout");
        let reused = core.alloc(three_mib);
        assert!(!reused.is_null());
        assert_eq!(core.dbg_large_cache_hits() - hits_before, 1);
        let after_hit = core
            .large_geometry_for_test(reused)
            .expect("cache-hit Large");
        assert_eq!(
            (after_hit.0, after_hit.1, after_hit.2, after_hit.4),
            (before.0, before.1, before.2, before.4)
        );
        assert!(after_hit.3 < before.3, "cache hit lowers payload offset");
        assert_eq!(after_hit.3, page);
        assert!(
            after_hit.3 + min_eligible_request <= before.4,
            "eligible minimum must fit the preserved 16 MiB reservation"
        );
        assert_eq!(core.dbg_span_usable_of(reused), 4 * MIB);
        assert_range_nh(&core, reused, false);

        // SAFETY: the cache-hit pointer is live with `three_mib`; the eligible minimum fits
        // the original 16 MiB reserved capacity and successful realloc consumes it.
        let grown = unsafe { core.realloc(reused, three_mib, min_eligible_request) };
        assert_eq!(grown, reused, "reserved capacity permits in-place growth");
        let after_growth = core.large_geometry_for_test(grown).expect("grown Large");
        assert_eq!(
            (
                after_growth.0,
                after_growth.1,
                after_growth.2,
                after_growth.4
            ),
            (before.0, before.1, before.2, before.4)
        );
        assert_eq!(after_growth.3, after_hit.3);
        assert!(
            core.dbg_span_usable_of(grown) >= after_hit.3 + min_eligible_request,
            "realloc must commit the eligible payload end inside the preserved 16 MiB reservation"
        );
        assert_range_nh(&core, grown, false);
        let eligible_layout =
            Layout::from_size_align(min_eligible_request, 8).expect("eligible layout");
        // Flush the cache before this eligible dealloc: the grown mapping must
        // not be stored (budget `Some(0)`), otherwise it would shadow the later
        // below-minimum deposit and alter the expected `nh` chain.
        core.dbg_set_large_cache_budget(Some(0));
        // SAFETY: `grown` is live with the eligible layout.
        unsafe { core.dealloc(grown, eligible_layout) };
    }
    // From here on, cap the large cache so every deposit is immediately flushed:
    // `small`, the eligible 16 MiB block, and the boundary probe must not linger
    // as stale cache candidates for later same-sized requests.
    core.dbg_set_large_cache_budget(Some(0));
    let safe_below = Layout::from_size_align(4 * MIB, 8).expect("4 MiB layout");
    let small = core.alloc(safe_below);
    assert!(!small.is_null());
    let (_, _, small_base, small_offset, _) = core
        .large_geometry_for_test(small)
        .expect("fresh below-minimum Large");
    assert_eq!(small.addr(), small_base + small_offset);
    let small_span = core.dbg_span_usable_of(small);
    let small_reserved = core.dbg_reserved_capacity_of(small);
    let minimum_cache_span = rounded_large_span(page, min_eligible_request);
    #[cfg(feature = "large-reserved-capacity")]
    {
        assert!(small_reserved >= minimum_cache_span);
        assert_range_nh(&core, small, false);
    }
    #[cfg(not(feature = "large-reserved-capacity"))]
    {
        assert_eq!(small_reserved, small_span);
        assert!(small_span < minimum_cache_span);
        assert_range_nh(&core, small, true);
    }
    #[cfg(feature = "large-reserved-capacity")]
    {
        // SAFETY: `small` is live with its original layout; successful realloc consumes it.
        let grown = unsafe { core.realloc(small, safe_below, min_eligible_request) };
        assert_eq!(grown, small, "reserved capacity must allow in-place growth");
        assert_range_nh(&core, grown, false);
        let grown_layout =
            Layout::from_size_align(min_eligible_request, 8).expect("minimum layout");
        // SAFETY: `grown` is live with the new layout.
        unsafe { core.dealloc(grown, grown_layout) };
    }
    #[cfg(not(feature = "large-reserved-capacity"))]
    // SAFETY: `small` is live with its original layout.
    unsafe {
        core.dealloc(small, safe_below)
    };

    let aligned_below = Layout::from_size_align(3 * MIB, SegmentLayout::SEGMENT)
        .expect("below-minimum SEGMENT-aligned layout");
    let advice_before_aligned = AllocCore::dbg_thp_advised_bytes_total();
    let charged_before_aligned = AllocCore::dbg_thp_charged_total();
    let returned_before_aligned = AllocCore::dbg_thp_returned_total();
    let ledger_before_aligned = AllocCore::dbg_thp_ledger_used();
    let aligned = core.alloc(aligned_below);
    assert!(!aligned.is_null());
    let (_, _, aligned_base, aligned_offset, _) = core
        .large_geometry_for_test(aligned)
        .expect("SEGMENT-aligned Large geometry");
    assert_eq!(aligned.addr(), aligned_base + aligned_offset);
    assert_eq!(aligned.addr() % SegmentLayout::SEGMENT, 0);
    assert_eq!(core.large_thp_charge_for_test(aligned), Some(0));
    assert_eq!(
        AllocCore::dbg_thp_advised_bytes_total(),
        advice_before_aligned
    );
    assert_eq!(AllocCore::dbg_thp_charged_total(), charged_before_aligned);
    assert_eq!(AllocCore::dbg_thp_returned_total(), returned_before_aligned);
    assert_eq!(AllocCore::dbg_thp_ledger_used(), ledger_before_aligned);
    assert_range_nh(&core, aligned, false);
    // SAFETY: `aligned` is live with its original layout.
    unsafe { core.dealloc(aligned, aligned_below) };

    let eligible = Layout::from_size_align(16 * MIB, 8).expect("16 MiB layout");
    let advised_before = AllocCore::dbg_thp_advised_bytes_total();
    let large = core.alloc(eligible);
    assert!(!large.is_null());
    let (_, _, _, eligible_offset, _) = core
        .large_geometry_for_test(large)
        .expect("fresh eligible Large geometry");
    let advised_bytes = (eligible_offset + eligible.size()) / (2 * MIB) * (2 * MIB);
    assert!(advised_bytes > 0);
    assert_eq!(
        AllocCore::dbg_thp_advised_bytes_total() - advised_before,
        advised_bytes as u64,
        "eligible Always request records accepted advice for its exact prefix"
    );
    assert_range_flags(&core, large, advised_bytes, false, Some(true));
    assert_range_nh(&core, large, false);
    // SAFETY: `large` is live with its original layout.
    unsafe { core.dealloc(large, eligible) };

    let boundary_below =
        Layout::from_size_align(min_eligible_request - 1, 8).expect("boundary layout");
    let boundary = core.alloc(boundary_below);
    assert!(!boundary.is_null());
    let (_, _, _, boundary_offset, _) = core
        .large_geometry_for_test(boundary)
        .expect("fresh near-boundary Large");
    assert_eq!(
        boundary_offset, small_offset,
        "both requests use the same alignment geometry"
    );
    let boundary_span = core.dbg_span_usable_of(boundary);
    let minimum_cache_span = rounded_large_span(page, min_eligible_request);
    assert_eq!(boundary_span, minimum_cache_span);
    assert_range_nh(&core, boundary, false);
    assert_range_flags(&core, boundary, boundary_span, false, None);

    let hits_before = core.dbg_large_cache_hits();
    // Unbounded budget only for this deposit, so the boundary mapping is the
    // sole cache entry and the next eligible request must reuse it exactly.
    core.dbg_set_large_cache_budget(None);
    // SAFETY: `boundary` is live with its original layout.
    unsafe { core.dealloc(boundary, boundary_below) };

    let eligible_minimum =
        Layout::from_size_align(min_eligible_request, 8).expect("eligible layout");
    let cache_hit = core.alloc(eligible_minimum);
    assert_eq!(cache_hit, boundary);
    assert_eq!(core.dbg_large_cache_hits() - hits_before, 1);
    assert_eq!(core.dbg_span_usable_of(cache_hit), boundary_span);
    assert_range_nh(&core, cache_hit, false);
    assert_range_flags(&core, cache_hit, boundary_span, false, None);
    // SAFETY: cache_hit is live with the new layout after same-address reuse.
    unsafe { core.dealloc(cache_hit, eligible_minimum) };
    println!("[nh oracle checked]");
    drop(core);
}
