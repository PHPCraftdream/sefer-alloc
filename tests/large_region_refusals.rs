//! `large-region` (task #614): the size limit, a refused mapping, advice and
//! route, and the trim on a refusal elsewhere. Each time the block comes from the ordinary path.
#![cfg(all(
    feature = "large-region",
    feature = "alloc-global",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "hardened"),
    not(feature = "numa-aware"),
    target_os = "linux",
    target_pointer_width = "64",
    not(miri)
))]

use core::alloc::{GlobalAlloc, Layout};
use std::sync::{Mutex, MutexGuard};

use sefer_alloc::registry::segment_route::RouteDirectory;
use sefer_alloc::{
    AllocCore, CachedPayloadDecommit, LargeCacheConfig, LargeRegionConfig, LargeRegionMode,
    SeferAlloc,
};

const MIB: usize = 1 << 20;
const REGION: usize = 64 * MIB;

/// The refusal counter is process-wide.
static SERIAL: Mutex<()> = Mutex::new(());

fn serial() -> MutexGuard<'static, ()> {
    SERIAL.lock().unwrap_or_else(|p| p.into_inner())
}

const fn config(max_bytes: usize) -> LargeCacheConfig {
    LargeCacheConfig::new(CachedPayloadDecommit::Keep).large_region(
        LargeRegionConfig::new()
            .mode(LargeRegionMode::Always)
            .region_bytes(REGION)
            .max_bytes(max_bytes),
    )
}

fn layout() -> Layout {
    Layout::from_size_align(MIB + MIB / 4, 16).unwrap()
}

fn alloc(core: &mut AllocCore) -> *mut u8 {
    let p = core.alloc(layout());
    assert!(!p.is_null());
    // SAFETY: the first byte of a live block.
    unsafe { p.write(1) };
    p
}

fn free(core: &mut AllocCore, p: *mut u8) {
    // SAFETY: a live block of this core with `layout()`.
    unsafe { core.dealloc(p, layout()) };
}

/// Rejects: `>` for `>=` at the limit, which maps one region too many.
#[test]
fn a_heap_keeps_to_max_bytes() {
    let _serial = serial();
    for regions in [1, 2] {
        let mut core = AllocCore::new_with_config(config(regions * REGION)).expect("primordial");
        let count = (regions + 1) * REGION / layout().size();
        let blocks: Vec<_> = (0..count).map(|_| alloc(&mut core)).collect();
        let stats = core.dbg_large_region();
        assert_eq!(stats.regions, regions, "{stats:?}");
        assert!(stats.runs_carved < count as u64, "all fitted: {stats:?}");
        assert_eq!(stats.map_refused, 0);
        for p in blocks {
            free(&mut core, p);
        }
    }
}

/// Rejects: a refusal returned to the program, and one that asks the system
/// again at every call, or never.
#[test]
fn a_refused_region_is_asked_for_again_after_a_pause() {
    let _serial = serial();
    let mut core = AllocCore::new_with_config(config(4 * REGION)).expect("primordial");
    AllocCore::dbg_refuse_next_reserves(1);
    let first = alloc(&mut core);
    AllocCore::dbg_refuse_next_reserves(0);
    free(&mut core, first);
    let mut calls = 0;
    while core.dbg_large_region().regions == 0 {
        assert_eq!(core.dbg_large_region().map_refused, 1);
        assert!(calls < 1000, "no region after the pause");
        let p = alloc(&mut core);
        free(&mut core, p);
        calls += 1;
    }
    assert_eq!(calls, 65, "64 calls wait, the next one maps");
}

/// Rejects: `reclaim_retention` without `region_trim`, which keeps an empty
/// region mapped while the program gets null for something else.
#[test]
fn a_refusal_unmaps_the_empty_region() {
    let _serial = serial();
    let mut core = AllocCore::new_with_config(config(REGION)).expect("primordial");
    let run = alloc(&mut core);
    free(&mut core, run);
    assert_eq!(core.dbg_large_region().regions, 1, "precondition");
    // Above the block limit: the ordinary path, which the system refuses once.
    let big = Layout::from_size_align(100 * MIB, 16).unwrap();
    assert!(big.size() > core.dbg_large_region().in_force.max_block_bytes());
    AllocCore::dbg_refuse_next_reserves(1);
    let p = core.alloc(big);
    AllocCore::dbg_refuse_next_reserves(0);
    assert!(!p.is_null(), "the heap still held a region");
    let stats = core.dbg_large_region();
    assert_eq!((stats.regions, stats.regions_unmapped), (0, 1), "{stats:?}");
    // SAFETY: a live block of this core with `big`.
    unsafe { core.dealloc(p, big) };
}

/// Address space of the process, in bytes.
#[cfg(feature = "lazy-commit-fault-injection")]
fn address_space() -> usize {
    let statm = std::fs::read_to_string("/proc/self/statm").expect("statm");
    let pages: usize = statm.split_whitespace().next().unwrap().parse().unwrap();
    pages * aligned_vmem::page_size()
}

/// A refused huge-page advice turns regions off for the heap. Rejects: the
/// fresh mapping kept (not released), or a run carved from it.
#[cfg(feature = "lazy-commit-fault-injection")]
#[test]
fn a_refused_advice_releases_the_mapping() {
    // Above what other threads of the test program map meanwhile.
    const WIDE: usize = 512 * MIB;
    let _serial = serial();
    let wide = LargeRegionConfig::new()
        .mode(LargeRegionMode::Always)
        .region_bytes(WIDE)
        .max_bytes(WIDE);
    let mut core = AllocCore::new_with_config(
        LargeCacheConfig::new(CachedPayloadDecommit::Keep).large_region(wide),
    )
    .expect("primordial");
    let before = address_space();
    aligned_vmem::fault_injection::arm_fail_next_advise_range(1);
    let p = alloc(&mut core);
    aligned_vmem::fault_injection::arm_fail_next_advise_range(0);
    let grown = address_space().saturating_sub(before);
    let stats = core.dbg_large_region();
    assert!(stats.advice_refused, "{stats:?}");
    assert_eq!(
        (stats.regions, stats.regions_created, stats.runs_carved),
        (0, 0, 0),
        "{stats:?}"
    );
    assert_eq!(stats.map_refused, 0);
    assert!(grown < WIDE / 2, "the region stayed mapped: {grown}");
    let q = alloc(&mut core);
    assert_eq!(core.dbg_large_region().regions, 0, "asked again");
    free(&mut core, p);
    free(&mut core, q);
}

static ALLOC: SeferAlloc = SeferAlloc::with_config(config(4 * REGION));

fn global() -> *mut u8 {
    // SAFETY: nonzero size.
    let p = unsafe { ALLOC.alloc(layout()) };
    assert!(!p.is_null());
    p
}

fn release(p: *mut u8) {
    // SAFETY: a live block of `ALLOC` with `layout()`, freed once.
    unsafe { ALLOC.dealloc(p, layout()) };
}

/// Rejects: slots lost when the route directory refuses the run.
#[test]
fn a_refused_route_returns_the_slots() {
    let _serial = serial();
    let run = global();
    release(run);
    let before = ALLOC.dbg_current_large_region().expect("a bound heap");
    assert_eq!((before.regions, before.live_bytes), (1, 0));
    RouteDirectory::fail_next_registration_for_test();
    let other = global();
    let after = ALLOC.dbg_current_large_region().expect("a bound heap");
    assert_eq!(after.live_bytes, 0, "{after:?}");
    let again = global();
    assert_ne!(other, run, "the refused run was issued");
    assert_eq!(again, run, "its slots were lost");
    release(other);
    release(again);
}
