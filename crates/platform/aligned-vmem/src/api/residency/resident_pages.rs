//! `resident_pages` — how much of an address range is resident, by address.

/// Longest range one call accepts.
const MAX_BYTES: usize = 8 * 1024 * 1024;

/// `(resident, all)` base pages of `[addr, addr + len)`, by one `mincore(2)`.
///
/// Passive: the range is neither read nor written, so any address is sound to
/// pass. `None` for an unaligned `addr`, `len` of zero or above 8 MiB, a range
/// the kernel refuses (not mapped), and on targets without the backend
/// (all but Linux, so Android too; miri; `aligned_vmem_mock`). A swapped-out page counts as absent.
#[must_use]
pub fn resident_pages(addr: usize, len: usize) -> Option<(usize, usize)> {
    #[cfg(all(target_os = "linux", not(miri), not(aligned_vmem_mock)))]
    {
        let page = crate::try_page_size().ok()?;
        if len == 0 || len > MAX_BYTES || addr & (page - 1) != 0 {
            return None;
        }
        let pages = len.div_ceil(page);
        // Pages are at least 4 KiB.
        let mut vec = [0u8; MAX_BYTES / crate::MIN_PAGE];
        // SAFETY: `mincore` touches no byte of the range (an unmapped one is an
        // error return) and writes `pages <= vec.len()` bytes into `vec`.
        let rc = unsafe {
            super::mincore::mincore(
                core::ptr::without_provenance_mut(addr),
                pages * page,
                vec.as_mut_ptr(),
            )
        };
        if rc != 0 {
            return None;
        }
        Some((vec[..pages].iter().filter(|&&b| b & 1 != 0).count(), pages))
    }
    #[cfg(not(all(target_os = "linux", not(miri), not(aligned_vmem_mock))))]
    {
        let _ = (addr, len, MAX_BYTES);
        None
    }
}
