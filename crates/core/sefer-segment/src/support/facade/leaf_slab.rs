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
//!
//! Leaf hits (a slab on `avail`, or reuse of one on `returned`) happen under
//! the pool lock exactly as before. The cold path — the OS has to map a fresh
//! slab — releases the lock while it reserves and advises, bounded by at most
//! two concurrent cold admissions (`in_flight`); a caller that arrives while
//! both are busy waits on a condvar and rechecks, instead of faulting a third
//! slab or returning null.
#![allow(unsafe_code)]

use std::sync::{Condvar, Mutex};

const SLAB_BYTES: usize = 2 * 1024 * 1024;

/// Empty slabs that keep their pages, so that a heap that shrinks and grows
/// again does not fault them each time.
const KEEP_EMPTY: usize = 4;

/// Concurrent cold-path admissions per pool (task #664): the fresh slab a
/// candidate reserves is adopted only if the pool is still empty when it
/// retakes the lock; the loser is disposed outside the lock.
const COLD_ADMISSIONS: usize = 2;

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
    /// Cold candidates currently out of the lock reserving a slab (#664).
    in_flight: usize,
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
    in_flight: 0,
});

/// Signalled whenever a cold candidate finishes (its permit drops), so a
/// waiter can recheck `avail`/`returned`/`in_flight` (task #664).
static RESERVATION_DONE: Condvar = Condvar::new();

/// Stack RAII permit for one cold-path admission; dropped only after the
/// candidate has either been adopted or disposed. The drop retakes the lock,
/// releases the admission slot and wakes a waiter.
struct ReservePermit;

impl Drop for ReservePermit {
    fn drop(&mut self) {
        let mut p = POOL.lock().unwrap_or_else(|e| e.into_inner());
        p.in_flight -= 1;
        RESERVATION_DONE.notify_all();
    }
}

// Task #664 stage hooks, for deterministic tests only (`internals` +
// `bench-internals`, Linux): a thread-local `Copy` function pointer staged
// with `try_with`. `None` stages immediately before the real reserve and
// returning `false` injects a reserve refusal; `Some(aligned_base_addr)`
// stages after a successful reservation (its bool is ignored). Both run
// under no pool lock.
#[cfg(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals"
))]
type ReserveHook = fn(Option<usize>) -> bool;

#[cfg(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals"
))]
std::thread_local! {
    static RESERVE_HOOK: core::cell::Cell<Option<ReserveHook>> =
        const { core::cell::Cell::new(None) };
}

/// Stage the test hook; a dead thread-local simply keeps the current stage.
#[cfg(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals"
))]
pub(crate) fn set_reserve_hook_for_test(hook: Option<fn(Option<usize>) -> bool>) {
    let _ = RESERVE_HOOK.try_with(|cell| cell.set(hook));
}

/// Deterministic negative-control oracle: whether the pool lock can be taken
/// right now without blocking. A hook calls this before any synchronization;
/// on the cold path it must observe `true`.
#[cfg(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals"
))]
pub(crate) fn pool_is_unlocked_for_test() -> bool {
    // The guard, when taken, is dropped immediately: this never blocks.
    POOL.try_lock().is_ok()
}

/// Run the pre-reserve stage; `false` injects a reserve refusal.
#[cfg(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals"
))]
fn stage_before_reserve() -> bool {
    RESERVE_HOOK
        .try_with(|cell| match cell.get() {
            None => true,
            Some(hook) => hook(None),
        })
        .unwrap_or(true)
}

/// Run the post-reservation stage with the aligned base address.
#[cfg(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals"
))]
fn stage_after_reserve(base: usize) {
    let _ = RESERVE_HOOK.try_with(|cell| {
        if let Some(hook) = cell.get() {
            let _ = hook(Some(base));
        }
    });
}

#[cfg(not(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals"
)))]
fn stage_before_reserve() -> bool {
    true
}

#[cfg(not(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals"
)))]
fn stage_after_reserve(base: usize) {
    let _ = base;
}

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

    /// Make an empty slab available from `returned` (no OS call): move the
    /// front one back onto `avail` with a fresh header. False when `returned`
    /// is empty; the fresh-reserve fallback is the cold path, outside the lock.
    fn refill_returned(&mut self, chunk_bytes: usize) -> bool {
        let slab = self.returned;
        if slab.is_null() {
            return false;
        }
        // SAFETY: a returned slab keeps its header page.
        self.returned = unsafe { (*slab).next };
        self.returned_slabs -= 1;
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

    /// Carve a chunk off the front of `avail`. Null only when that slab has
    /// another stride.
    ///
    /// # Safety
    /// the pool lock is held and `avail` is a live, not full slab header.
    unsafe fn carve(&mut self) -> *mut u8 {
        // SAFETY: a slab on `avail` is live and only the lock holder touches it.
        let at = self.avail;
        let slab = unsafe { &mut *at };
        let chunk = if slab.free.is_null() {
            // SAFETY: a slab on `avail` is not full, so the carve stays inside it.
            let chunk = unsafe { at.cast::<u8>().add(slab.carved) };
            slab.carved += slab.chunk_bytes;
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
        self.empty -= usize::from(was_empty);
        if full {
            // SAFETY: `at` is on `avail`.
            unsafe { self.unlink(at) };
        }
        chunk
    }

    /// A leaf hit: a chunk from `avail`, reusing a `returned` slab first if
    /// needed. Both under the same lock hold; null when `avail` has another
    /// stride (unchanged behaviour).
    fn leaf_take(&mut self, chunk_bytes: usize) -> *mut u8 {
        if self.avail.is_null() && !self.refill_returned(chunk_bytes) {
            return core::ptr::null_mut();
        }
        // SAFETY: `avail` is live and only the lock holder touches it.
        let slab = unsafe { &mut *self.avail };
        // Another stride would carve past the slab.
        if slab.chunk_bytes != chunk_bytes {
            return core::ptr::null_mut();
        }
        // SAFETY: `avail` is live and not full for this stride.
        unsafe { self.carve() }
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
    loop {
        if !p.avail.is_null() || p.refill_returned(chunk_bytes) {
            return p.leaf_take(chunk_bytes);
        }
        if p.in_flight < COLD_ADMISSIONS {
            // Admit this call to the cold path: reserve outside the lock,
            // bounded, then recheck under the retaken lock.
            p.in_flight += 1;
            drop(p);
            return cold_take(chunk_bytes, ReservePermit);
        }
        // Both admissions are busy: wait for one to finish and recheck; a
        // leaf hit may have appeared while the lock was released.
        p = RESERVATION_DONE.wait(p).unwrap_or_else(|e| e.into_inner());
    }
}

/// Cold-path candidate reservation (task #664): runs WITHOUT the pool lock,
/// holding the caller's `ReservePermit`. `None` is a reserve refusal — real
/// or injected — which is deliberately NON-sticky: a temporary mmap failure
/// must not disable the pool; the caller retakes the lock to recheck, and
/// the next miss retries.
fn reserve_candidate(_permit: &ReservePermit) -> Option<aligned_vmem::Reservation> {
    if stage_before_reserve() {
        let slab = aligned_vmem::reserve_aligned(SLAB_BYTES, SLAB_BYTES)?;
        // Best effort, still outside the lock either way.
        let _ = slab.advise_huge_pages();
        stage_after_reserve(slab.as_ptr().addr());
        Some(slab)
    } else {
        // Injected refusal: the caller rechecks the pool anyway.
        None
    }
}

/// The cold path: the pool has no resident slab for this call and this call
/// holds one of the `COLD_ADMISSIONS` slots. Reserves and advises outside the
/// lock, then retakes the lock and rechecks `avail`/`returned` — even when
/// the reserve was refused — because a leaf hit may have appeared meanwhile.
/// A fresh slab is adopted only then; the loser is disposed outside the lock,
/// with the permit still live.
fn cold_take(chunk_bytes: usize, permit: ReservePermit) -> *mut u8 {
    let fresh = reserve_candidate(&permit);

    let mut p = POOL.lock().unwrap_or_else(|e| e.into_inner());
    // Recheck even when the reserve was refused: a leaf hit or a returned
    // slab may have appeared while the lock was released.
    if !p.avail.is_null() || p.refill_returned(chunk_bytes) {
        let chunk = p.leaf_take(chunk_bytes);
        // The guard (declared after `fresh`) drops first, so the surplus
        // reservation is munmap'd outside the lock, permit still held.
        drop(p);
        return chunk;
    }
    let Some(reservation) = fresh else {
        // Reserve failure (real or injected) is non-sticky: the permit drop
        // releases the slot and wakes a waiter.
        return core::ptr::null_mut();
    };
    // Adopt the fresh slab: no leaf hit exists for this stride. The aligned
    // base, not `into_parts().0`: that is the raw mapping, which may start
    // below it. `give` masks a chunk's address down to the base.
    let slab = reservation.as_ptr().cast::<Slab>();
    debug_assert!(slab.addr().is_multiple_of(SLAB_BYTES));
    // Process-lifetime slab: the reservation is deliberately never released.
    let _ = reservation.into_parts();
    // SAFETY: the fresh reservation holds the whole slab and nothing in it is
    // in use; its base is 2 MiB aligned and the first chunk is large enough
    // for a header.
    unsafe {
        slab.write(Slab {
            next: core::ptr::null_mut(),
            prev: core::ptr::null_mut(),
            free: core::ptr::null_mut(),
            carved: chunk_bytes,
            live: 0,
            chunk_bytes,
        });
        p.push(slab);
        p.empty += 1;
        p.slabs += 1;
        // SAFETY: `slab` is on `avail`, live and not full for this stride.
        p.carve()
    }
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
    // use, and `refill_returned` writes a new header before any chunk is carved
    // again.
    let _ = unsafe { aligned_vmem::try_decommit(at.cast(), kept, SLAB_BYTES) };
}

/// Test-only: slabs ever reserved, and how many of them hold no pages now.
#[cfg(feature = "internals")]
#[doc(hidden)]
pub fn counts() -> (usize, usize) {
    let p = POOL.lock().unwrap_or_else(|e| e.into_inner());
    (p.slabs, p.returned_slabs)
}
