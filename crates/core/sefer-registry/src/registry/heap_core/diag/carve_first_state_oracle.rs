//! TEST-ONLY (task #406 / P419 MAG oracle) carve-first pre-op state
//! snapshot helpers, split out of `diag/queries.rs` as a pure structural
//! move (item bodies VERBATIM, no behavior change, no new `unsafe`) so
//! `queries.rs` stays under the 1000-line structure limit; the `diag`
//! directory had width for one more entry. The nested return shape, the
//! thread-local snapshot cell and the three `HeapCore` oracle methods live
//! here; callers (`alloc/carve_first.rs`, the global-alloc face) reach them
//! through the unchanged `pub` inherent-method surface.

use crate::registry::heap_core::HeapCore;

/// TEST-ONLY (P419 MAG oracle): nested return shape of
/// `HeapCore::dbg_carve_first_state_for_test` —
/// `Some(((bump, live, head, frontier), magazine_count, depot_len))`.
#[doc(hidden)]
#[cfg(all(feature = "internals", feature = "bench-internals"))]
type CarveFirstStateForTest = Option<((usize, u32, u32, usize), u16, usize)>;

/// Snapshot cell payload: `(class_idx, state)`.
#[cfg(all(feature = "internals", feature = "bench-internals"))]
type CarveFirstSnapshotForTest = Option<(usize, ((usize, u32, u32, usize), u16, usize))>;

// TEST-ONLY (P419 MAG oracle) thread-local pre-op snapshot of the most
// recent carve-first candidate refill's state, written by `HeapCore` from
// its OWNED `&mut self` at Stage-0 entry (see
// `HeapCore::dbg_record_carve_first_state_for_test`) and read back through
// the associated doc-hidden getter
// `HeapCore::dbg_take_carve_first_state_snapshot_for_test` — no `unsafe`
// anywhere on this path (no heap-pointer dereference: the owner writes from
// its own exclusive `&mut self` borrow). Stored as `(class_idx, state)` so
// a reader can associate the snapshot with exactly the candidate class; a
// class-mismatched read observes `None`.
#[cfg(all(feature = "internals", feature = "bench-internals"))]
thread_local! {
    static CARVE_FIRST_STATE_SNAPSHOT_FOR_TEST: core::cell::Cell<CarveFirstSnapshotForTest> =
        const { core::cell::Cell::new(None) };
}

impl HeapCore {
    /// TEST-ONLY (P419 MAG oracle): `dbg_r11_issue_state_for_test(class_idx)`'s `(bump, live, head, frontier)` state plus this heap's magazine count and depot length for the class.
    #[doc(hidden)]
    #[rustfmt::skip]
    #[cfg(all(feature = "alloc-global", feature = "fastbin", feature = "internals", feature = "bench-internals"))]
    #[must_use]
    pub fn dbg_carve_first_state_for_test(
        &self,
        class_idx: usize,
    ) -> CarveFirstStateForTest {
        let state = self.core.dbg_r11_issue_state_for_test(class_idx)?;
        let class = &self.tcache.classes[class_idx];
        let parked = class.parked as usize;
        #[cfg(feature = "alloc-decommit")]
        // The overflow depot exists only for the first `DEPOT_CLASSES` classes;
        // the recorder runs for every class at Stage-0 entry.
        let depot_len = self.depot.as_deref().map_or(parked, |d| {
            if class_idx < crate::registry::heap_core::state::depot::DEPOT_CLASSES {
                parked + d.ovf.len(class_idx)
            } else {
                parked
            }
        });
        #[cfg(not(feature = "alloc-decommit"))]
        let depot_len = parked;
        Some((state, class.count as u16, depot_len))
    }

    /// TEST-ONLY (P419 MAG oracle) snapshot WRITER: records this heap's
    /// pre-op carve-first state for `class_idx` into the thread-local
    /// [`CARVE_FIRST_STATE_SNAPSHOT_FOR_TEST`]. Called by the carve-first
    /// refill helpers (`alloc/carve_first.rs`) from their OWNED `&mut self`
    /// immediately at Stage-0 entry — i.e. BEFORE the candidate refill of
    /// the in-flight allocation call mutates bump/frontier/magazine/depot —
    /// so a test that reads the snapshot right after that allocation call
    /// observes exactly the candidate refill's pre-op state, associated with
    /// its class. PURE OBSERVER + thread-local write: no production logic
    /// reads the snapshot; safe (`&mut self`, no pointer dereference).
    /// Gates mirror the read-side `dbg_carve_first_state_for_test`.
    #[doc(hidden)]
    #[rustfmt::skip]
    #[cfg(all(feature = "alloc-global", feature = "fastbin", feature = "internals", feature = "bench-internals"))]
    pub fn dbg_record_carve_first_state_for_test(&mut self, class_idx: usize) {
        if let Some(state) = self.dbg_carve_first_state_for_test(class_idx) {
            CARVE_FIRST_STATE_SNAPSHOT_FOR_TEST.with(|cell| {
                cell.set(Some((class_idx, state)));
            });
        }
    }

    /// TEST-ONLY (P419 MAG oracle) snapshot GETTER (associated, doc-hidden):
    /// takes the thread-local snapshot recorded by
    /// [`HeapCore::dbg_record_carve_first_state_for_test`] and returns its
    /// state ONLY when it belongs to `class_idx` (a mismatched or absent
    /// snapshot is `None`; a match CONSUMES it so a stale pre-op state is
    /// never served twice). Safe: reads only the thread-local cell — no heap
    /// pointer, no `unsafe`. Gates mirror the read-side
    /// `dbg_carve_first_state_for_test`.
    #[doc(hidden)]
    #[rustfmt::skip]
    #[cfg(all(feature = "alloc-global", feature = "fastbin", feature = "internals", feature = "bench-internals"))]
    #[must_use]
    pub fn dbg_take_carve_first_state_snapshot_for_test(
        class_idx: usize,
    ) -> CarveFirstStateForTest {
        CARVE_FIRST_STATE_SNAPSHOT_FOR_TEST.with(|cell| {
            match cell.get() {
                Some((cls, state)) if cls == class_idx => {
                    cell.set(None);
                    Some(state)
                }
                _ => None,
            }
        })
    }

    /// Steers the advisory hot cursor of the bounded Large-ingress probe
    /// (card 302 test). The consumer clamps it (`*cursor >= end` -> 0) and
    /// advances it itself, so any value only changes which route is probed
    /// first. `usize` in, no pointers, no `unsafe`.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "fastbin"
    ))]
    #[doc(hidden)]
    #[inline]
    pub fn dbg_set_large_hot_cursor(&mut self, slot: usize) {
        self.large_hot_cursor = slot;
    }
}
