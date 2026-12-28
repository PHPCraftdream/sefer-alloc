//! B4 §11 per-class discovery cursor (docs/perf/B4_MT_COLLAPSE_DIAGNOSIS.md
//! §11): remember the segment the last discovery served each class from,
//! probe it before the next scan, and start that scan after it.

use crate::alloc_core::segment_header::{SegmentKind, FREE_LIST_NULL};

use crate::alloc_core::alloc_core::{AllocCore, CLASS_CURSOR_NONE};
#[cfg(feature = "bench-internals")]
use crate::alloc_core::state_byte::StateByte;

impl AllocCore {
    /// Is `base` a non-null small/primordial segment whose header slot id is
    /// `slot`? Validates a cursor hint before its bin is read.
    #[inline]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    fn live_small_slot_at(base: *mut u8, slot: usize) -> bool {
        !base.is_null()
            && matches!(
                // SAFETY: `base` is the live owned segment being validated
                // (owner scan context); header kind-byte read only.
                // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
                unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) },
                SegmentKind::Small | SegmentKind::Primordial
            )
            // SAFETY: `base` is the aligned base of a live registered segment with an initialized header; the caller holds the owner's read permission for the write-once `segment_id` field.
            && unsafe { crate::alloc_core::segment_header::SegmentHeader::segment_id_at(base) } as usize == slot
    }
    /// B4 §11: next scan start = cursor slot + 1, or `None` (scan from 0)
    /// when no cursor is recorded or the slot is past the high-water mark.
    #[inline]
    pub(super) fn class_cursor_scan_start(&self, class_idx: usize, n: usize) -> Option<usize> {
        let slot = self.small_class_cursor[class_idx];
        if slot == CLASS_CURSOR_NONE {
            return None;
        }
        let slot = slot as usize;
        (slot < n).then_some(slot + 1)
    }

    /// B4 §11: remember `base` as the class's cursor after a discovery hit.
    /// Skipped for `small_cur` (tried before any discovery anyway).
    #[inline]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub(super) fn record_class_cursor(&mut self, class_idx: usize, base: *mut u8) {
        if base == self.small_cur {
            return;
        }
        // Slot ids are < MAX_SEGMENTS (4096), so they always fit `u16` and
        // never collide with the `u16::MAX` sentinel.
        // SAFETY: `base` is the aligned base of a live registered segment with an initialized header; the caller holds the owner's read permission for the write-once `segment_id` field.
        let slot = unsafe { crate::alloc_core::segment_header::SegmentHeader::segment_id_at(base) }
            as usize;
        debug_assert!(slot < usize::from(CLASS_CURSOR_NONE));
        if let Ok(slot) = u16::try_from(slot) {
            self.small_class_cursor[class_idx] = slot;
        }
    }

    /// B4 §11: drop every cursor naming `slot` (release/recycle point).
    #[cfg(feature = "alloc-decommit")]
    #[inline]
    pub(in crate::alloc_core) fn invalidate_class_cursor_for_slot(&mut self, slot: usize) {
        for cursor in self.small_class_cursor.iter_mut() {
            if *cursor as usize == slot {
                *cursor = CLASS_CURSOR_NONE;
            }
        }
    }

    /// B4 §11: clear all cursors (heap (re-)claim, cold-trim directory
    /// release) so a new owner never inherits the previous owner's hints.
    #[cfg_attr(
        not(any(feature = "alloc-global", feature = "alloc-segment-directory")),
        allow(dead_code)
    )]
    #[inline]
    #[doc(hidden)]
    pub fn invalidate_all_class_cursors(&mut self) {
        self.small_class_cursor.fill(CLASS_CURSOR_NONE);
    }

    /// B4 §11 test-only: this class's cursor slot (`None` = none recorded).
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    #[doc(hidden)]
    pub fn dbg_class_cursor_slot(&self, class_idx: usize) -> Option<usize> {
        let slot = *self.small_class_cursor.get(class_idx)?;
        (slot != CLASS_CURSOR_NONE).then_some(slot as usize)
    }

    #[cfg(feature = "bench-internals")]
    #[inline]
    fn cursor_hit(&self) {
        crate::alloc_core::B4_CURSOR_HITS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
    }

    #[cfg(feature = "bench-internals")]
    #[inline]
    fn cursor_miss(&self) {
        crate::alloc_core::B4_CURSOR_MISSES.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
    }

    /// B4 §11: validate this class's cursor segment. `None` = no cursor,
    /// stale (cleared + miss), or drained bin (kept + miss — never a trusted
    /// negative; the caller runs discovery). On `Some`, the segment is
    /// unpooled and its bin is non-empty, ready for a pop/drain.
    #[inline(never)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    fn cursor_probe_base(&mut self, class_idx: usize) -> Option<*mut u8> {
        let slot = self.small_class_cursor[class_idx];
        if slot == CLASS_CURSOR_NONE {
            return None;
        }
        let slot = slot as usize;
        let base = self.table.base_at(slot);
        let stale = base == self.small_cur || !Self::live_small_slot_at(base, slot);
        if stale {
            self.small_class_cursor[class_idx] = CLASS_CURSOR_NONE;
            #[cfg(feature = "bench-internals")]
            self.cursor_miss();
            return None;
        }
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        if unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) }
            .bin_table()
            .head(class_idx)
            == FREE_LIST_NULL
        {
            // Valid segment, drained bin: keep the cursor (it still anchors the
            // scan start); the caller runs discovery.
            #[cfg(feature = "bench-internals")]
            self.cursor_miss();
            return None;
        }
        // numa-aware: a foreign-node cursor (a discovery fallback) must not
        // bypass discovery's local-node preference.
        #[cfg(feature = "numa-aware")]
        {
            // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
            let seg_node =
                unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) }.node_id_of();
            if seg_node != self.current_node_cached()
                && seg_node != crate::alloc_core::segment_header::NO_NODE_RAW
            {
                self.small_class_cursor[class_idx] = CLASS_CURSOR_NONE;
                #[cfg(feature = "bench-internals")]
                self.cursor_miss();
                return None;
            }
        }
        #[cfg(feature = "alloc-decommit")]
        self.unpool_if_present(base);
        Some(base)
    }

    /// B4 §11: probe this class's discovery-cursor segment for one free
    /// block. `Ok(None)` = fall through to discovery; `Err(())` is a
    /// class-spill OOM propagated to the caller (same as discovery's pop).
    #[inline]
    fn pop_from_class_cursor(&mut self, class_idx: usize) -> Result<Option<*mut u8>, ()> {
        // Fast path: no cursor recorded — no call into the probe. Discovery
        // always follows in `alloc_small_via_discovery`.
        if self.small_class_cursor[class_idx] == CLASS_CURSOR_NONE {
            #[cfg(feature = "bench-internals")]
            crate::alloc_core::P371_NO_CURSOR_THEN_DISCOVERY_SCALAR
                .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            return Ok(None);
        }
        let Some(base) = self.cursor_probe_base(class_idx) else {
            // Cursor-present probe miss (stale/cleared/empty bin): discovery
            // follows below.
            #[cfg(feature = "bench-internals")]
            crate::alloc_core::P371_CURSOR_MISS_THEN_DISCOVERY_SCALAR
                .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            return Ok(None);
        };
        let popped = self.pop_free(base, class_idx);
        // P371 §5.1: a scalar hit serves the alloc with NO discovery; an
        // `Ok(None)` falls into discovery; an `Err(())` propagates with NO
        // discovery call.
        #[cfg(feature = "bench-internals")]
        match &popped {
            Ok(Some(_)) => {
                self.cursor_hit();
                crate::alloc_core::P371_CURSOR_HIT_ALLOC_COMPLETED
                    .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            }
            Ok(None) => {
                self.cursor_miss();
                crate::alloc_core::P371_CURSOR_MISS_THEN_DISCOVERY_SCALAR
                    .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            }
            Err(()) => {
                self.cursor_miss();
                crate::alloc_core::P371_CURSOR_MISS_SCALAR_ERROR_PROPAGATED
                    .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            }
        }
        popped
    }

    /// B4 §11: batch-drain this class's cursor segment's bin into `out`.
    /// Same semantics as [`pop_from_class_cursor`](Self::pop_from_class_cursor);
    /// `Err(())` is a class-spill OOM propagated to the caller. The P371
    /// pending hit/miss EVENT COUNTS (u64) in `window` ACCUMULATE across MAG
    /// refill iterations ONLY (`issue_state == StateByte::MAG`; the batch-API
    /// LIVE refill arm never creates a P371 magazine event): every hit bumps
    /// `.0`, every cursor-present miss/empty drain bumps `.1` (a hit is NOT
    /// erased by a later miss), so the discovery point fetch_add's BOTH
    /// pending counts and the refill-exit `Drop` still sees hits with no
    /// later discovery.
    #[inline]
    pub(in crate::alloc_core) fn batch_drain_from_class_cursor(
        &mut self,
        class_idx: usize,
        out: &mut [*mut u8],
        issue_state: u8,
        #[cfg(feature = "bench-internals")]
        window: &mut crate::alloc_core::alloc_core::counters::P371MagCursorWindow,
    ) -> Result<usize, ()> {
        // Fast path: no cursor recorded — no call into the probe. Discovery
        // always follows in the same refill iteration.
        if self.small_class_cursor[class_idx] == CLASS_CURSOR_NONE {
            #[cfg(feature = "bench-internals")]
            if issue_state == StateByte::MAG {
                crate::alloc_core::P371_NO_CURSOR_THEN_DISCOVERY_MAGAZINE
                    .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            }
            return Ok(0);
        }
        let Some(base) = self.cursor_probe_base(class_idx) else {
            // Cursor-present probe miss; discovery follows. ACCUMULATIVE: each
            // miss is its own event; a pending hit from an earlier iteration
            // is preserved. MAG-issue_state refills ONLY — the LIVE batch-API
            // refill arm never updates the window.
            #[cfg(feature = "bench-internals")]
            if issue_state == StateByte::MAG {
                window.1 += 1;
            }
            return Ok(0);
        };
        match self.try_drain_freelist_batch(base, class_idx, out, issue_state) {
            Ok(n) => {
                #[cfg(feature = "bench-internals")]
                {
                    // B4: the probe outcome is counted for ALL callers.
                    if n != 0 {
                        self.cursor_hit();
                    } else {
                        self.cursor_miss();
                    }
                    // P371: hit (bin served) or miss (empty drain → discovery);
                    // each event accumulates, neither clears the other. MAG-
                    // issue_state refills ONLY — the LIVE batch-API refill arm
                    // never updates the window.
                    if issue_state == StateByte::MAG {
                        if n != 0 {
                            window.0 += 1;
                        } else {
                            window.1 += 1;
                        }
                    }
                }
                Ok(n)
            }
            Err(()) => {
                #[cfg(feature = "bench-internals")]
                {
                    // B4: counted for ALL callers.
                    self.cursor_miss();
                    // P371: short refill — `return filled` upstream, NO scan.
                    // MAG-issue_state refills ONLY: clears the pending MISS
                    // events; pending HIT events stay so the refill-exit Drop
                    // still counts hit_refill_completed (no discovery
                    // followed). The LIVE batch-API refill arm never updates
                    // the window.
                    if issue_state == StateByte::MAG {
                        crate::alloc_core::P371_CURSOR_MISS_SHORT_REFILL
                            .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
                        window.1 = 0;
                    }
                }
                Err(())
            }
        }
    }

    /// B4 §11: shared "cursor probe → discovery → pop" step of the small
    /// scalar path. `Ok(Some(ptr))` = block served; `Ok(None)` = nothing
    /// found, caller carves; `Err(())` = class-spill OOM, caller returns null.
    pub(in crate::alloc_core) fn alloc_small_via_discovery(
        &mut self,
        class_idx: usize,
    ) -> Result<Option<*mut u8>, ()> {
        // Task #704: the scalar small path's per-allocation discovery entry —
        // open the shared one-segment ingress-sweep budget here, once (the
        // refill batch path opens its own in `refill_class_bump_impl`).
        #[cfg(feature = "bounded-ingress-sweep")]
        self.reset_ingress_sweep_budget();
        if let Some(ptr) = self.pop_from_class_cursor(class_idx)? {
            return Ok(Some(ptr));
        }
        let Some(seg) = self.find_segment_with_free(class_idx) else {
            return Ok(None);
        };
        match self.pop_free(seg, class_idx) {
            Ok(Some(ptr)) => Ok(Some(ptr)),
            Ok(None) => Ok(None),
            Err(()) => Err(()),
        }
    }
}
