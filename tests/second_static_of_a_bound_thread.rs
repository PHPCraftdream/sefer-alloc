//! A thread that already has a heap ignores the configuration of a second
//! `SeferAlloc`, and no counter shows it; a new thread gets the settings of the
//! static it uses first (`docs/CONFIGURATION.md`, section 6). One test: the
//! counters are process-wide.
#![cfg(all(feature = "alloc-global", feature = "alloc-decommit"))]

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, SeferAlloc};

const A_BUDGET: usize = 32 << 20;
const B_BUDGET: usize = 64 << 20;

const fn with_budget(bytes: usize) -> SeferAlloc {
    SeferAlloc::with_config(LargeCacheConfig::new(CachedPayloadDecommit::Keep).budget_bytes(bytes))
}

static A: SeferAlloc = with_budget(A_BUDGET);
static B: SeferAlloc = with_budget(B_BUDGET);

/// One allocation through `allocator`, then the budget of this thread's heap.
fn budget_after_use(allocator: &'static SeferAlloc) -> Option<usize> {
    let layout = Layout::from_size_align(64, 8).unwrap();
    // SAFETY: non-zero layout; the block is freed once, with the same layout.
    unsafe {
        let ptr = allocator.alloc(layout);
        assert!(!ptr.is_null());
        allocator.dealloc(ptr, layout);
    }
    let (budget, _) = allocator.current_retention_limits().expect("bound");
    budget
}

#[test]
fn a_second_static_changes_nothing_for_a_bound_thread_and_is_not_counted() {
    let counters = || {
        let s = A.stats();
        (
            s.config_conflicts,
            s.process_config_conflicts,
            A.fallback_config_conflicts(),
        )
    };
    assert_eq!(budget_after_use(&A), Some(A_BUDGET));
    assert_eq!(budget_after_use(&B), Some(A_BUDGET), "B was ignored");
    assert_eq!(counters(), (0, 0, 0), "and nothing reports it");

    // This thread keeps its heap, so the new thread gets a new one.
    let other = std::thread::spawn(|| budget_after_use(&B)).join().unwrap();
    assert_eq!(other, Some(B_BUDGET));
    assert_eq!(counters(), (0, 0, 0));

    // The next thread takes over the heap that B created: now it is counted.
    let taken_over = std::thread::spawn(|| budget_after_use(&A)).join().unwrap();
    assert_eq!(taken_over, Some(B_BUDGET));
    assert_eq!(counters(), (1, 0, 0));
}
