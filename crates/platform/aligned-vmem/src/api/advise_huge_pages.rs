//! `Reservation::try_advise_huge_pages_range` — range-limited transparent
//! huge-page advice (task #53, J13b VM-part). The whole-map TH-1 sibling
//! stays in `api/reserve.rs`; this file is the focused home for the
//! range-limited form.

use crate::error::VmemError;
use crate::page_size::{page_size_or_poison, PAGE_SIZE_QUERY_FAILED};
use crate::Reservation;

impl Reservation {
    /// Disable transparent huge-page backing for this reservation's entire
    /// usable span with Linux/Android `madvise(MADV_NOHUGEPAGE)`.
    ///
    /// This is an owning, whole-span operation: success means the kernel
    /// accepted the no-THP VMA policy for the exact usable mapping, including
    /// against system THP `always` and multi-size THP (mTHP). Call it on a
    /// fresh mapping before touching its payload when a later base-page
    /// residency sample needs that premise. It changes no payload bytes.
    /// Success is NOT proof that already-faulted huge backing was split or
    /// reclaimed; this operation is not retroactive evidence about residency.
    ///
    /// Explicit `MAP_HUGETLB` / other `is_huge()` reservations are rejected:
    /// this API controls transparent backing, not explicit huge pages. The
    /// complete usable range must be aligned to the runtime base-page size.
    /// No rounding or range widening is performed.
    ///
    /// # Errors
    ///
    /// - [`VmemError::invalid_argument`] for an explicitly huge reservation
    ///   or a usable span whose base/length is not runtime-page aligned;
    /// - [`VmemError::os_refusal_unknown_code`] for a poisoned page-size
    ///   query, unsupported targets, miri, `aligned_vmem_mock`, or the shared
    ///   range-advice hook. These cases never pretend success;
    /// - [`VmemError::last_os_error`] when the native `madvise` call fails.
    pub fn try_disable_transparent_huge_pages(&self) -> Result<(), VmemError> {
        if self.is_huge() {
            return Err(VmemError::invalid_argument());
        }
        let ps = page_size_or_poison();
        if ps == PAGE_SIZE_QUERY_FAILED {
            return Err(VmemError::os_refusal_unknown_code());
        }
        let base = self.as_ptr().addr();
        let length = self.len();
        if !base.is_multiple_of(ps) || !length.is_multiple_of(ps) {
            return Err(VmemError::invalid_argument());
        }
        #[cfg(all(
            any(target_os = "linux", target_os = "android"),
            not(miri),
            not(aligned_vmem_mock)
        ))]
        {
            #[cfg(feature = "fault-injection")]
            if crate::fault_injection::should_fail_advise_huge_range() {
                return Err(VmemError::os_refusal_unknown_code());
            }
            const MADV_NOHUGEPAGE: i32 = 15;
            // SAFETY: `self` owns this live reservation; the whole usable
            // span `[as_ptr(), as_ptr() + len())` is its mapped range, and
            // the checks above prove the exact address and length are aligned
            // to the runtime page size. MADV_NOHUGEPAGE changes VMA policy,
            // not the mapping's payload bytes.
            if unsafe { crate::os::madvise(self.as_ptr().cast(), length, MADV_NOHUGEPAGE) } == 0 {
                Ok(())
            } else {
                Err(VmemError::last_os_error())
            }
        }
        #[cfg(not(all(
            any(target_os = "linux", target_os = "android"),
            not(miri),
            not(aligned_vmem_mock)
        )))]
        {
            Err(VmemError::os_refusal_unknown_code())
        }
    }

    /// Range-limited no-THP form of [`Self::try_disable_transparent_huge_pages`]:
    /// Linux/Android `madvise(2)` + `MADV_NOHUGEPAGE` over
    /// `[offset, offset + length)` of the usable span
    /// ([`as_ptr`](Reservation::as_ptr) .. +[`len`](Reservation::len)).
    /// Task #701: an enlarged reservation (usable span strictly shorter than
    /// the OS reservation) must be able to pin the no-THP VMA policy on its
    /// ordinary prefix WITHOUT widening that policy over the enlarged tail —
    /// the whole-map operation above cannot do that, so callers with an
    /// oversized reservation previously had to skip the pin entirely and lost
    /// the negative policy on the parts they do use.
    ///
    /// Validation mirrors [`Self::try_advise_huge_pages_range`] and runs on
    /// EVERY platform before any backend decision, in this order:
    /// 1. an explicitly huge (`MAP_HUGETLB`) reservation yields
    ///    [`VmemError::invalid_argument`] — this API controls transparent
    ///    backing, not explicit huge pages;
    /// 2. a poisoned page-size query yields
    ///    [`VmemError::os_refusal_unknown_code`] (fail-closed);
    /// 3. `offset.checked_add(length)` overflow and
    ///    `offset + length > len()` yield
    ///    [`VmemError::invalid_argument`] — never clamped, never widened;
    /// 4. both endpoints must be page-size aligned in ABSOLUTE address
    ///    terms (`as_ptr().addr() + offset`, and `length` itself). No
    ///    rounding or range widening is performed; the CALLER owns the
    ///    policy granularity;
    /// 5. a well-formed `length == 0` is `Ok(0)` on every platform — a
    ///    no-op that consults no backend.
    ///
    /// Success is `Ok(length)`: the kernel accepted the no-THP VMA policy
    /// for exactly this range — never that already-faulted huge backing was
    /// split or reclaimed (see the whole-map operation's non-retroactivity
    /// note). The mapping and its contents do not change.
    ///
    /// # Errors
    ///
    /// - [`VmemError::invalid_argument`] for the violations in 1, 3 and 4
    ///   above;
    /// - [`VmemError::os_refusal_unknown_code`] for the poisoned page-size
    ///   query, unsupported targets, miri, `aligned_vmem_mock`, or the
    ///   shared range-advice fault-injection hook. These cases never
    ///   pretend success;
    /// - [`VmemError::last_os_error`] when the native `madvise` call fails.
    ///
    /// Task #701: this method exists only under the leaf feature
    /// `large-realloc-growth-room` (off by default, not part of any bundle).
    #[cfg(feature = "large-realloc-growth-room")]
    pub fn try_disable_transparent_huge_pages_range(
        &self,
        offset: usize,
        length: usize,
    ) -> Result<usize, VmemError> {
        if self.is_huge() {
            return Err(VmemError::invalid_argument());
        }
        let ps = page_size_or_poison();
        if ps == PAGE_SIZE_QUERY_FAILED {
            return Err(VmemError::os_refusal_unknown_code());
        }
        let Some(end) = offset.checked_add(length) else {
            return Err(VmemError::invalid_argument());
        };
        if end > self.len() {
            return Err(VmemError::invalid_argument());
        }
        let Some(start_abs) = self.as_ptr().addr().checked_add(offset) else {
            return Err(VmemError::invalid_argument());
        };
        if !start_abs.is_multiple_of(ps) || !length.is_multiple_of(ps) {
            return Err(VmemError::invalid_argument());
        }
        if length == 0 {
            return Ok(0);
        }
        #[cfg(all(
            any(target_os = "linux", target_os = "android"),
            not(miri),
            not(aligned_vmem_mock)
        ))]
        {
            #[cfg(feature = "fault-injection")]
            if crate::fault_injection::should_fail_advise_huge_range() {
                return Err(VmemError::os_refusal_unknown_code());
            }
            const MADV_NOHUGEPAGE: i32 = 15;
            let ptr = self.as_ptr();
            // SAFETY: `offset <= self.len()` was validated above, so
            // `ptr.add(offset)` stays inside this reservation's live,
            // exclusively owned usable span.
            let start = unsafe { ptr.add(offset) };
            // SAFETY: `[start, start + length)` lies within the live,
            // exclusively owned, page-aligned mapping (validated above);
            // MADV_NOHUGEPAGE changes VMA policy, not the mapping's payload
            // bytes.
            if unsafe { crate::os::madvise(start.cast(), length, MADV_NOHUGEPAGE) } == 0 {
                Ok(length)
            } else {
                Err(VmemError::last_os_error())
            }
        }
        #[cfg(not(all(
            any(target_os = "linux", target_os = "android"),
            not(miri),
            not(aligned_vmem_mock)
        )))]
        {
            Err(VmemError::os_refusal_unknown_code())
        }
    }

    /// Range-limited huge-page advice: Linux/Android `madvise(2)` +
    /// `MADV_HUGEPAGE` over `[offset, offset + length)` of the usable span
    /// ([`as_ptr`](Reservation::as_ptr) .. +[`len`](Reservation::len)).
    /// Advisory only: `Ok(length)` means the kernel accepted the hint for
    /// exactly this range — never that any huge page exists or will back it
    /// (THP `never`, no aligned extent, no free huge page). The mapping and
    /// its contents do not change.
    ///
    /// Validation runs on EVERY platform before any backend decision, in
    /// this order:
    /// 1. a poisoned page-size query yields
    ///    [`VmemError::os_refusal_unknown_code`] (fail-closed; mirrors
    ///    `Reservation::try_decommit`);
    /// 2. `offset.checked_add(length)` overflow and
    ///    `offset + length > len()` yield
    ///    [`VmemError::invalid_argument`] — never clamped, never widened;
    /// 3. both endpoints must be page-size aligned in ABSOLUTE address
    ///    terms (`as_ptr().addr() + offset`, and `length` itself) so the
    ///    kernel receives exactly the requested bytes — `madvise(2)` would
    ///    round a misaligned length up. The huge-page size is
    ///    arch/kernel-config dependent, so validation is deliberately at
    ///    `page_size()`; the CALLER owns the policy granularity (full
    ///    2-MiB-aligned ranges on x86_64 Linux/Android);
    /// 4. a well-formed `length == 0` is `Ok(0)` on every platform — a
    ///    no-op that consults no backend.
    ///
    /// # Errors
    ///
    /// - [`VmemError::invalid_argument`] for the range violations in 2–3
    ///   above;
    /// - [`VmemError::os_refusal_unknown_code`] for the poisoned page-size
    ///   query, on platforms without the backend (non-Linux/Android,
    ///   miri, `aligned_vmem_mock`), and under an armed `fault-injection`
    ///   hook. All of these are PRE-syscall: nothing was touched, zero
    ///   bytes advised, the reservation unchanged. They share the one
    ///   no-code sentinel and are deliberately NOT distinguishable from
    ///   each other (`is_invalid_argument() == false`,
    ///   `os_code() == None` for the whole class);
    /// - [`VmemError::last_os_error`] when the kernel refused the
    ///   `madvise` call (captured immediately; no intervening FFI).
    ///
    /// **Budget semantics of an OS refusal.** `madvise(2)` is not
    /// documented as all-or-nothing: an error return does NOT certify that
    /// the hint applied to zero bytes. A conservative caller treats the
    /// effect as UNKNOWN — neither credits nor debits budget for the range
    /// until the state is re-derived or the reservation is released. Only
    /// the pre-syscall class above certifies "nothing touched".
    pub fn try_advise_huge_pages_range(
        &self,
        offset: usize,
        length: usize,
    ) -> Result<usize, VmemError> {
        let ps = page_size_or_poison();
        if ps == PAGE_SIZE_QUERY_FAILED {
            return Err(VmemError::os_refusal_unknown_code());
        }
        let Some(end) = offset.checked_add(length) else {
            return Err(VmemError::invalid_argument());
        };
        if end > self.len() {
            return Err(VmemError::invalid_argument());
        }
        let Some(start_abs) = self.as_ptr().addr().checked_add(offset) else {
            return Err(VmemError::invalid_argument());
        };
        if !start_abs.is_multiple_of(ps) || !length.is_multiple_of(ps) {
            return Err(VmemError::invalid_argument());
        }
        if length == 0 {
            return Ok(0);
        }
        #[cfg(all(
            any(target_os = "linux", target_os = "android"),
            not(miri),
            not(aligned_vmem_mock)
        ))]
        {
            #[cfg(feature = "fault-injection")]
            if crate::fault_injection::should_fail_advise_huge_range() {
                return Err(VmemError::os_refusal_unknown_code());
            }
            const MADV_HUGEPAGE: i32 = 14;
            let ptr = self.as_ptr();
            // SAFETY: `offset <= self.len()` was validated above, so
            // `ptr.add(offset)` stays inside this reservation's live,
            // exclusively owned usable span.
            let start = unsafe { ptr.add(offset) };
            // SAFETY: `[start, start + length)` lies within the live,
            // exclusively owned, page-aligned mapping (validated above);
            // MADV_HUGEPAGE only sets a VMA hint and changes no page
            // contents.
            if unsafe { crate::os::madvise(start.cast(), length, MADV_HUGEPAGE) } == 0 {
                Ok(length)
            } else {
                Err(VmemError::last_os_error())
            }
        }
        #[cfg(not(all(
            any(target_os = "linux", target_os = "android"),
            not(miri),
            not(aligned_vmem_mock)
        )))]
        {
            Err(VmemError::os_refusal_unknown_code())
        }
    }

    /// Range-limited write-prefault: Linux-only `madvise(2)` +
    /// `MADV_POPULATE_WRITE` (advice 23) over `[offset, offset + length)` of
    /// the usable span ([`as_ptr`](Reservation::as_ptr) .. +`len`
    /// (Reservation::len)). Task #427 (P481) explicitly scopes the backend
    /// to `target_os = "linux"` — Android is NOT claimed and NOT called
    /// (it returns the unsupported-backend refusal like every other
    /// non-Linux target). On success (`Ok(length)`) every base page of the
    /// range has been faulted in for writing — the kernel guarantees full
    /// population or an error, unlike a best-effort pre-touch loop. The
    /// mapping's contents are unchanged (anonymous memory stays zeroed
    /// until first write through the caller); the operation only changes
    /// page residency/fault state.
    ///
    /// `MADV_POPULATE_WRITE` needs Linux 5.14+; older kernels (and kernels
    /// built without it) reject the unknown advice with `EINVAL`. That
    /// error surfaces as [`VmemError::last_os_error`] exactly like any
    /// other refusal — callers must treat every error as "nothing was
    /// prefaulted" and fall back to normal lazy touching; the operation
    /// never fails a reservation and never changes its allocation
    /// contract.
    ///
    /// Validation mirrors [`Reservation::try_advise_huge_pages_range`] and
    /// runs on EVERY platform before any backend decision, in this order:
    /// 1. a poisoned page-size query yields
    ///    [`VmemError::os_refusal_unknown_code`] (fail-closed);
    /// 2. `offset.checked_add(length)` overflow and
    ///    `offset + length > len()` yield
    ///    [`VmemError::invalid_argument`] — never clamped, never widened;
    /// 3. both endpoints must be page-size aligned in ABSOLUTE address
    ///    terms (`as_ptr().addr() + offset`, and `length` itself) so the
    ///    kernel receives exactly the requested bytes;
    /// 4. a well-formed `length == 0` is `Ok(0)` on every platform — a
    ///    no-op that consults no backend.
    ///
    /// # Errors
    ///
    /// - [`VmemError::invalid_argument`] for the range violations in 2–3
    ///   above;
    /// - [`VmemError::os_refusal_unknown_code`] for the poisoned page-size
    ///   query, on platforms without the backend (non-Linux — including
    ///   Android, which this API deliberately does not claim — miri,
    ///   `aligned_vmem_mock`). These are PRE-syscall: nothing was
    ///   touched, the reservation unchanged;
    /// - [`VmemError::last_os_error`] when the kernel refused the
    ///   `madvise` call (captured immediately; no intervening FFI) —
    ///   typically `EINVAL` on a kernel older than 5.14 that does not
    ///   know advice 23.
    pub fn try_populate_write(&self, offset: usize, length: usize) -> Result<usize, VmemError> {
        let ps = page_size_or_poison();
        if ps == PAGE_SIZE_QUERY_FAILED {
            return Err(VmemError::os_refusal_unknown_code());
        }
        let Some(end) = offset.checked_add(length) else {
            return Err(VmemError::invalid_argument());
        };
        if end > self.len() {
            return Err(VmemError::invalid_argument());
        }
        let Some(start_abs) = self.as_ptr().addr().checked_add(offset) else {
            return Err(VmemError::invalid_argument());
        };
        if !start_abs.is_multiple_of(ps) || !length.is_multiple_of(ps) {
            return Err(VmemError::invalid_argument());
        }
        if length == 0 {
            return Ok(0);
        }
        // Task #427 (P481): Linux ONLY. The task's platform scope names
        // Linux explicitly; Android is deliberately outside the claimed
        // (and called) surface, unlike `try_advise_huge_pages_range`.
        #[cfg(all(target_os = "linux", not(miri), not(aligned_vmem_mock)))]
        {
            const MADV_POPULATE_WRITE: i32 = 23;
            let ptr = self.as_ptr();
            // SAFETY: `offset <= self.len()` was validated above, so
            // `ptr.add(offset)` stays inside this reservation's live,
            // exclusively owned usable span.
            let start = unsafe { ptr.add(offset) };
            // SAFETY: `[start, start + length)` lies within the live,
            // exclusively owned, page-aligned mapping (validated above);
            // MADV_POPULATE_WRITE only faults pages in for writing and
            // changes no page contents.
            if unsafe { crate::os::madvise(start.cast(), length, MADV_POPULATE_WRITE) } == 0 {
                Ok(length)
            } else {
                Err(VmemError::last_os_error())
            }
        }
        #[cfg(not(all(target_os = "linux", not(miri), not(aligned_vmem_mock))))]
        {
            Err(VmemError::os_refusal_unknown_code())
        }
    }
}
