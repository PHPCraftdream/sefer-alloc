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

#[cfg(all(
    target_os = "linux",
    target_arch = "x86_64",
    not(feature = "large-reserved-capacity")
))]
#[path = "support/child_process.rs"]
mod child_process;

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

/// The share of the process budget goes back with the spans. Red without
/// `release_peak_large`: the spans are evicted, their share stays charged.
#[cfg(feature = "peak-retention")]
#[test]
fn a_refusal_returns_the_large_peak_share() {
    let _serial = serial();
    let mut core = quiet_core();
    // One 4 MiB span each; 80 of them pass the `production` slots.
    let span = layout(4 * MIB - aligned_vmem::page_size());
    let blocks: Vec<_> = (0..80)
        .map(|_| {
            let p = core.alloc(span);
            assert!(!p.is_null());
            p
        })
        .collect();
    for p in blocks {
        // SAFETY: live, freed once.
        unsafe { core.dealloc(p, span) };
    }
    let (_, _, _, share, held, _) = core.dbg_peak_retention();
    assert!(share > 0 && held > 0, "precondition: a charged span");
    AllocCore::dbg_refuse_next_reserves(1);
    let p = core.alloc(layout(100 * MIB));
    assert!(!p.is_null(), "the heap still held cached spans");
    let (_, _, _, share, held, _) = core.dbg_peak_retention();
    assert_eq!((share, held), (0, 0));
    // SAFETY: live, freed once.
    unsafe { core.dealloc(p, layout(100 * MIB)) };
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

    /// The same for the move leg of `realloc` on a block of another heap.
    /// Red with a plain `alloc_large_move_leg` there: the full sweep never
    /// runs and `realloc` returns null.
    #[test]
    fn a_moving_realloc_drains_remote_frees_and_retries() {
        const SMALL: usize = 1024;
        let _serial = serial();
        let _ = bootstrap::ensure();
        let config =
            LargeCacheConfig::new(CachedPayloadDecommit::Keep).decay_interval_ms(3_600_000);
        let mut lease = HeapRegistry::dbg_claim_lease_with_config(config).expect("claim");
        let mut other = HeapRegistry::dbg_claim_lease_with_config(config).expect("claim");
        let foreign = other.core().alloc(layout(SMALL));
        assert!(!foreign.is_null());
        // SAFETY: a live block of SMALL bytes.
        unsafe { foreign.write_bytes(0x5A, SMALL) };

        let heap = lease.core();
        let mut live = Vec::new();
        saturate(heap, &mut live);
        free_middle(heap, &mut live);
        // SAFETY: a live block of SMALL bytes, moved once.
        let p = unsafe { heap.realloc(foreign, layout(SMALL), LARGE) };
        assert!(!p.is_null(), "realloc");
        // SAFETY: a live block of at least SMALL bytes.
        assert!(unsafe { core::slice::from_raw_parts(p, SMALL) }
            .iter()
            .all(|&b| b == 0x5A));
        live.push(p);

        for p in live {
            // SAFETY: live, freed once by the owner.
            unsafe { heap.dealloc(p, layout(LARGE)) };
        }
        drop(other);
        drop(lease);
    }
}

/// A real refusal by the kernel: a child process under `RLIMIT_AS`. Not under
/// qemu, which ignores the limit of its guest.
#[cfg(all(
    target_os = "linux",
    target_arch = "x86_64",
    not(feature = "large-reserved-capacity")
))]
mod address_limit {
    use super::{layout, CachedPayloadDecommit, MIB};
    use crate::child_process::child_process;
    use sefer_alloc::alloc_core::LargeCacheConfig;
    use sefer_alloc::SeferAlloc;
    use std::alloc::GlobalAlloc;

    const CHILD: &str = "SEFER_RLIMIT_AS_CHILD";
    const HELD: usize = 200 * MIB;
    const WANT: usize = 272 * MIB;
    /// Room for `WANT` only after `HELD` has gone back.
    const ROOM: usize = 160 * MIB;
    const RLIMIT_AS: i32 = 9;

    #[repr(C)]
    struct Rlimit {
        cur: u64,
        max: u64,
    }

    extern "C" {
        fn getrlimit(resource: i32, limit: *mut Rlimit) -> i32;
        fn setrlimit(resource: i32, limit: *const Rlimit) -> i32;
    }

    static ALLOC: SeferAlloc = SeferAlloc::with_config(
        LargeCacheConfig::new(CachedPayloadDecommit::Keep).decay_interval_ms(3_600_000),
    );

    fn address_space() -> usize {
        let statm = std::fs::read_to_string("/proc/self/statm").expect("statm");
        let pages: usize = statm.split_whitespace().next().unwrap().parse().unwrap();
        pages * aligned_vmem::page_size()
    }

    fn child() {
        let before = address_space();
        // SAFETY: nonzero size.
        let p = unsafe { ALLOC.alloc(layout(HELD)) };
        assert!(!p.is_null());
        // SAFETY: live, freed once.
        unsafe { ALLOC.dealloc(p, layout(HELD)) };
        let size = address_space();
        assert!(size >= before + HELD, "precondition: the span stays cached");

        let mut limit = Rlimit { cur: 0, max: 0 };
        // SAFETY: a valid out-pointer.
        assert_eq!(unsafe { getrlimit(RLIMIT_AS, &mut limit) }, 0);
        limit.cur = (size + ROOM) as u64;
        // SAFETY: a valid limit; only this child process is affected.
        assert_eq!(unsafe { setrlimit(RLIMIT_AS, &limit) }, 0);
        let refused = Vec::<u8>::new().try_reserve_exact(WANT).is_err();
        assert!(refused, "precondition: the limit is in force");

        // SAFETY: nonzero size.
        let q = unsafe { ALLOC.alloc(layout(WANT)) };
        assert!(!q.is_null(), "the heap still held {HELD} bytes");
        // SAFETY: inside the live block.
        unsafe { q.add(WANT - 1).write(1) };
        // SAFETY: live, freed once.
        unsafe { ALLOC.dealloc(q, layout(WANT)) };
    }

    /// Red without the retry in the Large path: null under the limit.
    #[test]
    fn a_freed_large_block_makes_room_under_an_address_limit() {
        if std::env::var_os(CHILD).is_some() {
            child();
            return;
        }
        let output = child_process()
            .args([
                "--exact",
                "address_limit::a_freed_large_block_makes_room_under_an_address_limit",
                "--nocapture",
                "--test-threads=1",
            ])
            .env(CHILD, "1")
            .output()
            .expect("child");
        let stdout = String::from_utf8_lossy(&output.stdout);
        assert!(
            output.status.success() && stdout.contains("1 passed"),
            "{}\n{stdout}\n{}",
            output.status,
            String::from_utf8_lossy(&output.stderr)
        );
    }
}
