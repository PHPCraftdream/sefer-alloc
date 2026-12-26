#![cfg(all(
    target_os = "linux",
    target_env = "gnu",
    feature = "alloc-global",
    feature = "internals",
    not(miri),
    not(loom),
    not(kani)
))]
use sefer_alloc::registry::heaps_claimed_high_water;
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};
use std::alloc::{GlobalAlloc, Layout};
use std::os::raw::{c_int, c_uint, c_void};
use std::sync::atomic::{AtomicBool, Ordering};

/// Set by the destructor iff its allocation succeeded and was freed.
static SUCCESS: AtomicBool = AtomicBool::new(false);

extern "C" {
    fn pthread_key_create(
        key: *mut c_uint,
        dtor: Option<unsafe extern "C" fn(*mut c_void)>,
    ) -> c_int;
    fn pthread_setspecific(key: c_uint, value: *const c_void) -> c_int;
    fn pthread_key_delete(key: c_uint) -> c_int;
}

// Allocates one `u64` via a fresh `SeferAlloc`, frees it, records success; no panic.
unsafe extern "C" fn dtor(_value: *mut c_void) {
    let a = SeferAlloc::new(CachedPayloadDecommit::Keep);
    let layout = Layout::new::<u64>();
    // SAFETY: `layout` is non-zero and well-aligned for `u64`.
    let p = unsafe { a.alloc(layout) };
    if !p.is_null() {
        // SAFETY: `p` is a live `layout`-sized allocation from `a`.
        unsafe { a.dealloc(p, layout) };
        SUCCESS.store(true, Ordering::Relaxed);
    }
}

#[test]
fn pthread_key_dtor_first_alloc_claims_exactly_one_heap() {
    let mut key: c_uint = 0;
    // SAFETY: `key` is a valid out-pointer; destructor is our `dtor`.
    assert_eq!(unsafe { pthread_key_create(&mut key, Some(dtor)) }, 0);
    assert_eq!(heaps_claimed_high_water(), 0);
    for _ in 0..2 {
        let t = std::thread::spawn(move || {
            // SAFETY: key live until this join; dangling u8 is a dummy, never dereferenced
            unsafe { pthread_setspecific(key, std::ptr::dangling::<u8>().cast()) }
        });
        assert_eq!(t.join().expect("worker panicked"), 0);
        assert!(SUCCESS.swap(false, Ordering::Relaxed), "dtor alloc failed");
        assert_eq!(heaps_claimed_high_water(), 1);
    }
    // SAFETY: both worker threads are joined; no destructor can still run.
    assert_eq!(unsafe { pthread_key_delete(key) }, 0);
}
