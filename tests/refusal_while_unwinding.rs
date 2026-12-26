//! Task #686: an allocation refused on a panicking thread returns null; the
//! pass over the heaps of exited threads would end the process there.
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
/// Larger than any machine can back: the OS refuses it.
const HUGE: usize = 1 << 47;

static A: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 8).unwrap()
}

/// What every path saw from inside a destructor during unwinding.
struct AllocOnDrop(usize, *mut [bool; 4]);

impl Drop for AllocOnDrop {
    fn drop(&mut self) {
        assert!(std::thread::panicking());
        let small = layout(64);
        // SAFETY: nonzero layouts; `self.0` is a live block of layout `small`,
        // and `self.1` outlives the guard.
        unsafe {
            let p = A.alloc(small);
            (*self.1)[0] = !p.is_null();
            A.dealloc(p, small);
            (*self.1)[1] = A.alloc(layout(HUGE)).is_null();
            (*self.1)[2] = A.alloc_zeroed(layout(HUGE)).is_null();
            (*self.1)[3] = A.realloc(self.0 as *mut u8, small, HUGE).is_null();
        }
    }
}

fn refuse_while_unwinding(own: *mut u8) {
    let mut seen = [false; 4];
    let guard = AllocOnDrop(own as usize, &raw mut seen);
    let unwound = std::panic::catch_unwind(move || {
        let _guard = guard;
        panic!("unwind through an allocating destructor");
    });
    assert!(unwound.is_err());
    assert_eq!(seen, [true; 4], "served, then three null returns");
}

/// One test: the registry is process-wide. Red without the fix: the second
/// `refuse_while_unwinding` ends the process.
#[test]
fn a_refusal_during_unwinding_returns_null() {
    // Bind this thread first, so it does not claim the exited thread's slot.
    // SAFETY: nonzero layout.
    let own = unsafe { A.alloc(layout(64)) };
    assert!(!own.is_null());

    // No heap of an exited thread: nothing to reclaim.
    refuse_while_unwinding(own);

    let addr = std::thread::spawn(|| {
        // SAFETY: nonzero layout.
        let p = unsafe { A.alloc(layout(BLOCK)) };
        assert!(!p.is_null());
        p as usize
    })
    .join()
    .unwrap();
    // SAFETY: the live block of the exited thread, freed once.
    unsafe { A.dealloc(addr as *mut u8, layout(BLOCK)) };
    let released = A.stats().segments_released_total;
    refuse_while_unwinding(own);
    assert_eq!(A.stats().segments_released_total, released);

    // Outside unwinding the same refusal reclaims.
    // SAFETY: nonzero layout.
    assert!(unsafe { A.alloc(layout(HUGE)) }.is_null());
    assert!(A.stats().segments_released_total > released);
    // SAFETY: still live: every realloc failed.
    unsafe { A.dealloc(own, layout(64)) };
}
