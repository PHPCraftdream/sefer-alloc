//! `class-run-records`: up to two exact run descriptors of one 4 KiB page,
//! packed in one `u64`. A pure value: no atomics, no `unsafe`.

use crate::alloc_core::size_classes::{SizeClasses, MIN_BLOCK};

/// Granules of one page (one descriptor word covers one leaf).
const PAGE_GRANULES: usize = 256;

/// Bytes: `[code0, lo0, hi0, code1, lo1, hi1, 0, 0]`; code = class + 1, 0 = free
/// slot; lo/hi = first/last start granule of the run within its page.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(crate) struct RunWord(pub(crate) u64);

impl RunWord {
    /// Class code at segment granule `g`; 0 = no start recorded here.
    #[inline]
    pub(crate) fn code(self, g: usize) -> u8 {
        let b = self.0.to_le_bytes();
        let l = (g % PAGE_GRANULES) as u8;
        for s in [0, 3] {
            if b[s] != 0 && b[s + 1] <= l && l <= b[s + 2] {
                let start = SizeClasses::divides(usize::from(b[s] - 1), g * MIN_BLOCK);
                return if start { b[s] } else { 0 };
            }
        }
        0
    }

    /// The recorded runs as `(lo, hi, class)`.
    pub(crate) fn runs(self) -> impl Iterator<Item = (usize, usize, u8)> {
        let b = self.0.to_le_bytes();
        [0, 3]
            .into_iter()
            .filter(move |&s| b[s] != 0)
            .map(move |s| (usize::from(b[s + 1]), usize::from(b[s + 2]), b[s] - 1))
    }

    /// Word of an empty page after one run of starts `lo ..= hi`.
    #[inline]
    pub(crate) fn single(lo: usize, hi: usize, class: u8) -> Self {
        Self(u64::from_le_bytes([
            class + 1,
            lo as u8,
            hi as u8,
            0,
            0,
            0,
            0,
            0,
        ]))
    }

    /// Word after fresh starts `lo, lo + stride, ..= hi` of `page`; `None` =
    /// code them in the leaf. A stored code is never changed or removed.
    #[inline]
    pub(crate) fn with_run(
        self,
        page: usize,
        lo: usize,
        hi: usize,
        stride: usize,
        class: u8,
    ) -> Option<Self> {
        let mut b = self.0.to_le_bytes();
        let last = if b[3] != 0 { 3 } else { 0 };
        let used = b[last] != 0;
        let last_hi = usize::from(b[last + 2]);
        if (used && lo <= last_hi)
            || !SizeClasses::divides(usize::from(class), (page * PAGE_GRANULES + lo) * MIN_BLOCK)
        {
            return None;
        }
        if used && b[last] == class + 1 && lo == last_hi + stride {
            b[last + 2] = hi as u8; // the newest run continues
        } else {
            let s = if !used {
                0
            } else if last == 0 {
                3
            } else {
                return None;
            };
            b[s] = class + 1;
            b[s + 1] = lo as u8;
            b[s + 2] = hi as u8;
        }
        Some(Self(u64::from_le_bytes(b)))
    }
}
