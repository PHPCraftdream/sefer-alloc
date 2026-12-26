//! A refused allocation first gives back what other threads freed into the
//! heaps of exited threads.
#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "alloc-decommit",
    target_pointer_width = "64",
    not(miri)
))]

use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};
use std::alloc::{GlobalAlloc, Layout};

const BLOCK: usize = 8 * 1024 * 1024;
/// Larger than any machine can back, yet within the address space, so the
/// refusal still runs the reclaim (task #673).
const HUGE: usize = 1 << 47;

static A: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

#[test]
fn refusal_runs_maintenance_over_exited_heaps() {
    let block = Layout::from_size_align(BLOCK, 8).unwrap();
    let small = Layout::from_size_align(64, 8).unwrap();
    let huge = Layout::from_size_align(HUGE, 8).unwrap();
    // Bind this thread first, so it does not claim the exited thread's slot.
    // SAFETY: nonzero layout.
    let own = unsafe { A.alloc(small) };
    assert!(!own.is_null());

    for path in ["alloc", "alloc_zeroed", "realloc"] {
        let addr = std::thread::spawn(move || {
            // SAFETY: nonzero layout.
            let ptr = unsafe { A.alloc(block) };
            assert!(!ptr.is_null());
            ptr as usize
        })
        .join()
        .unwrap();
        let before = A.stats().segments_released_total;
        // SAFETY: the live block of the exited thread, freed once.
        unsafe { A.dealloc(addr as *mut u8, block) };
        assert_eq!(
            A.stats().segments_released_total,
            before,
            "{path}: a free for an exited heap is only published"
        );
        // SAFETY: nonzero layouts; `own` is live with layout `small`.
        let refused = unsafe {
            match path {
                "alloc" => A.alloc(huge),
                "alloc_zeroed" => A.alloc_zeroed(huge),
                _ => A.realloc(own, small, HUGE),
            }
        };
        assert!(refused.is_null(), "{path}: {HUGE} bytes cannot be served");
        assert!(
            A.stats().segments_released_total > before,
            "{path}: the refusal must release the exited heap's freed block"
        );
    }
    // SAFETY: `own` is still live (every realloc failed).
    unsafe { A.dealloc(own, small) };
}
