//! Own-thread fastbin free body for [`HeapCore`] (mechanical split of the
//! former flat `heap_core_free.rs`, itself a split of `heap_core.rs`,
//! task R6-CQ-7b): the single `dealloc_own_thread_with_base` method — the
//! Э9 (P7.1, task #160) variant of the own-thread dealloc taking the
//! table-derived root/block witness, whose magazine/bitmap oracles operate
//! on the stored root. Compiled only under `alloc-global` + `fastbin`,
//! hence the module gate on the declaration in `free/mod.rs`.

use crate::alloc_core::OwnedBlock;
use core::alloc::Layout;

#[cfg(all(feature = "alloc-global", feature = "fastbin"))]
// Ph3b: the physical-kind witness is needed in EVERY configuration — the
// Large pre-route below is what gives plain `production` the same routing
// the `medium-classes` promotion builds always had — so this import carries
// the module's own gate, not a feature predicate.
#[cfg(all(feature = "alloc-global", feature = "fastbin"))]
use crate::alloc_core::segment_header::BlockKind;
// Used only by the payload-start bound, which a release build without `misuse-checks` does not run.
#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    any(feature = "misuse-checks", debug_assertions)
))]
use crate::alloc_core::segment_header::Layout as SegmentLayout;

use crate::registry::heap_core::HeapCore;

/// Task #2002 (registry review): outcome of `small_free_guard`, the guard
/// chain shared verbatim between `HeapCore::dealloc_own_thread_with_base`
/// and `HeapCore::dealloc_batch_small` (`free/dealloc_batch.rs`). Before
/// this task the two functions carried independent, hand-copied bodies of
/// this exact guard chain — `dealloc_batch_small`'s own copy was MISSING the
/// F7 branch (A) promoted-Large-block routing entirely (it only had branch
/// B's simpler `hardened`-only no-op), a real, reachable correctness gap
/// under `medium-classes` promotion without `hardened` (a legitimate
/// promoted-and-grown Large block freed via `dealloc_batch` would fall
/// straight into the M2 oracles below and read/write the Large block's own
/// PAYLOAD bytes as bitmap state, exactly the corruption F7 exists to
/// prevent) — closed by this extraction, not a separate fix.
#[cfg(all(feature = "alloc-global", feature = "fastbin"))]
pub(super) enum SmallFreeGuard {
    /// All guards passed. `off` is the block's segment-relative offset,
    /// already computed here so the caller does not re-derive it for the
    /// magazine push that follows.
    Accept { off: u32 },
    /// Rejected as a benign no-op (double-free / interior-pointer /
    /// hardened Large-kind contract violation) — already fully handled; the
    /// caller does nothing further for this pointer. (R6-T55: the callers
    /// bump the `LOCAL_REJECT_FREES` diagnostic here.)
    RejectNoOp,
    /// F4 (review): identical no-op handling to `SmallFreeGuard::RejectNoOp`
    /// (the block is not freed, nothing else happens) but the callers do NOT
    /// bump `LOCAL_REJECT_FREES` — this is the base's wrong-class
    /// Accept-branch reject (`divides`-passing, `small_class_matches`-failing
    /// / the state byte's class-field mismatch at an aligned LIVE granule),
    /// which returned without a counter increment. Reason classification
    /// happens only on this cold reject path; the hot accept path is
    /// untouched.
    RejectNoOpSilent,
    /// F7 branch (A) / the Ph3b pre-route: `ptr` is a LEGITIMATE
    /// promoted-and-grown Large block (`medium-classes` promotion). The
    /// caller MUST route `ptr`/`layout` to the REAL substrate free
    /// (`self.core.dealloc` — the SAME call the scalar
    /// `dealloc_own_thread_with_base` makes, per the Ph3b note in
    /// `dealloc_batch_small`) — this is a correctness requirement, not a
    /// defensive guard; treating it as a no-op leaks the segment (see this
    /// module's doc comment history, F7/R14-4/R17-4/R18-3/R19-1).
    ///
    /// `#[cfg_attr]`: Ph3b added a pre-route (see the function body) that
    /// constructs this variant under EVERY non-`hardened` build in which the
    /// F7 branches (A)/(B) both compile out — `medium-classes` promotion AND
    /// plain `production` alike. So the only genuinely unconstructing
    /// configuration left is `hardened` without the promotion predicate,
    /// which is branch (B)'s (already hand-written) reject shape.
    // R6-T20: this `cfg_attr`'s `not(...)` predicate is the ONE promotion
    // predicate copy that must stay hand-written: a `cfg_attr` argument
    // cannot invoke a macro, and a macro invocation is not allowed between
    // enum variants at all. It only toggles a dead-code ALLOW (a lint), so
    // a divergent copy can never silently include or exclude code; the
    // code-inclusion gates in this file are macro-generated instead.
    #[cfg_attr(
        not(all(
            feature = "medium-classes",
            any(
                not(feature = "exact-span-large"),
                all(feature = "large-reserved-capacity", not(feature = "numa-aware"))
            )
        )),
        allow(dead_code)
    )]
    RouteToLargeFree,
}

/// Task #2002: the shared F7/H1/M2 guard chain both
/// `HeapCore::dealloc_own_thread_with_base` and
/// `HeapCore::dealloc_batch_small` apply to a small-classified free BEFORE
/// it may be pushed into the magazine. Self-less (no `&self`/`&mut self`
/// needed — every check reads only `base`'s own segment metadata, the
/// caller-supplied `layout`, or the process-global `HARDENED_LARGE_NOOP_COUNT`
/// stat), so both callers — one taking `&mut self`, one operating inside a
/// batch loop — can call it identically.
///
/// Guard-by-guard, in the SAME load-bearing order the two call sites
/// previously duplicated by hand (do NOT reorder — each guard's own comment
/// in the function body states why):
///
/// 1. **F7 branch (A)** (task #25; R17-4/task #321; R18-3/task #330;
///    `medium_promotion_reachable!`-gated): `class_for` classifies a free on
///    the caller's *layout*, not on where `ptr` actually lives — under
///    `medium-classes`, R14-4's medium→Large promotion (task #289) diverts a
///    medium block to a dedicated Large segment at the 256 KiB threshold,
///    then OPT-G grows it IN PLACE up to `SMALL_MAX` while it stays a Large
///    segment; its dealloc layout (the post-grow size) classifies small even
///    though the block lives in a Large segment. So THIS routing to the real
///    substrate free is a CORRECTNESS REQUIREMENT, not a defensive guard:
///    without it the free falls into the M2 oracles below and reads/writes
///    bitmap state out of the Large allocation's own PAYLOAD bytes — the
///    segment is also never released (leaks; every subsequent promotion
///    reserves a fresh one, the R14-4 gate §2.2 anomaly). Under `hardened`,
///    R19-1 (task #337) additionally verifies the caller's layout is
///    consistent with the segment's CURRENT `large_size`/`large_align`
///    (foreign publication uses independent route metadata and never
///    reaches this local guard) before trusting this as the
///    legitimate case — a mismatch degrades to the SAME counted no-op branch
///    (B) uses, instead of really freeing a pointer a contract-violating
///    caller fabricated. Non-hardened builds make no such defence promise
///    and skip the consistency check (unmeasured perf/behavior change risk
///    on the production hot path). Ph3b dropped the `layout.size() >=
///    MEDIUM_REALLOC_PROMOTION_THRESHOLD` term that used to ride inside this
///    `if`: the physical kind alone decides now, because a
///    promoted-and-grown block can be freed with a layout BELOW the
///    threshold. The `cfg!(feature = "hardened")` widening itself (a contract
///    violation can use ANY small layout, not just a >= threshold one) stays,
///    and stays pinned RED by `regression_hardened_large_kind_own_free`
///    (2 MiB Large freed with a 64-byte layout aliased via the magazine when
///    the size gate skipped `kind_at`).
/// 2. **F7 branch (B)** (`hardened && !promotion-reachable`, R18-3 task
///    #330): when promotion is compiled OUT, a legitimate
///    Large-with-small-layout is structurally unreachable, but the
///    ILLEGITIMATE case (a `GlobalAlloc`-contract violation) is still
///    reachable — any Large-segment hit under a small-classified `layout`
///    is a counted no-op. Mutually exclusive with branch (A) by
///    construction (branch (A) requires promotion ON; branch (B) requires
///    promotion OFF) — together they cover every `hardened` build and every
///    promotion build. Under plain `production` (neither `hardened` nor
///    promotion) BOTH compile out and the Ph3b pre-route above takes over
///    instead, paying the single `BlockKind`/`kind_at` read it needs.
///    R22-12 (task #363) shares ONE counter (`HARDENED_LARGE_NOOP_COUNT`)
///    between both branches' rejection paths.
/// 3. **H1** (task #167, `hardened`): a block start of class `c` always
///    sits at a segment offset that is a whole multiple of `block_size(c)`
///    (carve aligns the bump to `block_size`) — an INTERIOR pointer
///    (`off % block_size(c) != 0`) is BLIND to the M2 byte oracle below
///    (the state byte is indexed at 16 B granularity, so an interior
///    offset that is still 16 B-aligned reads the START granule's
///    `encode(c, LIVE)` byte, falling through to a push that later hands
///    out a mid-block address — silent aliasing). Rejected as a no-op. Costs a
///    real `%` by a non-power-of-two divisor (~tens of cycles) on every
///    small free, so `hardened`-gated (never on the production hot path).
/// 4. **M2 oracle 1 — in-magazine double-free** (Э6, P6.1; always): an O(1)
///    scan of the magazine's resident slots (the former RAD-5/E4 residency
///    bitmap became the per-granule state byte with B4 (в)), replacing the
///    pre-Э6 per-heap-key-stamped-into-the-block-body filter design, which
///    was UNSOUND under user writes (a user write to the stamped bytes made
///    a later double-free skip the oracle and double-issue the pointer).
///    `off`/`meta` computed here are reused by the byte oracle below.
/// 5. **M2 oracle 1.5** (always): uncarved/stale-free (`off >= bump`) — a
///    block carved into a segment later decommitted+reset has `off >= bump`
///    (the reset zeroed the state bytes, so the byte oracle below would NOT
///    catch it); parity with `dealloc_small` (`alloc_core.rs`).
/// 6. **M2 oracle 2 — the state byte** (always): the exact
///    `encode(class, LIVE)` compare, catching an in-magazine OR
///    flushed-then-double-freed block (any non-LIVE byte — MAG, FREE or
///    zero — rejects). Order 4-then-6 is load-bearing (unflushed resting
///    place first, flushed resting place second) — do NOT reorder.
///
/// **Residual M2 limit:** these guards recognize current magazine residency
/// and free-list state, not an earlier allocation instance. They do not
/// guarantee detection of own-thread duplicate free/reissue before a pending
/// sidecar record is reclaimed. That schedule violates the unsafe deallocation
/// contract. Task #164/X7's ring guard and residual-test references are
/// historical, not current coverage; see
/// `RING_MAGAZINE_XTHREAD_DOUBLE_FREE_FIX.md` §8.4 for that design history.
#[cfg(all(feature = "alloc-global", feature = "fastbin"))]
#[inline(always)]
// R25-1: holds one scoped `unsafe` block (the hardened Large-layout header
// reads below) behind the own-base classification guard.
#[allow(unsafe_code)]
pub(super) fn small_free_guard(
    base: *mut u8,
    ptr: *mut u8,
    c: usize,
    layout: Layout,
) -> SmallFreeGuard {
    #[cfg(feature = "hardened")]
    use crate::alloc_core::size_classes::SizeClasses;

    // R6-T16: `layout` is consumed only by the promotion-routed branch (A)
    // below; shim the unused-parameter lint exactly where that branch
    // compiles out (the macro is the predicate's single textual source).
    medium_promotion_unreachable! {
        let _ = layout;
    }

    // SAFETY: `base` is the aligned base of a live segment with an initialized header (owner-side free classification path; `BlockKind::of` # Safety).
    let kind = unsafe { BlockKind::of(base, Some(c)) };

    // ── Ph3b: physical-Large routing when the F7 branches do not ─────────
    // The segment header's `kind` byte — not the caller's layout, and not a
    // layout-size threshold — decides. Branches (A)/(B) below are
    // `medium_promotion_reachable!` / `hardened` gated, so under plain
    // `production` (neither `hardened` nor promotion) BOTH compile out and a
    // Large-segment block freed with a small-classified layout fell straight
    // through to the M2 oracles and the magazine push, reading and writing
    // the Large block's own PAYLOAD as bitmap state. This ONE extra arm
    // closes that gap with the SAME `BlockKind` read the F7 branches use,
    // and is compiled in exactly when neither of them is — no duplicated
    // `kind_at` read, and no second answer to "is this block Large".
    //
    // The predicate is the NEGATION of the F7 gate union
    // (`hardened || promotion`) — R6-T20: generated by the
    // `medium_promotion_unreachable!` macro, with the `alloc-global` +
    // `fastbin` + `not(hardened)` terms riding as ordinary `#[cfg]`
    // attributes inside the invocation (multiple cfg attributes AND).
    medium_promotion_unreachable! {
        #[cfg(feature = "alloc-global")]
        #[cfg(feature = "fastbin")]
        #[cfg(not(feature = "hardened"))]
        if matches!(&kind, BlockKind::Large) {
            // SEC-03: only this already-selected Large arm reads payload geometry.
            #[cfg(any(feature = "misuse-checks", debug_assertions))]
            // SAFETY: `base` is the aligned base of this owner's live Large
            // segment with an initialized header (own-base dealloc path,
            // post `BlockKind::Large` classification; header read stays
            // within the live mapped header; `ptr` is never dereferenced).
            if unsafe { crate::alloc_core::AllocCore::reject_large_interior_free(base, ptr) } {
                crate::alloc_core::state_byte::StateByte::shadow_reject(
                    b"sefer-alloc: misuse check rejected a Large free of an interior pointer in safe mode\n",
                );
                return SmallFreeGuard::RejectNoOp;
            }
            return SmallFreeGuard::RouteToLargeFree;
        }
    }

    // ── F7 branch (A): promoted-Large routing (correctness-required) ──
    // See this function's own doc comment above (point 1) for the full
    // case-split rationale.
    medium_promotion_reachable! {
    {
        if matches!(&kind, BlockKind::Large) {
            if !cfg!(feature = "hardened")
                // SAFETY: `base` is the aligned base of this owner's live
                // Large segment with an initialized header (own-base
                // dealloc path, post `BlockKind::Large` classification).
                || unsafe { super::dealloc::large_layout_matches(base, layout) }
            {
                // Preserve hardened layout rejection below: only a layout
                // accepted for Large routing reaches the address rejection.
                #[cfg(any(feature = "misuse-checks", debug_assertions))]
                // SAFETY: `base` is the aligned base of this owner's live
                // Large segment with an initialized header (own-base
                // dealloc path, post `BlockKind::Large` classification and
                // hardened layout acceptance; header read stays within the
                // live mapped header; `ptr` is never dereferenced).
                if unsafe { crate::alloc_core::AllocCore::reject_large_interior_free(base, ptr) } {
                    crate::alloc_core::state_byte::StateByte::shadow_reject(
                        b"sefer-alloc: misuse check rejected a Large free of an interior pointer in safe mode\n",
                    );
                    return SmallFreeGuard::RejectNoOp;
                }
                return SmallFreeGuard::RouteToLargeFree;
            }
            #[cfg(feature = "alloc-stats")]
            HARDENED_LARGE_NOOP_COUNT.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            return SmallFreeGuard::RejectNoOp;
        }
    }
    }

    // ── F7 branch (B): hardened-only, promotion unreachable ──
    // R6-T20: the `hardened ∧ not(<promotion-predicate>)` gate is generated
    // by the `medium_promotion_unreachable!` macro plus an ordinary
    // `#[cfg]` attribute inside the invocation (multiple cfg attributes
    // AND).
    medium_promotion_unreachable! {
        #[cfg(feature = "hardened")]
        {
            if matches!(&kind, BlockKind::Large) {
                // A Large block shrunk in place on OOM keeps its segment and
                // records the small size, so its own layout must free it.
                // SAFETY: as in branch (A); `ptr` is never dereferenced.
                if unsafe {
                    super::dealloc::large_layout_matches(base, layout)
                        && !crate::alloc_core::AllocCore::reject_large_interior_free(base, ptr)
                } {
                    return SmallFreeGuard::RouteToLargeFree;
                }
                #[cfg(feature = "alloc-stats")]
                HARDENED_LARGE_NOOP_COUNT.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
                return SmallFreeGuard::RejectNoOp;
            }
        }
    }

    // ── R6-T33 (review R6-CR-7): an untrusted segment kind ──
    // A `kind` byte that is not a legitimate discriminant decodes to
    // `BlockKind::Unknown`. The substrate free (`mem_impl.rs`) treats the same
    // case as a no-op (reject-not-guess); the magazine path must not run the
    // M2 oracles below against a segment whose real kind it cannot trust —
    // they would read the state bytes and `bump` as if Small and hand the
    // block to the magazine. One compare on the already-read `kind`.
    if matches!(&kind, BlockKind::Unknown) {
        return SmallFreeGuard::RejectNoOp;
    }

    // ── H1 (task #167): interior-pointer guard (HARDENED) ──
    #[cfg(feature = "hardened")]
    {
        let off_h = (ptr as usize).wrapping_sub(base as usize);
        let bs = SizeClasses::block_size(c);
        if !off_h.is_multiple_of(bs) {
            return SmallFreeGuard::RejectNoOp;
        }
    }

    // ── M2 double-free guard (Э6, P6.1) — see
    // `dealloc_own_thread_with_base`'s doc comment for the full design
    // rationale (order is load-bearing: in-magazine, THEN stale-free, THEN
    // flushed-bitmap).
    let off = (ptr as usize - base as usize) as u32;
    // Without `misuse-checks` (release) the payload-start and `bump` bounds below, like the state byte,
    // only reject a pointer the allocator never issued.
    #[cfg(any(feature = "misuse-checks", debug_assertions))]
    // SAFETY: `base` is a canonical registered root obtained under the allocator's table/route ownership protocol; the caller keeps the mapping live for every use of the returned metadata view (`SegmentMeta::new` # Safety).
    let meta = unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) };
    #[cfg(any(feature = "misuse-checks", debug_assertions))]
    {
        let payload_start = if matches!(&kind, BlockKind::Primordial) {
            SegmentLayout::primordial_meta_end()
        } else {
            SegmentLayout::small_meta_end()
        };
        if (off as usize) < payload_start {
            crate::alloc_core::state_byte::StateByte::shadow_reject(
                b"sefer-alloc: misuse check rejected a free in safe mode (small_free_guard payload start)\n",
            );
            return SmallFreeGuard::RejectNoOp;
        }
    }
    // B4 variant (в): the M2 double-free oracles collapse into ONE check on
    // the authoritative STATE BYTE. The alignment check above (H1, hardened)
    // plus the byte's class field (encoded at every issue site) subsume the
    // former `divides`/`small_class_matches` class-identity precursor; the
    // single reject below covers both the in-magazine and the stale-free
    // double-free cases (state MAG or FREE ⇒ not the caller's LIVE block).
    // F1 (review, B4 state-byte): an UNCONDITIONAL misalignment reject. The
    // byte is indexed `off >> 4`, so an interior offset `p+1..p+15` (without
    // `hardened`'s H1 stride check) indexes the START granule `p` and reads
    // `encode(c, LIVE)` — it would sail into the magazine push with `p+8`.
    // The base rejected these via `SizeClasses::divides` in the Accept
    // branch; here the reject collapses into the same single hot branch as
    // the byte compare (one OR / one branch — the hot path does not grow).
    // With invariant И1 (zero at every non-start granule) the alignment check
    // plus the exact byte compare is equivalent to the former `divides` +
    // class-identity pair.
    // F4 (review): the reject-reason split lives ONLY on this cold path.
    // `MAG`/`FREE`/zero (state) rejects and the remaining former
    // `RejectNoOp` sources reject with the base's increment
    // (`RejectNoOp`). MISALIGNED rejects match the base exactly: it
    // classified them via `divides` in the Accept branch and returned
    // WITHOUT bumping `LOCAL_REJECT_FREES`. The same holds for an ALIGNED
    // byte whose state is LIVE but whose CLASS field differs — the base's
    // wrong-class Accept-branch reject. Both surface as
    // `RejectNoOpSilent` (callers treat it identically minus the counter).
    // Without `misuse-checks` (release) the byte is neither written nor read.
    #[cfg(any(feature = "misuse-checks", debug_assertions))]
    // SAFETY: The owner lookup (or lane) matches this Small/Primordial
    // root to the pointer's aligned segment key, so off < SEGMENT before
    // the bump check. The live owner state array is initialized.
    let byte = unsafe { meta.state_byte().read(off) };
    #[cfg(any(feature = "misuse-checks", debug_assertions))]
    let expected = crate::alloc_core::state_byte::StateByte::encode(
        c,
        crate::alloc_core::state_byte::StateByte::LIVE,
    );
    if (off & (crate::alloc_core::size_classes::MIN_BLOCK as u32 - 1)) != 0 {
        return SmallFreeGuard::RejectNoOpSilent;
    }
    #[cfg(any(feature = "misuse-checks", debug_assertions))]
    if byte != expected {
        crate::alloc_core::state_byte::StateByte::shadow_reject(
            b"sefer-alloc: misuse check rejected a free in safe mode (small_free_guard)\n",
        );
        if byte != 0 && (byte >> 6) == crate::alloc_core::state_byte::StateByte::LIVE {
            return SmallFreeGuard::RejectNoOpSilent;
        }
        if byte == 0 {
            if (off as usize) < meta.bump_of() {
                return SmallFreeGuard::RejectNoOpSilent;
            }
            return SmallFreeGuard::RejectNoOp;
        }
        return SmallFreeGuard::RejectNoOp;
    }
    #[cfg(any(feature = "misuse-checks", debug_assertions))]
    if (off as usize) >= meta.bump_of() {
        crate::alloc_core::state_byte::StateByte::shadow_reject(
            b"sefer-alloc: misuse check rejected a free in safe mode (small_free_guard bump)\n",
        );
        return SmallFreeGuard::RejectNoOp;
    }

    SmallFreeGuard::Accept { off }
}

// `HARDENED_LARGE_NOOP_COUNT` stayed in the sibling `dealloc` module with
// the rest of the former file head (R6-T20: the `medium_promotion_reachable!`
// macro moved to the crate-wide single source of truth
// `alloc_core::config::medium_promotion`). The counter is used only at the
// two `alloc-stats`-gated `fetch_add` sites (branch (A) / branch (B)), so
// its import carries `alloc-stats ∧ (hardened ∪ promotion)`. R6-T20 spells
// that union as TWO mutually exclusive imports — branch (A) needs the
// promotion predicate, branch (B) needs `hardened ∧ ¬promotion`, and the
// two can never hold together — so both sides share the macro predicates
// instead of a third hand-written copy; multiple cfg attributes AND, and
// the two sets' union is exactly the original `any(hardened, promotion)`
// term.
use crate::alloc_core::{medium_promotion_reachable, medium_promotion_unreachable};
medium_promotion_reachable! {
    #[cfg(feature = "alloc-stats")]
    use super::dealloc::HARDENED_LARGE_NOOP_COUNT;
}
medium_promotion_unreachable! {
    #[cfg(all(feature = "alloc-stats", feature = "hardened"))]
    use super::dealloc::HARDENED_LARGE_NOOP_COUNT;
}

#[cfg(all(feature = "alloc-global", feature = "fastbin"))]
#[cold]
#[inline(never)]
fn route_to_large_free(core: &mut HeapCore, block: *mut u8, layout: Layout, root: *mut u8) {
    // SAFETY: this own-thread body is reached only
    // from `HeapCore::dealloc`, an `unsafe fn` whose
    // caller bound the block/layout to the free contract;
    // the witness retains the table-derived root.
    // The substrate routes by
    // `kind` (Large) and frees the segment via
    // `span_usable`, ignoring the layout.
    #[allow(unsafe_code)]
    // R6-MS-1/2: unsafe call into `AllocCore::dealloc_at_base`.
    unsafe {
        // PF-10: `root` is the table-derived canonical root from the
        // `OwnedBlock` witness; do not re-resolve it in the substrate.
        // The entry `debug_assert_eq!(canonical_root_for(block), Some(root))`
        // already proves the precondition.
        core.core.dealloc_at_base(block, layout, root)
    };
}

impl HeapCore {
    /// Own-thread free consumes a table-derived root/block witness without
    /// repeating the mutable canonical lookup. The allocation stays live
    /// until this call; magazine and bitmap guards are unchanged.
    ///
    /// Only compiled under fastbin (the magazine path).
    #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
    #[inline(always)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub(crate) fn dealloc_own_thread_with_base(&mut self, owned: OwnedBlock, layout: Layout) {
        let (root, block) = (owned.root(), owned.block());
        debug_assert_eq!(self.core.canonical_root_for(block), Some(root));
        {
            use crate::alloc_core::size_classes::{SizeClasses, MIN_BLOCK};
            use crate::registry::heap_core::state::tcache::{FREE_PARK_CAP, TCACHE_CAP};
            let size = layout.size().max(MIN_BLOCK);
            let align = layout.align();
            // C1 (0.3.0): gate removed — see the matching comment in `alloc`'s
            // magazine fast path above for the full soundness argument
            // (`class_for` guarantees `block_size % align == 0` for any
            // `Some(c)` it returns, so keying the magazine by class alone is
            // sound for any align it accepted, not just align<=16).
            //
            // Ph3b: the class is computed first because the magazine push
            // below needs it, but it NO LONGER decides Small-vs-Large —
            // `small_free_guard` does, from the segment header's `kind` byte
            // via `BlockKind` (see its F7 branch and the pre-route above it).
            {
                if let Some(c) = SizeClasses::class_for(size, align) {
                    let cnt = self.tcache.classes[c].count as usize;

                    // Task #2002: F7 (task #25; R17-4/task #321; R18-3/task
                    // #330) Large-kind routing, H1 (task #167) interior-pointer
                    // guard, and the M2 (Э6, P6.1) double-free oracle pair —
                    // now the shared `small_free_guard` this file defines
                    // above, called identically from `dealloc_batch_small`
                    // (`free/dealloc_batch.rs`). See that function's doc
                    // comment for the full guard-by-guard rationale (case
                    // split for F7's legitimate-promotion vs. contract-
                    // violation branches, H1's interior-pointer blind spot in
                    // the M2 oracles, the Э6 double-free-oracle redesign
                    // history, and the RESIDUAL M2 LIMIT this pair does NOT
                    // cover — task #164/X7).
                    let (off, meta) = match small_free_guard(root, block, c, layout) {
                        SmallFreeGuard::Accept { off } => {
                            // B4 variant (в): the state byte encodes the class
                            // at every issue site, and `small_free_guard`
                            // requires an exact LIVE match on (class, state) —
                            // the former `small_class_matches`/`divides`
                            // class-identity re-check is subsumed.
                            // SAFETY: `base` is a canonical registered root obtained under the allocator's table/route ownership protocol; the caller keeps the mapping live for every use of the returned metadata view (`SegmentMeta::new` # Safety).
                            (off, unsafe {
                                crate::alloc_core::segment_header::SegmentMeta::new(root)
                            })
                        }
                        SmallFreeGuard::RejectNoOp => {
                            // R6-T55: local no-op reject — internal counter,
                            // not the public foreign/unroutable stat. The
                            // guard's Large-interior cases surface HERE, so
                            // this is one increment per rejected free.
                            #[cfg(any(feature = "internals", feature = "bench-internals"))]
                            crate::alloc_core::LOCAL_REJECT_FREES
                                .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
                            return;
                        }
                        // F4: the base's wrong-class Accept-branch reject did
                        // not bump the counter — same no-op, no increment.
                        SmallFreeGuard::RejectNoOpSilent => {
                            return;
                        }
                        SmallFreeGuard::RouteToLargeFree => {
                            route_to_large_free(self, block, layout, root);
                            return;
                        }
                    };

                    // R1-01: free-side byte budget. `cap` is `TCACHE_CAP` for
                    // small classes (unchanged behaviour) and smaller for
                    // large small-classes, mirroring D3's refill-side budget
                    // — see `FREE_PARK_CAP`'s doc comment.
                    let cap = FREE_PARK_CAP[c] as usize;
                    if cnt < cap {
                        // Legit free → push. NO key stamp, NO block-body write.
                        //
                        // B4 variant (в): mark this block MAG in the state
                        // byte (was RAD-5's magazine-bitmap set).
                        // SAFETY: The owner guard accepted this aligned in-segment LIVE
                        // start and its class. The push commits LIVE -> MAG.
                        unsafe {
                            meta.state_byte().write(
                                off,
                                c,
                                crate::alloc_core::state_byte::StateByte::MAG,
                            )
                        };
                        // R6-T13: identity mask (`cnt < cap <= TCACHE_CAP`); skips bounds check.
                        self.tcache.classes[c].slots[cnt & (TCACHE_CAP - 1)] = block;
                        self.tcache.classes[c].count = (cnt + 1) as u8;
                        // R13-3 (task #273): a pushed-back block was
                        // previously issued (it is being FREED right now) —
                        // by the dispatch conjunct (§2 of both virgin-skip
                        // design docs) it is NEVER virgin, regardless of the
                        // bit any earlier occupant of physical slot `cnt`
                        // left behind. `PerClass::virgin_mask`'s own
                        // invariant ("bits >= count are 0") already
                        // guarantees bit `cnt` reads 0 here (it was `>=
                        // count` the instant before this push bumped
                        // `count`) — this is a defensive no-op AND, not a
                        // load-bearing clear, kept explicit so the invariant
                        // is visibly re-asserted at every mutation site
                        // rather than relying on readers to re-derive it.
                        #[cfg(feature = "virgin-zero-skip")]
                        {
                            self.tcache.classes[c].virgin_mask &=
                                !crate::registry::heap_core::state::tcache::virgin_bit(cnt);
                        }
                        return;
                    }
                    // B1-c: magazine full (depot park, R1-01 swap-top, overflow
                    // half-flush) runs out of line, so the push fast path above
                    // keeps no callee-saved registers. Same order, same guards.
                    self.free_magazine_park(c, cnt, off, root, block);
                    return;
                }
            }
        }
        // Large / non-small / non-fastbin: free directly at the witness root.
        // PF-10: `root` is the table-derived canonical root from the
        // `OwnedBlock` witness; do not re-resolve it in the substrate.
        // SAFETY: dealloc/realloc callers keep the witnessed allocation live
        // and bind its block/layout to the free contract. The magazine guards
        // returned above for small fastbin blocks. The entry
        // `debug_assert_eq!(canonical_root_for(block), Some(root))` proves the
        // precondition.
        #[allow(unsafe_code)] // R6-MS-1/2: unsafe call into `AllocCore::dealloc_at_base`.
        unsafe {
            self.core.dealloc_at_base(block, layout, root)
        };
    }
}

#[cfg(all(feature = "alloc-global", feature = "fastbin"))]
impl HeapCore {
    /// WB-3: the full-magazine dispatcher. Parks the full magazine into the
    /// floor while it has room, or into the overflow ring when
    /// `DepotOverflow::park_simple`
    /// takes the steady case — the same writes the generic
    /// `depot_park` / `park_overflow` / `depot_tick` chain makes there, with no
    /// call in between — and then starts the next magazine with `block`.
    /// Every other case goes to the unchanged `Self::free_magazine_full`.
    #[cold]
    #[inline(never)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    fn free_magazine_park(
        &mut self,
        c: usize,
        cnt: usize,
        off: u32,
        root: *mut u8,
        block: *mut u8,
    ) {
        use crate::registry::heap_core::state::depot::{parks_magazines, DEPOT_K};
        use crate::registry::heap_core::state::tcache::{keep_newest, park_depth, xfer};
        if cnt == park_depth(c) && parks_magazines(c) {
            #[cfg(feature = "alloc-decommit")]
            let budget = self.depot_budget as usize;
            if let Some(depot) = self.depot.as_deref_mut() {
                let class = &mut self.tcache.classes[c];
                // `depot_may_park`: the floor has room or the overflow is open.
                let parked = (class.parked as u16) < class.limit
                    && if class.parked < DEPOT_K[c] {
                        // `depot_park`'s floor arm.
                        let ok = depot.depot_park(c, &mut class.parked, xfer(&class.slots));
                        #[cfg(feature = "alloc-decommit")]
                        {
                            class.marks |= crate::registry::heap_core::state::tcache::MARK_FLOOR;
                        }
                        ok
                    } else {
                        // `park_overflow`'s steady case (the floor is full).
                        #[cfg(feature = "alloc-decommit")]
                        {
                            let ok = depot.ovf.park_simple(c, xfer(&class.slots), budget);
                            if ok {
                                class.ovf = 1;
                            }
                            ok
                        }
                        #[cfg(not(feature = "alloc-decommit"))]
                        {
                            false
                        }
                    };
                if parked {
                    #[cfg(feature = "virgin-zero-skip")]
                    {
                        class.virgin_mask = 0;
                    }
                    let i = keep_newest(&mut class.slots, c);
                    class.slots[i] = block;
                    class.count = (i + 1) as u8;
                    // SAFETY: The guard or fast lane accepted this aligned LIVE
                    // start and class in the live owner root. The push records MAG.
                    unsafe {
                        crate::alloc_core::segment_header::SegmentMeta::new(root)
                            .state_byte()
                            .write(off, c, crate::alloc_core::state_byte::StateByte::MAG)
                    };
                    return;
                }
            }
        }
        self.free_magazine_full(c, cnt, off, root, block);
    }

    /// The full-magazine tail of `dealloc_own_thread_with_base`
    /// (B1-c): `small_free_guard` already accepted `block` (class `c`, offset
    /// `off` in the segment at `root`) and the push found `cnt == FREE_PARK_CAP[c]`.
    /// AS-1: the fast lane's full-magazine exit. Four arguments keep the
    /// lane's call a register-only sibcall on Win64; `cnt` and `off` are
    /// re-derived here.
    #[cfg(not(feature = "hardened"))]
    #[cold]
    #[inline(never)]
    pub(super) fn free_magazine_full_fast(&mut self, c: usize, root: *mut u8, block: *mut u8) {
        use crate::registry::heap_core::state::tcache::{full_depth, FREE_PARK_CAP};
        let cnt = self.tcache.classes[c].count as usize;
        let off = block.addr().wrapping_sub(root.addr()) as u32;
        // P590: with `parked >= limit` neither park arm of
        // `free_magazine_park` runs (both need `depot_may_park`), so it would
        // fall through to `free_magazine_full` unchanged; go there directly.
        if !self.depot_may_park(c) {
            // The overflow half-flush (`cnt == cap == full_depth(c)`) whose
            // oldest slot shares the freed block's segment tries the
            // same-segment flush at `root`; one load rejects a scattered half.
            if cnt == full_depth(c)
                && FREE_PARK_CAP[c] as usize == full_depth(c)
                && (self.tcache.classes[c].slots[0].addr() ^ root.addr())
                    < crate::alloc_core::os::SEGMENT
            {
                return self.free_magazine_half_at_root(c, off, root, block);
            }
            return self.free_magazine_full(c, cnt, off, root, block);
        }
        self.free_magazine_park(c, cnt, off, root, block);
    }

    /// P590: `free_magazine_full`'s overflow arm (`cnt == cap == TCACHE_CAP`,
    /// the depot declined) for a magazine whose oldest slot shares the freed
    /// block's segment: when the whole half `slots[0..FLUSH_N]` does, it is
    /// flushed at `root` with no lookup, then compacted and `block` pushed
    /// exactly as there; otherwise the unchanged `free_magazine_full` runs.
    #[cfg(not(feature = "hardened"))]
    #[cold]
    #[inline(never)]
    fn free_magazine_half_at_root(&mut self, c: usize, off: u32, root: *mut u8, block: *mut u8) {
        use crate::registry::heap_core::state::tcache::full_depth;
        if !self.flush_half_at_root(c, root) {
            return self.free_magazine_full(c, full_depth(c), off, root, block);
        }
        self.magazine_compact_push(c, off, root, block);
    }

    /// The overflow tail shared by `free_magazine_full` and (P590)
    /// `free_magazine_half_at_root`, after `slots[0..flush_n(c)]` was flushed:
    /// compact the upper half down and push `block` (class `c`, offset `off`
    /// in the segment at `root`).
    #[inline(always)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    fn magazine_compact_push(&mut self, c: usize, off: u32, root: *mut u8, block: *mut u8) {
        use crate::registry::heap_core::state::tcache::{flush_n, full_depth};
        // SAFETY: `base` is a canonical registered root obtained under the allocator's table/route ownership protocol; the caller keeps the mapping live for every use of the returned metadata view (`SegmentMeta::new` # Safety).
        let meta = unsafe { crate::alloc_core::segment_header::SegmentMeta::new(root) };
        // Compact: shift entries [FLUSH_N..CAP] down to [0..CAP-FLUSH_N].
        let flushed = flush_n(c);
        let remaining = full_depth(c) - flushed;
        for i in 0..remaining {
            self.tcache.classes[c].slots[i] = self.tcache.classes[c].slots[i + flushed];
        }
        // R13-3 (task #273): the virgin mask undergoes the IDENTICAL shift as
        // `slots`; the flushed low half is dropped, not kept.
        #[cfg(feature = "virgin-zero-skip")]
        {
            crate::registry::heap_core::state::tcache::virgin_after_flush(
                &mut self.tcache.classes[c].virgin_mask,
                flushed,
            );
        }
        // Push (Э6: NO key stamp, NO block-body write). The oracles
        // above already ran before this overflow branch, so a
        // double-free is caught even when the magazine is full.
        // RAD-5: mark the newly-pushed block magazine-resident.
        // B4 (в): MAG in the state byte.
        // SAFETY: The accepted aligned LIVE start and its class are unchanged;
        // the owner push commits LIVE -> MAG.
        unsafe {
            meta.state_byte()
                .write(off, c, crate::alloc_core::state_byte::StateByte::MAG)
        };
        self.tcache.classes[c].slots[remaining] = block;
        self.tcache.classes[c].count = (remaining + 1) as u8;
        // R13-3: the newly-pushed block is a freed (previously
        // issued) block — never virgin (dispatch conjunct), same
        // reasoning as the non-overflow push arm above. Clear bit
        // `remaining` explicitly: after the `>>= FLUSH_N` shift
        // above, that bit holds whatever was at pre-shift index
        // `remaining + FLUSH_N` (`== TCACHE_CAP`, i.e. always 0 by
        // the mask invariant since no valid slot index reaches
        // `TCACHE_CAP`) — so this is defensive, not load-bearing,
        // matching the non-overflow arm's identical comment.
        #[cfg(feature = "virgin-zero-skip")]
        {
            self.tcache.classes[c].virgin_mask &=
                !crate::registry::heap_core::state::tcache::virgin_bit(remaining);
        }
    }

    /// P590: flush `slots[0..FLUSH_N]` at `root` when every one of them lies
    /// in the segment of the block being freed, whose canonical root `root`
    /// the caller holds: the one same-segment run that `flush_class_internal`
    /// would find, flushed with no lookup. Returns `false`, having written
    /// nothing, when the half spans another segment (or, under
    /// `bench-internals`, while a flush-ablation window is armed).
    #[cfg(not(feature = "hardened"))]
    #[inline(always)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    fn flush_half_at_root(&mut self, c: usize, root: *mut u8) -> bool {
        use crate::registry::heap_core::state::tcache::flush_n;
        let flushed = flush_n(c);
        let k = root.addr();
        debug_assert_eq!(k & (crate::alloc_core::os::SEGMENT - 1), 0);
        // One OR over the half: zero bits above the segment mask iff every
        // slot shares `root`'s SEGMENT-aligned window (a null slot cannot,
        // since `k >= SEGMENT`).
        let spread = self.tcache.classes[c].slots[..flushed]
            .iter()
            .fold(0usize, |acc, p| acc | (p.addr() ^ k));
        if spread >= crate::alloc_core::os::SEGMENT {
            return false;
        }
        #[cfg(feature = "bench-internals")]
        {
            if crate::registry::heap_core::diag::flush_ablate::ablate_active() {
                return false;
            }
            crate::registry::heap_core::diag::flush_ablate::record_real_flush(c, flushed);
        }
        // SAFETY (R6-MS-3): every slot in `slots[0..FLUSH_N]` is a valid live
        // small-class-`c` allocation owned by this core's magazine, returned
        // once here, exactly as on the generic flush. The test above puts each
        // in `root`'s segment; `root` is the table-derived canonical root of
        // the block being freed, which this owner borrow keeps registered.
        let recycled = unsafe {
            self.core
                .flush_class_at_root(c, root, &self.tcache.classes[c].slots[..flushed])
        };
        // The block being freed still holds its credit in this segment, so
        // the flush cannot empty it.
        debug_assert!(
            !recycled,
            "P590: same-segment half-flush emptied the segment"
        );
        let _ = recycled;
        true
    }

    #[cold]
    #[inline(never)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    fn free_magazine_full(
        &mut self,
        c: usize,
        cnt: usize,
        off: u32,
        root: *mut u8,
        block: *mut u8,
    ) {
        use crate::registry::heap_core::state::tcache::{
            flush_n, full_depth, kept_after_park, park_depth, FREE_PARK_CAP,
        };
        let cap = FREE_PARK_CAP[c] as usize;
        // SAFETY: `base` is a canonical registered root obtained under the allocator's table/route ownership protocol; the caller keeps the mapping live for every use of the returned metadata view (`SegmentMeta::new` # Safety).
        let meta = unsafe { crate::alloc_core::segment_header::SegmentMeta::new(root) };
        // B4 depot (DP-3): park the full magazine whole (cold),
        // then `block` starts the next one. `block` itself is not
        // parked into a body-write path: only `slots` pointers move.
        // G1-K7: `depot_park` fills the floor, then the overflow within the
        // heap's budget; the inline gate skips the cold call once full. An
        // overflow park counts its decay event inside the cold helper, after
        // the ring owns the magazine; it touches only older records.
        if cnt == park_depth(c) && self.depot_may_park(c) && self.depot_park(c) {
            // SAFETY: The guard or fast lane accepted the bounded aligned
            // LIVE start and class; parking commits LIVE -> MAG.
            unsafe {
                meta.state_byte()
                    .write(off, c, crate::alloc_core::state_byte::StateByte::MAG)
            };
            let i = kept_after_park(c);
            self.tcache.classes[c].slots[i] = block;
            self.tcache.classes[c].count = (i + 1) as u8;
            // `depot_park` cleared the mask; `block` is not virgin.
            return;
        }
        // ── R1-01: free-side byte-budget cap reached ───────
        // `cnt == cap < TCACHE_CAP`: this class's per-refill byte
        // budget (`FREE_PARK_CAP`) is exhausted, but the physical
        // magazine array is not — do NOT grow past `cap` (that
        // would re-open the D3 gap: parking more bytes on the
        // free side than a refill ever would). O(1) swap-top:
        // the magazine evicts its TOP block to the substrate and
        // the currently-freed block takes its slot, so the
        // budget is preserved (depth stays at exactly `cap`).
        //
        // The flushed block must NOT be `block` itself: `block`'s
        // body still belongs to the live `Box::drop`/dealloc
        // frame (P1-box / item 164) — `flush_run` writes `next`
        // into the block body (`Node::write_next`), which is the
        // R1-01 UB. The evicted block has long been resident in
        // the magazine and its frame is complete, so writing its
        // body is safe. The M2 oracles (`small_free_guard`)
        // already ran above; their order is unchanged.
        // Keep both expansions: bench-internals interception and feature-off production require different expansions.
        macro_rules! flush_class_internal {
            ($blocks:expr, $len:expr) => {{
                #[cfg(feature = "bench-internals")]
                let flush_ablated = crate::registry::heap_core::diag::flush_ablate::ablate_active()
                    && crate::registry::heap_core::diag::flush_ablate::divert(c, $blocks, self);
                #[cfg(feature = "bench-internals")]
                if !flush_ablated {
                    crate::registry::heap_core::diag::flush_ablate::record_real_flush(c, $len);
                    unsafe {
                        self.core.flush_class_internal(c, $blocks);
                    }
                }
                #[cfg(not(feature = "bench-internals"))]
                {
                    unsafe {
                        self.core.flush_class_internal(c, $blocks);
                    }
                }
            }};
        }
        if cap < full_depth(c) {
            let evicted = self.tcache.classes[c].slots[cnt - 1];
            // B4 (в): the evicted block LEAVES the magazine; its
            // MAG → FREE state-byte transition is committed by
            // `flush_run` inside the flush below (as on the
            // overflow path), so no separate clear happens here.
            debug_assert_eq!(
                self.core.canonical_root_for(evicted),
                Some(crate::alloc_core::os::segment_base_of_ptr(evicted)),
                "evicted magazine block must map to its segment base"
            );
            // P461: while an ablation window is armed, this ONE-ELEMENT flush
            // is diverted; otherwise it is flushed here at its original position.
            // SAFETY (R6-MS-3): `evicted` is a valid,
            // currently-live small-class-`c` allocation owned by
            // this heap's magazine (parked there by an earlier
            // free; its state byte reads MAG) — freed exactly
            // once here via a one-element batch, same guarantee
            // as the overflow path's flush of resident slots
            // below.
            flush_class_internal!(core::slice::from_ref(&evicted), 1);
            // The current block takes the evicted slot; `count`
            // is unchanged — the magazine still holds exactly
            // `cap` blocks (byte budget preserved).
            self.tcache.classes[c].slots[cnt - 1] = block;
            // B4 (в): the current block ENTERS the magazine —
            // commit LIVE → MAG (as on the push path above;
            // `meta`/`off` come from the guard). Metadata only:
            // the block body is not touched (R1-01).
            // SAFETY: The same accepted LIVE start is now entering the
            // magazine. The owner still holds its segment.
            unsafe {
                meta.state_byte()
                    .write(off, c, crate::alloc_core::state_byte::StateByte::MAG)
            };
            // R13-3 analogue: like the push path above, both the
            // current block (being FREED right now) and the
            // evicted block (previously issued from the
            // magazine) are NEVER virgin — defensive no-op AND,
            // kept explicit so the invariant is visibly
            // re-asserted at every mutation site.
            #[cfg(feature = "virgin-zero-skip")]
            {
                self.tcache.classes[c].virgin_mask &=
                    !crate::registry::heap_core::state::tcache::virgin_bit(cnt - 1);
            }
            #[cfg(feature = "bench-internals")]
            crate::registry::heap_core::diag::R1_01_CAP_ROUTE_FREES
                .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            return;
        }
        // ── Magazine overflow (cnt == full_depth(c)) ───────
        // P3 (task #147): the P7 dealloc-side bulk-mode bypass is
        // RETIRED together with the alloc-side bypass and the
        // `alloc_streak` counter. That branch fired only when the
        // alloc side had advanced the streak past BULK_THRESHOLD;
        // with the counter gone it could never fire, so keeping it
        // would be dead code guarded by a stuck-at-0 condition.
        // The always-taken half-flush + compact + push below is the
        // sole overflow policy now. D1/M2 unchanged: `flush_class`
        // returns blocks to the substrate via `dealloc_small`
        // (mark_free + dec_live) exactly as before.
        //
        // B4 variant (в): the former FLUSH_N magazine-bitmap
        // clear pre-pass is gone — `flush_class` itself commits
        // the LIVE/MAG → FREE transition via the state byte.
        // Normal overflow: half-flush, then push.
        // Same contract as the R1-01 eviction site above: the HALF-FLUSH
        // is diverted while an ablation window is armed, otherwise it is
        // flushed here before the compaction below.
        // SAFETY (R6-MS-3): every slot in `slots[0..FLUSH_N]` is a
        // valid live small-class-`c` allocation owned by this core's
        // magazine (just freed into it under the alloc-xthread/fastbin
        // path); each is returned to the substrate exactly once here.
        flush_class_internal!(&self.tcache.classes[c].slots[0..flush_n(c)], flush_n(c));
        self.magazine_compact_push(c, off, root, block);
    }
}
