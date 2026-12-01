//! Owning backing storage of one `SmallSidecar` (task #223): an OS-zeroed
//! anonymous VM span, or the System-heap fallback.
//!
//! ## Why
//!
//! Registering a Small/Primordial route used to pay a full ~40 KiB
//! userspace zero-fill: `System.alloc` returned fresh heap bytes that
//! `SmallSidecar::initialize_at` then wrote over field by field (LLVM folds
//! the pair into a `calloc`-shaped glibc zero-fill below the mmap
//! threshold). Every field of the sidecar EXCEPT the backing tag itself is
//! valid at all-zero (null leaf pointers, zero pending words —
//! `SidecarBitmap::publish` rejects a zero encoded class — and zero
//! presence bits), so a backing that is already zeroed by the OS removes
//! the whole fill: every real OS backend hands back zeroed anonymous pages
//! (Linux `mmap`, Windows `VirtualAlloc`); there is no userspace zero-fill
//! and no memset on the registration path.
//!
//! ## Fallbacks (required for correctness, not performance)
//!
//! - **`miri`**: the aligned-vmem miri backend is `System`-backed and does
//!   NOT hand back zeroed memory; `SmallSidecar::allocate` explicitly
//!   zeroes the span in that build, so the observed initial state is
//!   identical.
//! - **`cfg(loom)`**: loom atomics are tracked cells that must be built by
//!   `AtomicU64::new`/`AtomicPtr::new`; raw OS-zeroed bytes reinterpreted
//!   as atomics are not valid loom cells. Ghost builds never construct the
//!   `Vmem` variant (see the availability constant in
//!   `small_sidecar.rs`) and take the explicit-construction `System` path.
//! - **OOM**: if the reservation fails, `allocate` falls back to the
//!   historical `System.alloc` + `initialize_at` path; the tag records
//!   which backing is live so the OWNER releases it exactly once, in both
//!   cases after `ClassLeaves`' promoted-leaf chunk Drop has run (both
//!   `backing` and `classes` are `ManuallyDrop`; the release order is:
//!   `SmallSidecar::drop` drops only the payload `classes` while the
//!   storage is still live; `EntryHandle::free_sidecar` then moves the tag
//!   out with `take_backing`, runs `drop_in_place`, and only after that
//!   returns releases the storage via `release_taken_backing` —
//!   `Reservation` munmap for `Vmem`, `System.dealloc` for `System`; no
//!   automatic field glue runs and no release happens while any reference
//!   into the storage is live).
//!
//! ## Kernel cost (stated bound)
//!
//! The VM path enters the kernel exactly twice per segment cycle: one
//! reserve (`mmap` / `VirtualAlloc`) at registration and one release
//! (`munmap` / `VirtualFree`) at last-pin unlink; there is no per-page
//! decommit and no recommit call. Page faults stay proportional to the
//! pages actually touched (registration touches only the page holding the
//! backing tag; the historical path memset-dirtied all ~11 pages).
//!
//! ## Slab spans (dense heaps, task #252)
//!
//! A private span is a separate anonymous mapping at 4 KiB page granularity, so a heap with
//! hundreds of segments pays one `mmap`, a TLB entry and about ten 4 KiB page faults per segment
//! for its sidecar (about 3,100 of the 15,900 page faults of the `growmix` judge on a hosted
//! runner, attributed in task #252). While at least `SLAB_FROM_SIDECAR` VM-backed sidecars are
//! alive, a new span is instead carved from a
//! 2 MiB aligned slab advised `MADV_HUGEPAGE` (`SmallSidecarBacking::Slab`): one huge fault per
//! slab instead of about ten small ones per sidecar, and no per-segment `mmap`. Slabs live for
//! the process. A released span is handed back to the OS with `MADV_DONTNEED` (zero-fill on the next
//! touch: one syscall and no pass over its 36-44 KiB; a refused advice falls back to a `memset`) and
//! kept on an intrusive free list, so the next `take` hands out an all-zero span exactly like a
//! fresh OS mapping (the all-zero state is the documented valid initial state of every field except
//! the tag). The pool needs Linux, where `MADV_DONTNEED` zeroes anonymous memory (Darwin and the
//! BSDs treat it as advice) and where the kernel accepts the first slab's `MADV_HUGEPAGE`; on any
//! other target or backend (`advise_huge_pages` returns false) the pool turns itself off for the
//! process, and sparse heaps never reach it: both keep the private span.
#![allow(unsafe_code)]

use std::sync::Mutex;

/// A sidecar registered while at least this many VM-backed sidecars are alive takes its span from the
/// slab pool; a sparse heap keeps private OS-zeroed spans, so it never maps a 2 MiB slab.
/// Mirrors the default of `LargeCacheConfig::huge_page_after_segments`; `huge_page_after_segments(0)`
/// does not disable the slab (documented in the README section on transparent huge pages).
const SLAB_FROM_SIDECAR: usize = 4;
const SLAB_BYTES: usize = 2 * 1024 * 1024;

/// Free list and bump cursor of the sidecar span slabs.
struct SpanPool {
    /// Head of the intrusive free list: the first word of a free span links the next one.
    free: *mut u8,
    cur: *mut u8,
    left: usize,
    /// Span size in bytes (page-rounded `size_of::<SmallSidecar>()`), fixed by the first `take`.
    span: usize,
    /// The first slab's huge-page advice was refused: no new slab is mapped for this process.
    refused: bool,
}

// SAFETY: the pointers name process-lifetime slab memory that only this module hands out, always
// under the lock.
unsafe impl Send for SpanPool {}

static SPANS: Mutex<SpanPool> = Mutex::new(SpanPool {
    free: core::ptr::null_mut(),
    cur: core::ptr::null_mut(),
    left: 0,
    span: 0,
    refused: false,
});

/// Owning backing of one `SmallSidecar`. All-zero bytes are the documented
/// valid initial state of every other field; this tag is the one field that
/// is written explicitly (after the backing is in place) and it decides how
/// the OWNER releases the storage exactly once (moved out by
/// `SmallSidecar::take_backing`, released after the payload drop by
/// `SmallSidecar::release_taken_backing`).
// The `Vmem` payload is never read through: the inner `Reservation` is
// moved out by `SmallSidecar::take_backing` and dropped by
// `SmallSidecar::release_taken_backing` only AFTER the payload drop
// returned, so the field is written and moved, never dereferenced — the
// lint cannot see that path.
#[allow(dead_code)]
pub(crate) enum SmallSidecarBacking {
    /// An anonymous OS reservation from `aligned_vmem::reserve_aligned`:
    /// already zeroed by the OS (or explicitly under `miri`, see the module
    /// doc), so no userspace zero-fill runs on the registration path. The
    /// inner `Reservation` is moved out by `SmallSidecar::take_backing` and
    /// dropped (munmap) by `SmallSidecar::release_taken_backing` only after
    /// the payload drop returned; no automatic field glue runs afterwards.
    Vmem(aligned_vmem::Reservation),
    /// A span carved from a process-lifetime `MADV_HUGEPAGE` slab (dense heaps, see the module doc):
    /// all-zero when handed out, zeroed again and recycled by `give_slab_span` after the payload drop
    /// returned; never unmapped.
    Slab,
    /// `System`-heap fallback (`reserve_aligned` refused, or a ghost build):
    /// constructed fully in place by `SmallSidecar::initialize_at`; released
    /// by `SmallSidecar::release_taken_backing` with
    /// `Layout::new::<SmallSidecar>()` after the payload drop returned.
    System,
}

impl SmallSidecarBacking {
    /// Reserve an OS-zeroed anonymous span of `ceil(bytes / PAGE) * PAGE`
    /// bytes for one sidecar. `None` only on OOM — the caller falls back to
    /// the `System` heap path and must treat that as success, not failure.
    /// `bytes` is `size_of::<SmallSidecar>()`, never zero.
    pub(crate) fn reserve_zeroed_span(bytes: usize) -> Option<aligned_vmem::Reservation> {
        let page = aligned_vmem::PAGE;
        let size = bytes.checked_add(page - 1)? & !(page - 1);
        aligned_vmem::reserve_aligned(size, page)
    }

    /// An all-zero span of `ceil(bytes / PAGE) * PAGE` bytes from the slab pool, or `None` when the
    /// pool does not apply (fewer than `SLAB_FROM_SIDECAR` VM-backed sidecars alive, a different span
    /// size, or the OS refuses a slab or its huge-page advice, which also covers every backend without
    /// real pages): the caller then takes a private span.
    pub(crate) fn take_slab_span(bytes: usize, vm_backed_live: usize) -> Option<*mut u8> {
        if vm_backed_live < SLAB_FROM_SIDECAR {
            return None;
        }
        let page = aligned_vmem::PAGE;
        let span = bytes.checked_add(page - 1)? & !(page - 1);
        if span == 0 || span > SLAB_BYTES {
            return None;
        }
        let mut pool = SPANS.lock().unwrap_or_else(|e| e.into_inner());
        if pool.span == 0 {
            pool.span = span;
        }
        if pool.span != span {
            return None;
        }
        if !pool.free.is_null() {
            let raw = pool.free;
            // SAFETY: a free span is pool-owned and `span` long; its first word holds the next free
            // span (written by `give_slab_span` after the zeroing). Clearing it restores the all-zero
            // state the caller relies on.
            unsafe {
                pool.free = raw.cast::<*mut u8>().read();
                raw.cast::<*mut u8>().write(core::ptr::null_mut());
            }
            return Some(raw);
        }
        if pool.left < span {
            if pool.refused {
                return None;
            }
            let slab = aligned_vmem::reserve_aligned(SLAB_BYTES, SLAB_BYTES)?;
            if !slab.advise_huge_pages() {
                // No real huge-page advice (other target, backend without real pages, no THP in the
                // kernel): the pool is off for the process and the slab is dropped here.
                pool.refused = true;
                return None;
            }
            // Process-lifetime slab: the reservation is deliberately never released.
            let (base, _, _) = slab.into_parts();
            pool.cur = base;
            pool.left = SLAB_BYTES;
        }
        let raw = pool.cur;
        // SAFETY: `left >= span`, so the carve stays inside the slab.
        pool.cur = unsafe { raw.add(span) };
        pool.left -= span;
        Some(raw)
    }

    /// Return a span taken by `take_slab_span`: its pages go back to the OS (zero-fill on the next
    /// touch), or the span is zeroed in place when the OS refuses; then it is linked into the free list.
    ///
    /// # Safety
    /// `raw` came from `take_slab_span(bytes, _)`, nothing references the span any more (the payload
    /// drop has returned) and it is given back once.
    pub(crate) unsafe fn give_slab_span(raw: *mut u8, bytes: usize) {
        let page = aligned_vmem::PAGE;
        let span = (bytes + page - 1) & !(page - 1);
        // The slab is `SLAB_BYTES`-aligned, so the span's offset inside it is the low address bits.
        let start = (raw as usize) & (SLAB_BYTES - 1);
        // SAFETY: `raw` lies in a live slab (slabs are never released) whose usable base is
        // `raw - start`, and `[start, start + span)` is the span carved from it; the caller grants
        // exclusive ownership of the span, so discarding its pages is invisible to everyone else.
        let discarded = matches!(
            unsafe { aligned_vmem::try_decommit(raw.wrapping_sub(start), start, start + span) },
            Ok(aligned_vmem::DecommitOutcome::Advised)
        );
        if !discarded {
            // SAFETY: the caller grants exclusive ownership of the `span`-byte span; the slab is
            // mapped for the process lifetime.
            unsafe { core::ptr::write_bytes(raw, 0, span) };
        }
        let mut pool = SPANS.lock().unwrap_or_else(|e| e.into_inner());
        // SAFETY: the zeroed span is pool-owned from here on; its first word becomes the free-list link.
        unsafe { raw.cast::<*mut u8>().write(pool.free) };
        pool.free = raw;
    }
}
