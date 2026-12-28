//! [`AllocCore::refill_class_bump_impl`]: the refill loop of the magazine and
//! the batch API: free lists first, then discovery, then the bump carve.

#[cfg(feature = "bench-internals")]
use crate::alloc_core::alloc_core::counters::P371MagCursorWindow;
use crate::alloc_core::alloc_core::AllocCore;
use crate::alloc_core::node::NODE_SIZE;
use crate::alloc_core::size_classes::SizeClasses;
#[cfg(feature = "bench-internals")]
use crate::alloc_core::state_byte::StateByte;
#[cfg(all(
    feature = "alloc-stats",
    feature = "alloc-segment-directory",
    not(feature = "numa-aware")
))]
use sefer_segment::support::directory_counters as directory_stats;

/// Blocks carved; `Ok(0)`: no room, or the commit was refused; `Err`: the
/// sidecar could not be prepared.
pub(in crate::alloc_core) type CarveBatchResult = Result<usize, ()>;

impl AllocCore {
    // R6-T16: call sites compile only under feature-gated arms; internals
    // probes reach these directly.
    #[cfg_attr(not(feature = "internals"), allow(dead_code))]
    #[inline(always)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub(in crate::alloc_core) fn refill_class_bump_impl(
        &mut self,
        class_idx: usize,
        out: &mut [*mut u8],
        // R13-3 (task #273): `Some(mask)` accumulates a per-`out`-slot virgin
        // bitmask (bit `i` set ⟺ `out[i]` was served by a `carve_batch` run
        // on a segment whose `payload_virgin` bit read true, AND
        // `cfg!(not(miri))` — the identical predicate
        // `AllocCore::alloc_small_with_virgin` already uses). `None` from the
        // ordinary refill skips every bit-set below — one extra `is_none()` branch
        // per producer span (drain call or carve call), not per block, and
        // compiled out entirely when `virgin-zero-skip` is off (the parameter
        // does not exist in that build — see the two thin wrappers above).
        #[cfg(feature = "virgin-zero-skip")] mut virgin_out: Option<
            &mut crate::alloc_core::VirginMask,
        >,
        // S1 (B4-M): state byte committed per handed-out block (see
        // `refill_class_bump_state_internal`).
        issue_state: u8,
    ) -> usize {
        // P371: resolve the pending cursor-event classification at the refill
        // boundary. The window exists ONLY under `bench-internals`; its
        // hit/miss EVENT COUNTS ACCUMULATE across MAG refill iterations ONLY
        // (`issue_state == StateByte::MAG`; the batch-API LIVE refill arm
        // never accumulates, so its window stays empty and its Drop is a
        // no-op), and the `Drop` adds every still-pending hit to
        // `P371_CURSOR_HIT_REFILL_COMPLETED` on EVERY MAG-refill exit (return
        // filled / error / break), while pending misses are discarded.
        #[cfg(feature = "bench-internals")]
        let mut window = P371MagCursorWindow::default();
        // Task #704: one batch refill serves ONE allocation, and the loop
        // below can reach `find_segment_with_free` more than once (partial
        // batch drains). The ingress-sweep budget is per ALLOCATION, so it
        // is opened here — once, before the loop — and the loop's discovery
        // sites share it; `find_segment_with_free` itself does not reset.
        // The forced OOM rescue never reopens the budget: it is exhaustive
        // and never consults the ingress.
        #[cfg(feature = "bounded-ingress-sweep")]
        self.reset_ingress_sweep_budget();
        // B4-M (P1-2): count only magazine refills (batch-API callers pass
        // LIVE and are not counted).
        #[cfg(feature = "bench-internals")]
        if issue_state == StateByte::MAG {
            crate::alloc_core::alloc_core::S1_REFILL_EVENTS
                .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
        }
        let block_size = SizeClasses::block_size(class_idx);
        debug_assert!(block_size >= NODE_SIZE);
        let want = out.len();
        let mut filled = 0usize;
        // Once `find_segment_with_free` reports no reusable block of this
        // class, latch the miss for this refill. Own frees cannot happen
        // mid-refill; concurrent terminal publications after a candidate's
        // cut can wait for the next discovery pass. This avoids repeating
        // discovery on every carved block while preserving free-before-bump.
        let mut free_exhausted = false;
        while filled < want {
            // 1. FREE-DRAIN FIRST (order is non-negotiable — see doc). Prefer
            //    free blocks from the current segment, then from any owned
            //    segment (which also consumes terminal sidecar publications).
            //
            //    Э7 (task #161): drain the segment's freelist in ONE walk via
            //    `drain_freelist_batch` instead of one `pop_free` per block —
            //    `set_head`/`head`-read/`inc_live` are hoisted out of the
            //    per-block loop. The end-state (bitmap bits, live_count,
            //    freelist head) is byte-identical to the per-block path. Source
            //    order is UNCHANGED: current segment's freelist, then the
            //    sidecar-draining discovery scan, then bump-carve.
            //
            //    E1 (task W4): once `free_exhausted` is latched there is nothing
            //    left to reclaim for the rest of this refill (proof below), so we
            //    SKIP the per-iteration `drain_freelist_batch` re-read + subslice
            //    construction — a pure tautology after the latch — and go
            //    straight to the batched bump-carve. The head cannot become
            //    non-null mid-refill: no dealloc / reclaim / flush runs inside
            //    `refill_class_bump` after the latch, and a remote free that
            //    arrives now publishes into the route sidecar, deferred to a
            //    later drain pass. So re-draining the current segment's
            //    freelist would only ever pop 0 — safe to skip.
            if !free_exhausted {
                let n = match self.try_drain_freelist_batch(
                    self.small_cur,
                    class_idx,
                    &mut out[filled..],
                    issue_state,
                ) {
                    Ok(n) => n,
                    Err(()) => {
                        return filled;
                    }
                };
                if n != 0 {
                    filled += n;
                    continue;
                }
                // B4 §11: probe the per-class discovery cursor BEFORE the scan
                // — batch-drain the remembered segment's bin. A miss (stale or
                // empty bin) is never a trusted negative: discovery still runs
                // below (starting after the cursor's slot).
                let n = match self.batch_drain_from_class_cursor(
                    class_idx,
                    &mut out[filled..],
                    issue_state,
                    #[cfg(feature = "bench-internals")]
                    &mut window,
                ) {
                    Ok(n) => n,
                    Err(()) => {
                        return filled;
                    }
                };
                if n != 0 {
                    filled += n;
                    continue;
                }
                // `find_segment_with_free` consumes sidecar publications before
                // returning a usable base. Batch freelist drain uses that base
                // only after discovery's pool/release decision.
                // All discovery paths use the owner primitive's physical
                // free/magazine guards; no caller closure or output scan is needed.
                // P371: hit + discovery vs miss + discovery are INDEPENDENT
                // event populations; EACH pending hit/miss EVENT is tallied
                // (fetch_add of the pending count, not 1), then both clear for
                // the refill-exit Drop. MAG-issue_state refills ONLY — the
                // LIVE batch-API refill arm never creates a P371 magazine
                // event.
                #[cfg(feature = "bench-internals")]
                if issue_state == StateByte::MAG {
                    if window.0 != 0 {
                        crate::alloc_core::P371_CURSOR_HIT_FOLLOWED_BY_DISCOVERY
                            .fetch_add(window.0, core::sync::atomic::Ordering::Relaxed);
                    }
                    if window.1 != 0 {
                        crate::alloc_core::P371_CURSOR_MISS_THEN_DISCOVERY_MAGAZINE
                            .fetch_add(window.1, core::sync::atomic::Ordering::Relaxed);
                    }
                    window.0 = 0;
                    window.1 = 0;
                }
                let found_seg = self.find_segment_with_free(class_idx);
                if let Some(seg) = found_seg {
                    let n = match self.try_drain_freelist_batch(
                        seg,
                        class_idx,
                        &mut out[filled..],
                        issue_state,
                    ) {
                        Ok(n) => n,
                        Err(()) => {
                            return filled;
                        }
                    };
                    if n != 0 {
                        filled += n;
                        continue;
                    }
                }
                // Discovery found no free block in this pass: stop re-scanning
                // for this refill; later publications wait for a later pass.
                free_exhausted = true;
            }
            // 2. No free block anywhere: batched bump-carve DIRECTLY into `out`
            //    (E1, task W4). One `carve_batch` fills the whole remaining run
            //    from the current segment's bump in one shot — no BinTable
            //    round-trip, block live + bitmap-allocated, exactly the
            //    handed-out state (byte-identical to the per-block `carve_block`
            //    loop it replaces; see `carve_batch`).
            //
            // R13-3 (task #273): read the CURRENT segment's `payload_virgin`
            // bit BEFORE the carve (carve never mutates it — see
            // `AllocCore::alloc_small_with_virgin`'s doc for why reading
            // immediately before or after a successful carve on the SAME
            // segment observes the same value) and, if a `virgin_out` mask
            // was supplied, set one bit per block this `carve_batch` call
            // fills — the whole run shares ONE virgin signal (bump-monotonic
            // within a lifetime, §4.4 of both design docs: no intra-run
            // transition is possible).
            #[cfg(feature = "virgin-zero-skip")]
            let cur_virgin = virgin_out
                .is_some()
                // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
                .then(|| {
                    unsafe { crate::alloc_core::segment_header::SegmentMeta::new(self.small_cur) }
                        .payload_virgin_of()
                });
            let n = match self.try_carve_batch(
                class_idx,
                block_size,
                &mut out[filled..],
                issue_state,
            ) {
                Ok(n) => n,
                Err(()) => {
                    // Task #388 (P336): an `Err(())` here is a resource failure
                    // (sidecar/issue-run prepare — for a carve, possibly a PARTIAL
                    // prepare that must never be re-run), never a capacity miss.
                    // Task #704: one bounded forced rescue, then stop.
                    #[cfg(all(feature = "bounded-ingress-sweep", not(feature = "numa-aware")))]
                    {
                        filled =
                            self.rescue_carve_prepare_failure(class_idx, out, filled, issue_state);
                    }
                    return filled;
                }
            };
            if n != 0 {
                #[cfg(feature = "virgin-zero-skip")]
                if let (Some(mask), Some(true)) = (virgin_out.as_deref_mut(), cur_virgin) {
                    if cfg!(not(miri)) {
                        #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
                        let run_bits: u16 = ((1u32 << n) - 1) as u16;
                        // `1 <= n <= 64`: `n != 0` and `n <= out.len()`.
                        #[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
                        let run_bits = u64::MAX >> (64 - n as u32);
                        *mask |= run_bits << filled;
                    }
                }
                filled += n;
                continue;
            }
            // 3. Current segment is full: reserve a fresh one and retry the
            //    carve. If reserve fails, stop and return what we have.
            match self.reserve_small_segment() {
                Some(_) => {
                    #[cfg(feature = "virgin-zero-skip")]
                    let fresh_virgin = virgin_out
                        .is_some()
                        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
                        .then(|| {
                            unsafe {
                                crate::alloc_core::segment_header::SegmentMeta::new(self.small_cur)
                            }
                            .payload_virgin_of()
                        });
                    let n = match self.try_carve_batch(
                        class_idx,
                        block_size,
                        &mut out[filled..],
                        issue_state,
                    ) {
                        Ok(n) => n,
                        Err(()) => {
                            // Task #388 (P336): an `Err(())` here is a resource failure
                            // (sidecar/issue-run prepare — for a carve, possibly a PARTIAL
                            // prepare that must never be re-run), never a capacity miss.
                            // Task #704: one bounded forced rescue — the drain
                            // serves the pending target from a discovered
                            // segment's free list, fresh segment included.
                            #[cfg(all(
                                feature = "bounded-ingress-sweep",
                                not(feature = "numa-aware")
                            ))]
                            {
                                filled = self.rescue_carve_prepare_failure(
                                    class_idx,
                                    out,
                                    filled,
                                    issue_state,
                                );
                            }
                            return filled;
                        }
                    };
                    if n != 0 {
                        #[cfg(feature = "virgin-zero-skip")]
                        if let (Some(mask), Some(true)) = (virgin_out.as_deref_mut(), fresh_virgin)
                        {
                            if cfg!(not(miri)) {
                                #[cfg(not(all(
                                    feature = "small-lane-batch",
                                    not(feature = "hardened")
                                )))]
                                let run_bits: u16 = ((1u32 << n) - 1) as u16;
                                #[cfg(all(
                                    feature = "small-lane-batch",
                                    not(feature = "hardened")
                                ))]
                                let run_bits = u64::MAX >> (64 - n as u32);
                                *mask |= run_bits << filled;
                            }
                        }
                        filled += n;
                        continue;
                    }
                    // A fresh segment that cannot fit even one block indicates
                    // metadata corruption; stop gracefully rather than loop.
                    break;
                }
                None => {
                    // R9-8 (task #230): rescue scan before surfacing OOM to the
                    // magazine refill. Same rationale as `alloc_small`'s step-4
                    // rescue: a directory-trust miss (R8-2) may have hidden a
                    // real free block for `class_idx`, leading to a spurious
                    // carve that just OOM'd. Run ONE forced O(S) scan ignoring
                    // the directory-trust and, if it finds a segment, drain its
                    // freelist into `out` instead of stopping short. Physical
                    // metadata guards apply equally to ordinary and rescue scans.
                    #[cfg(all(feature = "alloc-segment-directory", not(feature = "numa-aware")))]
                    if !self.directory_sidecar.is_null() || self.ingress_armed() {
                        #[cfg(feature = "bench-internals")]
                        crate::alloc_core::alloc_core::counters::note_p371_forced_rescue();
                        let seg = self.find_segment_with_free_forced(class_idx);
                        if let Some(seg) = seg {
                            #[cfg(feature = "alloc-stats")]
                            directory_stats::directory_rescue_oom_avoided()
                                .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
                            let n = match self.try_drain_freelist_batch(
                                seg,
                                class_idx,
                                &mut out[filled..],
                                issue_state,
                            ) {
                                Ok(n) => n,
                                Err(()) => {
                                    return filled;
                                }
                            };
                            if n != 0 {
                                filled += n;
                                continue;
                            }
                        }
                    }
                    break;
                }
            }
        }
        filled
    }

    // ---- Task #388 (P336): tagged refill wrappers (feature-gated) ----

    /// Task #704 (`bounded-ingress-sweep`): bounded-only recovery for a carve
    /// metadata preparation failure (`try_carve_batch`'s `Err(())`): ONE
    /// forced rescue scan (budget NOT reopened, no retry loop); on a hit, one
    /// freelist drain serves the pending target into `out[filled..]`.
    #[cfg(all(feature = "bounded-ingress-sweep", not(feature = "numa-aware")))]
    fn rescue_carve_prepare_failure(
        &mut self,
        class_idx: usize,
        out: &mut [*mut u8],
        filled: usize,
        issue_state: u8,
    ) -> usize {
        if !self.directory_sidecar.is_null() || self.ingress_armed() {
            #[cfg(feature = "bench-internals")]
            crate::alloc_core::alloc_core::counters::note_p371_forced_rescue();
            if let Some(seg) = self.find_segment_with_free_forced(class_idx) {
                #[cfg(feature = "alloc-stats")]
                directory_stats::directory_rescue_oom_avoided()
                    .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
                if let Ok(n) =
                    self.try_drain_freelist_batch(seg, class_idx, &mut out[filled..], issue_state)
                {
                    return filled + n;
                }
            }
        }
        filled
    }
}
