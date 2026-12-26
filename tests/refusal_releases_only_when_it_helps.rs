//! Task #673: a refusal empties caches and retries only when that can help.
#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "alloc-decommit",
    feature = "fastbin",
    feature = "internals",
    feature = "bench-internals",
    target_pointer_width = "64",
    not(feature = "numa-aware"),
    not(miri)
))]

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{AllocCore, CachedPayloadDecommit, SeferAlloc};

const MIB: usize = 1 << 20;
const BLOCK: usize = 8 * MIB;
/// Past any user address space.
const UNSERVABLE: usize = 1 << 60;

static A: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 16).unwrap()
}

/// A thread that exits holding a small block it freed and `blocks` Large
/// blocks; returns the latter.
fn exited_thread(blocks: usize) -> Vec<usize> {
    std::thread::spawn(move || {
        // SAFETY: nonzero layout; freed once.
        unsafe {
            let p = A.alloc(layout(64));
            assert!(!p.is_null());
            A.dealloc(p, layout(64));
        }
        (0..blocks)
            .map(|_| {
                // SAFETY: nonzero layout.
                let p = unsafe { A.alloc(layout(BLOCK)) };
                assert!(!p.is_null());
                p as usize
            })
            .collect()
    })
    .join()
    .unwrap()
}

fn free_from_here(blocks: Vec<usize>) {
    for p in blocks {
        // SAFETY: a live block of the exited thread, freed once.
        unsafe { A.dealloc(p as *mut u8, layout(BLOCK)) };
    }
}

/// One test: the refusal hook, the counters and the registry are
/// process-wide.
#[test]
fn a_refusal_releases_and_retries_only_when_that_can_help() {
    an_unservable_request_keeps_the_large_cache();
    unservable_and_invalid_sizes_run_no_maintenance();
    // With regions a visited heap always gives the retry.
    if !cfg!(feature = "large-region") {
        a_pass_that_releases_nothing_gives_no_retry();
    }
}

/// Red without the early refusal in `alloc_large`: the cache is emptied.
fn an_unservable_request_keeps_the_large_cache() {
    let mut core = AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial");
    core.dbg_set_decay_config(1000, 3_600_000, 256 * MIB);
    let p = core.alloc(layout(32 * MIB));
    assert!(!p.is_null());
    // SAFETY: live, freed once.
    unsafe { core.dealloc(p, layout(32 * MIB)) };
    let cached = core.dbg_large_cache_used();
    assert!(cached >= 32 * MIB, "precondition");

    assert!(core.alloc(layout(UNSERVABLE)).is_null());
    assert_eq!(core.dbg_large_cache_used(), cached);

    // A servable request refused once still takes the cache back.
    AllocCore::dbg_refuse_next_reserves(1);
    let p = core.alloc(layout(100 * MIB));
    AllocCore::dbg_refuse_next_reserves(0);
    assert!(!p.is_null());
    assert_eq!(core.dbg_large_cache_used(), 0);
    // SAFETY: live, freed once.
    unsafe { core.dealloc(p, layout(100 * MIB)) };
}

/// Red without the bound in `reclaim_exited_heaps` (the pass runs) or in
/// `collect_after_refusal` (the own cache goes, given a remote free).
fn unservable_and_invalid_sizes_run_no_maintenance() {
    // SAFETY: nonzero layout.
    let own = unsafe { A.alloc(layout(64)) };
    assert!(!own.is_null());
    // SAFETY: nonzero layouts.
    let (remote, cached) = unsafe { (A.alloc(layout(64)), A.alloc(layout(32 * MIB))) };
    assert!(!remote.is_null() && !cached.is_null());
    // SAFETY: live, freed once by the owner: stays in the own cache.
    unsafe { A.dealloc(cached, layout(32 * MIB)) };
    let remote = remote as usize;
    // SAFETY: a live block handed over, freed once.
    std::thread::spawn(move || unsafe { A.dealloc(remote as *mut u8, layout(64)) })
        .join()
        .unwrap();
    free_from_here(exited_thread(1));
    let released = A.stats().segments_released_total;
    let steps = A.dbg_background_ingress_step_calls();
    // SAFETY: nonzero layouts; `own` is live with layout 64. A new size past
    // `isize::MAX` is outside the contract and is answered with null.
    unsafe {
        assert!(A.alloc(layout(UNSERVABLE)).is_null());
        assert!(A.alloc_zeroed(layout(UNSERVABLE)).is_null());
        assert!(A.realloc(own, layout(64), UNSERVABLE).is_null());
        assert!(A.realloc(own, layout(64), usize::MAX - 8).is_null());
    }
    assert_eq!(A.dbg_background_ingress_step_calls(), steps);
    assert_eq!(A.stats().segments_released_total, released);

    // A servable request the OS refuses empties everything.
    // SAFETY: nonzero layout; past any machine's memory.
    assert!(unsafe { A.alloc(layout(1 << 47)) }.is_null());
    assert!(A.stats().segments_released_total > released);

    // Refused once, it runs the pass, and the retry succeeds.
    free_from_here(exited_thread(1));
    let steps = A.dbg_background_ingress_step_calls();
    AllocCore::dbg_refuse_next_reserves(1);
    // SAFETY: nonzero layout.
    let p = unsafe { A.alloc(layout(100 * MIB)) };
    AllocCore::dbg_refuse_next_reserves(0);
    assert!(!p.is_null());
    assert!(A.dbg_background_ingress_step_calls() > steps);
    // SAFETY: live, freed once each.
    unsafe {
        A.dealloc(p, layout(100 * MIB));
        A.dealloc(own, layout(64));
    }
}

/// Red while a visited heap counts as released memory: the retry is not
/// refused and the request is served.
fn a_pass_that_releases_nothing_gives_no_retry() {
    // SAFETY: nonzero layout.
    let own = unsafe { A.alloc(layout(64)) };
    assert!(!own.is_null());
    // Leave no cache here or in exited heaps.
    exited_thread(0);
    let want = layout(300 * MIB);
    for _ in 0..2 {
        // SAFETY: nonzero layout; past any machine's memory.
        assert!(unsafe { A.alloc(layout(1 << 47)) }.is_null());
    }
    let steps = A.dbg_background_ingress_step_calls();
    AllocCore::dbg_refuse_next_reserves(1);
    // SAFETY: nonzero layout.
    let p = unsafe { A.alloc(want) };
    AllocCore::dbg_refuse_next_reserves(0);
    assert!(
        A.dbg_background_ingress_step_calls() > steps,
        "precondition: a heap was visited"
    );
    assert!(p.is_null(), "nothing was released, so no retry");
    // SAFETY: live, freed once.
    unsafe { A.dealloc(own, layout(64)) };
}
