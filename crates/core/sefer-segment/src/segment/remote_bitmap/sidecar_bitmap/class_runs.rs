//! `class-run-records`: the run-word half of [`ClassLeaves`] (accessors,
//! prepare and issue of fresh sub-1 KiB runs).

use super::{ClassLeaves, LEAF_GRANULES, LEAVES};
use super::{Ordering, RunWord};
#[cfg(all(feature = "internals", feature = "bench-internals"))]
use super::{FAIL_NEXT_SPILLS, FAIL_SPILL_AFTER};
use crate::alloc_core::fatal::fatal;
use crate::alloc_core::size_classes::{SizeClasses, MIN_BLOCK, SMALL_CLASS_COUNT};

impl ClassLeaves {
    /// Producer/reader view of a page's run word.
    #[inline]
    pub(crate) fn run_word(&self, page: usize) -> RunWord {
        RunWord(self.runs[page].load(Ordering::Acquire))
    }

    /// Owner view: the owner is the sole writer, so no ordering is needed.
    #[inline]
    pub(crate) fn own_run_word(&self, page: usize) -> RunWord {
        RunWord(self.runs[page].load(Ordering::Relaxed))
    }

    /// Owner-only publication, from `issue_run` and the reset.
    #[inline]
    pub(super) fn put_run_word(&self, page: usize, word: RunWord) {
        crate::ghost::ghost_assert!(
            "class-runs/codes-only-grow",
            word.0 == 0 || {
                let old = self.own_run_word(page);
                (page * LEAF_GRANULES..(page + 1) * LEAF_GRANULES)
                    .all(|g| old.code(g) == 0 || old.code(g) == word.code(g))
            },
            "run word of page {page} changed a stored class code"
        );
        self.runs[page].store(word.0, Ordering::Release);
    }

    #[inline]
    pub(super) fn stride_of(class: u8) -> usize {
        SizeClasses::block_size(usize::from(class)) / MIN_BLOCK
    }

    /// A run of one at `granule` fits a descriptor of its page.
    #[inline]
    pub(super) fn run_slot(&self, granule: usize, class: u8) -> bool {
        let (page, lo) = (granule / LEAF_GRANULES, granule % LEAF_GRANULES);
        self.own_run_word(page)
            .with_run(page, lo, lo, Self::stride_of(class), class)
            .is_some()
    }

    /// Starts of an ascending run that fall in its first page.
    #[inline]
    fn starts_in_first_page(lo: usize, stride: usize, count: usize) -> usize {
        let room = LEAF_GRANULES - 1 - lo;
        if (count - 1) * stride <= room {
            count
        } else {
            room / stride + 1
        }
    }

    /// `prepare_range` for run records: the first page takes a descriptor or
    /// its leaf. Later pages are fresh, so theirs are always free. Consumes
    /// `count` steps of the prepare fault countdown.
    #[inline]
    pub(crate) fn prepare_run(
        &self,
        start_granule: usize,
        stride_granules: usize,
        count: usize,
        class: u8,
    ) -> bool {
        if count == 0 {
            return true;
        }
        let limit = LEAVES * LEAF_GRANULES;
        if start_granule >= limit
            || stride_granules == 0
            || (count - 1)
                .checked_mul(stride_granules)
                .is_none_or(|span| span > limit - 1 - start_granule)
            || usize::from(class) >= SMALL_CLASS_COUNT
        {
            return false;
        }
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        if Self::fail_prepare_range(count) {
            return false;
        }
        // A reissued start keeps its record.
        if count == 1 && self.encoded(start_granule) != 0 {
            return true;
        }
        let (page, lo) = (start_granule / LEAF_GRANULES, start_granule % LEAF_GRANULES);
        let hi =
            lo + stride_granules * (Self::starts_in_first_page(lo, stride_granules, count) - 1);
        if self
            .own_run_word(page)
            .with_run(page, lo, hi, stride_granules, class)
            .is_some()
            || self.leaf_prepared(start_granule)
        {
            return true;
        }
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        if FAIL_NEXT_SPILLS.try_with(Self::fail_next).unwrap_or(false)
            || FAIL_SPILL_AFTER
                .try_with(Self::fail_countdown)
                .unwrap_or(false)
        {
            return false;
        }
        self.promote(page)
    }

    /// Record `count` fresh bump-carved starts prepared by `prepare_run`. A
    /// third run in the first page goes to the leaf; its words stay unchanged.
    #[inline]
    pub(crate) fn issue_run(
        &self,
        start_granule: usize,
        stride_granules: usize,
        count: usize,
        class: u8,
    ) {
        if count == 0 {
            return;
        }
        let stride = stride_granules;
        let page = start_granule / LEAF_GRANULES;
        let mut lo = start_granule % LEAF_GRANULES;
        let first = Self::starts_in_first_page(lo, stride, count);
        let hi = lo + (first - 1) * stride;
        match self
            .own_run_word(page)
            .with_run(page, lo, hi, stride, class)
        {
            Some(word) => self.put_run_word(page, word),
            None => {
                let cursor = self
                    .prepared_cursor(start_granule)
                    .unwrap_or_else(|| fatal(b"leaf_classes: run issue on unprepared leaf\n"));
                self.issue_local_run(&cursor, lo, stride, first, class);
            }
        }
        let mut left = count - first;
        if left == 0 {
            return;
        }
        // `256 = q * stride + r`: a later page whose first start is `lo` holds
        // `q + 1` starts if `lo < r`, else `q`.
        let (q, r) = (LEAF_GRANULES / stride, LEAF_GRANULES % stride);
        lo = lo + first * stride - LEAF_GRANULES;
        let mut page = page + 1;
        while left != 0 {
            let in_page = (q + usize::from(lo < r)).min(left);
            debug_assert_eq!(self.own_run_word(page), RunWord(0));
            let hi = lo + (in_page - 1) * stride;
            let word = RunWord(0)
                .with_run(page, lo, hi, stride, class)
                .unwrap_or_else(|| fatal(b"leaf_classes: run start not class aligned\n"));
            self.put_run_word(page, word);
            left -= in_page;
            // Past this page only while starts remain, so no underflow.
            if left != 0 {
                lo = lo + in_page * stride - LEAF_GRANULES;
            }
            page += 1;
        }
    }

    /// Scalar issue through the run records; `None` = the leaf path codes it.
    #[inline]
    pub(super) fn issue_start(&self, granule: usize, class: u8) -> Option<bool> {
        let code = self.encoded(granule);
        if code != 0 {
            // A recorded start keeps its class; a mismatch is fatal upstream.
            return Some(code == class + 1);
        }
        if !self.run_slot(granule, class) {
            return None;
        }
        self.issue_run(granule, Self::stride_of(class), 1, class);
        Some(true)
    }
}
