//! `resident_pages` — how much of an address range is resident, by address.

/// Longest range one call accepts.
pub(super) const MAX_BYTES: usize = 8 * 1024 * 1024;

/// Pages per `K32QueryWorkingSetEx` call: 2 KiB of stack.
#[cfg(all(
    windows,
    target_pointer_width = "64",
    not(miri),
    not(aligned_vmem_mock)
))]
pub(super) const BATCH: usize = 128;

/// `PSAPI_WORKING_SET_EX_INFORMATION`.
#[cfg(all(
    windows,
    target_pointer_width = "64",
    not(miri),
    not(aligned_vmem_mock)
))]
#[repr(C)]
#[derive(Clone, Copy)]
struct WorkingSetEntry {
    address: *mut core::ffi::c_void,
    attributes: usize,
}

#[cfg(all(
    windows,
    target_pointer_width = "64",
    not(miri),
    not(aligned_vmem_mock)
))]
extern "system" {
    fn GetCurrentProcess() -> *mut core::ffi::c_void;
    fn K32QueryWorkingSetEx(
        process: *mut core::ffi::c_void,
        entries: *mut WorkingSetEntry,
        bytes: u32,
    ) -> i32;
}

/// How many of the pages at `at(0..n)`, `n` at most `BATCH`, are in the working
/// set: one call. The addresses are only asked about, never accessed.
#[cfg(all(
    windows,
    target_pointer_width = "64",
    not(miri),
    not(aligned_vmem_mock)
))]
pub(super) fn resident_among(n: usize, at: impl Fn(usize) -> usize) -> Option<usize> {
    let mut batch = [WorkingSetEntry {
        address: core::ptr::null_mut(),
        attributes: 0,
    }; BATCH];
    let batch = &mut batch[..n];
    for (i, entry) in batch.iter_mut().enumerate() {
        entry.address = core::ptr::without_provenance_mut(at(i));
    }
    // SAFETY: the current-process pseudo handle; `batch` holds `n` writable
    // entries; the queried pages are not accessed.
    let ok = unsafe {
        K32QueryWorkingSetEx(
            GetCurrentProcess(),
            batch.as_mut_ptr(),
            core::mem::size_of_val(batch) as u32,
        )
    };
    // Bit 0 is `Valid`: the page is in the working set.
    (ok != 0).then(|| batch.iter().filter(|e| e.attributes & 1 != 0).count())
}

/// `(resident, all)` base pages of `[addr, addr + len)`: one `mincore(2)` on
/// Linux; on 64-bit Windows `K32QueryWorkingSetEx`, one call per 128 pages
/// (at most 16). Every page is asked for.
///
/// Passive: the range is neither read nor written, so any address is sound to
/// pass. `None` for an unaligned `addr`, `len` of zero or above 8 MiB, a
/// refused query, and on other targets (Android too), miri and
/// `aligned_vmem_mock`. A swapped-out page counts as absent. A range that is
/// not mapped is `None` on Linux; on Windows its pages count as absent, as do
/// pages trimmed from the working set.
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
    #[cfg(all(
        windows,
        target_pointer_width = "64",
        not(miri),
        not(aligned_vmem_mock)
    ))]
    {
        let page = crate::try_page_size().ok()?;
        if len == 0 || len > MAX_BYTES || addr & (page - 1) != 0 {
            return None;
        }
        addr.checked_add(len)?;
        let pages = len.div_ceil(page);
        let (mut resident, mut done) = (0, 0);
        while done < pages {
            let n = (pages - done).min(BATCH);
            resident += resident_among(n, |i| addr + (done + i) * page)?;
            done += n;
        }
        Some((resident, pages))
    }
    #[cfg(not(any(
        all(target_os = "linux", not(miri), not(aligned_vmem_mock)),
        all(
            windows,
            target_pointer_width = "64",
            not(miri),
            not(aligned_vmem_mock)
        )
    )))]
    {
        let _ = (addr, len, MAX_BYTES);
        None
    }
}
