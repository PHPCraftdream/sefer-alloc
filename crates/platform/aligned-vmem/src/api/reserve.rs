use crate::error::VmemError;
#[cfg(aligned_vmem_mock)]
use crate::mock;
use crate::os::reserve_aligned_raw;
use crate::Reservation;

use super::internal::{finish_reservation, validate_size_align, RawReservation};

/// Reserve `size` bytes of anonymous virtual memory whose base is aligned to
/// `align`.
///
/// - `align` must be a power of two `>=` [`PAGE`](crate::page::PAGE).
/// - `size` must be a non-zero multiple of [`PAGE`](crate::page::PAGE) —
///   the COMPILE-TIME 4 KiB constant, not the runtime
///   [`page_size()`](crate::page_size::page_size). **On a host where those
///   differ (e.g. Apple Silicon macOS, 16 KiB pages)**, a `size` that is a
///   `PAGE` multiple but not also a `page_size()` multiple is accepted here
///   but produces a reservation whose span can never be fully decommitted:
///   `Reservation::decommit`/the free [`decommit`](crate::api::decommit)
///   validate against the runtime `page_size()`, so `decommit(0, size)` on
///   such a reservation is a debug-build panic (`debug_assert!`) and a
///   silent permanent no-op in release. This is the SAME fail-closed
///   contract [`try_reserve_aligned_lazy`](crate::try_reserve_aligned_lazy)'s
///   `initial_commit` parameter already enforces at the runtime granularity
///   (task #1256/OH13-F3) — this eager constructor does not, by design, to
///   avoid a runtime `page_size()` read on every call; validate against
///   `page_size()` yourself first if your `size` is not already a multiple
///   of the platform's largest supported page size.
///
/// On 32-bit Unix, first tries an ordinary exact-size `mmap` and checks
/// whether the kernel happened to place it at an `align`-aligned address
/// (fast path; hit rate depends on the OS's placement heuristics, not on any
/// hint this crate passes); on a miss (wrong alignment), over-reserves
/// `size + align` bytes and keeps the full mapping. On 64-bit Unix, the fast
/// path is compiled out (`target_pointer_width = "32"` — see task #944,
/// finding P-1), with ONE exception: on Linux AND Android, with the `huge-pages`
/// feature on, a request for `align == LINUX_HUGE_PAGE_SIZE` (2 MiB) huge pages
/// takes an exact-size `MAP_HUGETLB` attempt first, which when it succeeds
/// reserves exactly `size`. That exception is gated on
/// `any(target_os = "linux", target_os = "android")` + `feature = "huge-pages"`,
/// NOT on pointer width — which is both why it still fires on 64-bit and why
/// calling it Linux-only would be wrong. When it does not apply, a 64-bit Unix
/// reservation over-reserves `size + align`
/// bytes in one `mmap` call. On Windows, uses one syscall (fast path
/// for `align <= 64 KiB`, over-reserving nothing — base == region); for a larger
/// `align` with the whole span committed, an over-reserve probe that is released
/// before exactly `size` bytes are taken at the aligned address; otherwise two
/// syscalls (over-reserving `size + align` and keeping the full mapping). The `Reservation::reservation_ptr` / `reservation_len` fields
/// expose the full reservation; `Reservation::as_ptr` / `len` expose the
/// aligned usable span.
///
/// **Cost on 32-bit Unix fast-path miss:** the reservation holds `size + align`
/// bytes of virtual address space for its lifetime (measured hit rate: 34.4% at
/// 64 KiB align, 46.7% at 1 MiB, 56.7% at 4 MiB — commit `35d51e6`, task #849;
/// measured on WSL2/Linux, x86_64; 30-run aggregate; scope: 32-bit only — the
/// hit rate is kernel- and ASLR-dependent and is not expected to transfer to
/// other Unix platforms). **On 64-bit Unix these numbers do not apply**: the
/// fast path never runs, so every reservation pays the "miss" cost of
/// `size + align` bytes held for the reservation's lifetime, unconditionally.
///
/// Returns `None` on a contract violation or if the OS refuses the reservation
/// (OOM) — never panics, so it is safe to call from inside a `GlobalAlloc`
/// implementation. For the failure cause use [`try_reserve_aligned`].
#[must_use]
pub fn reserve_aligned(size: usize, align: usize) -> Option<Reservation> {
    try_reserve_aligned(size, align).ok()
}
/// Fallible [`reserve_aligned`]: returns a [`VmemError`] carrying the OS cause
/// (`errno` / `GetLastError`) on failure instead of a bare `None`.
///
/// A contract violation (bad `size`/`align`) returns
/// [`VmemError::invalid_argument`] without touching the OS.
pub fn try_reserve_aligned(size: usize, align: usize) -> Result<Reservation, VmemError> {
    validate_size_align(size, align)?;
    // Mock fault-injection: honour a scripted reserve failure first.
    #[cfg(aligned_vmem_mock)]
    if let Some(e) = mock::take_reserve_fault() {
        mock::record(mock::Call::Reserve { size, align });
        return Err(e);
    }
    #[cfg(aligned_vmem_mock)]
    mock::record(mock::Call::Reserve { size, align });

    // task #713: `reserve_aligned_raw` now captures its own `VmemError`
    // immediately at the point of failure (before any cleanup FFI); this
    // just propagates it rather than re-deriving a possibly-stale one here.
    finish_reservation(
        size,
        align,
        reserve_aligned_raw(size, align).map(|(base, reservation, reservation_len)| {
            RawReservation {
                base,
                reservation,
                reservation_len,
                granted_huge: false,
            }
        }),
    )
}

impl Reservation {
    /// TH-1: asks the OS to back the usable span with transparent huge pages
    /// (Linux/Android `madvise(MADV_HUGEPAGE)`); a no-op elsewhere. Advisory:
    /// the contents and the mapping do not change, and the kernel may still
    /// use ordinary pages (THP `never`, no aligned 2 MiB range, no free huge
    /// page). Returns `true` when the kernel accepted the hint.
    pub fn advise_huge_pages(&self) -> bool {
        #[cfg(all(
            any(target_os = "linux", target_os = "android"),
            not(miri),
            not(aligned_vmem_mock)
        ))]
        {
            const MADV_HUGEPAGE: i32 = 14;
            // SAFETY: `[as_ptr, as_ptr + len)` is this reservation's own live
            // mapping, page-aligned; MADV_HUGEPAGE changes no page contents.
            unsafe { crate::os::madvise(self.as_ptr().cast(), self.len(), MADV_HUGEPAGE) == 0 }
        }
        #[cfg(not(all(
            any(target_os = "linux", target_os = "android"),
            not(miri),
            not(aligned_vmem_mock)
        )))]
        {
            false
        }
    }
}

/// Successful 64 KiB page reservations of this process.
#[cfg(feature = "windows-64k-pages")]
static RESERVATIONS_64K: core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);

/// How many reservations of this process were made with `MEM_64K_PAGES`. It
/// counts accepted requests; Windows may still map some of them with 4 KiB
/// pages. Always `0` off 64-bit Windows.
#[cfg(feature = "windows-64k-pages")]
#[cfg_attr(docsrs, doc(cfg(feature = "windows-64k-pages")))]
#[must_use]
pub fn windows_64k_page_reservations() -> u64 {
    RESERVATIONS_64K.load(core::sync::atomic::Ordering::Relaxed)
}

/// Whether [`try_reserve_aligned_prefer_64k_pages`] can still ask for 64 KiB
/// pages: 64-bit Windows with `VirtualAlloc2`, no call refused so far.
#[cfg(feature = "windows-64k-pages")]
#[cfg_attr(docsrs, doc(cfg(feature = "windows-64k-pages")))]
#[must_use]
pub fn windows_64k_pages_available() -> bool {
    #[cfg(all(
        windows,
        target_pointer_width = "64",
        not(miri),
        not(aligned_vmem_mock)
    ))]
    {
        crate::os::pages_64k::available()
    }
    #[cfg(not(all(
        windows,
        target_pointer_width = "64",
        not(miri),
        not(aligned_vmem_mock)
    )))]
    {
        false
    }
}

/// [`try_reserve_aligned`] that asks 64-bit Windows to back the span with
/// 64 KiB pages (`VirtualAlloc2`, `MEM_64K_PAGES`), for spans that will be
/// filled densely: touching one byte brings in 64 KiB.
///
/// Silently takes the [`try_reserve_aligned`] path elsewhere, when `size` is not
/// a multiple of 64 KiB, when `align` is below 64 KiB, and when the system lacks
/// `VirtualAlloc2` (before Windows 10 1803). The first refused call switches the
/// 64 KiB path off for the whole process. The result is released, decommitted
/// and recommitted like any other [`Reservation`].
#[cfg(feature = "windows-64k-pages")]
#[cfg_attr(docsrs, doc(cfg(feature = "windows-64k-pages")))]
pub fn try_reserve_aligned_prefer_64k_pages(
    size: usize,
    align: usize,
) -> Result<Reservation, VmemError> {
    #[cfg(all(
        windows,
        target_pointer_width = "64",
        not(miri),
        not(aligned_vmem_mock)
    ))]
    {
        validate_size_align(size, align)?;
        if let Some(base) = crate::os::pages_64k::reserve(size, align) {
            RESERVATIONS_64K.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            return finish_reservation(
                size,
                align,
                Ok(RawReservation {
                    base,
                    reservation: base,
                    reservation_len: size,
                    granted_huge: false,
                }),
            );
        }
    }
    try_reserve_aligned(size, align)
}
