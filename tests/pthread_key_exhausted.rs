//! Linux: a process without a free `pthread_key_t` cannot register the release of
//! a thread's heap. The bind is then undone: the fallback serves the thread, and
//! the claimed slot goes back instead of being lost at every call.
//! One test: the keys and the failed creation belong to the process.
#![cfg(all(
    target_os = "linux",
    target_env = "gnu",
    feature = "alloc-global",
    feature = "internals",
    feature = "bench-internals",
    not(miri),
    not(loom),
    not(kani)
))]

use std::alloc::{GlobalAlloc, Layout};
use std::os::raw::{c_int, c_uint, c_void};

use sefer_alloc::global::dbg_fallback_lock_acquisitions;
use sefer_alloc::global::tls_heap::dbg_slot_and_cell;
use sefer_alloc::registry::heaps_claimed_high_water;
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

// Not the global allocator: the test decides when a thread uses it first.
static A: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);
const ROUNDS: usize = 200;

extern "C" {
    fn pthread_key_create(
        key: *mut c_uint,
        dtor: Option<unsafe extern "C" fn(*mut c_void)>,
    ) -> c_int;
    fn pthread_key_delete(key: c_uint) -> c_int;
}

fn use_the_allocator() {
    let layout = Layout::from_size_align(64, 8).unwrap();
    for round in 0..ROUNDS {
        let before = dbg_fallback_lock_acquisitions();
        // SAFETY: nonzero size.
        let p = unsafe { A.alloc(layout) };
        assert!(!p.is_null());
        assert!(
            dbg_fallback_lock_acquisitions() > before,
            "call {round} was not served by the fallback"
        );
        assert_eq!(dbg_slot_and_cell(), (0, 0), "a heap stayed bound");
        // SAFETY: a live block of 64 bytes, freed once with its layout.
        unsafe {
            p.write_bytes(round as u8, layout.size());
            assert_eq!(p.add(63).read(), round as u8);
            A.dealloc(p, layout);
        }
    }
}

#[test]
fn a_thread_without_a_key_uses_the_fallback_and_returns_the_slot() {
    // A first thread, so that std owns every key it needs before they run out.
    std::thread::spawn(|| ()).join().unwrap();
    let mut keys = Vec::new();
    loop {
        let mut key = 0;
        // SAFETY: a valid out-pointer, no destructor.
        if unsafe { pthread_key_create(&mut key, None) } != 0 {
            break;
        }
        keys.push(key);
        assert!(keys.len() < 1 << 16, "the keys never ran out");
    }
    assert!(!keys.is_empty());
    assert_eq!(heaps_claimed_high_water(), 0);

    for _ in 0..2 {
        std::thread::spawn(use_the_allocator)
            .join()
            .expect("the worker failed");
    }
    // Every call claimed a slot and gave it back: always the same one.
    assert_eq!(heaps_claimed_high_water(), 1);

    for key in keys {
        // SAFETY: created above, no value was ever set.
        assert_eq!(unsafe { pthread_key_delete(key) }, 0);
    }
}
