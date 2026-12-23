//! `class-run-records`: the run-word half of [`ClassLeaves`] (accessors,
//! prepare and issue of fresh sub-1 KiB runs, copy into leaf bytes).

use super::{ClassLeaves, LEAF_GRANULES, LEAVES};
use super::{Ordering, RunWord};
#[cfg(all(feature = "internals", feature = "bench-internals"))]
use super::{FAIL_NEXT_SPILLS, FAIL_SPILL_AFTER};
use crate::alloc_core::fatal::fatal;
use crate::alloc_core::size_classes::{SizeClasses, MIN_BLOCK, SMALL_CLASS_COUNT};

/// The notified drain of a segment that first copies its run records.
const FOREIGN_DRAINS_BEFORE_COPY: usize = 8;
/// Payload bytes of one run word and one leaf.
const PAGE_BYTES: usize = LEAF_GRANULES * MIN_BLOCK;

#[cfg(all(feature = "internals", feature = "bench-internals"))]
std::thread_local! {
    /// (segments copied, records copied) by this thread.
    static LEAF_COPIES: core::cell::Cell<(usize, usize)> =
        const { core::cell::Cell::new((0, 0)) };
}

impl ClassLeaves {
    /// Owner-only, once per notified drain and before it, with the segment's
    /// bump. From the 8th call, writes the leaf byte of every run-recorded
    /// start below `bump`; the drain's scan then skips the run words.
    ///
    /// Run words are only read here, never changed or cleared. A concurrent
    /// producer (`misuse-checks`, debug) probes the run word first, so it
    /// accepts a recorded start whether or not it sees the new leaf byte, and
    /// the byte equals the word's code, so no address changes its answer. The
    /// owner reads these bytes in program order. A refused leaf leaves the
    /// mark, so the scan keeps probing run words; a later call rewrites.
    #[inline(never)]
    pub(crate) fn note_foreign_drain(&self, bump: usize) {
        let seen = self.foreign_drains.load(Ordering::Relaxed);
        if seen < FOREIGN_DRAINS_BEFORE_COPY {
            self.foreign_drains.store(seen + 1, Ordering::Relaxed);
            if seen + 1 < FOREIGN_DRAINS_BEFORE_COPY {
                return;
            }
        }
        let from = self.leaf_coded_to();
        if bump <= from {
            return;
        }
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        let mut records = 0;
        // The mark's page again: its newest run may have continued.
        for page in from / PAGE_BYTES..bump.div_ceil(PAGE_BYTES).min(LEAVES) {
            let word = self.own_run_word(page);
            if word.0 == 0 {
                continue;
            }
            if !self.spill_leaf(page * LEAF_GRANULES) {
                return;
            }
            let cursor = self
                .prepared_cursor(page * LEAF_GRANULES)
                .unwrap_or_else(|| fatal(b"leaf_classes: run copy on unprepared leaf\n"));
            for (lo, hi, class) in word.runs() {
                let stride = Self::stride_of(class);
                let count = (hi - lo) / stride + 1;
                self.issue_local_run(&cursor, lo, stride, count, class);
                #[cfg(all(feature = "internals", feature = "bench-internals"))]
                {
                    records += (0..count)
                        .filter(|i| (page * LEAF_GRANULES + lo + i * stride) * MIN_BLOCK >= from)
                        .count();
                }
            }
        }
        self.leaf_coded_to.store(bump, Ordering::Relaxed);
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        let _ = LEAF_COPIES.try_with(|totals| {
            let (segments, copied) = totals.get();
            totals.set((segments + usize::from(from == 0), copied + records));
        });
    }

    /// Owner-only: the byte offset below which leaf bytes are complete.
    #[inline]
    pub(crate) fn leaf_coded_to(&self) -> usize {
        self.leaf_coded_to.load(Ordering::Relaxed)
    }

    /// Owner-only, from the retained reset.
    pub(super) fn forget_leaf_copy(&self) {
        self.leaf_coded_to.store(0, Ordering::Relaxed);
        self.foreign_drains.store(0, Ordering::Relaxed);
    }

    /// (segments copied, records copied) by the calling thread.
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    pub(crate) fn leaf_copy_totals() -> (usize, usize) {
        LEAF_COPIES
            .try_with(|totals| totals.get())
            .unwrap_or((0, 0))
    }

    /// The leaf of `granule`, promoted if absent; `false` = refused.
    #[inline]
    fn spill_leaf(&self, granule: usize) -> bool {
        if self.leaf_prepared(granule) {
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
        self.promote(granule / LEAF_GRANULES)
    }

    /// [`Self::encoded`] for segments not copied yet, kept out of the drain
    /// loop so that the copied path stays as without the feature.
    #[inline(never)]
    pub(crate) fn encoded_outlined(&self, granule: usize) -> u8 {
        self.encoded(granule)
    }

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

    /// `prepare_range` for run records, with every argument check. Consumes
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
        // A reissued start keeps its record.
        if count == 1 && self.encoded(start_granule) != 0 {
            #[cfg(all(feature = "internals", feature = "bench-internals"))]
            if Self::fail_prepare_range(count) {
                return false;
            }
            return true;
        }
        self.plan_run(start_granule, stride_granules, count, class)
            .is_some()
    }

    /// The fallible half for a range the caller has bounds-checked: the run
    /// word the first page will take, or 0 once its leaf is prepared instead.
    /// Later pages are fresh, so theirs are always free. `None` = refused.
    #[inline]
    pub(crate) fn plan_run(
        &self,
        start_granule: usize,
        stride_granules: usize,
        count: usize,
        class: u8,
    ) -> Option<u64> {
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        if Self::fail_prepare_range(count) {
            return None;
        }
        if let Some(word) = self.first_page_word(start_granule, stride_granules, count, class) {
            return Some(word.0);
        }
        self.spill_leaf(start_granule).then_some(0)
    }

    /// The first page's word after this run; `None` = its starts go to the
    /// leaf (also for a start the class does not divide).
    #[inline]
    fn first_page_word(
        &self,
        start_granule: usize,
        stride: usize,
        count: usize,
        class: u8,
    ) -> Option<RunWord> {
        let (page, lo) = (start_granule / LEAF_GRANULES, start_granule % LEAF_GRANULES);
        let hi = lo + stride * (Self::starts_in_first_page(lo, stride, count) - 1);
        self.own_run_word(page)
            .with_run(page, lo, hi, stride, class)
    }

    /// Record `count` fresh bump-carved starts. `word` is what `plan_run`
    /// returned for this very range, with no issue in between. A third run in
    /// the first page (word 0) goes to the leaf; its words stay unchanged.
    #[inline]
    pub(crate) fn issue_run(
        &self,
        word: u64,
        start_granule: usize,
        stride: usize,
        count: usize,
        class: u8,
    ) {
        if count == 0 {
            return;
        }
        let page = start_granule / LEAF_GRANULES;
        let mut lo = start_granule % LEAF_GRANULES;
        let first = Self::starts_in_first_page(lo, stride, count);
        if word != 0 {
            debug_assert_eq!(
                self.first_page_word(start_granule, stride, count, class),
                Some(RunWord(word))
            );
            self.put_run_word(page, RunWord(word));
        } else {
            let cursor = self
                .prepared_cursor(start_granule)
                .unwrap_or_else(|| fatal(b"leaf_classes: run issue on unprepared leaf\n"));
            self.issue_local_run(&cursor, lo, stride, first, class);
        }
        let mut left = count - first;
        if left == 0 {
            return;
        }
        // A corrupted cursor: the leaf took the first page, later pages must
        // not get descriptors. (A non-zero word already proves alignment.)
        if word == 0 && !SizeClasses::divides(usize::from(class), start_granule * MIN_BLOCK) {
            fatal(b"leaf_classes: run start not class aligned\n");
        }
        // `256 = q * stride + r`: a later page whose first start is `lo` holds
        // `q + 1` starts if `lo < r`, else `q`.
        let (q, r) = (LEAF_GRANULES / stride, LEAF_GRANULES % stride);
        lo = lo + first * stride - LEAF_GRANULES;
        let mut page = page + 1;
        while left != 0 {
            let in_page = (q + usize::from(lo < r)).min(left);
            debug_assert_eq!(self.own_run_word(page), RunWord(0));
            debug_assert!(SizeClasses::divides(
                usize::from(class),
                (page * LEAF_GRANULES + lo) * MIN_BLOCK
            ));
            self.put_run_word(
                page,
                RunWord::single(lo, lo + (in_page - 1) * stride, class),
            );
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
        let stride = Self::stride_of(class);
        let word = self.first_page_word(granule, stride, 1, class)?;
        self.issue_run(word.0, granule, stride, 1, class);
        Some(true)
    }
}
