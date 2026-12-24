//! Owner-only numeric candidate enumeration and independent diagnostic census.

#[cfg(all(feature = "internals", feature = "bench-internals"))]
use super::MAX_SEGMENTS;
use super::{ActiveKindIndex, SegmentTable};
use crate::alloc_core::fatal::fatal;
#[cfg(all(feature = "internals", feature = "bench-internals"))]
use crate::alloc_core::segment_header::SegmentHeader;
use crate::alloc_core::segment_header::SegmentKind;

impl SegmentTable {
    /// Numeric enumeration only. Resolve every result with a fresh `base_at`.
    #[inline]
    pub fn next_active(&self, kind: SegmentKind, from: usize) -> Option<usize> {
        let next = ActiveKindIndex::next(self.active_kind, kind, from);
        if next.is_some_and(|i| i >= self.count() as usize) {
            fatal(b"active_kind_ops: active index entry beyond table count\n");
        }
        next
    }

    /// Whether the table holds at least one active slot of `kind`: exactly
    /// `next_active(kind, 0).is_some()`, answered from the kind's summary
    /// word without walking a leaf (P590 follow-up: the Small-miss Large
    /// probe pays one load on a heap with no Large slot).
    #[inline]
    pub fn any_active(&self, kind: SegmentKind) -> bool {
        ActiveKindIndex::any(self.active_kind, kind)
    }

    /// The mask words with an active slot of `kind`, one bit each.
    #[inline]
    pub fn active_summary(&self, kind: SegmentKind) -> u64 {
        ActiveKindIndex::summary(self.active_kind, kind)
    }

    /// The active slots of `kind` in mask word `w`.
    #[inline]
    pub fn active_word(&self, kind: SegmentKind, w: usize) -> u64 {
        ActiveKindIndex::leaf(self.active_kind, kind, w)
    }

    /// Cold test-only census; no mutation is performed.
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    #[allow(unsafe_code)]
    pub fn active_kind_census(&self) -> (usize, usize, bool) {
        let mut small = 0;
        let mut large = 0;
        let mut exact = true;
        for i in 0..MAX_SEGMENTS {
            let base = self.base_at(i);
            let (expect_small, expect_large) = if base.is_null() {
                (false, false)
            } else {
                // SAFETY: census reads only canonical bases returned by
                // `base_at` (same live-header contract as `kind_at`).
                match unsafe { SegmentHeader::kind_at(base) } {
                    SegmentKind::Small | SegmentKind::Primordial => (true, false),
                    SegmentKind::Large => (false, true),
                    SegmentKind::Unknown => fatal(b"active_kind_ops: unknown segment kind\n"),
                }
            };
            small += usize::from(expect_small);
            large += usize::from(expect_large);
            exact &=
                ActiveKindIndex::contains(self.active_kind, i, SegmentKind::Small) == expect_small;
            exact &=
                ActiveKindIndex::contains(self.active_kind, i, SegmentKind::Large) == expect_large;
        }
        let mut index_small = 0;
        let mut from = 0;
        while let Some(i) = self.next_active(SegmentKind::Small, from) {
            index_small += 1;
            from = i + 1;
        }
        let mut index_large = 0;
        from = 0;
        while let Some(i) = self.next_active(SegmentKind::Large, from) {
            index_large += 1;
            from = i + 1;
        }
        (
            small,
            large,
            exact && index_small == small && index_large == large,
        )
    }
}
