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

    /// SC-6 owner half: take the notified slots one by one, re-arm and fully
    /// drain each, up to the first whose bin for `class_idx` is then not
    /// empty: the hit. The others wait, still notified, for the next miss: one
    /// call drains one useful segment, not every segment other threads freed
    /// into (task #611). `None` means that all of them were drained.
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
        let mut hit = None;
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
        if let Some(base) = hit {
            self.finalize_ingress_hit(base, class_idx);
        }
        hit
    }

    /// The hit tail of [`Self::process_ingress`] (out of line: see there).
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
