//! Task #609: before an allocation reports out of memory, the heap gives back
//! what it holds itself and tries once more: the Large cache, table slots of
//! pooled segments, and Large blocks other threads freed. A refused region,
//! which is optional, costs it nothing.
#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "alloc-decommit",
    feature = "fastbin",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    not(miri)
))]

use std::alloc::Layout;
use std::sync::{Mutex, MutexGuard};

use sefer_alloc::{AllocCore, CachedPayloadDecommit};

const MIB: usize = 1 << 20;

/// The refusal hook is process-wide.
static SERIAL: Mutex<()> = Mutex::new(());

struct Serial(#[allow(dead_code)] MutexGuard<'static, ()>);

fn serial() -> Serial {
    Serial(SERIAL.lock().unwrap_or_else(|p| p.into_inner()))
}

impl Drop for Serial {
    fn drop(&mut self) {
        AllocCore::dbg_refuse_next_reserves(0);
    }
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 16).unwrap()
}

/// A core without decay steps, so that only a refusal releases memory.
fn quiet_core() -> AllocCore {
    let mut core = AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial");
    core.dbg_set_decay_config(1000, 3_600_000, 256 * MIB);
    core
}

/// Leave a freed Large block in the cache.
fn fill_cache(core: &mut AllocCore) {
    let p = core.alloc(layout(32 * MIB));
    assert!(!p.is_null());
    // SAFETY: live, freed once.
    unsafe { core.dealloc(p, layout(32 * MIB)) };
    assert!(core.dbg_large_cache_used() >= 32 * MIB, "precondition");
}

/// Red without the fix: the cache is not counted as reclaimable, so the
/// refusal is final and the call returns null.
#[test]
fn a_refused_large_reservation_releases_the_large_cache_and_retries() {
    let _serial = serial();
    let mut core = quiet_core();
    fill_cache(&mut core);
    AllocCore::dbg_refuse_next_reserves(1);
    // More than twice the cached span: no cache hit.
    let p = core.alloc(layout(100 * MIB));
    assert!(!p.is_null(), "the heap still held a cached span");
    assert_eq!(core.dbg_large_cache_used(), 0);
    // SAFETY: live, freed once.
    unsafe { core.dealloc(p, layout(100 * MIB)) };
}

/// The same for the segment behind a small block.
#[test]
fn a_refused_small_segment_releases_the_large_cache_and_retries() {
    let _serial = serial();
    let mut core = quiet_core();
    fill_cache(&mut core);
    AllocCore::dbg_refuse_next_reserves(1);
    let mut blocks = Vec::new();
    // Two segments of 1 KiB blocks pass the primordial one.
    for _ in 0..8 * MIB / 1024 {
        let p = core.alloc(layout(1024));
        assert!(!p.is_null(), "the heap still held a cached span");
        blocks.push(p);
    }
    assert_eq!(core.dbg_large_cache_used(), 0);
    for p in blocks {
        // SAFETY: live, freed once.
        unsafe { core.dealloc(p, layout(1024)) };
    }
}

/// A region is optional: its refusal takes the ordinary path and leaves the
/// pooled segments alone. Red without the fix: the pool is emptied.
#[cfg(all(
    feature = "large-region",
    not(feature = "hardened"),
    target_os = "linux",
    target_pointer_width = "64"
))]
#[test]
fn a_refused_region_keeps_the_retained_memory() {
    let _serial = serial();
    if !std::fs::read_to_string("/sys/kernel/mm/transparent_hugepage/enabled")
        .is_ok_and(|s| s.contains("[madvise]"))
    {
        return;
    }
    let mut core = quiet_core();
    let small: Vec<_> = (0..12 * MIB / 1024)
        .map(|_| core.alloc(layout(1024)))
        .collect();
    for p in small {
        // SAFETY: live, freed once.
        unsafe { core.dealloc(p, layout(1024)) };
    }
    let pooled = core.dbg_pooled_count();
    assert!(pooled > 0, "precondition");
    // Two dense blocks open the gate; the next block asks for a region.
    const DENSE: usize = 2 * MIB + MIB / 2;
    let dense = [0, 1].map(|_| {
        let p = core.alloc(layout(DENSE));
        assert!(!p.is_null());
        // SAFETY: inside the live block.
        unsafe { p.write_bytes(1, DENSE) };
        p
    });
    AllocCore::dbg_refuse_next_reserves(1);
    let p = core.alloc(layout(MIB / 2));
    assert!(!p.is_null());
    let stats = core.dbg_large_region();
    assert_eq!((stats.map_refused, stats.regions), (1, 0), "{stats:?}");
    assert_eq!(core.dbg_pooled_count(), pooled);
    // SAFETY: live, freed once each.
    unsafe {
        core.dealloc(p, layout(MIB / 2));
        for d in dense {
            core.dealloc(d, layout(DENSE));
        }
    }
}

/// A full segment table. Not on Windows, where 4095 live Large blocks commit
/// 16 GiB.
#[cfg(not(any(
    windows,
    feature = "exact-span-large",
    feature = "large-reserved-capacity"
)))]
mod full_table {
    use super::{layout, serial, AllocCore, CachedPayloadDecommit, MIB};
    use sefer_alloc::alloc_core::LargeCacheConfig;
    use sefer_alloc::registry::{bootstrap, HeapCore, HeapRegistry};
    use sefer_alloc::SeferAlloc;
    use std::alloc::GlobalAlloc;

    /// Classified as Large in every feature set.
    const LARGE: usize = 2 * MIB;
    const FREED: usize = 5;

    fn saturate(heap: &mut HeapCore, live: &mut Vec<*mut u8>) {
        for _ in 0..=AllocCore::dbg_max_segments() {
            let p = heap.alloc(layout(LARGE));
            if p.is_null() {
                return;
            }
            live.push(p);
        }
        panic!("the table never filled");
    }

    /// Another thread frees blocks from the middle; the probe cursor starts at
    /// slot 0, so the bounded probe finds only live ones. Not the newest: they
    /// sit in the low slots the pool gave up.
    fn free_middle(heap: &mut HeapCore, live: &mut Vec<*mut u8>) {
        let middle = live.len() / 2;
        let freed: Vec<usize> = live
            .drain(middle..middle + FREED)
            .map(|p| p as usize)
            .collect();
        std::thread::spawn(move || {
            let face = SeferAlloc::new(CachedPayloadDecommit::Keep);
            for p in freed {
                // SAFETY: a live block handed over, freed once.
                unsafe { face.dealloc(p as *mut u8, layout(LARGE)) };
            }
        })
        .join()
        .unwrap();
        heap.dbg_set_large_hot_cursor(0);
    }

    /// Red without the fix: the pool keeps its table slots at the refusal, and
    /// each request returns null although other threads freed five blocks.
    #[test]
    fn pooled_segments_and_remote_frees_make_room() {
        let _serial = serial();
        let _ = bootstrap::ensure();
        let config =
            LargeCacheConfig::new(CachedPayloadDecommit::Keep).decay_interval_ms(3_600_000);
        let mut lease = HeapRegistry::dbg_claim_lease_with_config(config).expect("claim");
        let heap = lease.core();

        let small: Vec<_> = (0..12 * MIB / 1024)
            .map(|_| heap.alloc(layout(1024)))
            .collect();
        for p in small {
            // SAFETY: live, freed once.
            unsafe { heap.dealloc(p, layout(1024)) };
        }
        heap.dbg_flush_all();
        assert!(heap.dbg_pooled_count() > 0, "precondition");

        let mut live = Vec::new();
        saturate(heap, &mut live);
        assert_eq!(heap.dbg_pooled_count(), 0, "the pool gave its slots up");

        free_middle(heap, &mut live);
        let p = heap.alloc(layout(LARGE));
        assert!(!p.is_null(), "alloc");
        live.push(p);

        saturate(heap, &mut live);
        // SAFETY: a live block of LARGE bytes; the next request may reuse one.
        unsafe { live[live.len() - 1].write_bytes(0xA5, LARGE) };
        free_middle(heap, &mut live);
        let p = heap.alloc_zeroed(layout(LARGE));
        assert!(!p.is_null(), "alloc_zeroed");
        // SAFETY: a live block of LARGE bytes.
        assert!(unsafe { core::slice::from_raw_parts(p, LARGE) }
            .iter()
            .all(|&b| b == 0));
        live.push(p);

        for p in live {
            // SAFETY: live, freed once by the owner.
            unsafe { heap.dealloc(p, layout(LARGE)) };
        }
        drop(lease);
    }
}
