//! A different process-wide setting is ignored, but counted in
//! `AllocStats::process_config_conflicts`, both when a heap is set up and when
//! an exited thread's heap is taken over. One test: the settings are
//! process-wide.
#![cfg(all(feature = "alloc-global", feature = "alloc-decommit"))]

use std::alloc::{GlobalAlloc, Layout};
use std::sync::mpsc;

use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, SeferAlloc};

static FIRST: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);
static OTHER: SeferAlloc = SeferAlloc::with_config(other_config());

const fn other_config() -> LargeCacheConfig {
    let config = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
        .huge_page_after_segments(7)
        .route_pin_cache_slots(8);
    #[cfg(feature = "windows-64k-pages")]
    let config = config.windows_64k_pages_after_segments(7);
    config
}

/// The settings `OTHER` differs in that this build publishes.
const IGNORED: u64 = 1
    + cfg!(not(feature = "numa-aware")) as u64
    + cfg!(all(
        feature = "windows-64k-pages",
        not(feature = "numa-aware"),
        not(feature = "small-segment-lazy-commit")
    )) as u64;

fn bind(allocator: &'static SeferAlloc) {
    let layout = Layout::from_size_align(64, 8).unwrap();
    // SAFETY: non-zero layout; the block is freed once, with the same layout.
    unsafe {
        let ptr = allocator.alloc(layout);
        assert!(!ptr.is_null());
        allocator.dealloc(ptr, layout);
    }
}

fn on_thread(allocator: &'static SeferAlloc) {
    std::thread::spawn(move || bind(allocator)).join().unwrap();
}

#[test]
fn ignored_process_settings_are_counted() {
    let ignored = || FIRST.stats().process_config_conflicts;
    let (bound_tx, bound_rx) = mpsc::channel();
    let (exit_tx, exit_rx) = mpsc::channel::<()>();
    let holder = std::thread::spawn(move || {
        bind(&FIRST);
        bound_tx.send(()).unwrap();
        exit_rx.recv().unwrap();
    });
    bound_rx.recv().unwrap();
    assert_eq!(ignored(), 0);

    // A second heap is set up while the first is held.
    on_thread(&OTHER);
    assert_eq!(ignored(), IGNORED);

    exit_tx.send(()).unwrap();
    holder.join().unwrap();

    // Both heaps are free: the next thread takes one over.
    let heaps = FIRST.stats().heaps_claimed_high_water;
    on_thread(&OTHER);
    assert_eq!(FIRST.stats().heaps_claimed_high_water, heaps);
    assert_eq!(ignored(), 2 * IGNORED);

    // The values in force ignore nothing.
    on_thread(&FIRST);
    assert_eq!(ignored(), 2 * IGNORED);
}
