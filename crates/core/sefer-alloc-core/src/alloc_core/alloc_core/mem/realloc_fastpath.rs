//! In-place realloc fast-path family for [`AllocCore`] (split out of `mem.rs`).
//!
//! Holds `safe_payload_read_span` (+ its `small_committed_bound` helper),
//! `realloc_inplace_fast_path_known_base`, `try_grow_large_reserved_capacity`,
//! `try_realloc_inplace_known_base`, and the task #332 stage A MOVE-leg
//! allocator `alloc_realloc_move` (housed here so the `mem` directory stays
//! within its 7-entry limit).
//!
//! oxx R2-02 (`docs/reviews/2026-09-28-154558-src-review-oxx-round-2.md`):
//! `safe_payload_read_span` bounds owner-segment Small/Primordial reads by
//! the exact lazy-commit frontier instead of a coarse `SEGMENT`-wide bound.
//! Its private API requires a live, mapped segment owned by the caller — see
//! that method's doc for the full rationale.

use core::alloc::Layout;

#[cfg(feature = "alloc-stats")]
use super::super::counters::{
    OPT_H_ATTEMPTS, OPT_H_HITS, RELOC_FASTPATH_DECLINE_CALLS, RELOC_INPLACE_LARGE_CALLS,
    RELOC_INPLACE_SMALL_CALLS,
};
use crate::alloc_core::alloc_core::AllocCore;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
use crate::alloc_core::config::policy::large_thp_runtime::ThpRuntime;
use crate::alloc_core::os;
use crate::alloc_core::policy::large_thp_runtime::ReservationOrigin;
#[cfg(feature = "large-reserved-capacity")]
use crate::alloc_core::segment_header::align_up;
use crate::alloc_core::segment_header::{SegmentHeader, SegmentKind};
use crate::alloc_core::size_classes::AllocKind;

impl AllocCore {
    /// R2-1 (soundness): the maximum number of bytes starting at `payload`
    /// that lie within the COMMITTED span of the segment at `base`, computed
    /// purely from segment-header metadata — WITHOUT trusting any
    /// caller-supplied `Layout`.
    ///
    /// [`realloc`](Self::realloc) and `HeapCore::realloc` are `unsafe pub fn`s
    /// (their signature already trusts the caller's `old_layout`) — this is
    /// defence-in-depth, not a soundness requirement of the signature itself:
    /// a caller bug that passes a bogus `old_layout.size()` must not turn
    /// into an out-of-bounds read in the move leg's `Node::copy_nonoverlapping`.
    /// `contains_base(base)` proves the segment
    /// is OURS and MAPPED, but says nothing about how large the block at
    /// `payload` actually is; this method supplies that missing upper bound.
    ///
    /// For a Large segment the committed span is the header's `span_usable`
    /// (the physical OS reservation, `>=` the logical `large_size`, so all real
    /// data is preserved). For a Small/Primordial segment, on the EAGER path
    /// (both `primordial-lazy-commit` and `small-segment-lazy-commit` off, or
    /// Unix/miri, which always take the eager fallback regardless of feature)
    /// the whole segment is committed on reserve, so `SEGMENT` is exact. Under
    /// either lazy-commit feature (Windows; `primordial-lazy-commit` is part
    /// of plain `production`) only a PREFIX is actually committed at first —
    /// `SEGMENT` alone is then a false upper bound that reaches past the
    /// commit frontier (R2-02: `safe_payload_read_span` treating a
    /// lazily-committed segment as fully committed let a bogus/oversized
    /// `old_layout.size()` pass this guard and drive `Node::copy_nonoverlapping`
    /// class of bug this guard exists to prevent). The caller must own the
    /// segment so the owner-only frontier can be read without a race.
    ///
    /// In all cases the result is an upper bound on the bytes that can be
    /// read from `payload` without faulting or escaping the segment's OS
    /// allocation; the move legs reject (`old_layout.size() >` this value)
    /// before any copy rather than reading past the segment.
    ///
    /// # Ownership requirement
    ///
    /// The calling thread MUST own the segment. `contains_base(base)` through
    /// exclusive access to the owning `AllocCore`/`HeapCore` — its registry
    /// slot claim or fallback `LockGuard` — proves ownership and mapping.
    /// The cross-heap foreign realloc leg validates via the route directory's
    /// descriptor and does not call this header-reading helper; a route pin
    /// is not a mapping/ownership proof for this API.
    ///
    /// Small/Primordial reads use the OWNER-ONLY `committed_payload_end`
    /// frontier (`SegmentMeta::committed_payload_end_of`). Its writers use
    /// plain, non-atomic stores during segment init, grow-on-carve, and
    /// decommit-on-empty, so exclusive owner access is required to avoid a
    /// data race. Grow-on-carve commits and raises the frontier BEFORE
    /// advancing `bump`, so it covers every legally-carved block's end.
    /// The frontier only resets on decommit-on-empty (`live_count == 0`),
    /// when no legal block remains. A correct `old_layout.size()` is
    /// therefore never rejected by this tightening.
    ///
    /// # Safety
    ///
    /// (P2.2: formerly the `# Preconditions` prose of the safe signature —
    /// the same contract is now the `unsafe fn` obligation.)
    ///
    /// `base` MUST already be proven to be a live, mapped segment owned by
    /// the calling thread. This method reads `kind`/`span_usable`/
    /// `committed_payload_end` header fields at `base`, which is only sound
    /// under that ownership/mapping proof.
    ///
    /// P2.2 cross-crate exposure: the root crate's `HeapCore::realloc` move
    /// leg calls this before its copy. Its raw-pointer precondition is now an
    /// `unsafe fn` contract instead of a trusted-caller assumption on a safe
    /// `pub(crate)` signature (the R6-fixes security review flagged exactly
    /// this shape).
    #[cfg_attr(
        not(any(feature = "misuse-checks", debug_assertions)),
        allow(dead_code)
    )]
    #[doc(hidden)]
    #[inline]
    #[allow(unsafe_code)] // P2.2: `unsafe fn` boundary (owner-root header-read contract).
    pub unsafe fn safe_payload_read_span(base: *mut u8, payload: *mut u8) -> usize {
        let seg_span =
            // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
            if unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) } == SegmentKind::Large {
                // SAFETY: `base` is the aligned base of a live registered segment with an initialized header; the read follows the header's `span_usable` field discipline.
                unsafe { crate::alloc_core::segment_header::SegmentHeader::span_usable_at(base) }
            } else {
                Self::small_committed_bound(base)
            };
        let off = (payload as usize).wrapping_sub(base as usize);
        seg_span.saturating_sub(off)
    }

    /// Small/Primordial half of [`safe_payload_read_span`](Self::safe_payload_read_span) — split out
    /// purely so the cfg-gated tightening (R2-02) reads as one small,
    /// independently-named unit. See that method's doc for the full
    /// caller ownership requirement.
    #[cfg_attr(
        not(any(feature = "misuse-checks", debug_assertions)),
        allow(dead_code)
    )]
    #[inline]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    fn small_committed_bound(base: *mut u8) -> usize {
        #[cfg(any(
            feature = "primordial-lazy-commit",
            feature = "small-segment-lazy-commit"
        ))]
        {
            // SAFETY: `base` is a canonical registered root obtained under the allocator's table/route ownership protocol; the caller keeps the mapping live for every use of the returned metadata view (`SegmentMeta::new` # Safety).
            unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) }
                .committed_payload_end_of()
        }
        #[cfg(not(any(
            feature = "primordial-lazy-commit",
            feature = "small-segment-lazy-commit"
        )))]
        {
            // Neither lazy-commit feature is compiled: the whole segment is
            // always committed on reserve (eager path), so `SEGMENT` is
            // exact for the caller's owned segment.
            let _ = base;
            os::SEGMENT
        }
    }

    /// Single source of truth for the OPT-F / OPT-G in-place realloc fast
    /// paths. Returns `Some(ptr)` (the SAME pointer, unchanged or with its
    /// Large header's `large_size` updated in place) when an in-place resize
    /// is possible, `None` otherwise. Does NOT fall through to `self.alloc` —
    /// callers own that decision (the substrate-level [`realloc`](Self::realloc)
    /// calls `self.alloc` + copy + `self.dealloc`; the registry-level
    /// [`try_realloc_inplace_known_base`](Self::try_realloc_inplace_known_base) is consumed by `HeapCore::realloc`, which routes
    /// its alloc leg through the magazine-aware `HeapCore::alloc`).
    ///
    /// Both callers share these detection predicates so a bugfix applied to
    /// one cannot silently fail to reach the other (the X-arc retrospective
    /// C2 hazard).
    ///
    /// # OPT-G — Large→Large in-place grow
    ///
    /// Preconditions (all must hold to take the fast path):
    ///   1. The pointer lives in one of OUR segments (registered in the
    ///      table).
    ///   2. The segment kind is `Large` (dedicated single-allocation
    ///      segment). Huge is excluded conservatively — only Large segments
    ///      have a verified committed-span guarantee via `span_usable`.
    ///   3. GROW or SAME size only (clamped: `new_eff >= old_eff`). A
    ///      shrink falls through to the slow path, which reclaims RSS by
    ///      moving the payload to a smaller segment/class.
    ///   4. The grown payload fits the committed span:
    ///      `payload_offset + new_eff <= span_usable` (checked add to
    ///      guard against usize wrap on pathological sizes).
    ///
    /// MIN_BLOCK clamping keeps the stored Large size consistent with the
    /// allocator's effective request size. Foreign frees are routed through
    /// the route directory and sidecar; they do not re-derive a class from
    /// this header field.
    ///
    /// Soundness:
    // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
    ///   (a) `dealloc` routes Large frees by `unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) }`,
    ///       NOT by the passed layout. A grown-in-place block stays a Large
    ///       segment, so `dealloc(ptr, new_layout)` frees the whole segment
    ///       correctly regardless of `new_size`.
    ///   (b) `crates/platform/aligned-vmem` reserves large segments with
    ///       `VirtualAlloc(MEM_RESERVE|MEM_COMMIT)` over the WHOLE span;
    ///       the large-cache keeps pages committed on deposit. The entire
    ///       `span_usable` region is committed and writable — growing into
    ///       it cannot fault.
    ///   (c) Large reservations round UP to whole SEGMENT (4 MiB) multiples,
    ///       so e.g. a 512 KiB large alloc owns a full 4 MiB committed span
    ///       and can grow to ~4 MiB in place.
    ///
    /// When all hold: update the header's `large_size` to the CLAMPED
    /// `new_eff` and return the SAME pointer. The grown tail is
    /// uninitialised (matching `GlobalAlloc`).
    ///
    /// # OPT-F — Small→Small same-class in-place
    ///
    /// Preconditions (all must hold to take the fast path):
    ///   1. The pointer lives in one of OUR segments (registered in the table).
    ///   2. The segment kind is Small or Primordial (has a BinTable / class).
    ///   3. Both the old layout and the new size classify as Small (not Large).
    ///   4. new_class_idx == old_class_idx → the block stays in EXACTLY the
    ///      same size class.
    ///
    /// Why `==` and NOT `<=` (the subtle correctness point): a caller that
    /// reallocs `ptr` then later frees it MUST, per the `GlobalAlloc`
    /// contract, pass the NEW layout (`new_size`, same align) to `dealloc`.
    /// Our `dealloc` (post-#114) derives the block's size class from that
    /// layout alone — NOT from where the block physically sits. A block is
    /// carved at an offset that is a multiple of ITS class's `block_size`;
    /// that offset is NOT necessarily a multiple of a *smaller* class's
    /// `block_size` (the class sizes are not divisors of one another —
    /// e.g. the 132464-byte class is not a multiple of the 4096-byte
    /// class). So if we returned `ptr` unchanged for a shrink that crosses
    /// into a smaller class (`new_class < old_class`), the eventual
    /// `dealloc` would push this block's offset onto the SMALLER class's
    /// free list, where the offset is misaligned — corrupting that free
    /// list so a later `alloc` from it returns a mis-placed pointer. This
    /// was latent until task B1 added page-aligned classes (512..16384):
    /// before B1 the shrink target for a page-aligned request classified
    /// to `None` (Large) and never hit this path, so the bug never
    /// manifested. `==` keeps the block in its own class, where the
    /// carved offset is valid for the free list `dealloc` will use.
    ///
    /// When the class matches we return `ptr` unchanged. No copy (the
    /// block has not moved), no dealloc (we reuse it); the alloc-bitmap
    /// and live-count are unaffected (the block stays live).
    ///
    /// A cross-class shrink (`new_class < old_class`) falls through to the
    /// slow path (alloc new block in the smaller class + copy + dealloc
    /// old block in its own class) — correct, just not zero-copy. Growth
    /// (`new_class > old_class`) and Large on either side also fall
    /// through.
    /// In-place realloc for a caller that has already established ownership.
    /// This still probes `canonical_base_of` to recover the allocator-held
    /// root, validate the supplied base, and reconstruct the block pointer;
    /// it does not eliminate the table lookup.
    #[inline]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub(super) fn realloc_inplace_fast_path_known_base(
        &mut self,
        base: *mut u8,
        ptr: *mut u8,
        old_layout: Layout,
        new_size: usize,
    ) -> Option<*mut u8> {
        let key = os::segment_base_of_ptr(ptr);
        let canonical = self.table.canonical_base_of(key)?;
        if base.addr() != canonical.addr() && base.addr() != key.addr() {
            return None;
        }
        let base = canonical;
        // R6-MS-1 (T22): bound the caller-derived offset BEFORE `Node::deref`'s
        // `add` — a foreign address sharing the 4 MiB key window (exact-span-
        // large / biased Large) must reject without forming an out-of-bounds
        // witness pointer.
        let off = ptr.addr().wrapping_sub(base.addr());
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        let kind = unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) };
        let span = if kind == SegmentKind::Large {
            // SAFETY: `base` is the aligned base of a live registered segment with an initialized header; the read follows the header's `span_usable` field discipline.
            unsafe { crate::alloc_core::segment_header::SegmentHeader::span_usable_at(base) }
        } else {
            os::SEGMENT
        };
        if off >= span {
            return None;
        }
        // `ptr` is an address key, possibly a narrow reborrow. Return the
        // allocator-derived block pointer even for an in-place resize.
        let ptr = crate::alloc_core::node::Node::deref(base, off);
        // OPT-G: Large→Large in-place grow.
        //
        // R6-CR-3 (Large SHRINK): a shrink (`new_eff < old_eff`) is still
        // declined here (perf item 83 NO-GO — in-place shrink is not on the
        // hot path) and falls to the move leg in `HeapCore::realloc`. But if
        // that move leg's allocation fails, `HeapCore::realloc` now keeps the
        // block in place and records `large_size = new_eff` instead of
        // returning null, so a Large shrink no longer reports OOM.
        if kind == SegmentKind::Large {
            return self.realloc_large_inplace_known_base(base, ptr, old_layout, new_size);
        }
        // OPT-F: Small→Small same-class in-place.
        if matches!(kind, SegmentKind::Small | SegmentKind::Primordial) {
            let old_size = old_layout
                .size()
                .max(crate::alloc_core::size_classes::MIN_BLOCK);
            let align = old_layout.align();
            let clamped_new = new_size.max(crate::alloc_core::size_classes::MIN_BLOCK);
            if let (Some(old_class), Some(new_class)) = (
                crate::alloc_core::size_classes::SizeClasses::class_for(old_size, align),
                crate::alloc_core::size_classes::SizeClasses::class_for(clamped_new, align),
            ) {
                if new_class == old_class {
                    #[cfg(feature = "alloc-stats")]
                    RELOC_INPLACE_SMALL_CALLS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
                    // Task #366 (bench-internals only): OPT-F same-class
                    // carve succeeded — an in-place success, never a move.
                    // The bench counter is a count of in-place GROWTHS, so it
                    // is bumped only for strict growth (`new_size >
                    // old_layout.size()`); same-size (and same-class shrink)
                    // OPT-F successes stay in place but are NOT counted.
                    #[cfg(feature = "bench-internals")]
                    if new_size > old_layout.size() {
                        crate::alloc_core::note_realloc_inplace_ok();
                    }
                    return Some(ptr);
                }
                // OPT-H STAGE-1 DIAGNOSTIC ONLY (R21-2, task #351,
                // `docs/perf/R20_3_INPLACE_MEDIUM_GROW_DESIGN.md` §6.1/§8 step
                // 1) — OBSERVATION, NOT IMPLEMENTATION. OPT-F declined (the
                // class changed), so this is exactly the case a FUTURE OPT-H
                // mechanism would target: a cross-class Small/Primordial
                // grow. We only COUNT how often OPT-H's six preconditions
                // (design §2.1) would hold here; we do NOT carve, do NOT
                // move `bump`, do NOT return `Some` — the function still
                // falls through to the unchanged `None` below in every case,
                // exactly as before this diagnostic existed.
                //
                // The entire precondition-evaluation block below is gated on
                // `alloc-stats` (not just the two `fetch_add` calls) so that
                // a plain `production` build (which does NOT include
                // `alloc-stats`) pays zero cost here: no extra branch, no
                // extra load, no extra arithmetic on the hot path beyond what
                // OPT-F already computed. This is a stricter gate than the
                // `LARGE_ZERO_PASS_CALLS`/`SMALL_ZERO_PASS_CALLS` precedent
                // needs (those sit on a path that already does multi-KiB
                // work), because this new comparison chain sits directly on
                // the realloc-grow hot path callers execute on every
                // cross-class Small/medium grow, `alloc-stats` or not.
                #[cfg(feature = "alloc-stats")]
                if crate::alloc_core::size_classes::SizeClasses::block_size(new_class)
                    > crate::alloc_core::size_classes::SizeClasses::block_size(old_class)
                {
                    // Precondition 1 holds (growing, cross-class). This is
                    // the Stage-1 denominator. Precondition 2 (segment kind
                    // Small/Primordial) is already established by the
                    // enclosing `if matches!(kind, ...)` above.
                    OPT_H_ATTEMPTS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);

                    let off = ptr as usize - base as usize;
                    let old_block_size =
                        crate::alloc_core::size_classes::SizeClasses::block_size(old_class);
                    let new_block_size =
                        crate::alloc_core::size_classes::SizeClasses::block_size(new_class);
                    // SAFETY: `base` is a canonical registered root obtained under the allocator's table/route ownership protocol; the caller keeps the mapping live for every use of the returned metadata view (`SegmentMeta::new` # Safety).
                    let meta = unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) };

                    // Precondition 3 (tail-adjacency): this block must be
                    // the segment's current bump tail — the most-recently
                    // carved, not-yet-grown-or-freed block. Reusing the
                    // existing owner-only `bump_of` accessor (same
                    // single-field read `carve_block` itself uses), not
                    // hand-rolling a new bump read.
                    let tail_adjacent = off + old_block_size == meta.bump_of();
                    // Precondition 4 (new-class alignment): the offset must
                    // be a legal carve position for `new_class` — i.e.
                    // indistinguishable from an ordinarily-carved
                    // `new_class` block to every subsystem that later reads
                    // this offset (BinTable free-list reuse on dealloc).
                    let new_class_aligned = off.is_multiple_of(new_block_size);
                    // Precondition 5 (segment capacity): the grown block
                    // must still fit within the segment (same `SEGMENT`
                    // constant OPT-G's Large-path checks and `carve_block`
                    // use — not a hardcoded literal).
                    let fits_segment = off + new_block_size <= crate::alloc_core::os::SEGMENT;
                    // Precondition 6 (lazy-commit frontier). Under
                    // `primordial-lazy-commit`/`small-segment-lazy-commit`,
                    // `carve_block` never advances `bump` past
                    // `committed_payload_end` without first committing the
                    // tail up to at least the new `bump` value (see
                    // `carve_block`'s B2 grow-on-carve block (the owner
                    // commit step immediately before `set_bump`), and only ever sets
                    // `committed_payload_end` to a value `>=` the new
                    // `bump`). So for a block that satisfies precondition 3
                    // (`off + old_block_size == bump`), the frontier is
                    // already `>= bump == off + old_block_size` at every
                    // instant — i.e. the frontier is always at least as far
                    // as the CURRENT tail. This does NOT by itself prove the
                    // frontier already covers `off + new_block_size` (the
                    // GROWN tail may extend past the current frontier if
                    // `new_block_size > old_block_size` pushes past a
                    // `GROW_CHUNK` boundary the frontier hasn't reached yet)
                    // — a real OPT-H implementation would still need to run
                    // `carve_block`'s own commit-frontier step for the
                    // stretch `[bump, off + new_block_size)`. For THIS
                    // observation-only Stage-1 counter, when the lazy-commit
                    // features are OFF there is nothing to commit (trivially
                    // satisfied); when they are ON we do NOT independently
                    // verify the frontier already covers the grown tail —
                    // this is a known, documented overcount for lazy-commit
                    // builds specifically (Stage-1 hit rate on such a build
                    // may be a slight overcount versus a real
                    // implementation's actual hit rate), not a new checked
                    // code path, per this task's explicit scope boundary
                    // (inventing frontier-verification logic here would add
                    // an untested new code path for a precondition that, in
                    // this observation-only task, has zero behavioral
                    // consequence either way). See
                    // `docs/perf/R21_2_OPT_H_STAGE1_HIT_RATE.md` §3's
                    // "overcounting-configuration caveat" for why the
                    // Stage-1 measurement's 0-hit result is trustworthy
                    // despite this overcount, and why a future non-zero
                    // reading under a lazy-commit build must be read as an
                    // upper bound, not an exact count.
                    let lazy_commit_frontier_ok = true;

                    if tail_adjacent && new_class_aligned && fits_segment && lazy_commit_frontier_ok
                    {
                        OPT_H_HITS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
                    }
                }
            }
        }
        #[cfg(feature = "alloc-stats")]
        RELOC_FASTPATH_DECLINE_CALLS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
        None
    }

    #[cold]
    #[inline(never)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    fn realloc_large_inplace_known_base(
        &mut self,
        base: *mut u8,
        ptr: *mut u8,
        old_layout: Layout,
        new_size: usize,
    ) -> Option<*mut u8> {
        #[cfg(feature = "dense-large-huge")]
        self.dense_gate.settle();
        let old_eff = old_layout
            .size()
            .max(crate::alloc_core::size_classes::MIN_BLOCK);
        let new_eff = new_size.max(crate::alloc_core::size_classes::MIN_BLOCK);
        if new_eff >= old_eff {
            let payload_off =
                // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the mapping stays live through this read (`SegmentHeader::read_at` # Safety).
                unsafe { crate::alloc_core::segment_header::SegmentHeader::read_at(base) }.payload_offset;
            if ptr.addr() != base.addr() + payload_off {
                return None;
            }
            // SAFETY: `base` is the aligned base of a live registered segment with an initialized header; the read follows the header's `span_usable` field discipline.
            let span_usable =
                unsafe { crate::alloc_core::segment_header::SegmentHeader::span_usable_at(base) };
            if let Some(end) = payload_off.checked_add(new_eff) {
                if end <= span_usable {
                    // A successful in-place grow invalidates the first-life
                    // control observation: the token AND the old recorded
                    // large size are read BEFORE the setter (which itself
                    // clears the token) so the invalidation is attributed to
                    // its token-derived group exactly once and an unknown
                    // token's defensive error is attributed to the mapping's
                    // own request size; zero = never a control observation,
                    // nothing to sample.
                    #[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
                    #[allow(unsafe_code)]
                    // SAFETY (R25-1, scoped unsafe block, owner-realloc contract): `base` is
                    // the aligned base of this owner's live
                    // Large segment with an initialized header; the
                    // observation field is plain and owner-only.
                    let token = unsafe { SegmentHeader::thp_observation_at(base) };
                    #[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
                    let old_size =
                        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the mapping stays live through this read (`SegmentHeader::read_at` # Safety).
                        unsafe { crate::alloc_core::segment_header::SegmentHeader::read_at(base) }.large_size;
                    // SAFETY: `base` is this owner's canonical live Large metadata root under exclusive owner access (realloc grow path).
                    unsafe { SegmentHeader::set_large_size_at(base, new_eff) };
                    #[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
                    if token != 0 {
                        ThpRuntime::note_realloc_invalidated_by_token(token, old_size);
                    }
                    #[cfg(feature = "alloc-stats")]
                    RELOC_INPLACE_LARGE_CALLS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
                    // Task #366 (bench-internals only): OPT-G grow-in-span
                    // succeeded — an in-place success, never a move. The
                    // bench counter is a count of in-place GROWTHS, so a
                    // same-size outcome (`new_size == old_layout.size()`,
                    // `new_eff == old_eff` here) is NOT counted.
                    #[cfg(feature = "bench-internals")]
                    if new_size > old_layout.size() {
                        crate::alloc_core::note_realloc_inplace_ok();
                    }
                    return Some(ptr);
                }
                // R12-4 (feature `large-reserved-capacity`): the grow no
                // longer fits the COMMITTED span (`span_usable`), but the
                // segment may have extra RESERVED-but-uncommitted VA
                // (`reserved_capacity`, always `>= span_usable`) it can
                // grow into — committing just the missing tail instead
                // of falling through to the slow alloc+copy+free path.
                // See `SegmentHeader::reserved_capacity`'s doc and the
                // `large-reserved-capacity` feature doc in `Cargo.toml`
                // for the full R12-3/R12-4 motivation.
                #[cfg(feature = "large-reserved-capacity")]
                {
                    // Capture-before-implicit-clear: the token and old size
                    // MUST be read BEFORE `try_grow_large_reserved_capacity`,
                    // because on success that helper's `set_span_usable_at`
                    // clears the token — reading after the call would always
                    // yield 0. On success account exactly once (the helper
                    // has already cleared); on failure do NOT account: the
                    // helper leaves the header untouched, the token survives,
                    // and the fall-through moving leg consumes it exactly
                    // once — no double count.
                    #[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
                    #[allow(unsafe_code)]
                    // SAFETY (R25-1, scoped unsafe block, owner-realloc contract): `base` is
                    // the aligned base of this owner's live
                    // Large segment with an initialized header; the
                    // observation field is plain and owner-only.
                    let token = unsafe { SegmentHeader::thp_observation_at(base) };
                    #[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
                    let old_size =
                        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the mapping stays live through this read (`SegmentHeader::read_at` # Safety).
                        unsafe { crate::alloc_core::segment_header::SegmentHeader::read_at(base) }.large_size;
                    if self.try_grow_large_reserved_capacity(base, end) {
                        #[allow(unsafe_code)]
                        // R25-1: scoped unsafe block, owner-realloc contract.
                        // SAFETY: `base` is the aligned base of this owner's
                        // live Large segment with an initialized header; the
                        // owning `realloc` path is its single writer
                        // (`set_large_size_at` owner-only field discipline).
                        unsafe {
                            SegmentHeader::set_large_size_at(base, new_eff)
                        };
                        #[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
                        if token != 0 {
                            ThpRuntime::note_realloc_invalidated_by_token(token, old_size);
                        }
                        #[cfg(feature = "alloc-stats")]
                        RELOC_INPLACE_LARGE_CALLS
                            .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
                        // Task #366 (bench-internals only): reserved-capacity
                        // in-place commit succeeded — an in-place success,
                        // never a move. Same strict-growth gate as the OPT-G
                        // committed-span arm: same-size outcomes are NOT
                        // counted (the counter counts in-place GROWTHS).
                        #[cfg(feature = "bench-internals")]
                        if new_size > old_layout.size() {
                            crate::alloc_core::note_realloc_inplace_ok();
                        }
                        return Some(ptr);
                    }
                }
            }
        }
        #[cfg(feature = "alloc-stats")]
        RELOC_FASTPATH_DECLINE_CALLS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
        None
    }

    /// R12-4 (feature `large-reserved-capacity`): try to grow a Large
    /// segment's COMMITTED span (`span_usable`) up to at least `required_end`
    /// bytes (segment-relative), by committing the missing tail
    /// `[span_usable, page_round(required_end))` — WITHOUT moving the
    /// allocation. Called only from the OPT-G grow path, only after the
    /// existing committed-span check (`required_end <= span_usable`) has
    /// already failed.
    ///
    /// Returns `true` (and leaves `span_usable` advanced to cover
    /// `required_end`) iff:
    ///   1. `required_end <= reserved_capacity` — the grow fits within the
    ///      segment's RESERVED VA span (checked with `checked_add`-free
    ///      arithmetic since `required_end` was already computed via a
    ///      `checked_add` at the call site); and
    ///   2. the OS commit of the missing tail succeeds (`os::commit_pages`
    ///      — can fail on genuine commit-charge exhaustion, in which case
    ///      this returns `false` and the caller falls through to the slow
    ///      alloc+copy+free path, exactly as if `reserved_capacity` had not
    ///      existed).
    ///
    /// Returns `false` (no OS call, header unchanged) if `required_end`
    /// exceeds `reserved_capacity` — the segment has no more VA to grow into
    /// and the caller must fall through to the slow path.
    ///
    /// # Why committing a REAL-PAGE-SAFE round of `required_end`, not
    /// `required_end` itself
    ///
    /// `commit_pages` (like every commit/decommit primitive in this crate)
    /// requires offsets aligned to the RUNTIME OS page size — `required_end`
    /// is an arbitrary byte count (a payload size), not necessarily
    /// page-aligned at all. Rounding UP to the next
    /// [`os::MAX_REALISTIC_PAGE_SIZE`] (64 KiB) boundary (capped at
    /// `reserved_capacity`, which is itself always a runtime-page multiple —
    /// see `os::Segment::reserve_capacity_exact`'s contract; that method
    /// exists only when the `numa-aware` feature is disabled, so it is not
    /// linked here) commits a
    /// whole number of pages on EVERY host page size while still covering
    /// `required_end`; the extra bytes up to the boundary are committed but
    /// not yet claimed by any allocation — exactly the same "commit whole
    /// pages, track the logical frontier separately" pattern
    /// `alloc-lazy-commit`'s `committed_payload_end` uses for small segments.
    ///
    /// Task #1077 (the fifth escape of the compile-time-page-constant bug
    /// class): this used to round to the compile-time `os::PAGE` (4 KiB),
    /// but `os::commit_pages` -> `aligned_vmem::try_commit_range` validates
    /// its endpoint against the RUNTIME `aligned_vmem::page_size()` — on a
    /// 16 KiB (Apple Silicon) or 64 KiB (aarch64-linux-64k) host a
    /// 4-KiB-only multiple is rejected as `invalid_argument`, the commit
    /// returns `false`, and the grow silently degrades to the slow
    /// alloc+copy+free path: no memory-safety consequence, but the
    /// `large-reserved-capacity` feature is a permanent no-op there and
    /// `tests/large_reserved_capacity.rs`'s same-pointer assertions are a
    /// latent red. 64 KiB is a superset multiple of every page size this
    /// crate supports (see `os::MAX_REALISTIC_PAGE_SIZE`'s invariant), so
    /// one rounding serves all hosts; the ≤ ~60 KiB of extra committed
    /// tail per grow is negligible against the ≥ 4x reserved headroom
    /// (`LARGE_RESERVED_CAP_GROWTH_FACTOR`).
    #[cfg(feature = "large-reserved-capacity")]
    #[inline]
    fn try_grow_large_reserved_capacity(&mut self, base: *mut u8, required_end: usize) -> bool {
        #[allow(unsafe_code)] // R25-1: scoped unsafe block, owner-realloc contract.
        // SAFETY: `base` is the aligned base of this owner's live segment
        // with an initialized header; read-only, owner-held.
        let reserved_capacity = unsafe { SegmentHeader::reserved_capacity_at(base) };
        if required_end > reserved_capacity {
            return false;
        }
        #[allow(unsafe_code)] // R25-1: scoped unsafe block, owner-realloc contract.
        // SAFETY: `base` is the aligned base of this owner's live segment
        // with an initialized header; read-only, owner-held.
        // SAFETY: `base` is the aligned base of a live registered segment with an initialized header; the read follows the header's `span_usable` field discipline.
        let span_usable =
            unsafe { crate::alloc_core::segment_header::SegmentHeader::span_usable_at(base) };
        // `required_end > span_usable` is guaranteed by the call site (this
        // is only reached after the committed-span check already failed),
        // so the commit range below is always non-empty.
        // task #1077: MAX_REALISTIC_PAGE_SIZE (64 KiB), NOT the compile-time
        // `PAGE` (4 KiB) — see the doc block above; the runtime-page-size
        // validator in `try_commit_range` rejects 4-KiB-only multiples on
        // 16/64 KiB-page hosts. The `.min(reserved_capacity)` clamp stays
        // validator-safe: `reserved_capacity` is itself a runtime-page
        // multiple (built from `usable`, which task #1074 already rounds to
        // `aligned_vmem::page_size()` in `alloc_large_slow`).
        let new_span_usable =
            align_up(required_end, crate::alloc_core::os::MAX_REALISTIC_PAGE_SIZE)
                .min(reserved_capacity);
        if !os::commit_pages(base, span_usable, new_span_usable) {
            // Commit-charge exhaustion / genuine OOM on the incremental
            // commit: leave the header untouched (span_usable unchanged —
            // still describes exactly what is actually committed) and let
            // the caller fall through to the slow path.
            return false;
        }
        #[allow(unsafe_code)] // R25-1: scoped unsafe block, owner-realloc contract.
        // SAFETY: `base` is the aligned base of this owner's live segment
        // with an initialized header; the owning `realloc` path just
        // committed exactly `[old span_usable, new_span_usable)` above.
        unsafe {
            SegmentHeader::set_span_usable_at(base, new_span_usable);
        }
        true
    }

    /// Try in-place realloc after the caller's ownership check. The helper
    /// still probes `canonical_base_of` to validate the base and recover the
    /// allocator-held root and block pointer.
    ///
    /// P2.2 cross-crate exposure: the root crate's `HeapCore::realloc` calls
    /// this as its in-place attempt (OPT-F/OPT-G).
    ///
    /// R25-1 audit (P2.2): the canonical-key probe proves only that `ptr`'s
    /// 4-MiB key window maps to one of THIS `AllocCore`'s registered segments
    /// — it does NOT prove that `ptr` is the start of a live allocation, that
    /// `old_layout` matches that allocation, or that the caller uniquely owns
    /// it. A violating call can mutate a live Large segment's `large_size`/
    /// `span_usable` header (OPT-G leg) or resurrect/misplace a block (OPT-F
    /// same-class leg), so the precondition is a caller obligation: the safe
    /// `pub(crate)` signature is converted to `unsafe fn` with the contract
    /// below instead of adding hot-path checks.
    ///
    /// # Safety
    ///
    /// - `base` is the canonical registered root of the segment containing
    ///   `ptr`, already proven by the caller (the "known base" of the name).
    /// - `ptr` is the exact start of a currently-LIVE allocation from this
    ///   `AllocCore`, not an interior or already-freed address.
    /// - `old_layout` exactly matches that allocation's layout; `new_size`
    ///   obeys the `GlobalAlloc::realloc` size contract (≤ `isize::MAX`
    ///   unrounded). A mismatch can corrupt allocator headers of live
    ///   neighbours — undetectable here by design.
    /// - No aliasing violation: no other reference to the block's bytes is
    ///   live across this call (it may be moved or re-headered in place).
    #[cfg(feature = "alloc-global")]
    #[doc(hidden)]
    #[inline]
    #[allow(unsafe_code)] // R25-1: `unsafe fn` boundary (live-block/known-base caller contract).
    pub unsafe fn try_realloc_inplace_known_base(
        &mut self,
        base: *mut u8,
        ptr: *mut u8,
        old_layout: Layout,
        new_size: usize,
    ) -> Option<*mut u8> {
        if ptr.is_null() {
            return None;
        }
        self.realloc_inplace_fast_path_known_base(base, ptr, old_layout, new_size)
    }

    /// Cold, dedicated move-leg allocator for `realloc` destinations that
    /// classify as Large (task #332 stage A): routes straight to
    /// [`alloc_large`](Self::alloc_large) with
    /// [`ReservationOrigin::ReallocMove`] — a fresh Large mapping born of a
    /// realloc move — WITHOUT adding a branch or argument to the Small hot
    /// path of [`alloc`](Self::alloc) (ordinary allocation keeps
    /// `ReservationOrigin::Alloc` at its existing Large arm).
    ///
    /// # Safety
    ///
    /// Same caller contract as [`alloc_large`](Self::alloc_large): `align`
    /// MUST be a non-zero power of two; `size` may be any `usize` (checked
    /// arithmetic yields null, not UB). The freshness bool is discarded —
    /// realloc destinations are uninitialised-memory by contract. `size` is
    /// clamped up to `MIN_BLOCK` here exactly as `alloc` / `alloc_with_class`
    /// do before `alloc_large`, so the recorded size and the THP eligibility
    /// input match the pre-#332 `HeapCore::alloc` route.
    #[doc(hidden)]
    #[inline(never)] // cold: only the Large move legs call this.
    #[allow(unsafe_code)] // P2.2: item-scoped; `alloc_large` contract above.
    pub unsafe fn alloc_large_move_leg(&mut self, size: usize, align: usize) -> *mut u8 {
        let size = size.max(crate::alloc_core::size_classes::MIN_BLOCK);
        // SAFETY (`alloc_large` # Safety): upheld by THIS function's caller
        // (see `# Safety` above).
        unsafe { self.alloc_large(size, align, ReservationOrigin::ReallocMove) }.0
    }

    /// Realloc MOVE-leg allocator (task #332 stage A): identical to
    /// [`alloc`](Self::alloc)'s body except that the Large arm carries
    /// [`ReservationOrigin::ReallocMove`] — the destination is a fresh Large
    /// mapping born of a realloc's move — instead of `Alloc`. The ONE
    /// `classify` call is the same single classification `alloc` performs
    /// (the Small arm is exactly `alloc_small(class_idx)`), so a realloc
    /// whose destination classifies Small does strictly no more work than
    /// the previous shape (which classified here AND again inside `alloc`);
    /// only explicit `ReallocMove` attribution on the Large arm is added.
    /// This is PRIVATE to the `mem` module (task #332 stage A): it has no
    /// cross-crate caller, so it stays an internal implementation detail of
    /// the realloc move leg (housed in this realloc fast-path family module
    /// to keep the `mem` directory within its 7-entry limit).
    #[must_use]
    #[inline(always)]
    pub(super) fn alloc_realloc_move(&mut self, layout: Layout) -> *mut u8 {
        let size = layout
            .size()
            .max(crate::alloc_core::size_classes::MIN_BLOCK);
        let align = layout.align();
        match Self::classify(size, align) {
            AllocKind::Small { class_idx } => self.alloc_small(class_idx),
            // `.0` discards the freshness bool — a move-leg destination is
            // uninitialised memory by contract, exactly like `alloc`.
            // SAFETY (`alloc_large` # Safety): `layout` is a canonical
            // caller-supplied `Layout` (validated by the realloc caller), so
            // `align = layout.align()` is a power of two and (`size`,
            // `align`) — with `size` small-clamp-adapted exactly as the
            // Safety text permits — is one for which
            // `Layout::from_size_align` succeeds.
            #[allow(unsafe_code)] // P2.2: item-scoped; `alloc_large` contract above.
            AllocKind::Large => unsafe {
                self.alloc_large(size, align, ReservationOrigin::ReallocMove)
                    .0
            },
        }
    }
}
