//! Process-wide pool of sidecar leaf chunks carved from 2 MiB aligned slabs
//! advised `MADV_HUGEPAGE`: one huge fault instead of 512 small ones for the
//! class-code tables of dense heaps (`docs/perf/P253_G1_LEAFPOOL_LINUX.md`).
//! Free chunks are kept on an intrusive list (the first word of a free chunk
//! links the next), so the pool never allocates through the global allocator.
//! Slabs live for the process; chunks are recycled by [`give`]. Every caller
//! passes the same chunk size.
#![allow(unsafe_code)]

use std::sync::Mutex;

const SLAB_BYTES: usize = 2 * 1024 * 1024;

struct Pool {
    free: *mut u8,
    cur: *mut u8,
    left: usize,
}

// SAFETY: the pointers name process-lifetime slab memory that only this
// module touches, always under the lock.
unsafe impl Send for Pool {}

static POOL: Mutex<Pool> = Mutex::new(Pool {
    free: core::ptr::null_mut(),
    cur: core::ptr::null_mut(),
    left: 0,
});

/// A `chunk_bytes` chunk (fresh OS pages or recycled), or null when the OS
/// refuses a slab. `chunk_bytes` is a power of two no larger than a slab.
pub(crate) fn take(chunk_bytes: usize) -> *mut u8 {
    debug_assert!(chunk_bytes.is_power_of_two() && chunk_bytes <= SLAB_BYTES);
    let mut p = POOL.lock().unwrap_or_else(|e| e.into_inner());
    if !p.free.is_null() {
        let chunk = p.free;
        // SAFETY: a free chunk is pool-owned, `chunk_bytes` long, and its
        // first word holds the next free chunk (written by `give`).
        p.free = unsafe { chunk.cast::<*mut u8>().read() };
        return chunk;
    }
    if p.left < chunk_bytes {
        let Some(slab) = aligned_vmem::reserve_aligned(SLAB_BYTES, SLAB_BYTES) else {
            return core::ptr::null_mut();
        };
        let _ = slab.advise_huge_pages();
        // Process-lifetime slab: the reservation is deliberately never released.
        let (base, _, _) = slab.into_parts();
        p.cur = base;
        p.left = SLAB_BYTES;
    }
    let chunk = p.cur;
    // SAFETY: `left >= chunk_bytes`, so the carve stays inside the slab.
    p.cur = unsafe { chunk.add(chunk_bytes) };
    p.left -= chunk_bytes;
    chunk
}

/// Return a chunk taken by [`take`].
///
/// # Safety
/// `chunk` came from `take`, is not referenced any more and is given back once.
pub(crate) unsafe fn give(chunk: *mut u8) {
    let mut p = POOL.lock().unwrap_or_else(|e| e.into_inner());
    // SAFETY: the caller grants exclusive ownership of the chunk; its first
    // word becomes the free-list link.
    unsafe { chunk.cast::<*mut u8>().write(p.free) };
    p.free = chunk;
}
