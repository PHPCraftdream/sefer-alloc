//! [`Tcache`] -- per-thread, per-class magazine cache (Phase P2).
//!
//! A fixed array of per-class magazines, each an array of pointers (a
//! "magazine"/"stack"). Push/pop touch only the magazine array (hot,
//! sequential, cache-friendly); the block's own memory (its payload/body) is
//! never read or written by the magazine push/pop itself — that part of the
//! original claim still holds.
//!
//! **Stale since RAD-5 (2026-07-11), corrected here:** this module's pop no
//! longer skips ALL dependent loads on the hit path. The alloc-hit magazine
//! pop (`HeapCore::alloc`, `src/registry/heap_core/alloc/hot.rs`'s RAD-5 E4
//! block) derives `os::segment_base_of_ptr(issued)` from the just-popped
//! pointer, then does a per-granule state-byte read-modify-write
//! (`SegmentMeta::new(base).state_byte().set_state(off as u32, StateByte::LIVE)`) at the
//! derived offset (B4 (в); the former magazine-BITMAP RMW had the same
//! shape) — a load, and a store, dependent on the popped pointer's
//! value, on EVERY magazine hit under `production`. That RMW targets the
//! segment's state-byte metadata, a region the magazine array itself does not
//! cover — it is not a re-read of the popped block's own body. See
//! `docs/perf/R29_10_ALLOC_HIT_CLEAR_MAGAZINE_ISOLATION_GATE.md` for the
//! isolated per-pop cost of this RMW.
//!
//! Owner-private: only the owning thread touches it. No atomics, no locks.
//! Cross-thread frees are published to independent route sidecars and
//! reclaimed by the owner; they do not access this magazine.

use crate::alloc_core::size_classes::{SizeClasses, SMALL_CLASS_COUNT};

// P7 bulk-mode bypass — RETIRED in P3 (task #147). The former
// `BULK_THRESHOLD` / `BULK_LOW_THRESHOLD` / `alloc_streak` machinery skipped
// the magazine on alloc-without-free streaks. With Э1 (bump-direct batched
// carve, see `AllocCore::refill_class_bump`) a magazine miss now carves
// straight into the magazine at near-`memcpy` cost, so bulk mode buys
// nothing and both the alloc-side and dealloc-side bypasses were removed
// (retiring one without the other would leave a permanently-dead branch).

// TCACHE_KEY — REMOVED in P6.1 (Э6). The magazine double-free guard no longer
// stamps a per-heap key into a block's word1 (block body). The two exact
// oracles (in-magazine scan + BinTable `is_free` bitmap) are now consulted on
// every magazine free with no block-body filter gating them (see
// `HeapCore::dealloc_own_thread`), so the free path never reads or writes the
// block body — cheaper on cold working sets AND stronger M2 for the own-thread
// double-free (the old key filter was skipped once the user overwrote word1,
// missing a flushed double-free; the bitmap oracle now catches it regardless of
// block-body contents). The two oracles are EXACT for the two own-thread
// resting places (this class's magazine + the BinTable free list).
//
// RESIDUAL M2 LIMIT (task #164): they do NOT cover a block whose cross-thread
// free is still in-flight (published, unreclaimed) in the route sidecar's
// pending bits — a publication sets neither oracle. A cross-thread double-free
// (own-thread free of a block already published unreclaimed) therefore slips
// past both. Pre-existing
// since fastbin; Э6 neither opened nor closed it. See the RESIDUAL M2 LIMIT
// note in `HeapCore::dealloc_own_thread`.

/// Magazine capacity per size class: 16, 64 under `small-lane-batch`, 128 under
/// `deep-magazine` (see [`full_depth`] for the classes that hold less).
///
/// This is the physical size of the `slots[c]` array — a COMPILE-TIME bound,
/// shared by every class regardless of `block_size`. It is NOT the per-class
/// refill amount (see [`refill_n_for_class`], task D3): a class may use fewer
/// than `TCACHE_CAP` slots on a given refill, but the array itself must be
/// sized for the largest per-class refill (`TCACHE_CAP` itself, for the
/// smallest classes) plus headroom for `push`-side accumulation up to a full
/// magazine before an overflow flush.
#[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
pub(crate) const TCACHE_CAP: usize = 16;
#[cfg(all(
    feature = "small-lane-batch",
    not(feature = "deep-magazine"),
    not(feature = "hardened")
))]
pub(crate) const TCACHE_CAP: usize = 64;
#[cfg(all(feature = "deep-magazine", not(feature = "hardened")))]
pub(crate) const TCACHE_CAP: usize = 128;

/// Blocks per depot exchange (and the most one refill takes).
#[cfg(not(all(feature = "deep-magazine", not(feature = "hardened"))))]
pub(crate) const XFER_CAP: usize = TCACHE_CAP;
#[cfg(all(feature = "deep-magazine", not(feature = "hardened")))]
pub(crate) const XFER_CAP: usize = 64;

// R14-10 (task #295, P3): `PerClass::virgin_mask` below is a single `u16`
// carrying ONE bit per physical `slots` index — that only covers every slot
// if `TCACHE_CAP <= 16` (a `u16` has exactly 16 bits). This relationship was
// previously held only by convention/doc comment; pin it at compile time so
// a future bump of `TCACHE_CAP` past 16 fails to compile instead of silently
// leaving the top slots permanently un-representable in the mask (bit `i`
// for `i >= 16` would have nowhere to live).
#[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
const _: () = assert!(
    TCACHE_CAP <= 16,
    "TCACHE_CAP must fit in PerClass::virgin_mask's u16 (one bit per slot)"
);
// `small-lane-batch`: the mask widens with the refill size (and must be the
// width `sefer-alloc-core` was built with); `count` stays `u8`. Slots past the
// mask width share bits, see `virgin_bit`.
#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
const _: () = assert!(
    XFER_CAP <= crate::alloc_core::VirginMask::BITS as usize && TCACHE_CAP <= u8::MAX as usize
);

// R6-T13: the alloc/free sides index `slots` with `idx & (TCACHE_CAP - 1)`
// (bounds-check elision); that is only an identity under a power-of-two cap.
const _: () = assert!(
    TCACHE_CAP.is_power_of_two(),
    "magazine slot indexing relies on `idx & (TCACHE_CAP - 1)` being an identity"
);

/// Per-class byte budget for a magazine refill (task D3). mimalloc-style:
/// cap the bytes a single refill parks in one thread's magazine, not just the
/// block COUNT. With `SMALL_MAX` around 253 KiB, a large small-class refilled
/// at a fixed `TCACHE_CAP` (= 16) block count would park up to
/// `16 * ~253 KiB` ≈ 4 MiB in a single thread's magazine for ONE size class —
/// real RSS parked in a per-thread cache that may sit idle. 64 KiB keeps a
/// refill's footprint bounded while leaving small classes (whose blocks are
/// tiny) at their old fixed-`TCACHE_CAP` behaviour (the byte budget for them
/// comfortably exceeds `TCACHE_CAP * block_size`).
///
/// Task D3 replaced the former unconditional `REFILL_N = TCACHE_CAP` constant
/// (used for every class regardless of `block_size`) with this budget, read
/// through [`refill_n_for_class`].
///
/// **R6-OPT-P0-3a (`medium-classes`, correctness-surface item #2 — "a refill
/// batch size... assumption a 3-4-block segment would violate"):** this byte
/// budget already generalises correctly to the new 256 KiB..1 MiB classes
/// with NO code change needed — it was designed (task D3) for exactly this
/// shape of problem (a large `block_size` shrinking the per-refill block
/// count), just never previously exercised past ~253 KiB. For the new 1 MiB
/// class, `REFILL_BYTE_BUDGET / block_size = 65536 / 1048576 = 0`, which
/// [`refill_n_for_class`] clamps to `1` (its documented "never 0" floor): a
/// magazine miss for the 1 MiB class refills exactly ONE block, not 16 — so a
/// 4 MiB segment holding only ~4 such blocks (see `alloc_core_small.rs`'s
/// carve/refill machinery) is never asked to refill more blocks than it can
/// hold. Verified by the `refill_n_for_medium_classes_is_bounded_by_budget`
/// test (`medium_classes` feature).
///
/// **R1-01:** this budget was, until then, a REFILL-side-only bound — a free
/// could still push blocks into the magazine past what a refill would ever
/// have parked there, up to the full `TCACHE_CAP`. [`FREE_PARK_CAP`] now
/// applies this same budget to the free side too, via [`refill_n_for_class`].
pub(crate) const REFILL_BYTE_BUDGET: usize = 64 * 1024;

/// Compute the refill amount (number of blocks; `deep-magazine`: the free-side
/// depth, a refill takes at most `XFER_CAP`) for a class with the given
/// `block_size`, honouring both `REFILL_BYTE_BUDGET` and the physical
/// `TCACHE_CAP` array-size ceiling (task D3).
///
/// `refill_n = clamp(REFILL_BYTE_BUDGET / block_size, 1, TCACHE_CAP)`
///
/// - Never 0: even a class whose single block exceeds the byte budget still
///   gets 1 block per refill (a magazine miss must make progress).
/// - Never more than `TCACHE_CAP`: the physical `slots[c]` array bound.
/// - Small classes (`block_size` small relative to the budget) get the full
///   `TCACHE_CAP`, matching the pre-D3 behaviour exactly (no regression for
///   the common small-object case).
/// - Large small-classes (block_size approaching `SMALL_MAX`) get fewer
///   blocks per refill, bounding the RSS a single magazine miss parks in one
///   thread's cache.
#[inline]
pub(crate) const fn refill_n_for_class(block_size: usize) -> usize {
    let depth = full_depth_for(block_size);
    if block_size == 0 {
        return TCACHE_CAP; // defensive; block_size is always > 0 in practice.
    }
    let by_budget = REFILL_BYTE_BUDGET / block_size;
    if by_budget == 0 {
        1
    } else if by_budget > depth {
        depth
    } else {
        by_budget
    }
}

/// Depth at which a magazine of `block_size` blocks is full: `TCACHE_CAP`.
/// Under `small-lane-batch` that is 64 for the depot classes (`<= 1024` B,
/// whose depot shrinks to compensate) and 16 for the classes without a depot.
/// Under `deep-magazine` classes `<= 144` B are 128 deep.
#[inline(always)]
pub(crate) const fn full_depth_for(block_size: usize) -> usize {
    #[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
    {
        if block_size > 1024 {
            16
        } else if block_size > 144 {
            XFER_CAP
        } else {
            TCACHE_CAP
        }
    }
    #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
    {
        let _ = block_size;
        TCACHE_CAP
    }
}

/// [`full_depth_for`] by class index.
#[inline(always)]
pub(crate) const fn full_depth(c: usize) -> usize {
    #[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
    {
        full_depth_for(crate::alloc_core::size_classes::SIZE_CLASS_TABLE[c])
    }
    #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
    {
        let _ = c;
        TCACHE_CAP
    }
}

/// Half-flush batch of class `c`: half its full depth.
#[inline(always)]
pub(crate) const fn flush_n(c: usize) -> usize {
    #[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
    {
        full_depth(c) / 2
    }
    #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
    {
        let _ = c;
        FLUSH_N
    }
}

/// Blocks a miss of class `c` refills.
#[inline(always)]
pub(crate) fn refill_want(c: usize) -> usize {
    #[cfg(all(feature = "deep-magazine", not(feature = "hardened")))]
    {
        (FREE_PARK_CAP[c] as usize).min(XFER_CAP)
    }
    #[cfg(not(all(feature = "deep-magazine", not(feature = "hardened"))))]
    {
        FREE_PARK_CAP[c] as usize
    }
}

/// Magazine depth at which class `c` (a parking class) parks into the depot.
#[inline(always)]
pub(crate) const fn park_depth(c: usize) -> usize {
    #[cfg(all(feature = "deep-magazine", not(feature = "hardened")))]
    {
        full_depth(c)
    }
    #[cfg(not(all(feature = "deep-magazine", not(feature = "hardened"))))]
    {
        let _ = c;
        TCACHE_CAP
    }
}

/// Blocks class `c` keeps when it parks: 64 for the 128-deep classes, else 0.
#[inline(always)]
pub(crate) const fn kept_after_park(c: usize) -> usize {
    #[cfg(all(feature = "deep-magazine", not(feature = "hardened")))]
    {
        full_depth(c) - XFER_CAP
    }
    #[cfg(not(all(feature = "deep-magazine", not(feature = "hardened"))))]
    {
        let _ = c;
        0
    }
}

/// The oldest `XFER_CAP` slots: what a depot record is made of.
#[inline(always)]
pub(crate) fn xfer(slots: &[*mut u8; TCACHE_CAP]) -> &[*mut u8; XFER_CAP] {
    #[cfg(all(feature = "deep-magazine", not(feature = "hardened")))]
    {
        slots.first_chunk().expect("XFER_CAP <= TCACHE_CAP")
    }
    #[cfg(not(all(feature = "deep-magazine", not(feature = "hardened"))))]
    {
        slots
    }
}

/// [`xfer`], mutable.
#[inline(always)]
pub(crate) fn xfer_mut(slots: &mut [*mut u8; TCACHE_CAP]) -> &mut [*mut u8; XFER_CAP] {
    #[cfg(all(feature = "deep-magazine", not(feature = "hardened")))]
    {
        slots.first_chunk_mut().expect("XFER_CAP <= TCACHE_CAP")
    }
    #[cfg(not(all(feature = "deep-magazine", not(feature = "hardened"))))]
    {
        slots
    }
}

/// After the oldest blocks of class `c` were parked: move the newer ones down
/// (LIFO order kept) and return how many stay.
#[inline(always)]
pub(crate) fn keep_newest(slots: &mut [*mut u8; TCACHE_CAP], c: usize) -> usize {
    let keep = kept_after_park(c);
    #[cfg(all(feature = "deep-magazine", not(feature = "hardened")))]
    if keep != 0 {
        slots.copy_within(XFER_CAP..XFER_CAP + keep, 0);
    }
    #[cfg(not(all(feature = "deep-magazine", not(feature = "hardened"))))]
    let _ = slots;
    keep
}

/// Virgin-mask bit of slot `i`. `deep-magazine`: slot `64 + k` shares bit `k`; a
/// push or pop there clears it, so a set bit still means virgin.
#[cfg(feature = "virgin-zero-skip")]
#[inline(always)]
pub(crate) const fn virgin_bit(i: usize) -> crate::alloc_core::VirginMask {
    #[cfg(all(feature = "deep-magazine", not(feature = "hardened")))]
    {
        (1 as crate::alloc_core::VirginMask).wrapping_shl(i as u32)
    }
    #[cfg(not(all(feature = "deep-magazine", not(feature = "hardened"))))]
    {
        1 << i
    }
}

/// Shift the virgin mask with the slots after `n` of them were flushed
/// (`deep-magazine`: `n` can be the whole mask width).
#[cfg(feature = "virgin-zero-skip")]
#[inline(always)]
pub(crate) fn virgin_after_flush(mask: &mut crate::alloc_core::VirginMask, n: usize) {
    #[cfg(all(feature = "deep-magazine", not(feature = "hardened")))]
    {
        *mask = mask.checked_shr(n as u32).unwrap_or(0);
    }
    #[cfg(not(all(feature = "deep-magazine", not(feature = "hardened"))))]
    {
        *mask >>= n;
    }
}

/// Flush batch size on magazine overflow. Half-flush hysteresis: leave
/// `CAP - FLUSH_N` entries in the magazine after a flush, avoiding
/// flush/refill thrash when the working set hovers near CAP.
#[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
pub(crate) const FLUSH_N: usize = TCACHE_CAP / 2; // 8

/// Free-side park cap per class (R1-01, `docs/reviews/2026-09-28-005939-src-review-oxx-round-1.md`):
/// the magazine depth own-thread `dealloc`/`dealloc_batch` may PUSH to for
/// size class `c`, before routing further frees straight to the substrate
/// instead of parking them.
///
/// **Problem this closes:** before R1-01, own-thread free pushed into the
/// magazine while `count < TCACHE_CAP` (16) regardless of `block_size` — D3's
/// [`REFILL_BYTE_BUDGET`] only bounded how many blocks a REFILL parks, not
/// how many a FREE parks, so a thread that happened to free 16 blocks of a
/// large small-class (e.g. ~253 KiB) could park ~4 MiB in its own idle
/// magazine for that one class, and — because a magazine-resident block
/// COUNTS AS LIVE (`HeapCore`'s D1 invariant) — its segment could never empty
/// out to trigger pool/decommit/release.
///
/// **Fix:** reuse the SAME byte budget [`refill_n_for_class`] already
/// applies to refill, so free-side depth and refill depth are symmetric —
/// `FREE_PARK_CAP[c] == refill_n_for_class(block_size(c))`. A class's
/// magazine can therefore never hold, on either side, more than one refill's
/// worth of bytes. Small classes (`block_size` small relative to
/// `REFILL_BYTE_BUDGET`) get the full `TCACHE_CAP` — unchanged behaviour —
/// only large small-classes (block_size approaching `SMALL_MAX`) get a
/// smaller cap.
///
/// **Why a precomputed table, not a per-call division:** the free path
/// (`dealloc_own_thread_with_base`, `dealloc_batch_small`) runs far more
/// often than a magazine refill, so recomputing `refill_n_for_class`'s
/// `REFILL_BYTE_BUDGET / block_size` division on every free would add a
/// division to the hottest allocator path. This table pays that division
/// exactly once per class, at compile time; the free path reads one `u8`
/// out of a small array instead.
pub(crate) const FREE_PARK_CAP: [u8; SMALL_CLASS_COUNT] = {
    let mut table = [0u8; SMALL_CLASS_COUNT];
    let mut c = 0;
    while c < SMALL_CLASS_COUNT {
        // `refill_n_for_class` is clamped to `1..=TCACHE_CAP` (16, 64 or 128),
        // so the `as u8` cast is lossless.
        table[c] = refill_n_for_class(SizeClasses::block_size(c)) as u8;
        c += 1;
    }
    table
};

/// PERF-PASS-5 (G7/FP2, task #53): one size class's magazine, with its
/// depth counter adjacent to its pointer array.
///
/// Before this change, `Tcache` stored `slots: [[*mut u8; CAP]; N]` and
/// `count: [u16; N]` as two SEPARATE top-level arrays (`count` ~6 KiB away
/// from `slots` in the enclosing `HeapCore`/`HeapSlot`), so every magazine
/// hit/push/pop touched `count[c]` (one line) AND `slots[c]` (a different,
/// far-away line) — two dependent cache lines for what is architecturally a
/// single "check depth, touch top-of-stack" operation. Grouping `count` and
/// `slots` into one `PerClass` struct and using `[PerClass; N]` puts a
/// class's depth counter directly adjacent to (in front of) its own pointer
/// stack. Physical cache-line sharing depends on placement and the slot
/// accessed. Full-capacity alternating Small alloc/free can use depth 15↔16
/// and `slots[15]` at offset 128, outside the counter's 64-byte line.
///
/// `count` is `u8`, not `u16`: `TCACHE_CAP` (16, 64 or 128) fits in a
/// `u8` (max 255), and every accumulation of `count` is compared against
/// the class's full depth or half-flush batch before use — see the call sites in
/// `free/dealloc_own_base.rs` (`cnt + 1`, `remaining + 1` after a half-flush) — so no
/// arithmetic on this path ever approaches the `u8` range limit. The smaller
/// field does not reduce this `repr(C)` struct's size: padding still places
/// `slots` at offset 8.
///
/// F4 (task #496): `#[repr(C)]` + this DECLARATION order (`count`,
/// `virgin_mask`, `slots`) is load-bearing, not decorative. Without
/// `#[repr(C)]` the struct used Rust's unspecified default layout
/// (`repr(Rust)`), and rustc's actual field-reordering heuristic (sort by
/// descending alignment) put the 8-aligned `slots` array FIRST and the
/// small fields LAST — verified empirically via `core::mem::offset_of!`:
/// `offset_of(slots) == 0`, `offset_of(count) == 128` (no `virgin_mask`) /
/// `130` (with it), `offset_of(virgin_mask) == 128`. That placed `count`
/// 128+ bytes from `slots[0]`, outside its 64-byte line. That historical
/// shallow-slot observation does not describe full-capacity churn.
/// `#[repr(C)]` fixes the field order to declaration order:
/// `count` at offset 0, `parked` at offset 1, the G1-K7 `ovf` hint at
/// offset 2 (next to `parked`, so the refill gate reads both in one load) and
/// `marks` at 3, `virgin_mask` (when present) at offset 4, `limit` in the
/// remaining padding, `slots`
/// padded up to its own 8-byte alignment and starting at offset 8 in both
/// configurations — see the `offset_of!` const-asserts on [`PerClass`]
/// immediately below, which pin this rather than leaving it aspirational.
/// Under `small-lane-batch` the mask is a `u64`, so with `virgin-zero-skip`
/// the fields after `marks` move: mask at 8, `limit` at 16, `slots` at 24.
#[repr(C)]
#[derive(Clone, Copy)]
pub(crate) struct PerClass {
    /// Current magazine depth for this class (0..=`TCACHE_CAP`). `u8`: see
    /// the [`PerClass`] doc for why `TCACHE_CAP` safely fits. F4: kept
    /// FIRST in declaration order under `#[repr(C)]` so it lands at struct
    /// offset 0, preceding the pointer array at offset 8.
    pub(crate) count: u8,
    /// B4 depot (DP-5 iteration 2): full magazines of this class parked in
    /// the slot's depot floor (`0..=DEPOT_CAP[c]`). Sits in the padding byte
    /// after `count` (no size change), so the overflow / miss branches gate
    /// the cold depot calls without leaving this line. G1-K7 records above
    /// the floor are counted by the overflow ring, not here.
    pub(crate) parked: u8,
    /// G1-K7: 1 while the class's overflow ring holds a record, else 0 —
    /// the refill path's inline hint to try the cold overflow reload once
    /// the floor is empty. Written only by the cold overflow paths; they
    /// re-check the ring length, so the hint is never trusted for a reload.
    pub(crate) ovf: u8,
    /// G1-K7: two flags. [`MARK_FLOOR`]: the class parked into its floor
    /// during the current decay epoch (the decay treats it as active;
    /// cleared at the epoch's end). [`MARK_TICK`]: a segment refill of this
    /// class counts a decay event — set on every class while the overflow
    /// holds bytes, dropped lazily by the class's own refill once it finds
    /// the overflow empty.
    pub(crate) marks: u8,
    /// R13-3 (task #273): magazine-resident virginity bitmask, ONE bit per
    /// `slots` index (bit `i` set ⟺ `slots[i]` is a genuinely virgin —
    /// never-before-served, `Node::zero`-skippable — block, per the
    /// `is_virgin(segment, O, C)` predicate `docs/perf/R9_5_VIRGIN_ZERO_SKIP_DESIGN.md`
    /// / `docs/perf/R11_8_SMALL_VIRGIN_ZERO_SKIP_DESIGN.md` both derive).
    /// One bit per physical slot (`u16` for 16 slots, `u64` for 64) — one
    /// word, no per-slot array.
    ///
    /// INVARIANT (maintained at every mutation of `slots`/`count` in this
    /// class's magazine — `HeapCore::alloc`'s magazine-hit pop,
    /// `refill_magazine_slow`'s refill, `dealloc_own_thread_with_base`'s
    /// push/overflow-flush/compact, `alloc_batch`'s drain, `dealloc_batch`'s
    /// push, `flush_all_tcache`'s teardown): bits `>= count` are always 0,
    /// and bit `i` for `i < count`, when SET, reflects `slots[i]`'s TRUE
    /// virgin status at that instant (a pushed-back block, freed after being
    /// issued, is NEVER virgin — dispatch conjunct, §2 of both design docs —
    /// so every push clears the bit(s) it (over)writes before storing the
    /// pointer). The converse does NOT hold: a CLEAR bit does not guarantee
    /// `slots[i]` is non-virgin. `refill_magazine_slow` (the plain,
    /// non-virgin-tracking miss path used by ordinary `alloc`/magazine
    /// refills) never writes this mask at all, so blocks it parks keep
    /// whatever bit was already there — 0, by the invariant holding at
    /// `count == 0` refill time — even when the underlying block is
    /// genuinely virgin. Only `refill_magazine_slow_virgin` (the
    /// `alloc_zeroed`-only sibling, gated `virgin-zero-skip`) actually SETS
    /// bits for virgin blocks. These are safe false negatives, never false
    /// positives: a clear bit on an actually-virgin block costs one
    /// unnecessary `Node::zero()` call (conservative), while a set bit is
    /// always trustworthy (the sole place bits are ever set is
    /// `refill_magazine_slow_virgin`'s own freshly-observed virginity
    /// result).
    ///
    /// Gated on `virgin-zero-skip` (opt-in, requires `alloc-decommit`) so a
    /// build without the feature pays NOT ONE EXTRA BYTE in `PerClass` and
    /// not one extra instruction on the magazine hot path (`alloc`'s own
    /// pop/push bodies are `cfg`-gated to skip every mask read/write below
    /// when the feature is off — see `HeapCore::alloc`'s magazine-hit arm).
    /// F4: declared SECOND (before `slots`) so `#[repr(C)]` keeps it, too,
    /// inside the same leading 8-byte region as `count`, ahead of the
    /// pointer array.
    #[cfg(feature = "virgin-zero-skip")]
    pub(crate) virgin_mask: crate::alloc_core::VirginMask,
    /// G1-K7: `parked` bound the free path checks inline before the cold
    /// depot call — the floor `DEPOT_CAP[c]`, or above it while the class's
    /// overflow ring accepts; latched back to the floor when the overflow
    /// refuses (budget, OS) or its ring fills, until the overflow shrinks.
    /// In the padding before `slots` (no size change).
    pub(crate) limit: u16,
    /// This class's pointer stack. `slots[0..count as usize]` are valid.
    /// F4: declared LAST so `#[repr(C)]` places it after the small fields —
    /// `#[repr(C)]` still pads `slots` up to its own 8-byte alignment (no
    /// change from before: the struct's overall alignment is `align_of::<
    /// *mut u8>() == 8` either way), it just no longer reorders it to the
    /// front.
    pub(crate) slots: [*mut u8; TCACHE_CAP],
}

// F4 (task #496): pin the `#[repr(C)]` layout claim made in this struct's
// doc comment with the same `const _: () = assert!(...)` pattern this file
// already uses for `TCACHE_CAP <= 16` above. A field reorder or removal of
// `#[repr(C)]` that changes these offsets fails the build. The assertions
// pin field offsets, not one-line access or a measured performance benefit.
//
// R2-17 (docs/reviews/2026-09-22-120730-src-review-xa-round-2.md §R2-17): the `slots`-at-offset-8 premise is a 64-bit truth by virtue of the
// crate-root R2-17 target gate in `src/lib.rs`, which rejects any
// `alloc-core`-built (and therefore any allocator-feature) build on a
// `target_pointer_width != 64` target outright — so `#[repr(C)]`'s padding of
// the pointer array up to its own 8-byte alignment is only ever evaluated
// where `*mut u8` really is 8 bytes wide (on a 32-bit ABI `slots` starts at
// offset 4). The assert itself stays UNCONDITIONAL on purpose: if the
// crate-root gate is ever removed or weakened, this pin must keep failing
// loudly instead of silently admitting a 32-bit magazine layout that the
// pinned 64-bit field-offset contract never covered.
const _: () = assert!(
    ::core::mem::offset_of!(PerClass, count) == 0,
    "PerClass::count must sit at offset 0 (repr(C), declared first) for the documented magazine cache-line locality"
);
const _: () = assert!(
    ::core::mem::offset_of!(PerClass, parked) == 1,
    "PerClass::parked must use the pad byte after count (offset 1)"
);
const _: () = assert!(
    ::core::mem::offset_of!(PerClass, ovf) == 2 && ::core::mem::offset_of!(PerClass, marks) == 3,
    "PerClass::ovf must follow parked (offset 2) for the refill gate's one load; marks at 3"
);
#[cfg(all(
    feature = "virgin-zero-skip",
    not(all(feature = "small-lane-batch", not(feature = "hardened")))
))]
const _: () = assert!(
    ::core::mem::offset_of!(PerClass, virgin_mask) == 4
        && ::core::mem::offset_of!(PerClass, limit) == 6,
    "PerClass::virgin_mask at offset 4 and limit at 6 (repr(C), after the four u8 fields)"
);
#[cfg(not(feature = "virgin-zero-skip"))]
const _: () = assert!(
    ::core::mem::offset_of!(PerClass, limit) == 4,
    "PerClass::limit (u16) must sit in the padding before slots (offset 4)"
);
// R2-17: this is the concrete pin the crate-root gate in `src/lib.rs` exists
// to host — `slots` reaches offset 8 only on a 64-bit `repr(C)` ABI, and the
// R2-17 target gate already rejects every 32-bit allocator build, so this
// assert does not depend on the pointer width (see the F4 note above for the
// full rationale,
// docs/reviews/2026-09-22-120730-src-review-xa-round-2.md §R2-17).
#[cfg(not(all(
    feature = "virgin-zero-skip",
    all(feature = "small-lane-batch", not(feature = "hardened"))
)))]
const _: () = assert!(
    ::core::mem::offset_of!(PerClass, slots) == 8,
    "PerClass::slots must start at offset 8 (repr(C), 8-byte-aligned pointer array placed after the small fields) for the documented magazine cache-line locality"
);
#[cfg(all(
    feature = "virgin-zero-skip",
    all(feature = "small-lane-batch", not(feature = "hardened"))
))]
const _: () = assert!(
    ::core::mem::offset_of!(PerClass, virgin_mask) == 8
        && ::core::mem::offset_of!(PerClass, limit) == 16
        && ::core::mem::offset_of!(PerClass, slots) == 24,
    "PerClass with a u64 virgin mask: mask at 8, limit at 16, slots at 24"
);

/// G1-K7: `PerClass::marks` bit — the class parked into its floor this epoch.
#[cfg(feature = "alloc-decommit")]
pub(crate) const MARK_FLOOR: u8 = 1;
/// G1-K7: `PerClass::marks` bit — the class's segment refill ticks the decay.
#[cfg(feature = "alloc-decommit")]
pub(crate) const MARK_TICK: u8 = 2;

impl PerClass {
    /// Construct an empty per-class magazine (count zero, all slots null).
    const fn new() -> Self {
        Self {
            count: 0,
            parked: 0,
            ovf: 0,
            marks: 0,
            slots: [::core::ptr::null_mut(); TCACHE_CAP],
            #[cfg(feature = "virgin-zero-skip")]
            virgin_mask: 0,
            limit: 0,
        }
    }
}

/// Per-thread, per-class magazine cache.
///
/// `classes[c].slots[0..classes[c].count as usize]` are valid free-block
/// pointers of class `c`. The magazine is owner-private (single thread
/// reads/writes it). No atomics, no locks.
pub(crate) struct Tcache {
    /// Per-class magazines: each entry bundles that class's depth counter
    /// with its pointer stack (see [`PerClass`] for the cache-locality
    /// rationale). (P3: the former `alloc_streak` companion array was
    /// removed with the P7 bulk-mode bypass — see the module-level note.)
    pub(crate) classes: [PerClass; SMALL_CLASS_COUNT],
}

// `small-lane-batch`: the per-class sizes `HeapCore`'s budget is built on.
#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
const _: () = assert!(
    ::core::mem::size_of::<PerClass>()
        == if cfg!(feature = "virgin-zero-skip") {
            536
        } else {
            520
        } + if cfg!(feature = "deep-magazine") {
            512
        } else {
            0
        }
);

// A field added to `Tcache` must be written by `init_in`.
#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
const _: fn(&Tcache) = |Tcache { classes: _ }| {};

impl Tcache {
    /// Write an empty magazine at `dst` one class at a time: `Self` is too
    /// large to build on the stack here.
    ///
    /// # Safety
    ///
    /// `dst` must be valid for writes of `Self` and aligned for it.
    #[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
    #[allow(unsafe_code)]
    pub(crate) unsafe fn init_in(dst: *mut Self) {
        // SAFETY: the caller gives writable storage for `Self`; this only
        // computes the address of its `classes` array.
        let classes = unsafe { ::core::ptr::addr_of_mut!((*dst).classes) }.cast::<PerClass>();
        let mut c = 0;
        while c < SMALL_CLASS_COUNT {
            let mut class = PerClass::new();
            class.limit = crate::registry::heap_core::state::depot::DEPOT_CAP[c] as u16;
            // SAFETY: `c < SMALL_CLASS_COUNT`, the length of the array.
            unsafe { classes.add(c).write(class) };
            c += 1;
        }
    }

    /// [`Self::init_in`] into zeroed memory: zero is already the empty class, so
    /// only the non-zero park limits are written and no slot page is touched.
    ///
    /// # Safety
    ///
    /// `dst` must be valid for writes of `Self`, aligned, and every byte zero.
    #[cfg(all(feature = "deep-magazine", not(feature = "hardened")))]
    #[allow(unsafe_code)]
    pub(crate) unsafe fn init_zeroed_in(dst: *mut Self) {
        // SAFETY: the caller gives writable storage for `Self`; this only
        // computes the address of its `classes` array.
        let classes = unsafe { ::core::ptr::addr_of_mut!((*dst).classes) }.cast::<PerClass>();
        let mut c = 0;
        while c < SMALL_CLASS_COUNT {
            let limit = crate::registry::heap_core::state::depot::DEPOT_CAP[c] as u16;
            if limit != 0 {
                // SAFETY: `c < SMALL_CLASS_COUNT`, the length of the array.
                unsafe { ::core::ptr::addr_of_mut!((*classes.add(c)).limit).write(limit) };
            }
            c += 1;
        }
    }

    /// Construct an empty magazine (all counts zero, all slots null).
    /// `const fn` so it can be used in `HeapCore::new` with zero allocation
    /// at construction (M5-clean).
    #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
    pub(crate) const fn new() -> Self {
        let mut classes = [PerClass::new(); SMALL_CLASS_COUNT];
        let mut c = 0;
        while c < SMALL_CLASS_COUNT {
            classes[c].limit = crate::registry::heap_core::state::depot::DEPOT_CAP[c] as u16;
            c += 1;
        }
        Self { classes }
    }
}
