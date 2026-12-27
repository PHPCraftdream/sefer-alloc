//! Strict-commit backend (`--cfg aligned_vmem_strict_commit`, Linux).

use super::unix;
use crate::error::VmemError;
use crate::os::DecommitKind;

const PROT_NONE: i32 = 0x0;
const PROT_READ: i32 = 0x1;
const PROT_WRITE: i32 = 0x2;

unsafe extern "C" {
    // SAFETY: libc symbol; same linkage surface as unix.rs's mmap/munmap.
    fn mprotect(addr: *mut core::ffi::c_void, len: usize, prot: i32) -> i32;
}

/// `mprotect` `[base+start, base+end)`.
///
/// SAFETY: `[start, end)` must be page-multiple offsets inside a live
/// reservation owned by the caller, with `start <= end`.
unsafe fn protect(base: *mut u8, start: usize, end: usize, prot: i32) -> Result<(), VmemError> {
    if start < end {
        // SAFETY: forwarded live reservation span, page-multiple per contract.
        let ret = unsafe { mprotect(base.wrapping_add(start).cast(), end - start, prot) };
        if ret != 0 {
            return Err(VmemError::last_os_error());
        }
    }
    Ok(())
}

/// Lazy reservation with the un-committed suffix protected `PROT_NONE`.
///
/// SAFETY: `initial_commit` is a page-multiple offset validated by the API
/// layer; `size`/`align` follow the unix reserve contract.
#[cfg(feature = "lazy-commit")]
pub(crate) fn reserve_aligned_lazy_raw(
    size: usize,
    align: usize,
    initial_commit: usize,
) -> Result<(core::ptr::NonNull<u8>, core::ptr::NonNull<u8>, usize), VmemError> {
    let (base, reservation, reservation_len) =
        unix::reserve_aligned_lazy_raw(size, align, initial_commit)?;
    // SAFETY: `[initial_commit, size)` lies inside the fresh reservation.
    if let Err(e) = unsafe { protect(base.as_ptr(), initial_commit, size, PROT_NONE) } {
        // SAFETY: live reservation from the reserve above, released once.
        unsafe { unix::release_reservation(reservation, reservation_len, align) };
        return Err(e);
    }
    Ok((base, reservation, reservation_len))
}

/// SAFETY: forwarded caller contract (page-multiple range in a live reservation).
#[cfg(feature = "lazy-commit")]
pub(crate) unsafe fn commit_range_impl(
    base: *mut u8,
    start: usize,
    end: usize,
) -> Result<(), VmemError> {
    // SAFETY: forwarded.
    unsafe { unix::commit_range_impl(base, start, end) }?;
    // SAFETY: forwarded contract.
    unsafe { protect(base, start, end, PROT_READ | PROT_WRITE) }
}

/// SAFETY: forwarded caller contract (page-multiple range in a live reservation).
pub(crate) unsafe fn recommit_pages_impl(
    base: *mut u8,
    start: usize,
    end: usize,
) -> Result<(), VmemError> {
    // SAFETY: forwarded.
    unsafe { unix::recommit_pages_impl(base, start, end) }?;
    // SAFETY: forwarded contract.
    unsafe { protect(base, start, end, PROT_READ | PROT_WRITE) }
}

/// SAFETY: forwarded caller contract (page-multiple range in a live reservation,
/// `start <= end`).
pub(crate) unsafe fn decommit_pages_impl(
    base: *mut u8,
    start: usize,
    end: usize,
    kind: DecommitKind,
) -> Result<(), VmemError> {
    // SAFETY: forwarded.
    unsafe { unix::decommit_pages_impl(base, start, end, kind) }?;
    // SAFETY: forwarded contract.
    unsafe { protect(base, start, end, PROT_NONE) }
}
