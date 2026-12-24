//! Process-wide pool of sidecar leaf chunks carved from 2 MiB aligned slabs
//! advised `MADV_HUGEPAGE`: one huge fault instead of 512 small ones for the
//! class-code tables of dense heaps (`docs/perf/P253_G1_LEAFPOOL_LINUX.md`).
//!
//! The first chunk of a slab holds its `Slab` header; free chunks are kept on
//! an intrusive list per slab, so the pool never allocates through the global
//! allocator. A slab without a chunk in use gives its pages back to the OS once
//! `KEEP_EMPTY` others are empty too; its addresses stay reserved and are used
//! again. Every caller passes the same chunk size. Linux only: elsewhere a page
//! given back needs a call before it is used again.
#![allow(unsafe_code)]

use std::sync::Mutex;

const SLAB_BYTES: usize = 2 * 1024 * 1024;

/// Empty slabs that keep their pages, so that a heap that shrinks and grows
/// again does not fault them each time.
const KEEP_EMPTY: usize = 4;

/// Header in the first chunk of a slab.
struct Slab {
    /// Neighbours in [`Pool::avail`]; `next` alone links [`Pool::returned`].
    next: *mut Slab,
    prev: *mut Slab,
    free: *mut u8,
    /// Bytes carved so far, the header's chunk included.
    carved: usize,
    live: usize,
    chunk_bytes: usize,
}

struct Pool {
    /// Slabs with room and resident pages.
    avail: *mut Slab,
    /// Empty slabs whose pages went back to the OS.
    returned: *mut Slab,
    /// Slabs in `avail` without a chunk in use.
    empty: usize,
    /// Slabs reserved and slabs in `returned`, for [`counts`].
    slabs: usize,
    returned_slabs: usize,
}

// SAFETY: the pointers name process-lifetime slab memory that only this
// module touches, always under the lock.
unsafe impl Send for Pool {}

static POOL: Mutex<Pool> = Mutex::new(Pool {
    avail: core::ptr::null_mut(),
    returned: core::ptr::null_mut(),
    empty: 0,
    slabs: 0,
    returned_slabs: 0,
});

impl Pool {
    /// Put `slab` in front of `avail`.
    ///
    /// # Safety
    /// `slab` is a live header of this pool and is on neither list.
    unsafe fn push(&mut self, slab: *mut Slab) {
        // SAFETY: the pool lock is held and both headers are live.
        unsafe {
            (*slab).prev = core::ptr::null_mut();
            (*slab).next = self.avail;
            if !self.avail.is_null() {
                (*self.avail).prev = slab;
            }
        }
        self.avail = slab;
    }

    /// Take `slab` out of `avail`.
    ///
    /// # Safety
    /// `slab` is on `avail`.
    unsafe fn unlink(&mut self, slab: *mut Slab) {
        // SAFETY: the pool lock is held; the neighbours are live headers.
        unsafe {
            let (prev, next) = ((*slab).prev, (*slab).next);
            if prev.is_null() {
                self.avail = next;
            } else {
                (*prev).next = next;
            }
            if !next.is_null() {
                (*next).prev = prev;
            }
        }
    }

    /// An empty slab in front of `avail`: a returned one, or a new one.
    fn refill(&mut self, chunk_bytes: usize) -> bool {
        let mut slab = self.returned;
        if slab.is_null() {
            let Some(fresh) = aligned_vmem::reserve_aligned(SLAB_BYTES, SLAB_BYTES) else {
                return false;
            };
            let _ = fresh.advise_huge_pages();
            // The aligned base, not `into_parts().0`: that is the raw mapping, which
            // may start below it. `give` masks a chunk's address down to the base.
            slab = fresh.as_ptr().cast::<Slab>();
            debug_assert!(slab.addr().is_multiple_of(SLAB_BYTES));
            // Process-lifetime slab: the reservation is deliberately never released.
            let _ = fresh.into_parts();
            self.slabs += 1;
        } else {
            // SAFETY: a returned slab keeps its header page.
            self.returned = unsafe { (*slab).next };
            self.returned_slabs -= 1;
        }
        // SAFETY: the slab is owned by the pool and nothing in it is in use; its
        // base is 2 MiB aligned and the first chunk is large enough for a header.
        unsafe {
            slab.write(Slab {
                next: core::ptr::null_mut(),
                prev: core::ptr::null_mut(),
                free: core::ptr::null_mut(),
                carved: chunk_bytes,
                live: 0,
                chunk_bytes,
            });
            self.push(slab);
        }
        self.empty += 1;
        true
    }
}

/// Whether every chunk of `slab` is in use.
fn is_full(slab: &Slab) -> bool {
    slab.free.is_null() && slab.carved == SLAB_BYTES
}

/// A `chunk_bytes` chunk (its content is arbitrary), or null when the OS
/// refuses a slab. `chunk_bytes` is a power of two, at most half a slab, and
/// holds a `Slab`; null too for another size, or one that differs from the
/// size of the slab in use.
pub fn take(chunk_bytes: usize) -> *mut u8 {
    // A safe fn: the size bounds the carve below, so check it in every build.
    if !chunk_bytes.is_power_of_two()
        || chunk_bytes >= SLAB_BYTES
        || chunk_bytes < size_of::<Slab>()
    {
        return core::ptr::null_mut();
    }
    let mut p = POOL.lock().unwrap_or_else(|e| e.into_inner());
    if p.avail.is_null() && !p.refill(chunk_bytes) {
        return core::ptr::null_mut();
    }
    let at = p.avail;
    // SAFETY: a slab on `avail` is live and only the lock holder touches it.
    let slab = unsafe { &mut *at };
    // Another stride would carve past the slab.
    if slab.chunk_bytes != chunk_bytes {
        return core::ptr::null_mut();
    }
    let chunk = if slab.free.is_null() {
        // SAFETY: a slab on `avail` is not full, so the carve stays inside it.
        let chunk = unsafe { at.cast::<u8>().add(slab.carved) };
        slab.carved += chunk_bytes;
        chunk
    } else {
        let chunk = slab.free;
        // SAFETY: a free chunk is pool-owned and its first word holds the next
        // free chunk (written by `give`).
        slab.free = unsafe { chunk.cast::<*mut u8>().read() };
        chunk
    };
    let was_empty = slab.live == 0;
    slab.live += 1;
    let full = is_full(slab);
    p.empty -= usize::from(was_empty);
    if full {
        // SAFETY: `at` is on `avail`.
        unsafe { p.unlink(at) };
    }
    chunk
}

/// Return a chunk taken by [`take`].
///
/// # Safety
/// `chunk` came from `take`, is not referenced any more and is given back once.
pub unsafe fn give(chunk: *mut u8) {
    let at = chunk.map_addr(|a| a & !(SLAB_BYTES - 1)).cast::<Slab>();
    let mut p = POOL.lock().unwrap_or_else(|e| e.into_inner());
    // SAFETY: a chunk lies in the slab at the aligned address below it, whose
    // header is live and touched only under the lock.
    let slab = unsafe { &mut *at };
    let was_full = is_full(slab);
    // SAFETY: the caller grants exclusive ownership of the chunk; its first
    // word becomes the free-list link.
    unsafe { chunk.cast::<*mut u8>().write(slab.free) };
    slab.free = chunk;
    slab.live -= 1;
    let empty = slab.live == 0;
    let chunk_bytes = slab.chunk_bytes;
    if was_full {
        // SAFETY: a full slab is on neither list.
        unsafe { p.push(at) };
    }
    if !empty {
        return;
    }
    if p.empty < KEEP_EMPTY {
        p.empty += 1;
        return;
    }
    // SAFETY: `at` is on `avail`.
    unsafe {
        p.unlink(at);
        (*at).next = p.returned;
    }
    p.returned = at;
    p.returned_slabs += 1;
    // The header's page stays. A refusal leaves the pages resident, no more.
    let kept = chunk_bytes.max(aligned_vmem::page_size());
    // SAFETY: the slab is a live reservation of this pool, no chunk of it is in
    // use, and `refill` writes a new header before any chunk is carved again.
    let _ = unsafe { aligned_vmem::try_decommit(at.cast(), kept, SLAB_BYTES) };
}

/// Test-only: slabs ever reserved, and how many of them hold no pages now.
#[cfg(feature = "internals")]
#[doc(hidden)]
pub fn counts() -> (usize, usize) {
    let p = POOL.lock().unwrap_or_else(|e| e.into_inner());
    (p.slabs, p.returned_slabs)
}
