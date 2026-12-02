//! Ph3a: the Small-block **issue transaction** witness.
//!
//! [`IssueTransaction`] is the type-level half of the private
//! `prepare -> commit` protocol every Small issuance path already follows:
//! a witness exists only after every fallible sidecar preparation for
//! `(segment_index, base, offset, class)` succeeded (retained promotions are
//! zero-filled copies a later retry may reuse), and only
//! [`commit`](IssueTransaction::commit) publishes the block. Between the two
//! the caller mutates freelist head, alloc bitmap, bump cursor, live credit,
//! directory bits and its output buffer — the ordering the sidecar audit
//! already found correct, now made explicit by the type system instead of by
//! convention at five call sites.
//!
//! # `IssueRun` — the batch twin (B4-R3)
//!
//! [`IssueRun`] is the run-level twin for whole-batch refills (one run = one
//! refill batch in one segment, used by `try_drain_freelist_batch` and
//! `try_carve_batch`). It hoists the per-block prepare/commit chain:
//!
//! - The fatal route guards (live slot, matching root, materialised Small
//!   sidecar) run ONCE per run, in `prepare_small_issue_run`.
//! - Preparedness is a per-LEAF property, not a per-block one: a promoted
//!   256-granule leaf stays promoted for every granule in it, and per-granule
//!   class stores overwrite, so once the leaf backing exists any granule in
//!   it can be written. Therefore the per-block prepare reduces to a
//!   same-leaf check (`RoutedIssueRun::prepare_for`) that only calls the
//!   fallible promotion on a leaf CHANGE — `Err`/rollback OOM semantics are
//!   unchanged (callers still run the whole prepare loop before ANY
//!   mutation, C6).
//! - The per-block commit reduces to one Release class store
//!   (`RoutedIssueRun::commit`); on a leaf CHANGE it re-resolves the leaf,
//!   and a NEVER-promoted leaf aborts (release-mode trap) — a skipped
//!   prepare cannot silently store, mirroring the scalar commit's
//!   abort-on-violation contract.
//! - Borrow soundness: the run borrows the table (`&'a SegmentTable` ->
//!   `&'a RouteSlots` -> the route's sidecar leaves), so the borrow checker
//!   itself excludes route removal / `&mut self` table work for the run's
//!   entire lifetime.
//!
//! The unrouted (standalone, route-less) branch preserves today's semantics
//! exactly: `prepare_for` is an unconditional tautology and `commit` a
//! documented no-op. The producer protocol and its memory orderings (leaf
//! pointer Release-publish, class byte Release store) are untouched.
//!
//! Protocol type only — ADR
//! `docs/design/2026-10-01-adr-physical-boundary-and-progress.md` §Матрица:
//! `IssueTransaction`/`IssueTicket` never become `pub unsafe`; tests observe
//! the protocol through numeric `dbg_*` observers under `bench-internals`.
//! This file is safe code: it owns no memory and dereferences no pointer; the
//! `base` it carries is an address token handed straight back to
//! [`SegmentTable`]'s own guarded accessors (stamped `segment_id` /
//! `base_at` / route-root comparison), which are what make the address sound
//! to use.

use super::segment_table_impl::SegmentTable;
use crate::segment::segment_header::SegmentHeader;

/// Witness that sidecar preparation for `(index, base, offset, class)` is
/// complete. Built only by the prepare side of the protocol —
/// `RouteSlots::prepare_small_issue` under `alloc-global`, or the standalone
/// (route-less) branch of `SegmentTable::prepare_small_issue` — and consumed
/// only by [`commit`](Self::commit).
///
/// Dropping an unconsumed witness is NOT a rollback and NOT an issue: the
/// promotions it stands for are retained by the sidecar and stay valid for a
/// later retry, which is exactly the pre-OOM state every caller's rollback
/// assertion relies on. No `Drop` impl, so a dropped witness cannot silently
/// turn an unissued block into a free one.
#[derive(Debug)]
#[doc(hidden)]
// NOTE P2.1 boundary: widened from pub(crate) to doc-hidden pub for the root allocator caller (sefer-alloc); layout/fields/semantics unchanged. Logged in .rush/p21-widening-final.csv.
pub struct IssueTransaction {
    /// Registry slot of the issuing segment (`segment_id_at(base)`).
    /// [`commit`](Self::commit) re-checks it against the segment's stamped id
    /// in debug builds; release builds leave it documentary because
    /// `SegmentTable::issue_small` re-derives and re-validates it there.
    #[cfg_attr(not(debug_assertions), allow(dead_code))]
    pub(super) index: usize,
    /// Segment base the transaction issues into.
    pub(super) base: *mut u8,
    /// Segment-relative block offset.
    pub(super) offset: u32,
    /// Size class of the block.
    pub(super) class: u8,
}

impl IssueTransaction {
    /// Witness for a routed prepare: `index`/`base`/`offset`/`class` passed
    /// `RouteSlots`' guards (live slot, matching root, materialised sidecar)
    /// and the sidecar promotion for them succeeded.
    #[cfg(feature = "alloc-global")]
    #[cfg_attr(not(debug_assertions), inline(always))]
    pub(super) fn prepared(index: usize, base: *mut u8, offset: u32, class: u8) -> Self {
        Self {
            index,
            base,
            offset,
            class,
        }
    }

    /// Witness for a standalone core with NO route: prepare there is a
    /// tautology and `SegmentTable::issue_small` a documented no-op, so only
    /// `base`/`offset` matter — the index is still the segment's real slot,
    /// because a lying one would make `commit`'s witness re-check fire.
    #[cfg_attr(not(debug_assertions), inline(always))]
    #[allow(unsafe_code)] // R25-1: scoped unsafe block, owner-issue contract.
    pub(super) fn unrouted(base: *mut u8, offset: u32) -> Self {
        Self {
            // SAFETY: `base` is the aligned base of a live segment with an
            // initialized header (owner-side issue path, pre-table mutation).
            index: unsafe { SegmentHeader::segment_id_at(base) } as usize,
            base,
            offset,
            class: u8::MAX,
        }
    }

    /// NOTE P2.1 boundary: widened from `pub(crate)` to doc-hidden `pub` for the
    /// root allocator caller (`sefer-alloc`); the abort-on-violation contract is
    /// unchanged. Logged in .rush/p21-widening-final.csv.
    /// Publish the prepared block. Abort-on-violation is preserved verbatim
    /// from the inline call this replaces: a route root that differs from
    /// `base`, a missing `prepared(offset, class)` bit, or a failed
    /// `issue_small` each abort — a commit cannot silently half-issue.
    ///
    /// # Safety
    /// The witness carries only an address token: nothing ties it to `table`
    /// or to the lifetime of the mapping. The caller guarantees that `table` is
    /// the table whose `prepare_small_issue` produced this witness, that the
    /// segment behind the witness `base` is still mapped and registered in that
    /// table when this call runs, and that nothing between prepare and commit
    /// unregistered or released it.
    #[allow(unsafe_code)]
    #[cfg_attr(not(debug_assertions), inline(always))]
    #[doc(hidden)]
    pub unsafe fn commit(self, table: &SegmentTable) {
        #[cfg(debug_assertions)]
        debug_assert_eq!(
            self.index,
            // SAFETY: the witness base is a live registered segment with an
            // initialized header (debug witness re-check).
            unsafe { SegmentHeader::segment_id_at(self.base) } as usize,
            "commit: witness index must still be its segment's stamped id",
        );
        // SAFETY: forwarded from this method's contract: `table` issued the witness and the segment is still mapped and registered in it.
        unsafe { table.issue_small(self.base, self.offset, usize::from(self.class)) };
    }
}

/// Run-level twin of [`IssueTransaction`] for whole-batch refills: see the
/// module docs for the soundness argument behind the per-run / per-leaf
/// hoist. Built only by `SegmentTable::prepare_small_issue_run`; consumed by
/// [`prepare_for`](Self::prepare_for) / [`commit`](Self::commit).
#[doc(hidden)]
// NOTE P2.1 boundary: widened from pub(crate) to doc-hidden pub for the root allocator caller (sefer-alloc); layout/fields/semantics unchanged. Logged in .rush/p21-widening-final.csv.
pub struct IssueRun<'a> {
    /// Registry slot of the issuing segment (`segment_id_at(base)`);
    /// debug-only witness, same contract as `IssueTransaction::index`.
    #[cfg_attr(not(debug_assertions), allow(dead_code))]
    index: usize,
    /// Segment base the run issues into (debug witness address token).
    #[cfg_attr(not(debug_assertions), allow(dead_code))]
    base: *mut u8,
    /// Routed half; `None` for a standalone core with NO route, where the
    /// per-block protocol is a tautology (see `IssueTransaction::unrouted`).
    #[cfg(feature = "alloc-global")]
    routed: Option<super::route_slots::RoutedIssueRun<'a>>,
    /// Ties `'a` to the table borrow when the routed half is compiled out.
    _table: core::marker::PhantomData<&'a ()>,
}

impl<'a> IssueRun<'a> {
    /// Run for a routed refill batch: `index`/`base` passed the fatal route
    /// guards once in `RouteSlots::prepare_small_issue_run`.
    #[cfg(feature = "alloc-global")]
    #[cfg_attr(not(debug_assertions), inline(always))]
    pub(super) fn routed(
        index: usize,
        base: *mut u8,
        inner: super::route_slots::RoutedIssueRun<'a>,
    ) -> Self {
        Self {
            index,
            base,
            routed: Some(inner),
            _table: core::marker::PhantomData,
        }
    }

    /// Run for a standalone core with NO route: per-block prepare is a
    /// tautology and commit a documented no-op; the index is still the
    /// segment's real slot (see `IssueTransaction::unrouted`).
    #[cfg_attr(not(debug_assertions), inline(always))]
    #[allow(unsafe_code)] // R25-1: scoped unsafe block, owner-issue contract.
    pub(super) fn unrouted(base: *mut u8) -> Self {
        Self {
            // SAFETY: `base` is the aligned base of a live segment with an
            // initialized header (owner-side issue path, pre-table mutation).
            index: unsafe { SegmentHeader::segment_id_at(base) } as usize,
            base,
            #[cfg(feature = "alloc-global")]
            routed: None,
            _table: core::marker::PhantomData,
        }
    }

    /// Per-block prepare for runs whose blocks each fill a whole leaf: the
    /// leaf-change promotion; `false` is the spill OOM. Unrouted: `true`.
    #[cfg_attr(not(debug_assertions), inline(always))]
    #[doc(hidden)]
    pub fn prepare_for(&mut self, offset: u32) -> bool {
        #[cfg(feature = "alloc-global")]
        if let Some(inner) = &mut self.routed {
            return inner.prepare_for(offset);
        }
        let _ = offset;
        true
    }

    /// Prepare every distinct start leaf before any commit-side mutation.
    #[cfg_attr(not(debug_assertions), inline(always))]
    #[doc(hidden)]
    pub fn prepare_range(&mut self, start: u32, stride: u32, count: usize) -> bool {
        // A block that fills a whole leaf gains nothing from grouping.
        if stride as usize >= 256 * crate::alloc_core::size_classes::MIN_BLOCK {
            let mut off = start;
            for _ in 0..count {
                if !self.prepare_for(off) {
                    return false;
                }
                off += stride;
            }
            return true;
        }
        #[cfg(feature = "alloc-global")]
        if let Some(inner) = &mut self.routed {
            return inner.prepare_range(start, stride, count);
        }
        let _ = (start, stride, count);
        true
    }

    /// Select an already-prepared leaf at a grouped-issue boundary.
    #[cfg_attr(not(debug_assertions), inline(always))]
    #[doc(hidden)]
    pub fn select_leaf(&mut self, offset: u32) {
        #[cfg(feature = "alloc-global")]
        if let Some(inner) = &mut self.routed {
            inner.select_leaf(offset);
        }
        #[cfg(not(feature = "alloc-global"))]
        let _ = offset;
    }

    /// # Safety
    /// `granule_in_leaf` is in the leaf selected for the current group.
    ///
    /// Freshness: this is only for FRESH monotonic bump-carved starts — starts
    /// produced by the sequential bump carve (`try_carve_batch`) that have never
    /// been issued at those offsets before. It must NOT be used for free-list or
    /// otherwise reissued (nonmonotonic) starts: a reissued start may carry a
    /// same-offset stale tile record, and this leaf-local half does not clear
    /// one. A free-list/nonmonotonic reissue must use the scalar guarded
    /// `issue` or the per-block guarded `issue_in`, which clear a same-start
    /// stale tile record.
    #[allow(unsafe_code)]
    #[cfg_attr(not(debug_assertions), inline(always))]
    #[doc(hidden)]
    pub unsafe fn commit_leaf_local(&mut self, granule_in_leaf: usize) {
        #[cfg(feature = "alloc-global")]
        if let Some(inner) = &mut self.routed {
            // SAFETY: forwarded from this method's caller.
            unsafe { inner.commit_leaf_local(granule_in_leaf) };
        }
        #[cfg(not(feature = "alloc-global"))]
        let _ = granule_in_leaf;
    }

    /// Per-block issue for runs whose blocks each fill a whole leaf: one
    /// [`commit`](Self::commit) per block in ascending order; MAG slots fill
    /// in reverse.
    ///
    /// # Safety
    /// `base` must be the live segment base owned by this run; `start` and
    /// `stride` must describe aligned block starts wholly within that segment,
    /// each in a leaf this run prepared. `slots` must contain one writable
    /// pointer slot per block, and the caller must own those blocks.
    #[allow(unsafe_code)]
    #[cfg_attr(not(debug_assertions), inline(always))]
    #[doc(hidden)]
    pub unsafe fn issue_per_block(
        &mut self,
        base: *mut u8,
        start: u32,
        stride: u32,
        slots: &mut [*mut u8],
        reverse_slots: bool,
    ) {
        let mut off = start as usize;
        let mut one = |slot: &mut *mut u8| {
            *slot = crate::support::node::Node::deref(base, off);
            self.commit(off as u32);
            off += stride as usize;
        };
        if reverse_slots {
            slots.iter_mut().rev().for_each(&mut one);
        } else {
            slots.iter_mut().for_each(&mut one);
        }
    }

    /// Issue one selected leaf group and write its block pointers to `slots`.
    ///
    /// # Safety
    /// `base` must be the live segment base owned by this run; `start_offset`
    /// and `stride` must describe aligned block starts wholly within that
    /// segment and within the currently selected, prepared leaf. `slots` must
    /// contain one writable pointer slot per block. The caller must retain
    /// exclusive ownership of those blocks and the selected leaf for the call.
    ///
    /// Freshness: ALL starts in the supplied group must be fresh monotonic
    /// bump-carved starts (within the selected prepared leaf) that have never
    /// been issued at those offsets before; callers must not route a
    /// prior-issued free-list node through this grouped path. A reissued
    /// (free-list/nonmonotonic) start can carry a same-offset stale tile record
    /// which this grouped path does not clear; such reissues must use the
    /// scalar guarded `issue` or the per-block guarded `issue_in`, which clear
    /// a same-start stale tile record.
    #[allow(unsafe_code)]
    #[cfg_attr(not(debug_assertions), inline(always))]
    #[doc(hidden)]
    pub unsafe fn issue_leaf_group(
        &mut self,
        base: *mut u8,
        start_offset: u32,
        stride: u32,
        slots: &mut [*mut u8],
        reverse_slots: bool,
    ) {
        #[cfg(feature = "alloc-global")]
        if let Some(inner) = &mut self.routed {
            // SAFETY: forwarded from this method's caller.
            unsafe { inner.issue_leaf_group(base, start_offset, stride, slots, reverse_slots) };
            return;
        }
        let mut offset = start_offset as usize;
        if reverse_slots {
            for slot in slots.iter_mut().rev() {
                *slot = crate::support::node::Node::deref(base, offset);
                offset += stride as usize;
            }
        } else {
            for slot in slots.iter_mut() {
                *slot = crate::support::node::Node::deref(base, offset);
                offset += stride as usize;
            }
        }
    }

    /// NOTE P2.1 boundary: widened doc-hidden `pub` for the root allocator
    /// caller; debug-witness contract unchanged. .rush/p21-widening-final.csv.
    /// Debug witness for drain (G1-K1): the block at `offset` already holds
    /// this run's class code. Unrouted: no codes exist, always `true`.
    #[cfg(debug_assertions)]
    #[doc(hidden)]
    pub fn code_present(&self, offset: u32) -> bool {
        #[cfg(feature = "alloc-global")]
        if let Some(inner) = &self.routed {
            return inner.code_present(offset);
        }
        let _ = offset;
        true
    }

    /// NOTE P2.1 boundary: widened doc-hidden `pub` for the root allocator
    /// caller; Release-store contract unchanged. .rush/p21-widening-final.csv.
    /// Infallible per-block half: one Release class store on the routed path,
    /// a documented no-op unrouted.
    #[allow(unsafe_code)]
    #[cfg_attr(not(debug_assertions), inline(always))]
    #[doc(hidden)]
    pub fn commit(&mut self, offset: u32) {
        #[cfg(debug_assertions)]
        debug_assert_eq!(
            self.index,
            // SAFETY: the witness base is a live registered segment with an
            // initialized header (debug witness re-check).
            unsafe { SegmentHeader::segment_id_at(self.base) } as usize,
            "batch commit: run index must still be its segment's stamped id",
        );
        #[cfg(feature = "alloc-global")]
        if let Some(inner) = &mut self.routed {
            inner.commit(offset);
        }
        #[cfg(not(feature = "alloc-global"))]
        let _ = offset;
    }
}
