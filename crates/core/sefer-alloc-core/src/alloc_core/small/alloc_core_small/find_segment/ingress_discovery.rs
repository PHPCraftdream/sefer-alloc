//! SC-6 A-exact owner half of the remote-free ingress (P23): this heap's
//! notification cell, taking notified slots, re-arming and fully draining
//! them. Discovery (`scan.rs`) trusts a negative answer of an armed heap.

#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    not(feature = "numa-aware"),
    feature = "alloc-decommit"
))]
use super::super::sidecar_drain_outcome::SidecarDrainOutcome;
#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    not(feature = "numa-aware")
))]
use super::scan::DirectoryCandidateContext;
use crate::alloc_core::alloc_core::AllocCore;
#[cfg(all(
    feature = "bounded-ingress-sweep",
    feature = "alloc-global",
    feature = "alloc-xthread",
    not(feature = "numa-aware")
))]
use crate::alloc_core::alloc_core::{
    DrainEnd, IngressSweepCursor, U31NoPendingObserver, INGRESS_SLICE_WORDS,
};
#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    not(feature = "numa-aware")
))]
#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    not(feature = "numa-aware")
))]
use crate::alloc_core::segment_header::{SegmentKind, FREE_LIST_NULL};
#[cfg(all(
    feature = "bounded-ingress-sweep",
    feature = "alloc-global",
    feature = "alloc-xthread",
    not(feature = "numa-aware")
))]
use sefer_segment::segment::segment_layout::SIDECAR_WORD_BYTES;
#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    not(feature = "numa-aware")
))]
#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    not(feature = "numa-aware")
))]
use sefer_segment::segment_route::{HeapIngress, Taken, INGRESS_CELLS, INGRESS_WORDS};

// The ingress cell geometry matches the table and the registry it serves.
#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    not(feature = "numa-aware")
))]
const _: () = {
    assert!(crate::alloc_core::segment_table::MAX_SEGMENTS == 64 * INGRESS_WORDS);
    assert!(crate::alloc_core::segment_header::MAX_HEAPS == INGRESS_CELLS);
};

impl AllocCore {
    /// SC-6 A-exact: this heap's ingress cell (routed registry heaps only).
    #[cfg(all(
        feature = "alloc-global",
        feature = "alloc-xthread",
        not(feature = "numa-aware")
    ))]
    #[inline]
    pub(super) fn ingress(&self) -> Option<&'static HeapIngress> {
        self.table.route_owner().and_then(HeapIngress::of)
    }

    /// SC-6: whether a negative discovery answer is trusted (armed heap), so
    /// the OOM rescue must run even without a materialised directory.
    #[cfg(all(
        feature = "alloc-global",
        feature = "alloc-xthread",
        not(feature = "numa-aware")
    ))]
    #[cfg_attr(
        any(feature = "numa-aware", not(feature = "alloc-segment-directory")),
        allow(dead_code)
    )]
    #[inline]
    pub(crate) fn ingress_armed(&self) -> bool {
        self.ingress().is_some()
    }
    #[cfg(not(all(
        feature = "alloc-global",
        feature = "alloc-xthread",
        not(feature = "numa-aware")
    )))]
    #[cfg_attr(
        any(feature = "numa-aware", not(feature = "alloc-segment-directory")),
        allow(dead_code)
    )]
    #[inline]
    pub(crate) fn ingress_armed(&self) -> bool {
        false
    }

    /// Task #704 (opt-in `bounded-ingress-sweep`): give THIS allocation a
    /// fresh sweep budget of one notified segment. Called at every
    /// ALLOCATION entry — the scalar small path
    /// (`alloc_small_via_discovery`) and the batch refill
    /// (`refill_class_bump_impl`, whose loop can reach discovery several
    /// times) — so no stale ("ghost") spent flag written by an earlier
    /// allocation can suppress this allocation's sweep, while the discovery
    /// sites WITHIN the allocation share the one budget (see
    /// [`Self::process_ingress`]). There is no retry machinery: the one
    /// ordinary budget is this allocation's own, and the forced OOM rescue
    /// never reopens it — it is exhaustive and never consults the ingress.
    #[cfg(feature = "bounded-ingress-sweep")]
    #[inline]
    pub(crate) fn reset_ingress_sweep_budget(&mut self) {
        #[cfg(not(feature = "numa-aware"))]
        {
            self.ingress_sweep_spent = false;
        }
    }

    /// SC-6 owner half: take the notified slots one by one, re-arm and fully
    /// drain each, up to the first whose bin for `class_idx` is then not
    /// empty: the hit. The others wait, still notified, for the next miss: one
    /// call drains one useful segment, not every segment other threads freed
    /// into (task #611). `None` means that all of them were drained.
    ///
    /// Task #704 (opt-in `bounded-ingress-sweep`): the sweep is further
    /// bounded to ONE notified segment per Small allocation — a budget shared
    /// by every discovery site of that allocation, spent even when the drain
    /// misses (the caller's later sites then answer `None` without touching
    /// the cell; the untouched notifications wait for the next allocation).
    /// The OOM rescue path never enters here (its `ingress` is `None`), and
    /// the teardown sweep is a different, exhaustive primitive: both stay
    /// unchanged with the feature on.
    ///
    /// P590: `#[inline]` so `take`'s nothing-notified exit (one load and a
    /// branch, inside `take` itself) costs no call frame on every negative
    /// discovery; the per-slot drain and the hit finalization stay out of
    /// line.
    #[cfg(all(
        feature = "alloc-global",
        feature = "alloc-xthread",
        not(feature = "numa-aware")
    ))]
    #[inline]
    pub(super) fn process_ingress(
        &mut self,
        class_idx: usize,
        ingress: &'static HeapIngress,
    ) -> Option<*mut u8> {
        // Task #704: this allocation's budget of one notified segment is
        // shared across the discovery sites; a spent budget ends the sweep
        // before the cell is touched at all (nothing is taken, re-armed or
        // drained here — the notifications keep waiting).
        #[cfg(feature = "bounded-ingress-sweep")]
        if self.ingress_sweep_spent {
            return None;
        }
        // Task #704 slicing: an in-flight sweep resumes WITHOUT taking from
        // the cell, so a producer's re-notify survives until the sweep
        // completes and the segment is re-drained from word 0.
        #[cfg(all(
            feature = "bounded-ingress-sweep",
            feature = "alloc-global",
            feature = "alloc-xthread",
            not(feature = "numa-aware")
        ))]
        if let Some(slot) = self.take_valid_ingress_resume() {
            self.ingress_sweep_spent = true;
            let hit = self.sweep_slot_slice(slot, class_idx);
            if let Some(base) = hit {
                self.finalize_ingress_hit(base, class_idx);
            }
            return hit;
        }
        #[cfg(all(
            feature = "bounded-ingress-sweep",
            feature = "alloc-global",
            feature = "alloc-xthread",
            not(feature = "numa-aware")
        ))]
        let rotation_start = self
            .ingress_sweep_resume
            .map(|cursor| cursor.slot() % (self.table.count() as usize).max(1));
        #[cfg(all(
            feature = "bounded-ingress-sweep",
            feature = "alloc-global",
            feature = "alloc-xthread",
            not(feature = "numa-aware")
        ))]
        if rotation_start.is_some() {
            self.ingress_sweep_resume = None;
        }
        #[cfg(not(feature = "bounded-ingress-sweep"))]
        let mut hit = None;
        #[cfg(not(feature = "bounded-ingress-sweep"))]
        ingress.take(|i| {
            // The Large drain takes its own notifications.
            if self.table.active_word(SegmentKind::Large, i / 64) >> (i % 64) & 1 != 0 {
                // #669: bench-only per-heap diagnostic (owner-private field).
                #[cfg(all(feature = "bench-internals", feature = "internals"))]
                if !self.diag_counted_keep {
                    self.diag_counted_keep = true;
                    self.diag_ingress_keep += 1;
                }
                return Taken::Keep;
            }
            #[cfg(all(feature = "bench-internals", not(feature = "numa-aware")))]
            crate::alloc_core::INGRESS_SLOTS_PROCESSED
                .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            hit = self.drain_notified_slot(i, class_idx);
            if hit.is_some() {
                #[cfg(all(feature = "bench-internals", not(feature = "numa-aware")))]
                crate::alloc_core::INGRESS_SWEEP_HITS
                    .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
                Taken::Stop
            } else {
                Taken::Next
            }
        });
        #[cfg(feature = "bounded-ingress-sweep")]
        let hit = {
            let mut hit = None;
            let selected = core::cell::Cell::new(false);
            let mut take_from = |wrap: bool| {
                ingress.take(|i| {
                    if let Some(start) = rotation_start {
                        if (!wrap && i < start) || (wrap && i >= start) {
                            return Taken::Keep;
                        }
                    }
                    if self.table.active_word(SegmentKind::Large, i / 64) >> (i % 64) & 1 != 0 {
                        #[cfg(all(feature = "bench-internals", feature = "internals"))]
                        if !self.diag_counted_keep {
                            self.diag_counted_keep = true;
                            self.diag_ingress_keep += 1;
                        }
                        return Taken::Keep;
                    }
                    selected.set(true);
                    self.ingress_sweep_resume =
                        Some(IngressSweepCursor::new(i.saturating_add(1), 0));
                    self.ingress_sweep_spent = true;
                    hit = self.sweep_slot_slice(i, class_idx);
                    Taken::Stop
                });
            };
            take_from(false);
            if !selected.get() && rotation_start.is_some_and(|start| start != 0) {
                take_from(true);
            }
            if !selected.get() {
                if let Some(start) = rotation_start {
                    self.ingress_sweep_resume = Some(IngressSweepCursor::new(start, 0));
                }
            }
            hit
        };
        if let Some(base) = hit {
            self.finalize_ingress_hit(base, class_idx);
        }
        hit
    }

    /// Task #704 slicing: the resume slot when the cursor still names a live
    /// Small/Primordial table entry; cleared otherwise.
    #[cfg(all(
        feature = "bounded-ingress-sweep",
        feature = "alloc-global",
        feature = "alloc-xthread",
        not(feature = "numa-aware")
    ))]
    #[inline]
    fn take_valid_ingress_resume(&mut self) -> Option<usize> {
        let cursor = self.ingress_sweep_resume?;
        if cursor.next_word() == 0 {
            return None;
        }
        let slot = cursor.slot();
        let valid = slot < self.table.count() as usize && {
            let base = self.table.base_at(slot);
            // SAFETY: canonical registered root; header stays mapped and live (`SegmentHeader::kind_at` # Safety).
            #[allow(unsafe_code)]
            let kind_ok = !base.is_null()
                && matches!(
                    unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) },
                    SegmentKind::Small | SegmentKind::Primordial
                );
            kind_ok
        };
        if valid {
            Some(slot)
        } else {
            // The segment is gone: keep the rotation, start at the next slot.
            self.ingress_sweep_resume = Some(IngressSweepCursor::new(slot + 1, 0));
            None
        }
    }

    #[cfg(all(
        feature = "bounded-ingress-sweep",
        feature = "alloc-global",
        feature = "alloc-xthread",
        not(feature = "numa-aware")
    ))]
    #[inline]
    fn arm_if_fresh(&mut self, slot: usize, base: *mut u8) {
        let is_resume = self
            .ingress_sweep_resume
            .is_some_and(|cursor| cursor.next_word() != 0 && cursor.slot() == slot);
        if !is_resume && !base.is_null() {
            self.table.arm_small_route(slot, base);
        }
    }

    /// Task #704 slicing: sweep at most `INGRESS_SLICE_WORDS` sidecar words of
    /// segment `i` (a word span, so the touched sidecar pages are bounded
    /// too), resuming the stored cursor when it names this entry. Every slice
    /// — fresh or resumed — counts one `INGRESS_SLOTS_PROCESSED`; a hit counts
    /// one `INGRESS_SWEEP_HITS`. The route is armed once, before
    /// the first slice (same fence contract as the full drain), the cell is never taken while a cursor is
    /// in flight (a producer's re-notify survives and the completed sweep is
    /// re-drained from word 0), finalization runs only at slice boundaries,
    /// and a pooled/released segment leaves the cursor cleared.
    #[cfg(all(
        feature = "bounded-ingress-sweep",
        feature = "alloc-global",
        feature = "alloc-xthread",
        not(feature = "numa-aware")
    ))]
    #[allow(unsafe_code)]
    #[inline(never)]
    fn sweep_slot_slice(&mut self, i: usize, class_idx: usize) -> Option<*mut u8> {
        // Early returns keep the caller's cursor, so a stale slot cannot reset
        // the rotation.
        if i >= self.table.count() as usize {
            return None;
        }
        let base = self.table.base_at(i);
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        if base.is_null()
            || !matches!(
                unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) },
                SegmentKind::Small | SegmentKind::Primordial
            )
        {
            return None;
        }
        self.arm_if_fresh(i, base);
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        let high_water =
            unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) }.bump_of();
        let end_word = high_water.div_ceil(SIDECAR_WORD_BYTES);
        // Patch S: never scan below the payload's first word.
        let payload_start = Self::sidecar_payload_start_word(base).min(end_word);
        let from = match self.ingress_sweep_resume {
            Some(cursor) if cursor.slot() == i => {
                cursor.next_word().max(payload_start).min(end_word)
            }
            _ => {
                self.ingress_sweep_resume = None;
                payload_start
            }
        };
        if from >= end_word {
            self.ingress_sweep_resume = Some(IngressSweepCursor::new(
                (i + 1) % (self.table.count() as usize).max(1),
                0,
            ));
            return None;
        }
        let window_end = if from % INGRESS_SLICE_WORDS == 0 {
            (from + INGRESS_SLICE_WORDS).min(end_word)
        } else {
            // Finish the first partial window at a slice boundary so the
            // later slices of the segment stay aligned.
            ((from / INGRESS_SLICE_WORDS + 1) * INGRESS_SLICE_WORDS).min(end_word)
        };
        // The fresh path armed before even the empty-window return above.
        // The span is passed as the scan's high-water byte cap: the scan stops
        // exactly at `window_end`, no cut is dropped unconsumed.
        #[cfg(all(feature = "bench-internals", not(feature = "numa-aware")))]
        crate::alloc_core::INGRESS_SLOTS_PROCESSED
            .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
        let (changed_classes, _reclaimed) = {
            let scan = self.scan_small_route_or_fatal(
                i,
                base,
                (window_end * SIDECAR_WORD_BYTES).min(high_water),
                from,
                b"find_segment: routed scan unavailable\n",
            );
            Self::consume_small_cuts(base, scan, U31NoPendingObserver::default())
        };
        // A completed/released segment advances selection, never returns it to zero.
        #[cfg(feature = "alloc-decommit")]
        let mut sweep_done = window_end >= end_word;
        #[cfg(not(feature = "alloc-decommit"))]
        let sweep_done = window_end >= end_word;
        if changed_classes != 0 {
            match self.finish_small_drain(base, i, changed_classes) {
                DrainEnd::Live => {}
                #[cfg(feature = "alloc-decommit")]
                DrainEnd::Pooled => sweep_done = true,
                #[cfg(feature = "alloc-decommit")]
                DrainEnd::Released => {
                    self.ingress_sweep_resume = Some(IngressSweepCursor::new(
                        (i + 1) % (self.table.count() as usize).max(1),
                        0,
                    ));
                    return None;
                }
            }
        }
        // Hit check AFTER finalization, mirroring `drain_notified_slot`.
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        let hit = (unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) }
            .bin_table()
            .head(class_idx)
            != FREE_LIST_NULL)
            .then_some(base);
        #[cfg(all(feature = "bench-internals", not(feature = "numa-aware")))]
        if hit.is_some() {
            crate::alloc_core::INGRESS_SWEEP_HITS
                .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
        }
        self.ingress_sweep_resume = if sweep_done {
            Some(IngressSweepCursor::new(
                (i + 1) % (self.table.count() as usize).max(1),
                0,
            ))
        } else {
            Some(IngressSweepCursor::new(i, window_end))
        };
        hit
    }
    #[cfg(all(
        feature = "alloc-global",
        feature = "alloc-xthread",
        not(feature = "numa-aware")
    ))]
    #[inline(never)]
    fn finalize_ingress_hit(&mut self, base: *mut u8, class_idx: usize) {
        self.finalize_hit(
            base,
            class_idx,
            DirectoryCandidateContext {
                #[cfg(feature = "alloc-stats")]
                routed_scan_was_nonempty: None,
                #[cfg(feature = "alloc-segment-directory")]
                periodic_revalidation_active: false,
                #[cfg(feature = "alloc-segment-directory")]
                rescue: false,
            },
        );
    }

    #[cfg(all(
        feature = "alloc-global",
        feature = "alloc-xthread",
        not(feature = "numa-aware")
    ))]
    // Only the kind and bin head reads need unsafe: the table owns the
    // registered segment root and keeps its header mapped for both reads.
    // Task #704 slicing: under `bounded-ingress-sweep` the take path calls
    // `sweep_slot_slice` instead; this full drain stays for the default sweep.
    #[cfg_attr(feature = "bounded-ingress-sweep", allow(dead_code))]
    #[allow(unsafe_code)]
    #[inline(never)]
    fn drain_notified_slot(&mut self, i: usize, class_idx: usize) -> Option<*mut u8> {
        if i >= self.table.count() as usize {
            return None;
        }
        let base = self.table.base_at(i);
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        if base.is_null()
            || !matches!(
                unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) },
                SegmentKind::Small | SegmentKind::Primordial
            )
        {
            return None;
        }
        // Arm (Release + SeqCst fence) BEFORE the full drain: a producer that
        // published before the fence is seen by the drain, one after it sees
        // ARMED and notifies again.
        self.table.arm_small_route(i, base);
        match self.drain_segment_sidecar(base) {
            #[cfg(feature = "alloc-decommit")]
            SidecarDrainOutcome::Decommitted { pooled: false } => return None,
            _ => {}
        }
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        (unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) }
            .bin_table()
            .head(class_idx)
            != FREE_LIST_NULL)
            .then_some(base)
    }
}
