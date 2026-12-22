//! Mechanical-split home of [`AllocCore::refill_class_bump_impl`] — the
//! shared free-drain → discovery → bump-carve refill loop (moved VERBATIM
//! from `alloc_core_small_magazine.rs`; task #388's only body additions are
//! the `#[cfg(feature = "carve-first")]` outcome-tag markers documented
//! inline, which compile out entirely without the feature, so the pre-#388
//! codegen of the default refill is unchanged).
//!
//! Task #388 (P336) also adds the tagged refill wrappers
//! (`AllocCore::refill_class_bump_state_tagged` and
//! `AllocCore::refill_class_bump_virgin_state_tagged`) used ONLY by the
//! carve-first magazine-refill fallback: they distinguish a complete refill /
//! non-empty prefix (short success), a clean capacity/no-room miss, and a
//! resource failure ALL THE WAY THROUGH the rescue, so the feature-enabled
//! outer helper can honor the exact P419 §1.4 retry predicate — retry only
//! on a capacity miss, only after a rescue drain that made progress (> 0),
//! only with a zero prefix, exactly once — and NEVER silently retry after a
//! resource failure (the #342 partial-prepare review blocker).
//!
//! Exact Stage-0 classification (P419 §1.3):
//! - `ResourceFailure` = commit / recommit / sidecar-prepare failure ONLY
//!   (drain/cursor `Err(())`, carve `Err(())` prepare, carve `Ok(0)` with
//!   room at the bump cursor = recommit / commit-charge failure);
//! - `CapacityMiss` = a clean, nothing-mutated exhaustion with zero prefix —
//!   including the RESERVE route: a failed small-segment reservation
//!   (reserve exhaustion / reservation-table / reservation-OOM) is a
//!   capacity miss (rescue-eligible), NOT a resource failure;
//! - `Served(filled)` = any non-empty prefix (short success, even when a
//!   later failure interrupted the batch).
//!
//! The ordinary free-before-bump ordering inside the loop is untouched, and
//! the batch-API LIVE arm (`refill_class_bump[_virgin]_internal`) keeps its
//! pre-#388 `usize` interface.

#[cfg(feature = "bench-internals")]
use crate::alloc_core::alloc_core::counters::P371MagCursorWindow;
use crate::alloc_core::alloc_core::AllocCore;
#[cfg(all(
    feature = "alloc-xthread",
    feature = "fastbin",
    feature = "virgin-zero-skip"
))]
use crate::alloc_core::fatal::fatal;
use crate::alloc_core::node::NODE_SIZE;
use crate::alloc_core::size_classes::SizeClasses;
#[cfg(feature = "carve-first")]
use crate::alloc_core::CarveFirstOutcome;
// The only non-comment uses (`StateByte::MAG` issue-state checks) live
// inside `#[cfg(feature = "bench-internals")]` arms of the refill loop;
// `carve-first` alone does not name `StateByte` here.
#[cfg(feature = "bench-internals")]
use crate::alloc_core::state_byte::StateByte;
#[cfg(all(
    feature = "alloc-stats",
    feature = "alloc-segment-directory",
    not(feature = "numa-aware")
))]
use sefer_segment::support::directory_counters as directory_stats;

/// Task #418: carve-first-only owner classification of one
/// [`AllocCore::try_carve_batch`] attempt (small Copy enum; only under
/// `carve-first` — feature-off builds keep the old `Result<usize, ()>`
/// return via `CarveBatchResult`). `Served(n)` is the carved prefix.
/// `NoRoom` covers the empty-`out` / no-room-for-even-one-block head —
/// nothing mutated, the clean capacity miss. `PrepareRefused` is the
/// issue-run prepare refusal (the old `Err(())`, possibly a partial
/// prepare — never re-run). `CommitMiss` is a room-present recommit /
/// grow-commit (commit-charge) `Ok(0)`. The owner path maps `CommitMiss`:
/// Stage-0 → `PreparedCommitMiss`, tagged refill → `ResourceFailure`
/// (defined stop); the legacy `carve_batch` wrapper maps every
/// non-`Served` outcome to 0.
#[cfg(feature = "carve-first")]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(in crate::alloc_core) enum CarveBatchOutcome {
    Served(usize),
    NoRoom,
    PrepareRefused,
    CommitMiss,
}

/// `try_carve_batch`'s return shape: the enum above under `carve-first`,
/// the original `Result<usize, ()>` in every other build (type alias —
/// zero runtime difference).
#[cfg(feature = "carve-first")]
pub(in crate::alloc_core) type CarveBatchResult = CarveBatchOutcome;
#[cfg(not(feature = "carve-first"))]
pub(in crate::alloc_core) type CarveBatchResult = Result<usize, ()>;

/// Dual-shape constructors for [`AllocCore::try_carve_batch`] (task #418):
/// one body, cfg-selected return representation; all `#[inline(always)]`, so the
/// feature-off expansions are exactly the old `Ok(n)`/`Err(())`/`Ok(0)`
/// expressions — no new discriminant branch in any build.
#[cfg(feature = "carve-first")]
#[inline(always)]
pub(in crate::alloc_core) fn cb_served(n: usize) -> CarveBatchOutcome {
    CarveBatchOutcome::Served(n)
}
#[cfg(not(feature = "carve-first"))]
#[inline(always)]
pub(in crate::alloc_core) fn cb_served(n: usize) -> Result<usize, ()> {
    Ok(n)
}
#[cfg(feature = "carve-first")]
#[inline(always)]
pub(in crate::alloc_core) fn cb_no_room() -> CarveBatchOutcome {
    CarveBatchOutcome::NoRoom
}
#[cfg(not(feature = "carve-first"))]
#[inline(always)]
pub(in crate::alloc_core) fn cb_no_room() -> Result<usize, ()> {
    Ok(0)
}
#[cfg(feature = "carve-first")]
#[inline(always)]
pub(in crate::alloc_core) fn cb_prepare_refused() -> CarveBatchOutcome {
    CarveBatchOutcome::PrepareRefused
}
#[cfg(not(feature = "carve-first"))]
#[inline(always)]
pub(in crate::alloc_core) fn cb_prepare_refused() -> Result<usize, ()> {
    Err(())
}
#[cfg(feature = "carve-first")]
#[inline(always)]
#[allow(dead_code)] // used only under alloc-decommit / internals respectively
pub(in crate::alloc_core) fn cb_commit_miss() -> CarveBatchOutcome {
    CarveBatchOutcome::CommitMiss
}
#[cfg(not(feature = "carve-first"))]
#[inline(always)]
#[allow(dead_code)] // used only under alloc-decommit / internals respectively
pub(in crate::alloc_core) fn cb_commit_miss() -> Result<usize, ()> {
    Ok(0)
}
/// Legacy `carve_batch` compatibility tail: non-Served is 0 (the old
/// `.unwrap_or(0)`); identity-on-Result feature-off.
#[cfg(feature = "carve-first")]
#[inline(always)]
#[allow(dead_code)] // used only under alloc-decommit / internals respectively
pub(in crate::alloc_core) fn cb_served_or_zero(outcome: CarveBatchOutcome) -> usize {
    match outcome {
        CarveBatchOutcome::Served(n) => n,
        _ => 0,
    }
}
#[cfg(not(feature = "carve-first"))]
#[inline(always)]
#[allow(dead_code)] // used only under alloc-decommit / internals respectively
pub(in crate::alloc_core) fn cb_served_or_zero(outcome: Result<usize, ()>) -> usize {
    outcome.unwrap_or(0)
}

impl AllocCore {
    // R6-T16: call sites compile only under feature-gated arms; internals
    // probes reach these directly.
    #[cfg_attr(not(feature = "internals"), allow(dead_code))]
    // S0 (P621): the observe-only reuse classifier adds an 8th parameter
    // under `carve-first` only.
    #[cfg_attr(feature = "carve-first", allow(clippy::too_many_arguments))]
    #[inline(always)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
                          // Task #388 (P336): `pub(in crate::alloc_core)` (was private, then
                          // `pub(super)` during the mechanical split) — the same visibility as the
                          // sibling helpers this loop calls (`try_carve_batch`,
                          // `try_drain_freelist_batch`, `reserve_small_segment`), so the moved
                          // method is callable from `alloc_core_small_magazine.rs` (wrapper call
                          // sites) under every feature set; pure visibility, no codegen change.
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
        #[cfg(feature = "carve-first")] carve_first_selected: bool,
        // Task #388 (P336): cfg-gated outcome tag threaded by the tagged
        // refill wrappers below (and by the feature-gated callers in
        // `alloc_core_small_magazine.rs`). Absent from every feature-off
        // build, so the pre-#388 signature — and codegen — is unchanged.
        // Invariant: `*tag` is only OBSERVED when the returned count is 0;
        // any non-empty prefix overrides it to a short success
        // (`CarveFirstOutcome::Served(filled)` in the wrappers), so the
        // markers below never misclassify a partially filled refill.
        #[cfg(feature = "carve-first")] tag: &mut CarveFirstOutcome,
        // Task #420 (carve-first flag): whether THIS refill attempt was
        // selected as carve-first. Only the carve-first-selected tagged
        // wrappers pass `true`; the untagged (`refill_class_bump[_virgin]_
        // state_internal`) and virgin untagged wrappers pass `false` so the
        // legacy loop shape is preserved even when the feature is enabled:
        // with `false` the `Ok(0)`-with-room probe below still classifies the
        // tag (which the untagged wrapper ignores) but NEVER alters control
        // flow — no early return before the reserve/retry, exactly the
        // pre-#388 path. With `true`, P419 §2 applies: a resource failure is
        // a defined stop, so the owner-classified room-present
        // `CommitMiss`/prepare refusal returns immediately (before and after
        // the fresh-segment reserve — no retry after a resource failure).
        // S0 (P621): read-only reuse classifier out-param — set to `true` at
        // every successful REUSE source (current-segment freelist, class
        // cursor, discovery drain, forced rescue scan). `None` from every
        // pre-existing caller keeps the refill byte-identical; a bumped-carve
        // result never writes it. Note (item 10): in a `carve-first` build
        // the `None`-threading through the LIVE batch-API wrappers relies on
        // const-propagation folding the classifier checks away — whether
        // the branches truly vanish is a matter for an IR check and is NOT
        // verified locally; the feature-off build carries none of it
        // textually.
        #[cfg(feature = "carve-first")] mut saw_reuse_out: Option<&mut bool>,
    ) -> usize {
        // Task #388 (P336): default outcome — the legacy order running to
        // completion with nothing served is the clean capacity/exhaustion
        // miss; every resource-failure site below overwrites it. Task #420:
        // only a carve-first-selected attempt writes the tag; the legacy
        // wrappers ignore it when false.
        #[cfg(feature = "carve-first")]
        if carve_first_selected {
            *tag = CarveFirstOutcome::CapacityMiss;
        }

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
                        // Task #388 (P336): an `Err(())` here is a resource failure
                        // (sidecar/issue-run prepare — for a carve, possibly a PARTIAL
                        // prepare that must never be re-run), never a capacity miss; the
                        // tagged outcome must prevent any retry.
                        #[cfg(feature = "carve-first")]
                        if carve_first_selected {
                            *tag = CarveFirstOutcome::ResourceFailure;
                        }

                        return filled;
                    }
                };
                if n != 0 {
                    // S0 (P621): classifier out-param exists only under
                    // `carve-first`; without it this use disappears and the
                    // refill loop is verbatim pre-S0.
                    #[cfg(feature = "carve-first")]
                    if let Some(saw) = saw_reuse_out.as_deref_mut() {
                        *saw = true;
                    }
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
                        // Task #388 (P336): an `Err(())` here is a resource failure
                        // (sidecar/issue-run prepare — for a carve, possibly a PARTIAL
                        // prepare that must never be re-run), never a capacity miss; the
                        // tagged outcome must prevent any retry.
                        #[cfg(feature = "carve-first")]
                        if carve_first_selected {
                            *tag = CarveFirstOutcome::ResourceFailure;
                        }

                        return filled;
                    }
                };
                if n != 0 {
                    // S0 (P621): classifier out-param exists only under
                    // `carve-first`; without it this use disappears and the
                    // refill loop is verbatim pre-S0.
                    #[cfg(feature = "carve-first")]
                    if let Some(saw) = saw_reuse_out.as_deref_mut() {
                        *saw = true;
                    }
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
                            // Task #388 (P336): an `Err(())` here is a resource failure
                            // (sidecar/issue-run prepare — for a carve, possibly a PARTIAL
                            // prepare that must never be re-run), never a capacity miss; the
                            // tagged outcome must prevent any retry.
                            #[cfg(feature = "carve-first")]
                            if carve_first_selected {
                                *tag = CarveFirstOutcome::ResourceFailure;
                            }

                            return filled;
                        }
                    };
                    if n != 0 {
                        // S0 (P621): classifier out-param exists only under
                        // `carve-first`; without it this use disappears and the
                        // refill loop is verbatim pre-S0.
                        #[cfg(feature = "carve-first")]
                        if let Some(saw) = saw_reuse_out.as_deref_mut() {
                            *saw = true;
                        }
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
            #[cfg(feature = "carve-first")]
            let n = match self.try_carve_batch(
                class_idx,
                block_size,
                &mut out[filled..],
                issue_state,
            ) {
                CarveBatchOutcome::Served(n) => n,
                CarveBatchOutcome::PrepareRefused => {
                    // Task #388 (P336): a prepare refusal is a resource failure
                    // (sidecar/issue-run prepare — possibly a PARTIAL prepare
                    // that must never be re-run), never a capacity miss; the
                    // tagged outcome must prevent any retry. Task #420:
                    // only a carve-first-selected attempt writes the tag.
                    if carve_first_selected {
                        *tag = CarveFirstOutcome::ResourceFailure;
                    }

                    return filled;
                }
                // Task #418: the owner classifies the old `Ok(0)` split, so
                // no room probe is needed here. A room-present recommit /
                // commit-charge failure is the tagged DEFINED STOP (P419 §2:
                // no implicit retry — return immediately; do NOT fall through
                // to `reserve_small_segment` + a second carve in the same
                // refill); a no-room miss is the clean `CapacityMiss` tag.
                // Task #420: with `carve_first_selected == false` the legacy
                // loop shape is preserved — no tag write, and both outcomes
                // fall through to the reserve/retry below exactly as before
                // #388.
                CarveBatchOutcome::CommitMiss => {
                    if carve_first_selected {
                        *tag = CarveFirstOutcome::ResourceFailure;
                        return filled;
                    }
                    0
                }
                CarveBatchOutcome::NoRoom => {
                    if carve_first_selected {
                        *tag = CarveFirstOutcome::CapacityMiss;
                    }
                    0
                }
            };
            #[cfg(not(feature = "carve-first"))]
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
                    #[cfg(feature = "carve-first")]
                    let n = match self.try_carve_batch(
                        class_idx,
                        block_size,
                        &mut out[filled..],
                        issue_state,
                    ) {
                        CarveBatchOutcome::Served(n) => n,
                        CarveBatchOutcome::PrepareRefused => {
                            // Task #388 (P336): a prepare refusal is a resource
                            // failure (sidecar/issue-run prepare — possibly a
                            // PARTIAL prepare that must never be re-run), never
                            // a capacity miss; the tagged outcome must prevent
                            // any retry. Task #420: only a carve-first-selected
                            // attempt writes the tag.
                            if carve_first_selected {
                                *tag = CarveFirstOutcome::ResourceFailure;
                            }

                            return filled;
                        }
                        // Task #418: owner classification as at the
                        // pre-reserve site — a room-present recommit /
                        // commit-charge failure is the tagged DEFINED STOP
                        // (return immediately instead of continuing the
                        // refill loop); a no-room miss is the clean
                        // `CapacityMiss` tag. `carve_first_selected == false`
                        // runs no stop and writes no tag, falling through to
                        // the legacy fresh-segment `break` below,
                        // byte-identical control flow.
                        CarveBatchOutcome::CommitMiss => {
                            if carve_first_selected {
                                *tag = CarveFirstOutcome::ResourceFailure;
                                return filled;
                            }
                            0
                        }
                        CarveBatchOutcome::NoRoom => {
                            if carve_first_selected {
                                *tag = CarveFirstOutcome::CapacityMiss;
                            }
                            0
                        }
                    };
                    #[cfg(not(feature = "carve-first"))]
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
                    // Task #388 (P336): a failed small-segment reservation is
                    // the clean reserve route — reserve exhaustion /
                    // reservation-table / reservation-OOM with NOTHING
                    // mutated — so the tagged outcome is CapacityMiss
                    // (rescue-eligible per P419 §1.4), NOT a resource
                    // failure. Explicit marker (matches the loop's default)
                    // so the classification is self-documenting; the R9-8
                    // rescue scan below may still fill, and any non-empty
                    // prefix overrides the tag to a short success. Task
                    // #420: only a carve-first-selected attempt writes the
                    // tag.
                    #[cfg(feature = "carve-first")]
                    if carve_first_selected {
                        *tag = CarveFirstOutcome::CapacityMiss;
                    }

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
                                    // Task #388 (P336): an `Err(())` here is a resource failure
                                    // (sidecar/issue-run prepare — for a carve, possibly a PARTIAL
                                    // prepare that must never be re-run), never a capacity miss; the
                                    // tagged outcome must prevent any retry. Task
                                    // #420: only a carve-first-selected attempt
                                    // writes the tag.
                                    #[cfg(feature = "carve-first")]
                                    if carve_first_selected {
                                        *tag = CarveFirstOutcome::ResourceFailure;
                                    }

                                    return filled;
                                }
                            };
                            if n != 0 {
                                // S0 (P621): classifier out-param exists only under
                                // `carve-first`; without it this use disappears and
                                // the refill loop is verbatim pre-S0.
                                #[cfg(feature = "carve-first")]
                                if let Some(saw) = saw_reuse_out.as_deref_mut() {
                                    *saw = true;
                                }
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

    /// Tagged sibling of [`AllocCore::refill_class_bump_state_internal`] for
    /// the carve-first fallback ONLY (the `HeapCore` feature-enabled
    /// refill-miss path). Returns the three-outcome contract:
    /// `Served(filled)` for any non-empty prefix (a later resource failure
    /// after a prefix is a SHORT success — the prefix is kept, never
    /// re-filled), `CapacityMiss` for a clean exhaustion with nothing
    /// served — INCLUDING the failed-reserve route (reserve exhaustion /
    /// reservation-table / reservation-OOM with zero prefix: rescue-eligible,
    /// NOT a resource failure) — and `ResourceFailure` when a drain/cursor/
    /// carve prepare or a recommit/commit-charge failure stopped the refill
    /// with nothing served.
    ///
    /// # Safety
    ///
    /// Identical contract to `refill_class_bump_state_internal` (`issue_state`
    /// restricted to LIVE — every filled slot handed straight to users — or
    /// MAG — every filled slot parked in the caller's own magazine and
    /// flipped MAG → LIVE before issue). `class_idx` is bounds-checked by
    /// `SizeClasses::block_size`.
    #[cfg(feature = "carve-first")]
    #[doc(hidden)]
    #[allow(unsafe_code)] // P2.2: declared unsafe fn under the LIVE/MAG publication contract.
    pub unsafe fn refill_class_bump_state_tagged(
        &mut self,
        class_idx: usize,
        out: &mut [*mut u8],
        issue_state: u8,
    ) -> CarveFirstOutcome {
        let mut tag = CarveFirstOutcome::CapacityMiss;
        // The caller's LIVE/MAG publication contract is forwarded unchanged
        // to `refill_class_bump_impl`, a safe internal (no unsafe op here).
        let filled = self.refill_class_bump_impl(
            class_idx,
            out,
            #[cfg(feature = "virgin-zero-skip")]
            None,
            issue_state,
            // Task #420: the carve-first-selected tagged wrapper — the
            // selected stop-on-resource-failure semantics apply.
            true,
            &mut tag,
            // S0 (P621): the carve-first-selected tagged refills never feed
            // the observe path (self-confirmation bias) — no classifier.
            None,
        );
        if filled > 0 {
            CarveFirstOutcome::Served(filled)
        } else {
            tag
        }
    }

    /// Tagged virgin-tracking sibling of
    /// `AllocCore::refill_class_bump_virgin_state_internal` for the
    /// carve-first fallback ONLY. Clears `virgin_out` before the refill
    /// (R2-15) and only bits below a served prefix may be set afterward,
    /// exactly like the untagged sibling; the outcome contract is the plain
    /// wrapper's.
    ///
    /// # Safety
    ///
    /// Identical contract to `refill_class_bump_virgin_state_internal`
    /// (LIVE/MAG publication contract plus a writable `VirginMask` slot; the
    /// magazine caller is bounded by `TCACHE_CAP <= VirginMask::BITS`).
    #[cfg(all(
        feature = "carve-first",
        feature = "alloc-xthread",
        feature = "fastbin",
        feature = "virgin-zero-skip"
    ))]
    #[doc(hidden)]
    #[allow(unsafe_code)] // P2.2: declared unsafe fn under the LIVE/MAG publication contract.
    pub unsafe fn refill_class_bump_virgin_state_tagged(
        &mut self,
        class_idx: usize,
        out: &mut [*mut u8],
        virgin_out: &mut crate::alloc_core::VirginMask,
        issue_state: u8,
    ) -> CarveFirstOutcome {
        const VIRGIN_MASK_BITS: usize = crate::alloc_core::VirginMask::BITS as usize;
        if out.len() > VIRGIN_MASK_BITS {
            fatal(
                b"refill_class_bump_virgin: out.len() exceeds the u16 virgin mask capacity (16 bits)\n",
            );
        }
        // Clear reused output bits before any partial or early return (R2-15).
        *virgin_out = 0;
        let mut tag = CarveFirstOutcome::CapacityMiss;
        // `refill_class_bump_impl` is a safe fn; the safety obligations of the
        // enclosing public unsafe fn (same contract as the untagged virgin
        // sibling) remain with this function itself and are forwarded to
        // callers, not discharged here.
        let filled = self.refill_class_bump_impl(
            class_idx,
            out,
            Some(virgin_out),
            issue_state,
            // Task #420: carve-first-selected — stop-on-resource-failure
            // semantics apply.
            true,
            &mut tag,
            // S0 (P621): the carve-first-selected tagged refills never feed
            // the observe path (self-confirmation bias) — no classifier.
            None,
        );
        if filled > 0 {
            CarveFirstOutcome::Served(filled)
        } else {
            tag
        }
    }
}
