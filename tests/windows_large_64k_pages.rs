//! `windows-large-64k-pages`: what opens the density gate on Windows and which
//! Large mappings are then reserved with 64 KiB pages.
#![cfg(all(
    windows,
    target_pointer_width = "64",
    feature = "alloc-global",
    feature = "windows-large-64k-pages",
    feature = "internals",
    feature = "bench-internals",
    not(miri),
    not(any(
        feature = "numa-aware",
        feature = "exact-span-large",
        feature = "large-reserved-capacity"
    ))
))]

use std::alloc::Layout;
use std::sync::{Mutex, MutexGuard};

use sefer_alloc::{AllocCore, CachedPayloadDecommit, LargeCacheConfig};

const KIB: usize = 1024;
const MIB: usize = 1024 * KIB;
const BLOCK: usize = 2 * MIB + 512 * KIB;
/// The mapping of one `BLOCK`: a segment, or the finer span.
const SPAN: u64 = if cfg!(feature = "windows-large-spans") {
    (2 * MIB + 768 * KIB) as u64
} else {
    4 * MIB as u64
};

/// The reservation counters are process-wide.
static SERIAL: Mutex<()> = Mutex::new(());

fn serial() -> MutexGuard<'static, ()> {
    SERIAL.lock().unwrap_or_else(|p| p.into_inner())
}

fn config(decommit: CachedPayloadDecommit) -> LargeCacheConfig {
    LargeCacheConfig::new(decommit)
}

fn core() -> AllocCore {
    AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial")
}

fn large_reservations() -> u64 {
    AllocCore::dbg_windows_64k_large_reservations()
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 16).unwrap()
}

/// Write one byte every `step` bytes.
fn write(p: *mut u8, size: usize, step: usize) {
    for offset in (0..size).step_by(step) {
        // SAFETY: inside the live block of `size` bytes.
        unsafe { p.add(offset).write_volatile(1) };
    }
}

fn alloc(core: &mut AllocCore, size: usize) -> *mut u8 {
    let p = core.alloc(layout(size));
    assert!(!p.is_null());
    p
}

fn dense(core: &mut AllocCore) -> *mut u8 {
    let p = alloc(core, BLOCK);
    write(p, BLOCK, 4 * KIB);
    p
}

fn free(core: &mut AllocCore, p: *mut u8, size: usize) {
    // SAFETY: live block of this core, freed once.
    unsafe { core.dealloc(p, layout(size)) };
}

/// Two dense blocks and the block that opens on them.
fn open(core: &mut AllocCore) -> *mut u8 {
    dense(core);
    dense(core);
    dense(core)
}

/// Mutants: the gate is not eligible on Windows; it is asked after the
/// reservation; a closed gate takes 64 KiB pages; the wide path rounds the
/// span differently.
#[test]
fn dense_blocks_open_the_gate_and_the_next_mapping_uses_64k_pages() {
    let _serial = serial();
    let mut core = core();
    let before = large_reservations();
    dense(&mut core);
    dense(&mut core);
    assert!(core.dbg_dense_large_gate().eligible);
    assert_eq!(large_reservations(), before);
    let p = dense(&mut core);
    let g = core.dbg_dense_large_gate();
    assert!(g.open && g.opened == 1 && g.dense_samples == 2);
    assert_eq!(large_reservations(), before + 1);
    assert_eq!(g.advised_bytes, SPAN);
    free(&mut core, p, BLOCK);
}

/// Mutants: any resident page is dense; a closed gate takes 64 KiB pages; a
/// judged block sits on 64 KiB pages (one byte in each reads as dense).
#[test]
fn sparse_blocks_never_open() {
    let _serial = serial();
    let mut core = core();
    let before = large_reservations();
    for _ in 0..8 {
        let p = alloc(&mut core, BLOCK);
        write(p, BLOCK, 64 * KIB);
    }
    let g = core.dbg_dense_large_gate();
    assert!(g.eligible && !g.open);
    assert_eq!((g.samples, g.dense_samples), (3, 0));
    assert_eq!(large_reservations(), before);
}

/// Mutants: a check is reserved with 64 KiB pages (it then reads as dense and
/// the gate never closes); no check is taken; a closed gate stays wide.
#[test]
fn checks_stay_on_4k_pages_and_sparse_checks_close_the_gate() {
    let _serial = serial();
    let mut core = core();
    let p = open(&mut core);
    free(&mut core, p, BLOCK);
    for check in 1..=5 {
        // Cache hits up to the period, then one that takes the cached span.
        for _ in 0..63 {
            let q = alloc(&mut core, BLOCK);
            free(&mut core, q, BLOCK);
        }
        let held = alloc(&mut core, BLOCK);
        let before = large_reservations();
        let r = alloc(&mut core, BLOCK);
        assert_eq!(core.dbg_dense_large_gate().checks, check);
        assert_eq!(large_reservations(), before, "check {check}");
        write(r, BLOCK, 64 * KIB);
        free(&mut core, held, BLOCK);
    }
    let g = core.dbg_dense_large_gate();
    assert!(!g.open && g.closed == 1, "{g:?}");
    let before = large_reservations();
    // The cached span serves one; the second is fresh.
    dense(&mut core);
    dense(&mut core);
    assert_eq!(large_reservations(), before);
}

/// Mutant: a fresh wide mapping is reported as not zero, or is not zero; a
/// reused one is reported as fresh.
#[test]
fn zeroed_blocks_are_zero_after_opening() {
    let _serial = serial();
    let mut core = core();
    let p = open(&mut core);
    free(&mut core, p, BLOCK);
    let before = large_reservations();
    let dirty = core.alloc_zeroed(layout(BLOCK));
    let fresh = core.alloc_zeroed(layout(BLOCK));
    assert_eq!(large_reservations(), before + 1);
    for q in [dirty, fresh] {
        assert!(!q.is_null());
        // SAFETY: a live block of `BLOCK` bytes.
        let bytes = unsafe { std::slice::from_raw_parts(q, BLOCK) };
        assert!(bytes.iter().all(|&b| b == 0));
        free(&mut core, q, BLOCK);
    }
}

/// Mutants: a recommit or a partial decommit of a wide span is wrong (a fault
/// or lost bytes); a realloc move loses the prefix.
#[test]
fn wide_blocks_survive_cache_reuse_decommit_and_realloc() {
    let _serial = serial();
    for decommit in [CachedPayloadDecommit::Keep, CachedPayloadDecommit::Release] {
        let mut core = AllocCore::new_with_config(config(decommit)).expect("core");
        let before = large_reservations();
        let p = open(&mut core);
        assert_eq!(large_reservations(), before + 1);
        free(&mut core, p, BLOCK);
        let q = alloc(&mut core, BLOCK);
        assert_eq!(large_reservations(), before + 1, "cache reuse reserves");
        write(q, BLOCK, KIB);
        // SAFETY: live block of this core with this layout.
        let r = unsafe { core.realloc(q, layout(BLOCK), 3 * BLOCK) };
        assert!(!r.is_null());
        for offset in (0..BLOCK).step_by(KIB) {
            // SAFETY: inside the live block.
            assert_eq!(unsafe { r.add(offset).read() }, 1, "{offset}");
        }
        write(r, 3 * BLOCK, KIB);
        // SAFETY: as above.
        let s = unsafe { core.realloc(r, layout(3 * BLOCK), BLOCK / 2) };
        assert!(!s.is_null());
        // SAFETY: inside the live block.
        assert_eq!(unsafe { s.read() }, 1);
        free(&mut core, s, BLOCK / 2);
    }
}

/// Mutant: "never 64 KiB pages" leaves Large blocks on them.
#[test]
fn a_config_that_forbids_64k_pages_keeps_the_gate_off() {
    let _serial = serial();
    let config = config(CachedPayloadDecommit::Keep).windows_64k_pages_after_segments(0);
    let mut core = AllocCore::new_with_config(config).expect("core");
    let before = large_reservations();
    open(&mut core);
    let g = core.dbg_dense_large_gate();
    assert!(!g.eligible && !g.open);
    assert_eq!(large_reservations(), before);
}
