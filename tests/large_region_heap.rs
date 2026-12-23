//! `large-region`: runs of a shared region through `AllocCore` (P654 design
//! sections 2.2 to 2.4). Regions exist on 64-bit Linux only.
#![cfg(all(
    feature = "large-region",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "hardened"),
    not(feature = "numa-aware"),
    target_os = "linux",
    target_pointer_width = "64"
))]

use core::alloc::Layout;

use sefer_alloc::{
    AllocCore, CachedPayloadDecommit, LargeCacheConfig, LargeRegionConfig, LargeRegionMode,
};

const MIB: usize = 1 << 20;
const WINDOW: usize = 4 * MIB;
const REGION: usize = 64 * MIB;

fn config(mode: LargeRegionMode) -> LargeCacheConfig {
    LargeCacheConfig::new(CachedPayloadDecommit::Keep)
        .large_region(LargeRegionConfig::new().mode(mode).region_bytes(REGION))
}

fn core() -> AllocCore {
    AllocCore::new_with_config(config(LargeRegionMode::Always)).expect("primordial")
}

/// 21 slots: two of these share a 4 MiB window.
fn layout() -> Layout {
    Layout::from_size_align(MIB + MIB / 4, 16).unwrap()
}

fn alloc(core: &mut AllocCore, layout: Layout) -> *mut u8 {
    let p = core.alloc(layout);
    assert!(!p.is_null());
    p
}

fn free(core: &mut AllocCore, p: *mut u8, layout: Layout) {
    // SAFETY: a block of this core with this layout.
    unsafe { core.dealloc(p, layout) };
}

/// First and last byte of a live block.
fn mark(p: *mut u8, layout: Layout, byte: u8) {
    // SAFETY: a live block of `layout.size()` bytes.
    unsafe {
        p.write(byte);
        p.add(layout.size() - 1).write(byte);
    }
}

fn marked(p: *mut u8, layout: Layout, byte: u8) -> bool {
    // SAFETY: a live block whose ends `mark` wrote.
    unsafe { p.read() == byte && p.add(layout.size() - 1).read() == byte }
}

/// Rejects: a lookup by the 4 MiB window key only, which finds neither run.
#[test]
fn two_runs_of_one_window_are_found_and_freed_in_both_orders() {
    let mut core = core();
    for swapped in [false, true] {
        let before = core.dbg_large_region();
        let a = alloc(&mut core, layout());
        let b = alloc(&mut core, layout());
        assert_eq!(a.addr() % 65_536, 4096);
        assert_eq!(b.addr() % 65_536, 4096);
        assert_eq!(a.addr() / WINDOW, b.addr() / WINDOW);
        mark(a, layout(), 1);
        mark(b, layout(), 2);
        assert!(marked(a, layout(), 1) && marked(b, layout(), 2));
        let (first, second) = if swapped { (b, a) } else { (a, b) };
        free(&mut core, first, layout());
        free(&mut core, second, layout());
        let after = core.dbg_large_region();
        assert_eq!(after.runs_carved - before.runs_carved, 2);
        assert_eq!(after.runs_freed - before.runs_freed, 2);
        assert_eq!(after.live_bytes, 0);
    }
}

/// Rejects: a start bit that survives a free, so a second free is accepted.
#[test]
fn a_second_free_is_rejected() {
    let mut core = core();
    let a = alloc(&mut core, layout());
    let b = alloc(&mut core, layout());
    mark(b, layout(), 7);
    free(&mut core, a, layout());
    free(&mut core, a, layout());
    assert_eq!(core.dbg_large_region().runs_freed, 1);
    assert!(marked(b, layout(), 7));
    let c = alloc(&mut core, layout());
    let d = alloc(&mut core, layout());
    assert_ne!(c, d);
    assert!(c != b && d != b);
    for p in [b, c, d] {
        free(&mut core, p, layout());
    }
}

/// Rejects: a run that keeps no slot free on the 4 MiB boundaries.
#[test]
fn no_payload_sits_at_a_window_start() {
    let mut core = core();
    let blocks: Vec<_> = (0..20).map(|_| alloc(&mut core, layout())).collect();
    for &p in &blocks {
        assert_ne!(p.addr() % WINDOW, 4096);
    }
    for p in blocks {
        free(&mut core, p, layout());
    }
}

/// Rejects: a recycled run reported as fresh zeroed memory, and a moving
/// realloc that loses contents or the old run.
#[test]
fn recycled_runs_are_zeroed_and_realloc_moves() {
    let mut core = core();
    let a = alloc(&mut core, layout());
    // SAFETY: a live block of `layout()`.
    unsafe { a.write_bytes(0xAB, 8192) };
    free(&mut core, a, layout());
    let z = core.alloc_zeroed(layout());
    assert_eq!(z, a, "the run is reused");
    // SAFETY: a live zeroed block.
    assert!(unsafe { core::slice::from_raw_parts(z, 8192) }
        .iter()
        .all(|&b| b == 0));
    mark(z, layout(), 9);
    let grown = Layout::from_size_align(3 * MIB, 16).unwrap();
    // SAFETY: `z` is live with `layout()`.
    let q = unsafe { core.realloc(z, layout(), grown.size()) };
    assert!(!q.is_null() && q != z);
    // SAFETY: the prefix of the old block was copied.
    assert_eq!(unsafe { q.read() }, 9);
    assert_eq!(core.dbg_large_region().live_bytes, 49 * 65_536);
    free(&mut core, q, grown);
}

/// Rejects: a block over the limit or over-aligned placed in a region, and
/// `Auto` doing something before its gate exists.
#[test]
fn ineligible_blocks_keep_their_own_mapping() {
    let mut core = core();
    let wide = Layout::from_size_align(MIB, 8192).unwrap();
    let big = Layout::from_size_align(33 * MIB, 16).unwrap();
    for layout in [wide, big] {
        let p = alloc(&mut core, layout);
        free(&mut core, p, layout);
    }
    assert_eq!(core.dbg_large_region().runs_carved, 0);
    let mut auto = AllocCore::new_with_config(config(LargeRegionMode::Auto)).expect("primordial");
    let p = alloc(&mut auto, layout());
    free(&mut auto, p, layout());
    assert_eq!(auto.dbg_large_region().runs_carved, 0);
}

/// Rejects: a teardown that faults on live runs.
#[test]
fn a_core_drops_with_live_runs() {
    let mut core = core();
    let p = alloc(&mut core, layout());
    mark(p, layout(), 3);
    drop(core);
}
