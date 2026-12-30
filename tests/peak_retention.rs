//! `peak-retention` (docs/perf/P637_PEAK_RETENTION_DESIGN.md): a heap keeps
//! freed memory up to its recent peak, everything above the `production`
//! limits comes from the 768 MiB process budget, and it goes back.
#![cfg(all(
    feature = "alloc-global",
    feature = "peak-retention",
    feature = "internals",
    feature = "bench-internals",
    not(miri)
))]

use core::alloc::{GlobalAlloc, Layout};
use std::sync::{Mutex, MutexGuard};

use sefer_alloc::alloc_core::policy::large_thp_runtime::PeakRetentionBudget as Budget;
use sefer_alloc::{
    AllocCore, CachedPayloadDecommit, LargeCacheConfig, SeferAlloc, SmallSegmentPoolConfig,
};

const MIB: usize = 1024 * 1024;
const SEG: usize = 4 * MIB;
/// Blocks of 64 KiB, about 100 segments of them.
const SMALL_BLOCKS: usize = 6300;

/// The budget is process-wide: one test at a time.
static SERIAL: Mutex<()> = Mutex::new(());

fn serial() -> MutexGuard<'static, ()> {
    let guard = SERIAL.lock().unwrap_or_else(|p| p.into_inner());
    assert_eq!(Budget::used(), 0, "a previous test leaked a share");
    guard
}

fn small() -> Layout {
    Layout::from_size_align(64 * 1024, 16).unwrap()
}

/// One 4 MiB span.
fn large() -> Layout {
    Layout::from_size_align(SEG - aligned_vmem::page_size(), 16).unwrap()
}

fn core_with(config: LargeCacheConfig) -> AllocCore {
    let mut core = AllocCore::new_with_config(config).expect("primordial");
    // No decay tick while a test fills the caches.
    let headroom = config.resolved_headroom_bytes();
    core.dbg_set_decay_config(1000, 3_600_000, headroom);
    core
}

fn core() -> AllocCore {
    core_with(LargeCacheConfig::new(CachedPayloadDecommit::Keep))
}

fn round(core: &mut AllocCore, layout: Layout, n: usize) {
    let blocks: Vec<_> = (0..n)
        .map(|_| {
            let p = core.alloc(layout);
            assert!(!p.is_null());
            p
        })
        .collect();
    for p in blocks {
        // SAFETY: live block of this core and layout, freed once.
        unsafe { core.dealloc(p, layout) };
    }
}

/// `(pool share, Large share, Large held)`.
fn shares(core: &AllocCore) -> (usize, usize, usize) {
    let (_, _, pool, large, held, _) = core.dbg_peak_retention();
    (pool, large, held)
}

#[test]
fn pool_keeps_the_peak_above_the_ceiling_on_a_share() {
    let _serial = serial();
    let mut core = core();
    round(&mut core, small(), SMALL_BLOCKS);
    let pooled = core.dbg_pooled_count();
    assert!(pooled >= 96, "without the policy 64: {pooled}");
    let (share, _, _) = shares(&core);
    assert_eq!(share, (pooled - 64).next_multiple_of(8) * SEG);
    assert_eq!(Budget::used(), share);
}

#[test]
fn large_spans_freed_before_the_sidecar_count_as_the_peak() {
    let _serial = serial();
    let mut core = core();
    round(&mut core, large(), 80);
    // 71 spans are live when the sidecar appears, plus the one being freed.
    // Without the policy 8 stay; without the recount of `live`, 64.
    assert_eq!(core.dbg_large_cache_used(), 72 * SEG);
    let (_, share, held) = shares(&core);
    assert_eq!(held, 64 * SEG);
    assert_eq!(share, held.next_multiple_of(Budget::STEP));
    assert_eq!(Budget::used(), share);
}

#[test]
fn cached_large_bytes_stay_under_the_recent_peak() {
    let _serial = serial();
    let mut core = core();
    round(&mut core, large(), 80);
    let wide = Layout::from_size_align(3 * SEG - aligned_vmem::page_size(), 16).unwrap();
    round(&mut core, wide, 10);
    // A base slot takes any span, as in `production`: at most 8 MiB more in
    // each of the 8. Without the limit all 120 MiB go on top.
    assert!(core.dbg_large_cache_used() <= 72 * SEG + 64 * MIB);
}

#[test]
fn shares_never_exceed_the_process_budget() {
    let _serial = serial();
    let foreign = Budget::BYTES - Budget::STEP;
    assert!(Budget::try_take(foreign, Budget::BYTES));
    let mut first = core();
    round(&mut first, small(), SMALL_BLOCKS);
    assert_eq!(shares(&first).0, Budget::STEP);
    assert!(first.dbg_pooled_count() <= 72);
    let mut second = core();
    round(&mut second, small(), SMALL_BLOCKS);
    round(&mut second, large(), 80);
    assert_eq!(shares(&second), (0, 0, 0));
    assert!(second.dbg_pooled_count() <= 64);
    assert_eq!(Budget::used(), Budget::BYTES);
    drop(first);
    drop(second);
    assert_eq!(Budget::used(), foreign);
    Budget::give_back(foreign);
}

/// The count is shared, the limit is each heap's own: `docs/CONFIGURATION.md`,
/// `peak_retention_bytes`.
#[test]
fn a_small_limit_of_one_heap_does_not_bind_another() {
    let _serial = serial();
    let small_limit =
        LargeCacheConfig::new(CachedPayloadDecommit::Keep).peak_retention_bytes(Budget::STEP);
    let mut narrow = core_with(small_limit);
    round(&mut narrow, small(), SMALL_BLOCKS);
    assert_eq!(shares(&narrow).0, Budget::STEP);
    let mut wide = core();
    round(&mut wide, small(), SMALL_BLOCKS);
    assert!(shares(&wide).0 >= 2 * Budget::STEP, "{:?}", shares(&wide));
    assert_eq!(Budget::used(), Budget::STEP + shares(&wide).0);
    // The shared count is above the small limit now, so a new heap gets nothing.
    let mut late = core_with(small_limit);
    round(&mut late, small(), SMALL_BLOCKS);
    assert_eq!(shares(&late).0, 0);
}

#[test]
fn a_decay_step_returns_memory_in_batches() {
    let _serial = serial();
    let mut core = core();
    round(&mut core, small(), SMALL_BLOCKS);
    let pooled = core.dbg_pooled_count();
    assert!(pooled >= 96);
    core.dbg_prime_pool_decay_clock();
    // A Large call is a cold edge of the pool decay; one step takes eight calls
    // and the next step waits for the interval of an hour.
    for call in 1..=10 {
        let p = core.alloc(large());
        assert!(!p.is_null());
        let after = core.dbg_pooled_count();
        assert_eq!(pooled - after, 4 * (2 * call - 1).min(8), "call {call}");
        assert_eq!(shares(&core).0, (after - 64).next_multiple_of(8) * SEG);
        // SAFETY: live block of this core, freed once.
        unsafe { core.dealloc(p, large()) };
    }

    round(&mut core, large(), 80);
    let (_, _, held) = shares(&core);
    assert!(held > 128 * MIB);
    core.dbg_set_decay_config(1000, 1000, 256 * MIB);
    core.dbg_force_decay_tick();
    let (_, share, held_after) = shares(&core);
    assert_eq!(held - held_after, 128 * MIB);
    assert_eq!(share, held_after.next_multiple_of(Budget::STEP));
    assert_eq!(Budget::used(), shares(&core).0 + share);
}

#[test]
fn small_activity_alone_returns_the_large_share() {
    let _serial = serial();
    let mut core = core();
    round(&mut core, large(), 80);
    let (_, _, held) = shares(&core);
    assert!(held > 0);
    core.dbg_set_decay_config(1000, 0, 256 * MIB);
    round(&mut core, small(), 200);
    assert!(shares(&core).2 < held, "no Large call was made");
}

#[test]
fn drop_and_thread_exit_return_every_share() {
    let _serial = serial();
    let mut core = core();
    round(&mut core, small(), SMALL_BLOCKS);
    round(&mut core, large(), 80);
    assert!(Budget::used() > 0);
    drop(core);
    assert_eq!(Budget::used(), 0);

    static SEFER: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);
    let held_inside = std::thread::spawn(|| {
        let layout = small();
        let blocks: Vec<_> = (0..SMALL_BLOCKS)
            // SAFETY: non-zero layout.
            .map(|_| unsafe { SEFER.alloc(layout) })
            .collect();
        for p in blocks {
            assert!(!p.is_null());
            // SAFETY: live block of this allocator and layout, freed once.
            unsafe { SEFER.dealloc(p, layout) };
        }
        Budget::used()
    })
    .join()
    .unwrap();
    assert!(held_inside > 0, "the thread took a share");
    assert_eq!(Budget::used(), 0, "thread exit returned it");
}

#[test]
fn explicit_settings_and_release_keep_the_production_limits() {
    let _serial = serial();
    let keep = LargeCacheConfig::new(CachedPayloadDecommit::Keep);
    let pool = SmallSegmentPoolConfig::new;
    let configs = [
        keep.budget_bytes(4096usize.saturating_mul(MIB)),
        keep.pool(pool().adaptive_pool_segments(64)),
        keep.pool(pool().adaptive_pool_byte_cap(256 * MIB)),
        keep.pool(pool().pool_segments(4)),
        keep.pool(pool().pool_byte_cap(16 * MIB)),
        keep.headroom_bytes(64 * MIB),
        LargeCacheConfig::new(CachedPayloadDecommit::Release),
        // The limit does not override an explicit setting.
        keep.peak_retention_bytes(2048 * MIB)
            .pool(pool().pool_segments(4)),
        keep.peak_retention_bytes(2048 * MIB)
            .budget_bytes(4096usize.saturating_mul(MIB)),
    ];
    for config in configs {
        let mut core = core_with(config);
        assert!(!core.dbg_peak_retention().0, "{config:?}");
        round(&mut core, small(), SMALL_BLOCKS);
        round(&mut core, large(), 80);
        assert!(core.dbg_pooled_count() <= 64, "{config:?}");
        assert_eq!(core.dbg_large_cache_used(), 8 * SEG, "{config:?}");
        assert_eq!(Budget::used(), 0, "{config:?}");
    }
}

/// `(on, pool limit in segments, configured limit)`.
fn limits(core: &AllocCore) -> (bool, usize, usize) {
    let (on, pool_limit, _, _, _, bytes) = core.dbg_peak_retention();
    (on, pool_limit, bytes)
}

#[test]
fn the_limit_resolves_in_steps_and_sets_the_pool_limit() {
    let _serial = serial();
    let keep = LargeCacheConfig::new(CachedPayloadDecommit::Keep);
    assert_eq!(limits(&core()), (true, 256, 768 * MIB));
    let rounded = keep.peak_retention_bytes(127 * MIB);
    assert_eq!(limits(&core_with(rounded)), (true, 64 + 24, 96 * MIB));
    let larger = keep.peak_retention_bytes(1024 * MIB);
    assert_eq!(limits(&core_with(larger)), (true, 64 + 256, 1024 * MIB));
    // Capped at 255 steps.
    let huge = keep.peak_retention_bytes(usize::MAX);
    // 8160 MiB; less where `usize` is 32 bits.
    let max = 255usize.saturating_mul(Budget::STEP);
    let max = max - max % Budget::STEP;
    assert_eq!(limits(&core_with(huge)), (true, 64 + max / SEG, max));
    for bytes in [0, Budget::STEP - 1] {
        let off = core_with(keep.peak_retention_bytes(bytes));
        assert_eq!(limits(&off), (false, 64, 0), "{bytes}");
    }
    // Not `core()`: it changes the decay interval that is compared.
    let default = AllocCore::new_with_config(keep).expect("primordial");
    assert!(default.live_config_matches(&keep.peak_retention_bytes(768 * MIB)));
    assert!(!default.live_config_matches(&larger));
}

#[test]
fn a_smaller_limit_bounds_the_ledger() {
    let _serial = serial();
    let keep = LargeCacheConfig::new(CachedPayloadDecommit::Keep);
    let small_limit = keep.peak_retention_bytes(64 * MIB);
    let mut alone = core_with(small_limit);
    round(&mut alone, small(), SMALL_BLOCKS);
    round(&mut alone, large(), 80);
    assert_eq!(Budget::used(), 64 * MIB);
    assert!(alone.dbg_pooled_count() <= 64 + 16);
    drop(alone);

    // A heap never raises the total above its own limit.
    let mut wide = core();
    round(&mut wide, small(), SMALL_BLOCKS);
    let taken = Budget::used();
    assert!(taken >= 64 * MIB);
    let mut narrow = core_with(small_limit);
    round(&mut narrow, small(), SMALL_BLOCKS);
    round(&mut narrow, large(), 80);
    assert_eq!(shares(&narrow), (0, 0, 0));
    assert_eq!(Budget::used(), taken);
}

/// One shared budget, two charge sites. A foreign reservation leaves 64 MiB
/// of the process budget. The small pool charges exactly the two remaining
/// steps, and a larger share is denied - to the pool and to the Large cache
/// of another heap; the pool release returns exactly its charge. A separate
/// step is reserved for the last phase: a Large heap takes exactly that one
/// remaining step, eight spans of the 4 MiB layout and no more, and its
/// trim returns exactly that step before the release does.
#[test]
fn pool_and_large_cache_share_the_process_budget() {
    let _serial = serial();
    let foreign = Budget::BYTES - 2 * Budget::STEP;
    assert!(Budget::try_take(foreign, Budget::BYTES));

    // The pool charges the whole remaining cap in two steps and nothing more.
    let mut pool_heap = core();
    round(&mut pool_heap, small(), SMALL_BLOCKS);
    let (share, _, _) = shares(&pool_heap);
    assert_eq!(share, 2 * Budget::STEP);
    assert!(pool_heap.dbg_pooled_count() <= 64 + 16);
    assert_eq!(Budget::used(), Budget::BYTES);

    // A larger share is denied while the cap holds it all, also to the
    // Large-cache charge site of a second heap.
    let mut denied = core();
    round(&mut denied, large(), 80);
    assert_eq!(shares(&denied), (0, 0, 0));
    drop(denied);

    // The pool release gives back exactly its charged two steps.
    drop(pool_heap);
    assert_eq!(Budget::used(), foreign);

    // A step stays aside for the cleanup; the Large heap takes exactly the
    // one remaining step. Eight spans fill it, the ninth is refused.
    assert!(Budget::try_take(Budget::STEP, Budget::BYTES));
    let mut large_heap = core();
    round(&mut large_heap, large(), 80);
    assert_eq!(shares(&large_heap), (0, Budget::STEP, 8 * SEG));
    assert_eq!(Budget::used(), Budget::BYTES);

    // The shared trim releases the charged spans and returns the whole step;
    // the ledger only moves when the memory itself did.
    large_heap.evict_all();
    assert_eq!(shares(&large_heap), (0, 0, 0));
    assert_eq!(Budget::used(), foreign + Budget::STEP);

    // The Large release returns exactly the charged step.
    drop(large_heap);
    assert_eq!(Budget::used(), foreign + Budget::STEP);
    Budget::give_back(Budget::STEP);
    Budget::give_back(foreign);
    assert_eq!(Budget::used(), 0);
}
