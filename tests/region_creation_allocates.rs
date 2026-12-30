//! Creating an empty region already allocates with the current `slotmap`; the
//! documentation must not promise the opposite. If this fails because a new
//! `slotmap` stopped allocating, the documentation may say so again.

use std::alloc::{GlobalAlloc, Layout, System};
use std::cell::Cell;

struct Counting;

thread_local! {
    static ALLOCATIONS: Cell<usize> = const { Cell::new(0) };
}

// SAFETY: every call goes to `System` unchanged; the counter does not allocate.
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let _ = ALLOCATIONS.try_with(|n| n.set(n.get() + 1));
        // SAFETY: the caller's contract is passed on.
        unsafe { System.alloc(layout) }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        // SAFETY: the caller's contract is passed on.
        unsafe { System.dealloc(ptr, layout) }
    }
}

#[global_allocator]
static GLOBAL: Counting = Counting;

#[test]
fn an_empty_region_may_already_hold_memory() {
    let before = ALLOCATIONS.with(Cell::get);
    let region = sefer_alloc::Region::<u64>::new();
    assert!(region.is_empty());
    assert_eq!(ALLOCATIONS.with(Cell::get), before + 1);
}
