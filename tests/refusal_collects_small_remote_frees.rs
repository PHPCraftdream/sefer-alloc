//! Task #685: a refused Large request also collects the Small segments that
//! other threads freed into its own heap.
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

use std::alloc::{GlobalAlloc, Layout};
use std::sync::{Mutex, MutexGuard};

use sefer_alloc::alloc_core::LargeCacheConfig;
use sefer_alloc::registry::{bootstrap, HeapCore, HeapLease, HeapRegistry};
use sefer_alloc::{AllocCore, CachedPayloadDecommit, SeferAlloc};

const MIB: usize = 1 << 20;
const SMALL: usize = 1024;
const OWN: usize = 2 * MIB;
const LARGE: usize = 8 * MIB;
/// Past the largest reserved capacity (64 MiB), so an own Large block moves.
const OWN_GROWN: usize = 72 * MIB;

/// The refusal hook and the release counter are process-wide.
static SERIAL: Mutex<()> = Mutex::new(());

fn serial() -> MutexGuard<'static, ()> {
    SERIAL.lock().unwrap_or_else(|p| p.into_inner())
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 16).unwrap()
}

/// Fill several Small segments and let another thread free every block.
fn free_small_segments_elsewhere(heap: &mut HeapCore) {
    let blocks: Vec<usize> = (0..24 * MIB / SMALL)
        .map(|_| {
            let p = heap.alloc(layout(SMALL));
            assert!(!p.is_null());
            p as usize
        })
        .collect();
    std::thread::spawn(move || {
        let face = SeferAlloc::new(CachedPayloadDecommit::Keep);
        for p in blocks {
            // SAFETY: a live block handed over, freed once.
            unsafe { face.dealloc(p as *mut u8, layout(SMALL)) };
        }
    })
    .join()
    .unwrap();
}

const PATHS: [&str; 4] = ["alloc", "alloc_zeroed", "realloc foreign", "realloc own"];

fn target(path: &str) -> usize {
    if path == "realloc own" {
        OWN_GROWN
    } else {
        LARGE
    }
}

fn claim() -> HeapLease {
    let _ = bootstrap::ensure();
    let config = LargeCacheConfig::new(CachedPayloadDecommit::Keep).decay_interval_ms(3_600_000);
    HeapRegistry::dbg_claim_lease_with_config(config).expect("claim")
}

/// The block `path` moves, if it is a `realloc`: of another heap, or an own
/// Large one (a Small own block could be promoted first, past the refusal).
fn source(path: &str, heap: &mut HeapCore, other: &mut HeapCore) -> Option<(*mut u8, Layout)> {
    let (p, l) = match path {
        "realloc foreign" => (other.alloc(layout(SMALL)), layout(SMALL)),
        "realloc own" => (heap.alloc(layout(OWN)), layout(OWN)),
        _ => return None,
    };
    assert!(!p.is_null());
    Some((p, l))
}

fn refusal_count(from: Option<(*mut u8, Layout)>) -> u32 {
    if from.is_some()
        && cfg!(all(
            target_os = "linux",
            feature = "large-realloc-growth-room",
            not(feature = "large-reserved-capacity")
        ))
    {
        2
    } else {
        1
    }
}

fn request(path: &str, heap: &mut HeapCore, from: Option<(*mut u8, Layout)>) -> *mut u8 {
    match from {
        // SAFETY: a live block with its layout, moved once.
        Some((p, l)) => unsafe { heap.realloc(p, l, target(path)) },
        None if path == "alloc" => heap.alloc(layout(LARGE)),
        None => heap.alloc_zeroed(layout(LARGE)),
    }
}

/// Red without the fix: only Large routes are drained on the refusal, nothing
/// is found, and the request returns null.
#[test]
fn a_refused_large_request_collects_remotely_freed_small_segments() {
    let _serial = serial();
    let mut other = claim();
    let mut held = Vec::new();
    for path in PATHS {
        let mut lease = claim();
        let heap = lease.core();
        let from = source(path, heap, other.core());
        free_small_segments_elsewhere(heap);
        assert_eq!(heap.dbg_large_cache_used(), 0, "precondition");
        let released = AllocCore::segments_released_total();

        AllocCore::dbg_refuse_next_reserves(refusal_count(from));
        let p = request(path, heap, from);
        assert!(!p.is_null(), "{path}: other threads freed whole segments");
        assert!(
            AllocCore::segments_released_total() > released,
            "{path}: the emptied segments go back before the retry"
        );
        assert_eq!(heap.dbg_pooled_count(), 0, "{path}");
        // SAFETY: live, freed once.
        unsafe { heap.dealloc(p, layout(target(path))) };
        held.push(lease);
    }
}

/// An accepted request pays nothing: the freed Small blocks stay published.
#[test]
fn an_accepted_large_request_does_not_collect_small_segments() {
    let _serial = serial();
    let mut other = claim();
    let mut held = Vec::new();
    for path in PATHS {
        let mut lease = claim();
        let heap = lease.core();
        let from = source(path, heap, other.core());
        free_small_segments_elsewhere(heap);
        let released = AllocCore::segments_released_total();
        let p = request(path, heap, from);
        assert!(!p.is_null(), "{path}");
        assert_eq!(AllocCore::segments_released_total(), released, "{path}");
        assert!(heap.dbg_drain_sidecar_ingress() > 0, "{path}: still there");
        // SAFETY: live, freed once.
        unsafe { heap.dealloc(p, layout(target(path))) };
        held.push(lease);
    }
}

/// Nothing was freed elsewhere: the refusal stands.
#[test]
fn a_refusal_with_nothing_to_collect_returns_null() {
    let _serial = serial();
    let mut other = claim();
    let mut held = Vec::new();
    for path in PATHS {
        let mut lease = claim();
        let heap = lease.core();
        let from = source(path, heap, other.core());
        AllocCore::dbg_refuse_next_reserves(refusal_count(from));
        let p = request(path, heap, from);
        AllocCore::dbg_refuse_next_reserves(0);
        assert!(p.is_null(), "{path}");
        if let Some((p, l)) = from {
            // SAFETY: a failed realloc leaves the block live.
            unsafe { heap.dealloc(p, l) };
        }
        held.push(lease);
    }
}
