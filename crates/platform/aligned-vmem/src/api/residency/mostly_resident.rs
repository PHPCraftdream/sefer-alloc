//! `mostly_resident` — whether at least half of a range is resident.

/// Whether at least half of the base pages of `[addr, addr + len)` are
/// resident; `None` as for [`resident_pages`](crate::resident_pages).
///
/// On 64-bit Windows a range of more than 128 pages is first asked about in one
/// call for 128 pages spread over it: below a quarter of them resident, the
/// answer is `false`. Otherwise every page is counted, so `true` is always
/// exact. Elsewhere every page is counted.
#[must_use]
pub fn mostly_resident(addr: usize, len: usize) -> Option<bool> {
    #[cfg(all(
        windows,
        target_pointer_width = "64",
        not(miri),
        not(aligned_vmem_mock)
    ))]
    {
        use super::resident_pages::{resident_among, BATCH, MAX_BYTES};
        let page = crate::try_page_size().ok()?;
        if len == 0 || len > MAX_BYTES || addr & (page - 1) != 0 {
            return None;
        }
        addr.checked_add(len)?;
        let pages = len.div_ceil(page);
        if pages > BATCH {
            let stride = pages / BATCH;
            // `i % stride` shifts the phase: a regular pattern is not missed.
            let probe = resident_among(BATCH, |i| addr + (i * pages / BATCH + i % stride) * page)?;
            if probe * 4 < BATCH {
                return Some(false);
            }
        }
    }
    let (resident, pages) = super::resident_pages::resident_pages(addr, len)?;
    Some(resident * 2 >= pages)
}
