//! Task #652: a rejected wrong or double free is counted in a build without
//! `internals`, as `AllocStats::rejected_frees`.
//!
//! Red without the fix: the field stays `0`.
#![cfg(all(feature = "alloc-global", feature = "misuse-checks"))]

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

static ALLOC: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

#[test]
fn every_rejected_own_thread_free_is_counted() {
    let small = Layout::from_size_align(64, 16).unwrap();
    let other_class = Layout::from_size_align(1024, 16).unwrap();
    let large = Layout::from_size_align(8 << 20, 16).unwrap();
    let count = || ALLOC.stats().rejected_frees;
    // SAFETY: every correct call uses a live block and its layout; the wrong
    // calls are the ones `misuse-checks` promises to reject without effect.
    unsafe {
        let p = ALLOC.alloc(small);
        let q = ALLOC.alloc(large);
        assert!(!p.is_null() && !q.is_null());
        let start = count();

        ALLOC.dealloc(p.add(8), small);
        assert_eq!(count(), start + 1, "misaligned pointer");
        ALLOC.dealloc(p.add(16), small);
        assert_eq!(count(), start + 2, "interior pointer");
        ALLOC.dealloc(p, other_class);
        assert_eq!(count(), start + 3, "layout of another class");
        ALLOC.dealloc(q.add(64), large);
        assert_eq!(count(), start + 4, "interior pointer of a Large block");

        ALLOC.dealloc(p, small);
        ALLOC.dealloc(q, large);
        assert_eq!(count(), start + 4, "valid frees are not counted");

        ALLOC.dealloc(p, small);
        assert_eq!(count(), start + 5, "double free");
    }
}
