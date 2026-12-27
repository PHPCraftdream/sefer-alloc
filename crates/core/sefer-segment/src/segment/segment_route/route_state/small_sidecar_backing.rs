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
//! The private-span VM path enters the kernel exactly twice per segment cycle: one reserve
//! (`mmap` / `VirtualAlloc`) at registration and one release (`munmap` / `VirtualFree`) at last-pin
//! unlink; there is no per-page decommit and no recommit call. Slab activation adds one process-wide
//! first-slab discard probe before huge-page advice. Page faults stay proportional to the pages
//! actually touched (registration touches only the page holding the backing tag; the historical path
//! memset-dirtied all ~11 pages).
//!
//! ## Slab spans (dense heaps, task #252)
//!
//! A private span is a separate anonymous mapping rounded to the runtime OS page size, so a heap
//! with hundreds of segments pays one `mmap`, a TLB entry and about ten 4 KiB page faults per segment
//! for its sidecar (about 3,100 of the 15,900 page faults of the `growmix` judge on a hosted
//! runner, attributed in task #252). While the process-wide live VM-backed sidecar count is at
//! least `SLAB_FROM_SIDECAR` (one dedicated Relaxed counter, task #267), a new span is instead carved from a
//! 2 MiB aligned slab advised `MADV_HUGEPAGE` (`SmallSidecarBacking::Slab`): one huge fault per
//! Slabs live for the process. Before huge-page advice and before any span is carved, the first
//! slab reservation gets a one-time probe: write a nonzero byte in the first runtime page, request
//! decommit of that page, and require both `Advised` and zero readback. Any failure refuses the pool;
//! a successful call alone is not proof that the discard happened. A released span is handed back to
//! the OS with `MADV_DONTNEED` (zero-fill on the next touch: one syscall and no pass over its 36-44
//! KiB; a refused advice falls back to a `memset`) and kept on an intrusive free list, so the next
//! `take` hands out an all-zero span exactly like a fresh OS mapping (the all-zero state is the
//! documented valid initial state of every field except the tag). The pool needs Linux, where
//! `MADV_DONTNEED` zeroes anonymous memory (Darwin and the BSDs treat it as advice) and where the
//! kernel accepts the first slab's `MADV_HUGEPAGE`; on any other target or backend
//! (`advise_huge_pages` returns false) the pool turns itself off for the process, and sparse heaps
//! never reach it: both keep the private span.
#![allow(unsafe_code)]

use core::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::Mutex;

/// A sidecar registered while the process-wide live VM-backed sidecar counter (`VMEM_BACKED_SIDECARS_LIVE`,
/// one Relaxed load; task #267) is at least this many takes its span from the slab pool; a sparse heap
/// keeps private OS-zeroed spans, so it never maps a 2 MiB slab.
/// Independent policy constant of the sidecar slab pool (NOT the default of
/// `LargeCacheConfig::huge_page_after_segments`, which is 1 since 2026-12-03 —
/// the slab stays at 4 by its own policy); `huge_page_after_segments(0)`
/// does not disable the slab (documented in the README section on transparent huge pages).
const SLAB_FROM_SIDECAR: usize = 4;
const SLAB_BYTES: usize = 2 * 1024 * 1024;
const SLAB_ADVICE_SUPPORTED: bool = cfg!(any(target_os = "linux", target_os = "android"))
    && aligned_vmem::Reservation::decommit_reclaims_and_zeroes();
#[cfg(not(any(target_os = "linux", target_os = "android")))]
const _: () = assert!(!SLAB_ADVICE_SUPPORTED);

/// Free list and bump cursor of the sidecar span slabs.
struct SpanPool {
    /// Head of the intrusive free list: the first word of a free span links the next one.
    free: *mut u8,
    cur: *mut u8,
    left: usize,
    /// Span size in bytes (runtime-page-rounded `size_of::<SmallSidecar>()`), fixed by the first
    /// `take`.
    span: usize,
    /// The first slab's huge-page advice was refused: no new slab is mapped for this process.
    refused: bool,
    /// The first slab's discard postcondition was checked successfully.
    zero_probe_complete: bool,
    /// Task #664: cold-path reserve candidates currently holding a permit.
    /// Cold-only: bumped only on the exhausted-pool miss path (never on a
    /// free-list hit or a warm carve). A plain counter under this same mutex
    /// — no new atomic ordering sites.
    in_flight: usize,
    /// Task #664: successful slab RESERVE activations only (a fresh
    /// `reserve_aligned` carved into), NOT free-list takes. Non-atomic on
    /// purpose: bumped under the pool lock, read under the same lock.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        target_os = "linux"
    ))]
    reserves: usize,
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
    zero_probe_complete: false,
    in_flight: 0,
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        target_os = "linux"
    ))]
    reserves: 0,
});

static SLAB_ADVICE_REFUSED: AtomicBool = AtomicBool::new(false);

/// At most this many concurrent cold-path reserve candidates (task #664).
/// When both permits are taken and the pool has nothing to serve, the take
/// falls back immediately (no waiting) to the caller's private-span path.
const MAX_CONCURRENT_RESERVE_CANDIDATES: usize = 2;

/// RAII permit for one cold-path reserve candidate (task #664). Admission is
/// the plain `SpanPool::in_flight` counter under the existing `SPANS` mutex
/// (no new atomics); `Drop` re-acquires `SPANS` to release it, so the permit
/// MUST be dropped only after any live pool guard was released — every
/// cold-path return drops its guard first (locals drop before the permit,
/// which lives in the caller's scope).
struct ReservePermit;

impl ReservePermit {
    /// Take one of the two concurrent-candidate permits while the pool lock
    /// is held, or `None` when both are already taken (the caller falls back
    /// without waiting).
    fn acquire_locked(pool: &mut SpanPool) -> Option<ReservePermit> {
        if pool.in_flight >= MAX_CONCURRENT_RESERVE_CANDIDATES {
            return None;
        }
        pool.in_flight += 1;
        Some(ReservePermit)
    }
}

impl Drop for ReservePermit {
    fn drop(&mut self) {
        let mut pool = SPANS.lock().unwrap_or_else(|e| e.into_inner());
        pool.in_flight -= 1;
    }
}

/// How a cold candidate's probe/advice qualification ended (task #664).
enum Qualify {
    /// The discard postcondition (when probed) and the huge-page advice both
    /// held for this candidate's slab.
    Qualified,
    /// The first-slab zero-discard postcondition failed.
    ProbeFailed,
    /// `advise_huge_pages` was refused for this slab.
    AdviceFailed,
}

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    target_os = "linux"
))]
/// Copy fn-pointer hook installed by the task #664 under-lock test.
type ReserveHookForTest = fn(Option<usize>) -> bool;

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    target_os = "linux"
))]
std::thread_local! {
    /// Task #664 test hook: `None` is passed immediately before the real
    /// reserve (a `false` return injects a deterministic reserve refusal and
    /// skips the real mmap); `Some(aligned base)` is passed after a successful
    /// real mmap (the `bool` return is ignored). Copy fn pointer, read with
    /// `try_with` so torn-down threads are harmless.
    static RESERVE_HOOK_FOR_TEST: core::cell::Cell<Option<ReserveHookForTest>> =
        const { core::cell::Cell::new(None) };
}

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    target_os = "linux"
))]
fn reserve_hook_for_test() -> Option<fn(Option<usize>) -> bool> {
    RESERVE_HOOK_FOR_TEST
        .try_with(|cell| cell.get())
        .unwrap_or(None)
}

/// Task #664 test API: install/uninstall the reserve hook (free function,
/// matching this file's existing `*_for_test` hook style).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    target_os = "linux"
))]
#[allow(dead_code)]
pub(crate) fn set_reserve_hook_for_test(hook: Option<fn(Option<usize>) -> bool>) {
    RESERVE_HOOK_FOR_TEST.with(|cell| cell.set(hook));
}

/// Task #664 test API: `true` only when NO thread currently holds the pool
/// lock (`Mutex::try_lock` succeeds — it fails for any holder, on this or
/// another thread). Reserve hooks assert this to prove the lock is dropped
/// across the kernel-side reserve/probe/advise without hanging on a
/// re-entrant (non-`try_lock`) acquisition. Called only from the test suite;
/// the lib build itself never calls it.
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    target_os = "linux"
))]
#[allow(dead_code)]
pub(crate) fn pool_is_unlocked_for_test() -> bool {
    SPANS.try_lock().is_ok()
}

#[cfg(all(feature = "internals", feature = "bench-internals"))]
std::thread_local! {
    static REFUSE_SLAB_ADVICE_FOR_TEST: core::cell::Cell<usize> = const { core::cell::Cell::new(0) };
}

#[cfg(all(feature = "internals", feature = "bench-internals"))]
fn should_refuse_slab_advice_for_test() -> bool {
    REFUSE_SLAB_ADVICE_FOR_TEST
        .try_with(|cell| {
            let remaining = cell.get();
            cell.set(remaining.saturating_sub(1));
            remaining != 0
        })
        .unwrap_or(false)
}

#[cfg(all(feature = "internals", feature = "bench-internals"))]
pub(crate) fn refuse_slab_advice_for_test(count: usize) {
    REFUSE_SLAB_ADVICE_FOR_TEST.with(|cell| cell.set(count));
}

#[cfg(all(feature = "internals", feature = "bench-internals"))]
std::thread_local! {
    static FAIL_SLAB_ZERO_PROBE_FOR_TEST: core::cell::Cell<usize> = const { core::cell::Cell::new(0) };
}

#[cfg(all(feature = "internals", feature = "bench-internals"))]
fn fail_slab_zero_probe_for_test() -> bool {
    FAIL_SLAB_ZERO_PROBE_FOR_TEST
        .try_with(|cell| {
            let remaining = cell.get();
            cell.set(remaining.saturating_sub(1));
            remaining != 0
        })
        .unwrap_or(false)
}

#[cfg(all(feature = "internals", feature = "bench-internals"))]
pub(crate) fn arm_slab_zero_probe_failure_for_test(count: usize) {
    FAIL_SLAB_ZERO_PROBE_FOR_TEST.with(|cell| cell.set(count));
}

/// RELEASE-only diagnostic classification for slab spans: (OS-advised decommits,
/// memset fallback releases). No protocol reads these relaxed totals.
#[cfg_attr(not(feature = "internals"), allow(dead_code))]
static SLAB_ADVISED_RELEASES: AtomicUsize = AtomicUsize::new(0);
#[cfg_attr(not(feature = "internals"), allow(dead_code))]
static SLAB_MEMSET_FALLBACK_RELEASES: AtomicUsize = AtomicUsize::new(0);

/// Sticky per-process slab refusal (task #664): MONOTONE true-only — both
/// flags are set together under the pool lock, never cleared.
fn set_sticky_refusal_locked(pool: &mut SpanPool) {
    pool.refused = true;
    SLAB_ADVICE_REFUSED.store(true, Ordering::Relaxed);
}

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
    /// returned; never unmapped. The exact runtime-page-rounded span size is retained for release.
    Slab { span: usize },
    /// `System`-heap fallback (`reserve_aligned` refused, or a ghost build):
    /// constructed fully in place by `SmallSidecar::initialize_at`; released
    /// by `SmallSidecar::release_taken_backing` with
    /// `Layout::new::<SmallSidecar>()` after the payload drop returned.
    System,
}

impl SmallSidecarBacking {
    /// Reserve one OS-zeroed span rounded to the runtime page size. Returns `None` for invalid
    /// geometry, rounding overflow, or reservation failure; callers use the heap fallback then.
    pub(crate) fn reserve_zeroed_span(bytes: usize) -> Option<aligned_vmem::Reservation> {
        let page = aligned_vmem::page_size();
        let size = Self::slab_span_geometry(bytes, page)?;
        aligned_vmem::reserve_aligned(size, page)
    }

    /// Checked runtime-page rounding for the slab span. `None` indicates invalid input, overflow, or
    /// a rounded result larger than the 2 MiB slab; the actual sidecar's 64 KiB rounding fits.
    pub(crate) fn slab_span_geometry(bytes: usize, page_size: usize) -> Option<usize> {
        if bytes == 0 || !page_size.is_power_of_two() {
            return None;
        }
        let span = bytes.checked_add(page_size - 1)? & !(page_size - 1);
        (span != 0 && span <= SLAB_BYTES).then_some(span)
    }

    /// Serve a span from pool state that is already in place: free list
    /// first, then a warm carve from the live cursor. `None` means the pool
    /// is exhausted (the cold path must run). Order matches the historical
    /// hit ordering exactly.
    fn serve_locked(pool: &mut SpanPool, span: usize) -> Option<(*mut u8, usize)> {
        if !pool.free.is_null() {
            let raw = pool.free;
            // SAFETY: a free span is pool-owned and `span` long; its first word holds the next free
            // span (written by `give_slab_span` after the zeroing). Clearing it restores the all-zero
            // state the caller relies on.
            unsafe {
                pool.free = raw.cast::<*mut u8>().read();
                raw.cast::<*mut u8>().write(core::ptr::null_mut());
            }
            return Some((raw, span));
        }
        if pool.left < span {
            return None;
        }
        let raw = pool.cur;
        // SAFETY: `left >= span`, so the carve stays inside the slab.
        pool.cur = unsafe { raw.add(span) };
        pool.left -= span;
        Some((raw, span))
    }

    /// Cold-path candidate reservation (task #664): runs WITHOUT the pool
    /// lock. `None` is a reserve refusal — real or injected — which is
    /// deliberately NON-sticky: a temporary mmap failure must not disable the
    /// pool; the caller retakes the lock to recheck, and the next miss
    /// retries.
    fn reserve_candidate_span(_permit: &ReservePermit) -> Option<aligned_vmem::Reservation> {
        #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            target_os = "linux"
        ))]
        if let Some(hook) = reserve_hook_for_test() {
            // Pre-reserve call with `None`: `false` injects a deterministic
            // reserve refusal and skips the real mmap.
            if !hook(None) {
                return None;
            }
        }
        let slab = aligned_vmem::reserve_aligned(SLAB_BYTES, SLAB_BYTES)?;
        #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            target_os = "linux"
        ))]
        if let Some(hook) = reserve_hook_for_test() {
            // Post-mmap call with the aligned base; the `bool` is ignored.
            let _ = hook(Some(slab.as_ptr().addr()));
        }
        Some(slab)
    }

    /// Probe + huge-page advice for one cold candidate slab (task #664):
    /// runs WITHOUT the pool lock, on a slab exclusively owned by this
    /// candidate until it is published or dropped. `needs_probe` is the
    /// one-time first-slab discard postcondition check; the huge-page advice
    /// runs for every fresh slab.
    fn qualify_candidate_span(
        slab: &aligned_vmem::Reservation,
        page: usize,
        needs_probe: bool,
    ) -> Qualify {
        if needs_probe {
            // SAFETY: `slab` is a live mapping; this byte is within its first runtime page, and
            // the reservation is exclusively owned here before it can be published or carved.
            unsafe { slab.as_ptr().write_volatile(0xA5) };
            let probe_advised = matches!(
                // SAFETY: the live reservation owns the full range `[0, page)`, and no other
                // owner can access it before `into_parts` publishes the slab.
                unsafe { aligned_vmem::try_decommit(slab.as_ptr(), 0, page) },
                Ok(aligned_vmem::DecommitOutcome::Advised)
            );
            #[cfg(all(feature = "internals", feature = "bench-internals"))]
            if fail_slab_zero_probe_for_test() {
                // SAFETY: the same first-page byte remains exclusively owned and mapped; this
                // injection restores a nonzero value after the discard call for the readback.
                unsafe { slab.as_ptr().write_volatile(0xA5) };
            }
            // SAFETY: the live reservation remains exclusively owned and the byte is within
            // the first runtime page; this volatile read observes the discard postcondition.
            let probe_zero = unsafe { slab.as_ptr().read_volatile() } == 0;
            if !probe_advised || !probe_zero {
                return Qualify::ProbeFailed;
            }
        }
        let advised = slab.advise_huge_pages();
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        let advised = {
            let refused = should_refuse_slab_advice_for_test();
            advised && !refused
        };
        if advised {
            Qualify::Qualified
        } else {
            Qualify::AdviceFailed
        }
    }

    /// All-zero runtime-page-rounded span from the slab pool, or `None` when the pool does not apply
    /// (threshold, geometry, or OS capability): the caller then takes a private span.
    pub(crate) fn take_slab_span(bytes: usize, vm_backed_live: usize) -> Option<(*mut u8, usize)> {
        if !SLAB_ADVICE_SUPPORTED
            || vm_backed_live < SLAB_FROM_SIDECAR
            || SLAB_ADVICE_REFUSED.load(Ordering::Relaxed)
        {
            return None;
        }
        let page = aligned_vmem::page_size();
        let span = Self::slab_span_geometry(bytes, page)?;
        let mut pool = SPANS.lock().unwrap_or_else(|e| e.into_inner());
        if pool.refused || SLAB_ADVICE_REFUSED.load(Ordering::Relaxed) {
            return None;
        }
        if pool.span == 0 {
            pool.span = span;
        }
        if pool.span != span {
            return None;
        }
        // Free list first, then a warm carve; `None` = cold miss. Hit
        // ordering unchanged by task #664.
        if let Some(served) = Self::serve_locked(&mut pool, span) {
            return Some(served);
        }
        // ---- Cold miss (task #664): the pool is exhausted. ----
        let needs_probe = !pool.zero_probe_complete;
        let Some(permit) = ReservePermit::acquire_locked(&mut pool) else {
            // Both permits are already held by concurrent candidates and the
            // pool has nothing to serve: do not wait; the caller uses its
            // existing private-span fallback.
            return None;
        };
        // Release the lock for the kernel-side work (reserve, one-time
        // discard probe, huge-page advice); the cold helper retakes it once
        // to recheck refusal/cache/free/cursor even when the reserve failed.
        // This function keeps exactly one textual `SPANS.lock()` (above); all
        // retakes live in `cold_take`.
        drop(pool);
        Self::cold_take(span, page, needs_probe, &permit)
    }

    /// Cold-path reserve candidate (task #664): runs the kernel-side
    /// reserve/probe/advise with the pool lock RELEASED (a reserve hook can
    /// assert `pool_is_unlocked_for_test`), then retakes the lock once to
    /// recheck refusal/cache/free/cursor — even when the reserve failed — and
    /// publishes the candidate or drops it (the surplus slab's `munmap` runs
    /// outside the lock: locals drop before the caller's permit). The sticky
    /// refusal state is MONOTONE true-only: set here exactly like the
    /// historical path, never cleared; a locked sticky refusal wins over any
    /// in-flight eligible candidate, which is discarded.
    fn cold_take(
        span: usize,
        page: usize,
        needs_probe: bool,
        _permit: &ReservePermit,
    ) -> Option<(*mut u8, usize)> {
        let slab = Self::reserve_candidate_span(_permit);
        let qualified = slab
            .as_ref()
            .map(|candidate| Self::qualify_candidate_span(candidate, page, needs_probe));
        let mut pool = SPANS.lock().unwrap_or_else(|e| e.into_inner());
        // Retake recheck #1 — locked sticky refusal wins (monotone, never
        // cleared, and the atomic flag is only ever stored together with
        // `pool.refused` under this lock, so the locked flag alone is
        // authoritative): discard even an eligible in-flight candidate. The
        // guard is released BEFORE the candidate slab drops, so its `munmap`
        // runs outside the lock while the permit is still held.
        if pool.refused {
            drop(pool);
            drop(slab);
            return None;
        }
        // `pool.span` was already fixed to `span` under the first lock and
        // never resets; only a geometry mismatch can refuse here.
        if pool.span != span {
            drop(pool);
            drop(slab);
            return None;
        }
        // Retake recheck #2 — another candidate may have published capacity
        // (or a span was freed) while the lock was released: reuse it rather
        // than publishing surplus, even when our own reserve failed.
        if let Some(served) = Self::serve_locked(&mut pool, span) {
            drop(pool);
            drop(slab); // surplus candidate slab: munmap outside the lock, permit still held
            return Some(served);
        }
        let Some(slab) = slab else {
            // Reserve failure (real or injected) is deliberately NON-sticky:
            // a temporary mmap refusal must not disable the pool. Another
            // candidate may still publish later; the next miss retries the
            // cold path.
            return None;
        };
        match qualified {
            Some(Qualify::Qualified) => {
                // Publish the qualified candidate: pool state under the
                // retaken lock, permit still held. The aligned base is
                // computed and checked BEFORE the reservation is moved into
                // the process-lifetime pool.
                let raw = slab.as_ptr();
                debug_assert!(raw.addr().is_multiple_of(SLAB_BYTES));
                // Process-lifetime slab: the reservation is deliberately never released.
                let _ = slab.into_parts();
                pool.cur = raw;
                pool.left = SLAB_BYTES;
                pool.zero_probe_complete = true;
                #[cfg(all(
                    feature = "internals",
                    feature = "bench-internals",
                    target_os = "linux"
                ))]
                {
                    pool.reserves += 1;
                }
                // SAFETY: `left >= span`, so the carve stays inside the slab.
                pool.cur = unsafe { raw.add(span) };
                pool.left -= span;
                Some((raw, span))
            }
            Some(Qualify::AdviceFailed) => {
                // A genuinely needed huge-page advice failure stays sticky
                // exactly like the historical path — even if another
                // candidate qualified earlier: advice capability is
                // process-wide, not per-slab surplus.
                set_sticky_refusal_locked(&mut pool);
                None
            }
            Some(Qualify::ProbeFailed) => {
                if pool.zero_probe_complete {
                    // Stale SURPLUS first-probe failure: another candidate
                    // has already qualified the pool (proving the discard
                    // postcondition works for this process) and the space it
                    // published is gone. Poisoning the pool would disable a
                    // proven-working pool based on surplus failure; decide
                    // defensively: drop this candidate, keep the pool
                    // enabled, and let the caller's private-span fallback
                    // serve; a later miss re-runs the cold path and decides
                    // again on fresh evidence.
                    None
                } else {
                    // No capacity, no qualified pool, and this candidate
                    // failed the first-slab discard postcondition: the
                    // sticky per-process refusal, as before.
                    set_sticky_refusal_locked(&mut pool);
                    None
                }
            }
            // `qualified` is `None` only when the reserve failed, which
            // returned above.
            None => unreachable!("reserve failure already returned above"),
        }
    }

    /// Return a span taken by `take_slab_span`: its pages go back to the OS (zero-fill on the next
    /// touch), or the span is zeroed in place when the OS refuses; then it is linked into the free list.
    ///
    /// # Safety
    /// `raw` came from `take_slab_span(bytes, _)`, nothing references the span any more (the payload
    /// drop has returned) and it is given back once with the exact span size returned by that take.
    pub(crate) unsafe fn give_slab_span(raw: *mut u8, span: usize) {
        // The slab is `SLAB_BYTES`-aligned, so the span's offset inside it is the low address bits.
        let start = (raw as usize) & (SLAB_BYTES - 1);
        // SAFETY: `raw` lies in a live slab (slabs are never released) whose usable base is
        // `raw - start`, and `[start, start + span)` is the span carved from it; the caller grants
        // exclusive ownership of the span, so discarding its pages is invisible to everyone else.
        let discarded = matches!(
            unsafe { aligned_vmem::try_decommit(raw.wrapping_sub(start), start, start + span) },
            Ok(aligned_vmem::DecommitOutcome::Advised)
        );
        if discarded {
            SLAB_ADVISED_RELEASES.fetch_add(1, Ordering::Relaxed);
        } else {
            // SAFETY: the caller grants exclusive ownership of the `span`-byte span; the slab is
            // mapped for the process lifetime.
            unsafe { core::ptr::write_bytes(raw, 0, span) };
            SLAB_MEMSET_FALLBACK_RELEASES.fetch_add(1, Ordering::Relaxed);
        }
        let mut pool = SPANS.lock().unwrap_or_else(|e| e.into_inner());
        // SAFETY: the zeroed span is pool-owned from here on; its first word becomes the free-list link.
        unsafe { raw.cast::<*mut u8>().write(pool.free) };
        pool.free = raw;
    }

    #[cfg(feature = "internals")]
    pub(crate) fn slab_release_counts_for_test() -> (usize, usize) {
        (
            SLAB_ADVISED_RELEASES.load(Ordering::Relaxed),
            SLAB_MEMSET_FALLBACK_RELEASES.load(Ordering::Relaxed),
        )
    }

    /// Task #664 bench hook: successful slab reserve activations of the sidecar
    /// span pool (fresh 2 MiB `reserve_aligned` slabs carved into, NOT free-list
    /// takes), read under the pool lock. Safe, `bench-internals` + `internals`.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        target_os = "linux"
    ))]
    pub(crate) fn slab_pool_reserve_counts_for_test() -> usize {
        let pool = SPANS.lock().unwrap_or_else(|e| e.into_inner());
        pool.reserves
    }
}
