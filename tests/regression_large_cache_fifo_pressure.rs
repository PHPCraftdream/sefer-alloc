use core::alloc::Layout;
use sefer_alloc::AllocCore;

const MIB: usize = 1024 * 1024;
const CACHE_SLOTS: usize = 8;

fn large_layout() -> Layout {
    Layout::from_size_align(2 * MIB, 8).expect("valid Large layout")
}

unsafe fn free(core: &mut AllocCore, ptr: *mut u8, layout: Layout) {
    // SAFETY: callers pass a live allocation from this core with this layout.
    unsafe { core.dealloc(ptr, layout) };
}

fn adaptive_mistakes(core: &AllocCore) -> u64 {
    core.dbg_large_cache_adaptive()
        .expect("production adaptive cache diagnostics")
        .3
}

fn assert_same_pointers(actual: &[*mut u8], expected: &[*mut u8]) {
    assert_eq!(actual.len(), expected.len());
    for &ptr in expected {
        assert!(
            actual.contains(&ptr),
            "missing expected cached pointer {ptr:p}"
        );
    }
}

fn pressure_case(redeposit_oldest: bool) {
    let mut core = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("AllocCore");
    core.dbg_set_large_cache_budget(None);
    let layout = large_layout();
    let live: Vec<_> = (0..CACHE_SLOTS + 1)
        .map(|_| {
            let ptr = core.alloc(layout);
            assert!(!ptr.is_null(), "simultaneously-live Large span allocation");
            ptr
        })
        .collect();

    let hits_before = core.dbg_large_cache_hits();
    for &ptr in &live[..CACHE_SLOTS] {
        // SAFETY: the allocated span is still live and freed once here.
        unsafe { free(&mut core, ptr, layout) };
    }
    let slot_sizes = core.dbg_large_cache_slot_sizes();
    let usable = slot_sizes[0].expect("first cache slot populated");
    assert!(slot_sizes.iter().all(|slot| *slot == Some(usable)));
    assert_eq!(core.dbg_large_cache_used(), CACHE_SLOTS * usable);
    assert_eq!(core.dbg_large_cache_hits() - hits_before, 0);

    let mut expected = live[..CACHE_SLOTS].to_vec();
    let prepared_hits = if redeposit_oldest {
        let hit_before = core.dbg_large_cache_hits();
        let reused = core.alloc(layout);
        assert_eq!(reused, live[0], "oldest entry should be served on hit");
        assert_eq!(core.dbg_large_cache_hits() - hit_before, 1);
        // Re-deposit the hit: its slot index is now 0 but its FIFO age is newest.
        // SAFETY: reused is live after the cache hit and is freed once here.
        unsafe { free(&mut core, reused, layout) };
        assert_eq!(core.dbg_large_cache_used(), CACHE_SLOTS * usable);
        1
    } else {
        0
    };

    let victim = if redeposit_oldest { live[1] } else { live[0] };
    let expected_released = AllocCore::dbg_segments_released_total();
    // Deposit the ninth span while all eight cache slots are occupied.
    // SAFETY: the ninth span remains live until this deposit and is freed once.
    unsafe { free(&mut core, live[CACHE_SLOTS], layout) };
    assert_eq!(
        AllocCore::dbg_segments_released_total() - expected_released,
        1
    );
    expected.retain(|&ptr| ptr != victim);
    expected.push(live[CACHE_SLOTS]);
    assert_eq!(core.dbg_large_cache_used(), CACHE_SLOTS * usable);
    let mistakes_before = adaptive_mistakes(&core);
    assert_eq!(mistakes_before, 0, "gone-note setup is not a cache miss");

    let hits_before_drain = core.dbg_large_cache_hits();
    let mut drained = Vec::with_capacity(CACHE_SLOTS);
    for _ in 0..CACHE_SLOTS {
        let ptr = core.alloc(layout);
        assert!(!ptr.is_null());
        drained.push(ptr);
    }
    assert_eq!(
        core.dbg_large_cache_hits() - hits_before_drain,
        CACHE_SLOTS as u64
    );
    assert_eq!(
        core.dbg_large_cache_hits() - hits_before,
        prepared_hits + CACHE_SLOTS as u64
    );
    assert_eq!(core.dbg_large_cache_used(), 0);
    assert_same_pointers(&drained, &expected);
    assert!(
        !drained.contains(&victim),
        "FIFO victim was released, not reused"
    );
    assert_eq!(adaptive_mistakes(&core), mistakes_before);

    let mistakes_before_match = adaptive_mistakes(&core);
    let miss1 = core.alloc(layout);
    assert!(!miss1.is_null());
    assert_eq!(adaptive_mistakes(&core), mistakes_before_match + 1);
    let miss2 = core.alloc(layout);
    assert!(!miss2.is_null());
    assert_eq!(adaptive_mistakes(&core), mistakes_before_match + 1);

    for ptr in drained.into_iter().chain([miss1, miss2]) {
        // SAFETY: each span in the drained cache/misses is live and freed once.
        unsafe { free(&mut core, ptr, layout) };
    }
}

#[test]
fn equal_size_pressure_evicts_fifo_oldest_and_tracks_gone_history() {
    pressure_case(false);
    pressure_case(true);
}
