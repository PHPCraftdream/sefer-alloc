//! Batch-allocation entry points for [`HeapCore`] (mechanical split of
//! `heap_core_alloc.rs`: the `alloc_batch` family — both `cfg` variants of
//! `alloc_batch` plus `alloc_batch_large`). Pure code-movement split of the
//! same `impl HeapCore` block; no behavior changed.

#[cfg(feature = "batch-api")]
use ::core::alloc::Layout;
#[cfg(all(feature = "alloc-stats", feature = "fastbin", feature = "batch-api"))]
use ::core::sync::atomic::Ordering;

// `finish_magazine_refill` lives here for the `hot.rs` line limit and
// needs the segment-OS seam.
#[cfg(feature = "fastbin")]
use crate::alloc_core::os;

use crate::registry::heap_core::HeapCore;

impl HeapCore {
    /// R10-7 (Part 2) — **tcache-aware batch allocation**.
    ///
    /// # ⚠ EXPERIMENTAL / UNSTABLE
    ///
    /// This API has NO semver guarantees. It may change signature, behavior,
    /// or be removed entirely in any release without a major version bump,
    /// for as long as the `batch-api` feature (which requires
    /// `experimental`) remains unstable. Use at your own risk in production
    /// code.
    ///
    /// `#[doc(hidden)]` — NOT committed public API — gated behind the
    /// `batch-api` Cargo feature so it is invisible to a default `production`
    /// build and cannot land in the semver/ABI surface by accident; reachable
    /// via `SeferAlloc::alloc_batch`,
    /// which carries the same experimental marker on its own (visible)
    /// rustdoc entry (R12-12). Fills `out` with up to `out.len()` live
    /// blocks of `layout` (same validity contract as a single `alloc`),
    /// returning the count written. Zero means either `out` was empty or
    /// no slot of a non-empty request could be allocated.
    ///
    /// Design — "drain what's already warm, batch-refill only the miss":
    /// 1. classify ONCE (vs N times for N scalar `alloc` calls).
    /// 2. DRAIN the per-class magazine directly into `out` — the exact
    ///    magazine-hit fast path, looped (pop + `hardened` gen bump). Reuses
    ///    the blocks already warmed there instead of carving/refilling around
    ///    them.
    /// 3. The ordinary `refill_class_bump` fills the remainder directly into
    ///    `out`, using the same metadata-guarded discovery as scalar refill.
    ///
    /// Magazine-residency bits for the drained prefix remain SET through the
    /// remainder refill. The owner retirement primitive reads those physical
    /// bits for every class, so an in-flight output block cannot be linked back
    /// into the substrate. After refill, one bulk pass clears the prefix bits
    /// before the output is handed to the caller.
    ///
    /// Genuinely different from R8-7/R9-9's measured arm, which called the
    /// `AllocCore`-level batch primitive directly, BYPASSING the magazine
    /// entirely. This path drains the magazine first (the warm layer the scalar
    /// path uses) and only batch-refills the deficit — closer to what a real
    /// public batch API would do.
    ///
    /// Correctness vs N scalar `alloc` calls: each returned block undergoes the
    /// SAME state transition as a single `alloc` (live + bitmap-allocated,
    /// segment-owner-stamped, hardened-gen-bumped at issue). The magazine is
    /// left with `count[c]` reduced by however many were drained; the next
    /// scalar `alloc` on a now-empty magazine takes the normal
    /// `refill_magazine_slow` miss path. The pre-existing cross-thread
    /// double-free residual (the "THIRD leg" documented at
    /// `free/dealloc_own_base.rs`'s `dealloc_own_thread_with_base`) is UNCHANGED —
    /// this path reuses the exact same refill + drain primitives, introducing
    /// no new invariant.
    #[cfg(all(feature = "fastbin", feature = "batch-api"))]
    #[doc(hidden)]
    #[must_use]
    pub fn alloc_batch(&mut self, layout: Layout, out: &mut [*mut u8]) -> usize {
        use crate::alloc_core::size_classes::{SizeClasses, MIN_BLOCK};

        let want = out.len();
        if want == 0 {
            return 0;
        }
        let size = layout.size().max(MIN_BLOCK);
        let align = layout.align();
        let class = SizeClasses::class_for(size, align);

        let Some(c) = class else {
            // Large-classified (or align beyond the small range): no magazine —
            // loop the substrate. Batching does not help the dedicated-segment
            // Large path; correctness == N scalar `alloc` calls.
            return self.alloc_batch_large(out, layout);
        };

        let mut filled = 0usize;

        // ── (1) Drain the warm magazine into `out` (the magazine-hit fast
        //     path, looped): decrement count + [hardened] bump the issue
        //     generation. ────────────────────────────────────────────────────
        //
        // Keep residency bits set through the guarded refill; clear the
        // drained blocks after it completes, before issuing pointers.
        while filled < want {
            debug_assert!(self.tcache.head_in_step(c), "stale magazine head");
            #[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
            let issued = self.tcache.heads[c];
            #[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
            if issued.is_null() {
                break;
            }
            #[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
            #[allow(unused_variables)]
            let (new_cnt, _) = self.tcache.drop_top(c);
            #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
            let cnt = self.tcache.counts[c] as usize;
            #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
            if cnt == 0 {
                break;
            }
            #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
            let new_cnt = cnt - 1;
            #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
            {
                self.tcache.counts[c] = new_cnt as u8;
            }
            // R13-3 (task #273): clear the popped slot's virgin bit — same
            // "bits >= count are 0" invariant the scalar `alloc` magazine-hit
            // arm maintains, and load-bearing here: this drained block is
            // handed straight to `alloc_batch`'s caller (a plain, uninitialised
            // `*mut u8` — `alloc_batch` has no `_zeroed` variant, so the bit's
            // VALUE is irrelevant to this call's own correctness), but a LATER
            // push back into this now-vacated physical slot index must not
            // observe a stale set bit from whatever virgin block last lived here.
            #[cfg(feature = "virgin-zero-skip")]
            {
                self.tcache.classes[c].virgin_mask &=
                    !crate::registry::heap_core::state::tcache::virgin_bit(new_cnt);
            }
            #[cfg(feature = "alloc-stats")]
            if let Some(hits) = self.tcache_hits {
                hits.store(
                    hits.load(Ordering::Relaxed).wrapping_add(1),
                    Ordering::Relaxed,
                );
            }
            #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
            let issued = self.tcache.slots[c][new_cnt];
            out[filled] = issued;
            filled += 1;
        }

        // Record how many were drained from the magazine: their residency
        // bits are still SET (the deferred-clear contract step 2 + step 3
        // below rely on).
        let magazine_drained = filled;

        // Refill the remainder directly into out. The owner-side retirement
        // primitive reads the physical magazine bitmap itself, including the
        // residency bits held through this batch's in-flight output phase.
        if filled < want {
            // Same miss-only placement as `refill_magazine_slow`: bounded probe
            // first, one full rescue sweep only if the refill comes back empty.
            self.drain_large_sidecar_ingress_hot_bounded();

            let n = self.refill_with_large_rescue(|heap| {
                heap.core.refill_class_bump_internal(c, &mut out[filled..])
            });
            filled += n;
        }

        // Clear the drained prefix's physical magazine-residency bits only
        // after the metadata-guarded refill has finished, before caller issue.
        //
        // Coalescing note: per-block clear (one byte RMW per block via
        // `clear_magazine`). The drained blocks tend to cluster by segment
        // (consecutive pops from one magazine class, which was typically
        // filled by a same-segment refill), so a further word-merge
        // (accumulate masks per state-byte → one RMW per byte instead of
        // per block) is the natural follow-up — but it needs a new
        // bulk-write primitive and is more API surface than this
        // bug fix warrants. The deferred-clear design itself does not
        // regress: this loop does exactly the same number of RMWs the
        // old per-pop clear did, just batched at the end.
        for &p in &out[..magazine_drained] {
            self.clear_magazine_on_issue(p);
        }

        filled
    }

    /// R10-7 (Part 2) — non-`fastbin` fallback: no magazine to drain, so
    /// batch-allocation loops the substrate `alloc`. Correctness is identical to
    /// N scalar `alloc` calls; the only amortisation is the single
    /// classification hoist (the TLS lookup is amortised at the `SeferAlloc`
    /// wrapper, not here).
    ///
    /// Large batches delegate to `alloc_batch_large` for terminal sidecar
    /// housekeeping. Small batches use `AllocCore::alloc_with_class`, whose
    /// free-list discovery consumes routed candidate sidecars on misses.
    ///
    /// # ⚠ EXPERIMENTAL / UNSTABLE
    ///
    /// Same `batch-api` (requires `experimental`) no-semver-guarantees status
    /// as the `fastbin` variant above — see that doc comment (R12-12).
    #[cfg(not(feature = "fastbin"))]
    #[cfg(feature = "batch-api")]
    #[doc(hidden)]
    #[must_use]
    #[allow(unsafe_code)] // P2.2: unsafe `AllocCore::alloc_with_class` call under its derived-class contract.
    pub fn alloc_batch(&mut self, layout: Layout, out: &mut [*mut u8]) -> usize {
        use crate::alloc_core::size_classes::{SizeClasses, MIN_BLOCK};

        // G3 (P2): ONE call carries ONE shared `layout` for the whole batch,
        // so classify ONCE at the top — the same single-classification shape
        // the `fastbin` `alloc_batch` above and the scalar `alloc` already
        // use — and route on it, instead of looping blind.
        let size = layout.size().max(MIN_BLOCK);
        let align = layout.align();
        let class = SizeClasses::class_for(size, align);

        // Large batches share `alloc_batch_large`: it uses
        // `drain_large_sidecar_ingress` without fastbin, or a bounded probe
        // followed by a no-progress rescue sweep with fastbin.
        if class.is_none() {
            return self.alloc_batch_large(out, layout);
        }

        let mut filled = 0usize;
        for slot in out.iter_mut() {
            // Ph3b: the class was classified ONCE at the top of this method
            // (and the Large case already left through `alloc_batch_large`),
            // so hand it down instead of letting `AllocCore::alloc`
            // re-derive it from the same `layout`. `alloc_with_class` is the
            // twin the scalar non-`fastbin` `alloc` uses for exactly this
            // purpose (`alloc/hot.rs`).
            //
            // SAFETY (`AllocCore::alloc_with_class` # Safety): `class` was
            // derived above as `SizeClasses::class_for(size, align)` for this
            // exact `layout` (`size` already `.max(MIN_BLOCK)`), so the
            // class-for-layout contract holds; `None` cannot reach this loop
            // — Large-classified batches returned via `alloc_batch_large`.
            let p = unsafe { self.core.alloc_with_class(layout, class) };
            if p.is_null() {
                break;
            }
            *slot = p;
            filled += 1;
        }
        filled
    }

    /// Large batch slow path: consume descriptor obligations once before
    /// issuing the batch and considering physical Large-cache reuse.
    #[cfg(feature = "batch-api")]
    fn alloc_batch_large(&mut self, out: &mut [*mut u8], layout: Layout) -> usize {
        // Bounded probe up front; one full rescue sweep only if the batch
        // cannot make progress (same shape as `refill_with_large_rescue`).
        #[cfg(feature = "fastbin")]
        self.drain_large_sidecar_ingress_hot_bounded();
        #[cfg(not(feature = "fastbin"))]
        self.drain_large_sidecar_ingress();

        let mut filled = 0usize;
        for slot in out.iter_mut() {
            #[cfg(feature = "fastbin")]
            let p = if filled == 0 {
                let mut first = core::ptr::null_mut();
                let _ = self.refill_with_large_rescue(|heap| {
                    first = heap.core.alloc(layout);
                    usize::from(!first.is_null())
                });
                first
            } else {
                self.core.alloc(layout)
            };
            #[cfg(not(feature = "fastbin"))]
            let p = self.core.alloc(layout);
            if p.is_null() {
                break;
            }
            *slot = p;
            filled += 1;
        }
        filled
    }
    /// Task #2002: the shared tail of `refill_magazine_slow`
    /// and `refill_magazine_slow_virgin` —
    /// they call two DIFFERENT `AllocCore` substrate refills (plain vs
    /// virgin-tracking) and (the virgin sibling only) do extra
    /// virgin-mask bookkeeping before this point, but from here on the two
    /// were byte-for-byte identical: given `n` freshly-refilled blocks now
    /// resident in `tcache.classes[c].slots[0..n]`, mark the first `n-1` as
    /// magazine-resident (RAD-5), pop the last (`slots[n-1]`) for the caller.
    ///
    /// # Preconditions
    ///
    /// `n >= 1` — both callers already return their own OOM signal (`null`
    /// for the plain sibling, `(null, false)` for the virgin one) on `n == 0`
    /// BEFORE calling this, so this function never sees that case. `n` must
    /// be the exact count the caller's own substrate refill call just wrote
    /// into `tcache.classes[c].slots[0..n]`.
    #[cfg(feature = "fastbin")]
    #[inline(always)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub(super) fn finish_magazine_refill(&mut self, c: usize, n: usize) -> *mut u8 {
        debug_assert!(
            n >= 1,
            "finish_magazine_refill requires n >= 1 (OOM is the caller's job)"
        );
        // Pop the top, leave n-1 in the magazine. (Task #2002: the refill
        // tail is state-byte / count bookkeeping only — no stamp pass.)
        // Before it the magazine is empty (the refill filled bare slots) or
        // a depot reload set its depth and head.
        debug_assert!(self.tcache.head_in_step(c), "stale magazine head");
        #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
        let new_cnt = n - 1;
        #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
        {
            self.tcache.counts[c] = new_cnt as u8;
        }
        // S1 (B4-M): the n-1 blocks REMAINING in the magazine were committed
        // MAG directly by the substrate refill (`refill_class_bump_state_internal`
        // → drain/carve `issue_state`), so this tail no longer scans
        // `segment_base_of_ptr` per retained block. Only the ONE block popped
        // to the caller needs a write here: flip its MAG → LIVE (single
        // `set_state`, class bits already correct per И1). Reclaim rejects MAG
        // blocks (same deferred-clear discipline as `alloc_batch`), so the
        // parked blocks are safe in flight between drain and park.
        #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
        let issued = self.tcache.slots[c][new_cnt];
        #[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
        {
            self.tcache.counts[c] = n as u8;
        }
        #[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
        let issued = self.tcache.slots[c][n - 1];
        #[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
        let (_, next) = self.tcache.drop_top(c);
        #[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
        self.prefetch_next_issue(next);
        let base = os::segment_base_of_ptr(issued);
        let off = (issued as usize - base as usize) as u32;
        debug_assert_eq!(
            // SAFETY: This is an initialized block start from the owner refill;
            // rounding its address down to the segment base gives off < SEGMENT.
            unsafe {
                crate::alloc_core::segment_header::SegmentMeta::new(base)
                    .state_byte()
                    .read(off)
            } >> 6,
            crate::alloc_core::state_byte::StateByte::MAG,
            "refill-issued block must arrive MAG from the parameterized drain/carve"
        );
        // SAFETY: The refill just committed this in-segment block as MAG;
        // popping its slot commits LIVE under the same owner access.
        unsafe {
            crate::alloc_core::segment_header::SegmentMeta::new(base)
                .state_byte()
                .set_state(off, crate::alloc_core::state_byte::StateByte::LIVE)
        };
        issued
    }
    /// One MAG refill attempt of class `c` straight into its empty magazine:
    /// the body `refill_magazine_slow` used to pass to
    /// `refill_with_large_rescue` as a closure.
    #[cfg(feature = "fastbin")]
    #[inline(always)]
    pub(super) fn refill_magazine_slots(&mut self, c: usize, want: usize) -> usize {
        let cur = &mut self.tcache.slots[c];
        // SAFETY (P2.2): the MAG arm of
        // `refill_class_bump_state_internal`'s contract is upheld exactly:
        // `issue_state` is `StateByte::MAG`; every filled slot stays
        // parked in THIS heap's own tcache magazine (`cur.slots`),
        // `finish_magazine_refill` (called by the caller with the same `n`)
        // flips the single issued block MAG → LIVE before it reaches any
        // user, and no MAG block is ever handed out unsafely (reclaim
        // rejects MAG under deferred-clear). `c` is a valid class index from
        // the caller's class table and `cur.slots[0..want]` are fresh,
        // unwritten magazine slots (empty-magazine refill invariant).
        #[allow(unsafe_code)]
        unsafe {
            self.core.refill_class_bump_state_internal(
                c,
                &mut cur[0..want],
                crate::alloc_core::state_byte::StateByte::MAG,
            )
        }
    }

    /// The retry half of `refill_with_large_rescue` for a MAG refill that
    /// yielded nothing: the full Large rescue drain, then one more attempt.
    /// Cold: reached only when a refill found no block at all.
    #[cfg(feature = "fastbin")]
    #[cold]
    #[inline(never)]
    pub(super) fn refill_magazine_slots_after_rescue(&mut self, c: usize, want: usize) -> usize {
        self.drain_large_sidecar_ingress_rescue();
        self.refill_magazine_slots(c, want)
    }

    // P590 follow-up: the plain MAG refill (`refill_magazine_slow`) no longer
    // goes through this closure wrapper (it calls `refill_magazine_slots` /
    // `refill_magazine_slots_after_rescue` directly); the remaining callers
    // are the virgin MAG refill, `alloc_batch` and the full-rescue model hook.
    #[cfg(all(
        feature = "fastbin",
        any(
            feature = "batch-api",
            feature = "virgin-zero-skip",
            all(feature = "internals", feature = "bench-internals")
        )
    ))]
    #[cold]
    pub(super) fn refill_with_large_rescue(
        &mut self,
        mut refill: impl FnMut(&mut Self) -> usize,
    ) -> usize {
        let n = refill(self);
        if n != 0 {
            return n;
        }
        self.drain_large_sidecar_ingress_rescue();
        refill(self)
    }

    /// Logical full-table model: a refill succeeds only after an active Large
    /// route retires. The sweep and retry are the production helper above.
    #[cfg(all(
        feature = "fastbin",
        feature = "internals",
        feature = "bench-internals"
    ))]
    #[doc(hidden)]
    pub fn dbg_large_rescue_refill_model(&mut self) -> (usize, usize) {
        let live_before = self.core.dbg_active_kind_census().1;
        let mut attempts = 0;
        let n = self.refill_with_large_rescue(|heap| {
            attempts += 1;
            usize::from(heap.core.dbg_active_kind_census().1 < live_before)
        });
        (n, attempts)
    }
}
