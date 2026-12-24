//! P674: on Windows x86-64 the thread's heap pointer is also kept in a slot of
//! the thread block; the `thread_local!` cell stays the truth.

#![cfg(all(feature = "alloc-global", feature = "internals"))]
#![cfg(feature = "bench-internals")]

use std::alloc::{GlobalAlloc, Layout};
use std::collections::BTreeSet;
use std::sync::atomic::{AtomicUsize, Ordering};

use sefer_alloc::global::tls_heap;
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

#[cfg(all(windows, target_arch = "x86_64", not(miri)))]
#[path = "support/child_process.rs"]
mod child_process;

// Not the global allocator: the order of the first use on a thread is the test's.
static A: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

const SLOT: bool = cfg!(all(windows, target_arch = "x86_64", not(miri)));
/// `LOCAL` after the teardown guard ran.
const TORN: usize = 1;

fn layout() -> Layout {
    Layout::from_size_align(64, 8).unwrap()
}

fn alloc() -> *mut u8 {
    // SAFETY: nonzero size.
    let p = unsafe { A.alloc(layout()) };
    assert!(!p.is_null());
    // SAFETY: a fresh 64-byte block.
    unsafe {
        p.write(0x5A);
        assert_eq!(p.read(), 0x5A);
    }
    p
}

fn free(p: *mut u8) {
    // SAFETY: a live block of `A` with this layout, freed once.
    unsafe { A.dealloc(p, layout()) };
}

/// The slot holds the heap of the cell (or nothing, off Windows x86-64).
fn assert_bound() -> usize {
    let (slot, cell) = tls_heap::dbg_slot_and_cell();
    assert!(cell > TORN, "no heap bound");
    assert_eq!(slot, if SLOT { cell } else { 0 });
    cell
}

/// Red if a bind does not fill the slot, or if `mark_local_torn` leaves it set.
#[test]
fn slot_follows_the_cell() {
    std::thread::spawn(|| {
        free(alloc());
        let cell = assert_bound();
        let saved = tls_heap::dbg_mark_local_torn_for_test();
        assert_eq!(tls_heap::dbg_slot_and_cell(), (0, TORN));
        free(alloc()); // fallback heap, torn thread
        assert_eq!(tls_heap::dbg_slot_and_cell(), (0, TORN));
        // SAFETY: `saved` is this thread's own binding, returned just above.
        unsafe { tls_heap::dbg_restore_local_for_test(saved) };
        assert_eq!(assert_bound(), cell);
    })
    .join()
    .unwrap();
}

static AFTER_GUARD: AtomicUsize = AtomicUsize::new(0);
static EXIT_RUNS: AtomicUsize = AtomicUsize::new(0);
static EXIT_BAD: AtomicUsize = AtomicUsize::new(0);

struct AtExit(*mut u8);

impl Drop for AtExit {
    // No asserts: a panic in a TLS destructor aborts without a message.
    fn drop(&mut self) {
        if self.0.is_null() {
            return;
        }
        let (slot, cell) = tls_heap::dbg_slot_and_cell();
        let expected = if SLOT && cell > TORN { cell } else { 0 };
        if slot != expected {
            EXIT_BAD.fetch_add(1, Ordering::Relaxed);
        }
        if cell == TORN {
            AFTER_GUARD.fetch_add(1, Ordering::Relaxed);
        }
        free(self.0);
        let p = alloc();
        free(p);
        EXIT_RUNS.fetch_add(1, Ordering::Relaxed);
    }
}

thread_local! {
    static EARLY: std::cell::RefCell<AtExit> =
        const { std::cell::RefCell::new(AtExit(std::ptr::null_mut())) };
    static LATE: std::cell::RefCell<AtExit> =
        const { std::cell::RefCell::new(AtExit(std::ptr::null_mut())) };
}

/// One destructor is registered before the guard and one after it, so whatever
/// order the platform runs them in, one runs after the guard. Red if the slot
/// still answers there with the released heap.
#[test]
fn destructors_after_the_guard_free_and_allocate() {
    const THREADS: usize = 16;
    for _ in 0..THREADS {
        std::thread::spawn(|| {
            EARLY.with(|_| {}); // registered before the first allocation
            let (a, b) = (alloc(), alloc());
            assert_bound();
            EARLY.with(|e| e.borrow_mut().0 = a);
            LATE.with(|l| l.borrow_mut().0 = b);
        })
        .join()
        .unwrap();
    }
    assert_eq!(EXIT_RUNS.load(Ordering::Relaxed), 2 * THREADS);
    assert_eq!(EXIT_BAD.load(Ordering::Relaxed), 0, "slot and cell differ");
    assert!(
        AFTER_GUARD.load(Ordering::Relaxed) >= THREADS,
        "no destructor ran after the guard"
    );
}

/// Each new thread sees its own binding in the slot, also when it takes over the
/// heap of a thread that ended. Red if a slot keeps an earlier thread's value.
#[test]
fn many_short_threads_reuse_heaps() {
    const THREADS: usize = 200;
    let mut heaps = BTreeSet::new();
    for _ in 0..THREADS {
        let heap = std::thread::spawn(|| {
            assert_eq!(tls_heap::dbg_slot_and_cell(), (0, 0), "not bound yet");
            let p = alloc();
            let heap = assert_bound();
            free(p);
            heap
        })
        .join()
        .unwrap();
        heaps.insert(heap);
    }
    assert!(heaps.len() < THREADS, "no heap was reused");
}

/// With no slot among the 64 of the thread block, everything goes through the
/// cell. Red if the allocator takes an index outside the thread block and reads
/// or writes past it.
#[cfg(all(windows, target_arch = "x86_64", not(miri)))]
#[test]
fn no_free_slot_works_through_the_cell() {
    const CHILD: &str = "SEFER_HEAP_SLOT_CHILD";
    extern "system" {
        fn TlsAlloc() -> u32;
    }
    if std::env::var_os(CHILD).is_none() {
        let status = child_process::child_process()
            .args(["--exact", "no_free_slot_works_through_the_cell"])
            .env(CHILD, "1")
            .status()
            .expect("child");
        assert!(status.success(), "{status}");
        return;
    }
    // Only this test runs in the child, so nothing has bound a heap yet.
    loop {
        // SAFETY: no preconditions; the indices stay allocated until exit.
        let index = unsafe { TlsAlloc() };
        assert_ne!(index, u32::MAX);
        if index >= 64 {
            break;
        }
    }
    for _ in 0..4 {
        std::thread::spawn(|| {
            let blocks: Vec<*mut u8> = (0..1000).map(|_| alloc()).collect();
            let (slot, cell) = tls_heap::dbg_slot_and_cell();
            assert_eq!(slot, 0);
            assert!(cell > TORN);
            blocks.into_iter().for_each(free);
        })
        .join()
        .unwrap();
    }
}
