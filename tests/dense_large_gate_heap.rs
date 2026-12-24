//! `dense-large-huge` (task #592) on a real heap: what opens the gate and what
//! it advises. On a host whose THP mode is not `madvise` the gate must stay
//! off, which is all these tests can show there.
#![cfg(all(
    target_os = "linux",
    feature = "alloc-global",
    feature = "dense-large-huge",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    not(miri)
))]

use std::alloc::Layout;
use std::sync::{Mutex, MutexGuard};

use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpRuntime;
use sefer_alloc::{AllocCore, CachedPayloadDecommit};

const KIB: usize = 1024;
const MIB: usize = 1024 * KIB;
/// Past the 2 MiB boundary by less than half: whole-span advice differs from
/// payload-prefix advice.
const BLOCK: usize = 2 * MIB + 512 * KIB;

/// The advice counters are process-wide.
static SERIAL: Mutex<()> = Mutex::new(());

fn serial() -> MutexGuard<'static, ()> {
    SERIAL.lock().unwrap_or_else(|p| p.into_inner())
}

fn host_madvises() -> bool {
    let on = std::fs::read_to_string("/sys/kernel/mm/transparent_hugepage/enabled")
        .is_ok_and(|s| s.contains("[madvise]"));
    assert!(
        on || std::env::var_os("SEFER_REQUIRE_THP_MADVISE").is_none(),
        "the host must run THP `madvise`"
    );
    on
}

#[cfg(not(feature = "large-region"))]
fn core() -> AllocCore {
    AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial")
}

/// Regions off: an open gate would send the blocks there instead of advising.
#[cfg(feature = "large-region")]
fn core() -> AllocCore {
    use sefer_alloc::{LargeCacheConfig, LargeRegionConfig, LargeRegionMode};
    let off = LargeRegionConfig::new().mode(LargeRegionMode::Off);
    let config = LargeCacheConfig::new(CachedPayloadDecommit::Keep).large_region(off);
    AllocCore::new_with_config(config).expect("primordial")
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 16).unwrap()
}

/// A block with the first `pages` 4 KiB pages written.
fn block(core: &mut AllocCore, size: usize, pages: usize) -> *mut u8 {
    let p = core.alloc(layout(size));
    assert!(!p.is_null());
    for i in 0..pages {
        // SAFETY: inside the live block of `size` bytes.
        unsafe { p.add(i * 4096).write_volatile(1) };
    }
    p
}

fn dense(core: &mut AllocCore, size: usize) -> *mut u8 {
    block(core, size, size / 4096)
}

/// Mutants: no judging at the next Large allocation; the gate does not reach
/// the advice; it advises the payload prefix only.
#[test]
fn dense_blocks_open_the_gate_and_the_next_mapping_is_advised() {
    let _serial = serial();
    let mut core = core();
    let before = ThpRuntime::advised_bytes_total();
    dense(&mut core, BLOCK);
    dense(&mut core, BLOCK);
    let closed = core.dbg_dense_large_gate();
    assert_eq!(closed.eligible, host_madvises());
    // Mutant: advice before the gate opens.
    assert_eq!(ThpRuntime::advised_bytes_total(), before);
    dense(&mut core, BLOCK);
    let g = core.dbg_dense_large_gate();
    if !closed.eligible {
        assert_eq!((g.open, g.advised_bytes), (false, 0));
        return;
    }
    assert!(g.open && g.opened == 1 && g.dense_samples == 2);
    assert!(g.advised_bytes > 0);
    #[cfg(not(feature = "exact-span-large"))]
    assert_eq!(g.advised_bytes, 4 * MIB as u64);
    assert_eq!(ThpRuntime::advised_bytes_total() - before, g.advised_bytes);
    drop(core);
    assert_eq!(ThpRuntime::ledger().used(), 0);
}

/// Mutants: any resident page is dense; faults of other blocks are counted.
#[test]
fn sparse_blocks_and_small_block_faults_never_open() {
    let _serial = serial();
    let mut core = core();
    let before = ThpRuntime::advised_bytes_total();
    for _ in 0..8 {
        block(&mut core, BLOCK, BLOCK / 4096 / 4);
        for _ in 0..256 {
            dense(&mut core, 8 * KIB);
        }
    }
    let g = core.dbg_dense_large_gate();
    assert!(!g.open);
    assert_eq!(g.dense_samples, 0);
    assert_eq!(g.advised_bytes, 0);
    assert_eq!(ThpRuntime::advised_bytes_total(), before);
    if g.eligible {
        // Blocks 1, 3 and 7: the pause grows after each sparse one.
        assert_eq!(g.samples, 3);
    }
}

/// Mutants: a free does not judge the watched block (its mapping is then
/// judged late or never); a cache hit is watched.
#[test]
fn a_free_judges_and_a_cache_hit_is_not_watched() {
    let _serial = serial();
    let mut core = core();
    let p = dense(&mut core, BLOCK);
    // SAFETY: live block of this core, freed once.
    unsafe { core.dealloc(p, layout(BLOCK)) };
    let g = core.dbg_dense_large_gate();
    if !g.eligible {
        return;
    }
    assert_eq!(g.samples, 1);
    let q = dense(&mut core, BLOCK);
    // SAFETY: as above.
    unsafe { core.dealloc(q, layout(BLOCK)) };
    assert_eq!(core.dbg_dense_large_gate().samples, 1);
}

/// Mutant: a block that today's policy already advises is judged.
#[test]
fn blocks_of_the_default_advice_size_are_not_judged() {
    let _serial = serial();
    let mut core = core();
    for _ in 0..4 {
        dense(&mut core, 8 * MIB);
    }
    let g = core.dbg_dense_large_gate();
    assert_eq!((g.samples, g.open, g.advised_bytes), (0, false, 0));
}

/// Mutant: the checks of an open gate advise their mapping.
#[test]
fn a_check_leaves_one_mapping_unadvised() {
    let _serial = serial();
    let mut core = core();
    if !host_madvises() {
        return;
    }
    dense(&mut core, BLOCK);
    dense(&mut core, BLOCK);
    let p = dense(&mut core, BLOCK);
    // 63 cache hits reach the period; the next fresh mapping is the check.
    // SAFETY: live block of this core, freed once.
    unsafe { core.dealloc(p, layout(BLOCK)) };
    for _ in 0..63 {
        let q = core.alloc(layout(BLOCK));
        // SAFETY: as above.
        unsafe { core.dealloc(q, layout(BLOCK)) };
    }
    let _ = core.alloc(layout(BLOCK));
    let advised = core.dbg_dense_large_gate().advised_bytes;
    dense(&mut core, BLOCK);
    let g = core.dbg_dense_large_gate();
    assert_eq!((g.checks, g.advised_bytes), (1, advised));
    dense(&mut core, BLOCK);
    let g = core.dbg_dense_large_gate();
    assert!(g.open && g.advised_bytes > advised);
    assert_eq!(g.dense_samples, 3);
}
