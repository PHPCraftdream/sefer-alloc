// Several items here are consumed only by the root `sefer-alloc` crate
// (cross-crate re-exports), so the in-crate dead-code lint is a false positive.
#![allow(dead_code)]
use super::*;
use crate::alloc_core::platform::os::PAGE;
use crate::node::Node;
// Only the `page-map-diag`-gated `PageClass` items below consume this.
#[cfg(feature = "page-map-diag")]
use crate::alloc_core::size_classes::SMALL_CLASS_COUNT;

// `allow(unused_imports)`: unlike a `const` declaration (this file's
// pre-reorg form), an equivalent re-export binding warns when unreferenced —
// and `SMALL_META_FOOTPRINT` has no consumer anywhere in the crate in any
// feature config; the re-export exists purely to keep the old
// `alloc_core::segment_header::SMALL_META_FOOTPRINT` path valid.
#[allow(unused_imports)]
pub(crate) use descriptors::SMALL_META_FOOTPRINT;
#[doc(hidden)]
pub use descriptors::{align_up, BinTable, Layout, PageMap, SegmentMeta, FREE_LIST_NULL};
#[doc(hidden)]
pub use layout_asserts::align_up_const;

/// Magic value written to every segment header at creation. Used as a sanity
/// check that a computed segment base really is one of our segments (defence
/// against a foreign pointer being passed to `dealloc`).
pub const SEGMENT_MAGIC: u32 = 0x5E_F5_E0_01;

// ---------------------------------------------------------------------------
// Segment ownership state (the `owner_state: u64` field).
//
// INERT: the field is initialized by the header constructors and is not used
// by route lookup or foreign-free publication; routing goes through the route
// directory. It remains for the pinned segment-header layout and test pins.
//
// Each small/primordial segment carries an `owner_state: u64` field packing:
//
//   bits [0]      : state    — retained layout bit; route state is held by
//                              independent descriptors, not this field.
//   bits [1..32]  : owner_id — the owning heap's registry slot index
//                              (MAX_HEAPS = 4096 ≪ 2^31, so 31 bits is ample)
//   bits [32..63] : generation — retained packing field, initialized to zero;
//                                not used for foreign-free routing.
//
// The packing is plain data (laid down / read through the `node` seam, like
// the rest of the header) so this file stays `unsafe`-free.
//
// `cfg_attr(not(alloc-global), allow(dead_code))`: the helpers below are used
// by the registry's owner-resolution path, which is `alloc-global`-gated.
// Without `alloc-global` the registry does not compile, so the helpers appear
// unused — but they are part of the segment header's documented contract (the
// fields exist in every build's layout), so we silence the dead-code lint
// rather than gate the fields themselves.
// ---------------------------------------------------------------------------

/// Owner-state bit layout.
#[cfg_attr(not(feature = "alloc-global"), allow(dead_code))]
#[doc(hidden)]
pub const OWNER_STATE_LIVE: u64 = 0;
/// Mask for the state bit (bit 0).
const OWNER_STATE_MASK: u64 = 0x1;
/// Bit-shift for the owner heap id field (starts at bit 1).
const OWNER_ID_SHIFT: u32 = 1;
// R6-T16/CQ-9: read only by `unpack_owner_id` below; that fn and this mask
// are a deliberately call-free documented pair (bug #1981 round-trip doc).
const OWNER_ID_MASK: u64 = ((1u64 << 31) - 1) << OWNER_ID_SHIFT;
/// Bit-shift for the generation field (starts at bit 32). Retained because
/// [`pack_owner`] packs a generation (always 0 now that the adoption substrate
/// that bumped it is gone — task #97 / R4-5; the field is kept for layout
/// stability).
const OWNER_GEN_SHIFT: u32 = 32;

/// Sentinel owner id meaning "not bound to any heap yet" (a freshly-reserved
/// segment before its first stamp). Distinct from a real slot index (which is
/// `< MAX_HEAPS`).
#[doc(hidden)]
pub const OWNER_ID_NONE: u32 = 0x7FFF_FFFF;

/// Owner id of the process-global fallback heap. It is not a registry slot,
/// so the fallback remains outside the registry-slot index range.
#[cfg_attr(not(feature = "alloc-global"), allow(dead_code))]
#[doc(hidden)]
pub const OWNER_ID_FALLBACK: u32 = 0x7FFF_FFFE;

const _: () = assert!(
    (OWNER_ID_FALLBACK as u64) < (1u64 << 31),
    "OWNER_ID_FALLBACK must be representable in the 31-bit owner-id field \
     so pack_owner/unpack_owner_id round-trip it exactly"
);
const _: () = assert!(
    OWNER_ID_FALLBACK != OWNER_ID_NONE,
    "OWNER_ID_FALLBACK must not collide with the unstamped-segment sentinel"
);
/// Maximum number of heaps the registry can hold. Each live thread claims one
/// slot for its heap; `recycle` returns it. 4096 is generous for realistic
/// thread counts (a process with > 4096 simultaneous threads is pathological
/// for an allocator; the cap can be raised if a measured workload needs it).
/// The slot space is chunked (see the registry bootstrap module doc) into
/// `chunk::NUM_CHUNKS` chunks of `chunk::CHUNK_SLOTS` slots, each materialised
/// lazily via `aligned_vmem::reserve_aligned` on first touch of an index
/// inside it — NOT a `.data`/`.bss` cost, and no longer a single whole-array
/// reservation either.
///
/// Defined HERE (segment-header layer, next to the owner-id packing it
/// bounds) because `OWNER_ID_FALLBACK`'s out-of-range guarantee is stated
/// against it; `registry::bootstrap` re-exports it for path stability.
pub const MAX_HEAPS: usize = 4096;

const _: () = assert!(
    OWNER_ID_FALLBACK as usize >= MAX_HEAPS,
    "OWNER_ID_FALLBACK must stay outside every real registry slot index \
     (< MAX_HEAPS) so owner-id resolution keeps treating it as \
     out-of-range"
);

/// Pack `(state, owner_id, generation)` into one `u64` word (the layout
/// documented above the [`OWNER_STATE_LIVE`] constant). `const` so the header
/// constructors can build the initial packed word at compile time.
///
/// `owner_id` is masked to the 31-bit id field before shifting, so no input
/// can leak across a field boundary (bug #1981: the unmasked shift let
/// `u32::MAX` set bit 32 — the generation field's LSB — and round-trip as
/// [`OWNER_ID_NONE`], never `u32::MAX`). An id >= 2^31 therefore clamps
/// rather than round-trips, which is why every id actually stamped into an
/// `owner_state` word — every `HeapCore::id`, plus the
/// [`OWNER_ID_FALLBACK`] sentinel — must stay < 2^31.
#[cfg_attr(not(feature = "alloc-global"), allow(dead_code))]
#[doc(hidden)]
#[inline(always)]
pub const fn pack_owner(state: u64, owner_id: u32, generation: u32) -> u64 {
    (state & OWNER_STATE_MASK)
        | (((owner_id as u64) & ((1u64 << 31) - 1)) << OWNER_ID_SHIFT)
        | ((generation as u64) << OWNER_GEN_SHIFT)
}

/// Unpack the owner heap id from an owner-state word.
// R6-T16/CQ-9: no live in-crate caller in any feature set — kept as the
// documented inverse of `pack_owner` (bug #1981 round-trip doc), reading
// `OWNER_ID_MASK` above.
#[doc(hidden)]
#[inline(always)]
pub const fn unpack_owner_id(word: u64) -> u32 {
    ((word & OWNER_ID_MASK) >> OWNER_ID_SHIFT) as u32
}

/// The number of pages in one segment (`SEGMENT / PAGE` = 1024 for the default
/// 4 MiB / 4 KiB pair). The `PageMap` has exactly this many entries.
pub const PAGES_PER_SEGMENT: usize = crate::alloc_core::os::SEGMENT / PAGE;

/// Kind of a segment. Lives in the header so `segment_of(ptr)` immediately
/// tells the Cartographer how to handle a pointer into this segment.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[repr(u8)]
pub enum SegmentKind {
    /// The primordial segment: hosts the global `SegmentTable` registry in
    /// its early bytes (after the header). Behaves as a small segment for the
    /// remaining payload.
    Primordial = 0,
    /// A small-segment: serves small size-class allocations via per-class free
    /// lists + a bump cursor over its payload pages.
    Small = 1,
    /// A large/huge segment: holds ONE allocation of arbitrary size/align. No
    /// page map; the header records the allocation's layout.
    Large = 2,
    /// L-5 (UBFIX-11): NOT a real segment kind ever written by
    /// `SegmentHeader::small`/`large` — a REJECT sentinel returned by
    /// [`SegmentHeader::kind_at`] when the raw `kind` byte is anything other
    /// than the three legitimate discriminants (0/1/2). Exists so a
    /// corrupted/garbled `kind` byte (e.g. a wild write from an unrelated
    /// heap-overflow, or the aftermath of an H-1-class defect before its fix)
    /// is CONTAINED rather than silently amplified into a specific wrong
    /// kind. See `kind_at`'s doc for the full rationale: every caller of
    /// `kind_at` uses `==`/`matches!` against a SPECIFIC expected kind (never
    /// an exhaustive match with a catch-all), so `Unknown` naturally fails
    /// every such check and each call site's existing "not this kind" branch
    /// becomes the safe no-op/reject path for free — no caller needed to
    /// change to benefit from this guard, except the one exhaustive `match`
    /// in `AllocCore::dealloc`, which gained an explicit `Unknown => no-op`
    /// arm.
    Unknown = 0xFF,
}

/// Per-page descriptor: the FIRST size class carved into a page, or `Free` if
/// the page is still uncarved. Encoded as a `u8` (~49 small classes + the
/// `Free`/`Meta` sentinels below).
///
/// NOTE: under this substrate's shared-bump-cursor model a page is
/// **mixed-class** — one segment-wide bump cursor interleaves blocks of
/// different classes, so consecutive carves of different classes are adjacent
/// and share pages. `set_class` records only the FIRST class to touch a page
/// (the "first class wins" rule, applied in `carve_block`/`carve_batch`); later
/// blocks of other classes landing on the same page are NOT re-recorded.
/// `PageMap` is therefore NOT a reliable class oracle — no production `dealloc`
/// path derives a block's class from it (see the [`PageMap`] struct doc and §13
/// of `RACE_DRAIN_RECLAIM.md`). This deliberately differs from mimalloc's "page
/// is owned by one size class" model, which would require a per-class bump
/// cursor.
///
/// R12-11 (task #262): diagnostic-only — see `PageMap`'s struct doc. Gated
/// behind `page-map-diag`; unused (and its `encode_class`/`decode` companions
/// with it) without that feature.
#[cfg(feature = "page-map-diag")]
pub(crate) enum PageClass {
    /// The page is uncarved (still part of the bump region).
    Free = 0xFF,
    /// The page is metadata (the header / page map / bin table).
    Meta = 0xFE,
}

// R6-OPT-P0-3a (correctness-surface item #4, "page map"): `PageClass` encodes
// a class index as a plain `u8` sharing its value space with the two sentinel
// discriminants `Free = 0xFF` / `Meta = 0xFE`. `encode_class`/`decode` are
// sound only while every real class index stays strictly below 0xFE (254) —
// otherwise a class-254 or class-255 page would be indistinguishable from
// `Meta`/`Free` and `decode` would silently misreport it as "not a class
// page". `medium-classes` (R6-OPT-P0-3a) grows `SMALL_CLASS_COUNT` from 49 to
// 55 — nowhere near 254 — but this pins the invariant at compile time (for
// EVERY feature configuration, not just `medium-classes`) rather than leaving
// it as an unstated assumption a much later class-count grower could violate
// silently.
#[cfg(feature = "page-map-diag")]
const _: () = assert!(
    SMALL_CLASS_COUNT < 0xFE,
    "PageClass encodes class indices as a u8 sharing its value space with the \
     Free (0xFF) / Meta (0xFE) sentinels; SMALL_CLASS_COUNT must stay strictly \
     below 0xFE (254) so no real class index can collide with either sentinel"
);

#[cfg(feature = "page-map-diag")]
impl PageClass {
    /// Encode a small-class index as a `PageClass::Class(c)` byte.
    pub(crate) const fn encode_class(c: usize) -> u8 {
        debug_assert!(c < SMALL_CLASS_COUNT, "class_idx out of range");
        c as u8
    }
    /// Decode a page-map byte. Returns `Some(class_idx)` for a class page,
    /// `None` for `Free` / `Meta`.
    pub(crate) fn decode(b: u8) -> Option<usize> {
        match b {
            0xFF | 0xFE => None,
            c => {
                debug_assert!((c as usize) < SMALL_CLASS_COUNT, "corrupt page map entry");
                Some(c as usize)
            }
        }
    }
}

/// A fixed-size `SegmentHeader` laid down at offset 0 of every segment.
/// The R6 terminal words follow this struct in page 0. They are actual atomic
/// objects, outside this `Copy` type and outside `read_at`'s byte range.
///
/// `#[repr(C)]` so the layout is deterministic and the bootstrap can compute
/// the page-map / bin-table offsets after it.
///
/// ## PERF-PASS-5 (G7, task #53) — field order is cache-line-aware
///
/// Field DECLARATION order here is the PHYSICAL byte order (guaranteed by
/// `#[repr(C)]`, unlike `AllocCore`'s `repr(Rust)`) — and `#[repr(C)]` does
/// NOT reorder for padding the way `repr(Rust)` does, so the declaration
/// order must ALREADY be alignment-descending within each hot/cold group to
/// avoid re-introducing padding gaps (a naive "hot fields first, in prose
/// order" declaration measurably grew this struct to 112 bytes — verified
/// with `-Zprint-type-sizes` while designing this reorder — because e.g.
/// `magic: u32` immediately followed by `bump: usize` forces a 4-byte gap to
/// re-align `bump` to 8). The layout actually used below is
/// alignment-descending within each group (8-byte fields, then 4-byte
/// fields, then the 1-byte `kind`), which packs with ZERO internal padding.
///
/// Owner-only bookkeeping and explicit Large geometry. Remote publishers never
/// read this header: their capability contains only an independent sidecar.
/// The plain snapshot excludes physical lifecycle words. Header and lifecycle
/// metadata must fit before the first page-map/payload boundary.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct SegmentHeader {
    // ── Hot set: bytes 0..41 (one cache line, alignment-descending: the
    // three 8-byte fields first, then the four 4-byte fields, then the
    // 1-byte `kind` — zero internal padding under `#[repr(C)]`) ────────────
    /// For small/primordial segments: the bump cursor, in BYTES from the
    /// segment base, of the next uncarved payload byte. The bootstrap sets it
    /// to the end of the metadata region (header + page map + bin table).
    /// Rewritten on every `carve_block` — the single hottest owner-write in
    /// the refill path.
    pub bump: usize,
    /// The segment's ownership state — packed
    /// `(state, owner_heap_id, generation)` (see the `OWNER_STATE_*` /
    /// `OWNER_ID_*` / `OWNER_GEN_*` const families above). The state bit is
    /// structurally always `LIVE` (the abandoned-segments / adoption
    /// substrate that wrote the `ABANDONED` value was removed — task #97 /
    /// R4-5; the bit is retained only for layout stability), and
    /// `generation` is always `0` for the same reason. INERT: the field is
    /// written once by the header constructors (`SegmentHeader::small`/
    /// `large`/`primordial`) and never updated or read by any production
    /// path afterward (foreign-free routing resolves through the route
    /// directory's terminal descriptors); it is kept solely to pin the
    /// 136-byte segment-header layout before the mapping observation token was
    /// added. Test hooks
    /// and the `pack_owner`/`unpack_owner_id` round-trip pins still touch
    /// it. Stored as a plain `u64` for header snapshots. Foreign-free routing
    /// reads the independent route descriptor, not this field.
    pub owner_state: u64,
    /// Sanity magic — every segment starts with this. A computed segment base
    /// that does not have this magic is not one of our segments (foreign ptr).
    /// Own-path base validation (`contains_base`) is a segment-table lookup
    /// that reads no header bytes; the cross-thread foreign-free path also
    /// reads no header bytes — it resolves the address against the route
    /// directory. Zeroed with an atomic Release store when a freed Large
    /// segment is deposited into the large cache.
    pub magic: u32,
    /// Phase 35 (M6 decommit): the **owner-only** count of live (carved-and-not-
    /// free) blocks in this small/primordial segment. Incremented when a block
    /// is handed to the caller (`pop_free` / `carve_block`), decremented when a
    /// block is freed (`dealloc_small` / `reclaim_sidecar_record`). At zero,
    /// the segment is empty; `alloc-decommit` policy may retain its committed
    /// pages in the bounded pool or release the whole reservation.
    ///
    /// **Not atomic — owner-only.** Every mutation runs on the segment's owner:
    /// own-thread alloc/free AND the owner-side sidecar-ingress reclaim
    /// (`reclaim_sidecar_record`).
    /// The cross-thread freer NEVER touches this field (it publishes an offset into
    /// the route sidecar's pending bits; the owner decrements when it reclaims). So a plain
    /// `u32` field, accessed through its `offset_of!` offset like `bump`, is
    /// race-free under the single-writer discipline (see §2 of the Phase 35
    /// design and the `bump_of`/`set_bump` precedent).
    ///
    /// Present in every build. This exactly-once ledger is correctness state
    /// under alloc-xthread as well as alloc-decommit; page policy is separate.
    pub live_count: u32,
    /// Owner-only reset/decommit flag (0 / 1). The release-leg reset sets it
    /// before whole-reservation release; the explicit retain-decommit hook
    /// sets it while retaining metadata for reuse. Production pool admission
    /// leaves it false and retains existing committed pages and free lists.
    /// Present in every layout, used under `alloc-decommit`.
    pub decommitted: u32,
    /// Segment kind used by owner-side allocation, deallocation and reclaim.
    /// Foreign-free dispatch uses `RouteKind` from the pinned descriptor.
    pub kind: SegmentKind,

    // ── Cold set: bytes 41.. (Large-only / teardown-only / unregister-only,
    // alignment-descending: 8-byte fields, then the 4-byte `segment_id` /
    // `node_id`) ─────────────────────────────────────────────────────────
    /// For large/huge segments: the size (bytes) of the single allocation.
    /// Unused for small/primordial (zero).
    pub large_size: usize,
    /// For large/huge segments: the alignment of the single allocation.
    pub large_align: usize,
    /// Explicit allocation start relative to the canonical usable root.
    pub payload_offset: usize,
    /// For Large segments, the current committed usable span from the
    /// canonical root. Initialized on reservation, carried forward on cache
    /// reuse, and increased after successful reserved-capacity growth. It is
    /// not necessarily a whole-SEGMENT multiple or the full reserved VA
    /// extent; never reconstruct it from `large_size`/`large_align`.
    ///
    /// This exists because `large_size`/`large_align` describe the CURRENT
    /// allocation living in the segment, which on a cache hit can be smaller
    /// than the segment's actual physical footprint (the OS reservation is
    /// reused as-is; only the header's logical size/align shrink to fit the
    /// new request). Recomputing "usable size" from `large_size`/`large_align`
    /// at deposit time (as an earlier version did — bug #134) therefore
    /// UNDER-reports the physical span for a reused-and-shrunk segment,
    /// corrupting the `large_cache` byte-budget accounting (`
    /// large_cache_used_bytes` and the cache-hit size-ratio matching) and
    /// causing unbounded RSS amplification. `span_usable` supplies current
    /// committed-span accounting across reserve, growth, cache reuse and
    /// deposit; it does not describe the full OS reservation.
    ///
    /// Unused for small/primordial (zero — inert, like `large_size`).
    pub span_usable: usize,
    /// The start of the OS reservation that produced this segment (may differ
    /// from the segment base due to the over-reserve + trim technique — see
    /// `crate::alloc_core::os`). Recorded so `AllocCore::drop` can release the WHOLE
    /// reservation by walking the registry (no `Vec<Segment>` needed — this is
    /// part of the self-hosting discipline).
    pub reservation: *mut u8,
    /// The full size of the OS reservation (head + usable + tail). Paired with
    /// `reservation` for the OS free call.
    pub reservation_len: usize,
    /// RAD-3 (E2, task #56) — the intrusive DOUBLY-linked list link to the
    /// NEXT more-recently-pooled segment in the empty-small-segment
    /// hysteresis pool (Mechanism 2), or `null` if this is the pool's HEAD
    /// (the warmest / most-recently-emptied entry) or the segment is not
    /// currently pooled. `AllocCore` keeps only `pool_head`/`pool_tail`/
    /// `pooled_count`/`pool_cap` — the list itself lives entirely in these two
    /// header fields, so the pool's storage cost does NOT scale with
    /// `POOL_MAX_SLOTS` (removed) x `MAX_HEAPS` the way the old fixed
    /// `[*mut u8; POOL_MAX_SLOTS]` array did (see the removed field's history
    /// in git blame / `docs/perf/PERF_PLAN_2026-07-10-radical-audit-
    /// implementation-plan.md` §E2 for the RSS-per-registry-slot rationale).
    ///
    /// **Owner-only, plain pointer (not atomic).** The pool is exclusively
    /// single-threaded bookkeeping — every push/pop/remove happens on the
    /// segment's owning thread inside `AllocCore`'s pool methods (mirroring
    /// `bump`/`live_count`'s owner-only discipline); remote publishers never
    /// access these fields.
    ///
    /// List order: HEAD = most-recently-pooled (`pop_pooled_segment` pops the
    /// head in O(1) — the "warmest" reuse the old max-seq scan achieved by
    /// comparison, now achieved for free by insertion order). TAIL =
    /// least-recently-pooled (the decay tick evicts the tail in O(1) — the
    /// "coldest" segment, mirroring the old min-seq scan).
    pub pool_next: *mut u8,
    /// RAD-3 (E2, task #56) — the intrusive link to the PREVIOUS
    /// (more-recently-pooled, i.e. closer to the list head) segment. Needed
    /// for O(1) removal from the MIDDLE of the list — `unpool_if_present`
    /// removes an arbitrary segment (the one just reused via
    /// `find_segment_with_free`, which is essentially never the coldest tail
    /// entry), which a singly-linked list could only do in O(n). `null` for
    /// the pool's TAIL entry or a non-pooled segment. Same owner-only, plain
    /// pointer discipline as [`pool_next`](Self::pool_next).
    pub pool_prev: *mut u8,
    /// B1 (R7 Workstream B): the owner-only, page-aligned frontier recording
    /// how far the payload has been committed. On the lazy-commit path
    /// (feature `alloc-lazy-commit`, Windows, not `numa-aware`) a fresh small
    /// segment starts with only a small initial chunk committed; the rest is
    /// reserved-but-uncommitted. `committed_payload_end` records the byte
    /// offset (from the segment base) up to which pages are committed. B2
    /// will grow this frontier on demand when a carve would exceed it.
    ///
    /// On the eager path (feature-OFF, Unix, miri, or `numa-aware`), the
    /// entire segment is committed at reservation time, so this field is set
    /// to `SEGMENT` (the full span) — every "is X above the frontier?" check
    /// is trivially false and the code behaves identically to pre-B1.
    ///
    /// **Present in EVERY build's layout** — the byte layout of
    /// `SegmentHeader` is identical regardless of feature config (same
    /// discipline as `live_count`/`node_id`). The field is
    /// READ and WRITTEN only under `#[cfg(any(feature = "primordial-lazy-commit",
    /// feature = "small-segment-lazy-commit"))]` (R12-9, task #260: the split
    /// sibling features of the former single `alloc-lazy-commit`, which is now
    /// a pure alias for "both together" — see the `Cargo.toml` doc); without
    /// either sub-feature it is inert dead data (lint silenced below). Adding
    /// this 8-byte field grows `size_of::<SegmentHeader>()` from 120 to 128,
    /// but `Layout::page_map_off()` (`align_up(128, 4096)`) remains 4096, so
    /// every downstream metadata offset is UNCHANGED.
    ///
    /// **Not atomic — owner-only.** Written at segment-init time and (B2,
    /// future) when the owner grows the frontier. The cross-thread freer
    /// NEVER touches this field (it publishes into the route sidecar; the
    /// owner grows when it reclaims). Accessed via the field-specific
    /// `committed_payload_end_of` / `set_committed_payload_end` accessor pair
    /// (same `offset_of!` discipline as `bump` and `live_count`).
    #[cfg_attr(
        not(any(
            feature = "primordial-lazy-commit",
            feature = "small-segment-lazy-commit"
        )),
        allow(dead_code)
    )]
    pub committed_payload_end: usize,
    /// R12-4 (feature `large-reserved-capacity`): for LARGE/huge segments
    /// only, the total VA byte span RESERVED for this segment — which may
    /// exceed `span_usable` (the COMMITTED span; `span_usable`'s own meaning
    /// and the bug #134 carry-forward discipline are UNCHANGED by this
    /// field's addition — see [`span_usable`](Self::span_usable)'s doc).
    /// `reserved_capacity >= span_usable` always.
    ///
    /// Lets a growing `realloc` (OPT-G,
    /// `AllocCore::realloc_inplace_fast_path_known_base`) commit just the
    /// missing tail `[span_usable, new_span_usable)` via
    /// `crate::alloc_core::os::commit_pages` and grow the pointer IN PLACE — without a
    /// copy — whenever the grown size still fits within `reserved_capacity`,
    /// instead of needing the WHOLE `reserved_capacity` pre-committed (which
    /// would defeat the RSS savings `exact-span-large` exists to provide).
    ///
    /// Set once at the segment's initial OS reservation
    /// (`alloc_large_slow`'s `large-reserved-capacity` arm, geometric
    /// `LARGE_RESERVED_CAP_GROWTH_FACTOR`x of the initial `span_usable`
    /// capped at `LARGE_RESERVED_CAP_BYTES`; **R14-6/task #291 raised the
    /// factor from 2x to 4x** — see that constant's doc in
    /// `alloc_core_large.rs` for the doubling-cadence-workload data behind
    /// the change) and carried forward
    /// verbatim on a large-cache-hit reuse — same discipline as
    /// `span_usable` (bug #134): never recomputed from `large_size`/
    /// `large_align`, because a cache-hit reuse can be smaller than the
    /// segment's actual physical capacity.
    ///
    /// **Without the feature** (or for a Small/Primordial segment, or a
    /// Large segment built before this feature existed / reused across a
    /// feature-off rebuild): equals `span_usable` — "reserved == committed",
    /// which makes every `reserved_capacity`-gated check in the OPT-G path a
    /// trivial no-op identical to pre-R12-4 behaviour (the committed-span
    /// check `payload_off + new_eff <= span_usable` already covers
    /// everything reachable).
    ///
    /// **Present in EVERY build's layout** — the byte layout of
    /// `SegmentHeader` is identical regardless of feature config (same
    /// discipline as `committed_payload_end`/`node_id`). The field is READ
    /// and WRITTEN only under `#[cfg(feature = "large-reserved-capacity")]`;
    /// without that feature it is inert dead data (lint silenced below).
    /// Adding this 8-byte field grows `size_of::<SegmentHeader>()` from 128
    /// to 136, but `Layout::page_map_off()` (`align_up(136, 4096)`) remains
    /// 4096, so every downstream metadata offset is UNCHANGED.
    ///
    /// **Not atomic — owner-only.** Written at segment-init time and grown
    /// by the owner's `realloc` path (never shrunk). The cross-thread freer
    /// never touches this field — it only reads `span_usable` (via
    /// `safe_payload_read_span`) to bound its own defensive copy length,
    /// which stays correct regardless of `reserved_capacity`'s value.
    #[cfg_attr(not(feature = "large-reserved-capacity"), allow(dead_code))]
    pub reserved_capacity: usize,
    /// Bytes of transparent-huge-page advice charged against the process
    /// budget for THIS mapping (bytes, not 2 MiB units: the charge is the
    /// exact amount to give back and the header has no spare 4-byte hole, so
    /// a narrower type would not shrink the struct). Zero means no charge.
    ///
    /// Lifecycle: set once by the owner after a successful advice on a fresh
    /// Large mapping; read by the terminal-release funnel just before the
    /// mapping is unmapped. It survives a large-cache deposit (deposit
    /// rewrites only the magic word) and a cache-hit reuse (reuse rewrites a
    /// fixed field list that excludes this one), and is never charged again
    /// for the same mapping. Meaningful only for Large mappings in a build
    /// with the advice mechanism; Small/Primordial headers keep it 0.
    ///
    /// **Not atomic — owner-only**, accessed through
    /// [`thp_charge_at`](Self::thp_charge_at) /
    /// `set_thp_charge_at`.
    #[cfg_attr(
        not(all(feature = "alloc-decommit", not(feature = "numa-aware"))),
        allow(dead_code)
    )]
    pub thp_charge: usize,
    /// Mapping-owned first-life huge-page observation token. Runtime code
    /// encodes its request group and state in this word; 0 means not selected
    /// or invalid. Unlike `thp_charge`, this is not an accounting charge.
    /// Adding it grows the header from 136 to 144 bytes; the page map remains
    /// at the same page-aligned offset.
    ///
    /// Every fresh Small/Large constructor initializes it to 0. A large-cache
    /// reuse invalidates it through `set_large_size_at`, rather than carrying
    /// an observation from the prior occupant. Geometry/request updates via
    /// `set_large_size_at` or `set_span_usable_at` also conservatively clear
    /// it, including same-value stores.
    ///
    /// **Not atomic — owner-only.** Remote free/publication never reads or
    /// writes this token; only the mapping's owner, including owner-side
    /// reclaim, may access it through the field-specific view accessors.
    pub thp_observation: u64,
    /// The segment's index in the global registry. `u32::MAX` until registered
    /// (the primordial segment is index 0). Unregister/recycle-only read.
    pub segment_id: u32,
    /// Phase B (numa-aware): the NUMA node on which this segment's physical
    /// pages were allocated. `NO_NODE_RAW` (`u32::MAX`) means "unknown / not
    /// bound to any NUMA node" (the sentinel used on all platforms and when
    /// `numa-aware` is OFF).
    ///
    /// **Present in EVERY build's layout** — the byte layout of `SegmentHeader`
    /// is identical regardless of feature config (same discipline as
    /// `live_count`/`decommitted`). The field is READ and WRITTEN only under
    /// `#[cfg(feature = "numa-aware")]`; without that feature it is inert dead
    /// data (lint silenced below). This keeps the header's `size_of` — and all
    /// downstream offsets (`page_map_off`, `bin_table_off`, etc.) — feature-
    /// invariant, so serialised segment headers can be re-read regardless of
    /// which feature set was active when they were written.
    ///
    /// **Not atomic — owner-only.** Written once at segment-init time
    /// (`reserve_small_segment` / `alloc_large`), never mutated thereafter.
    /// Cross-thread readers never touch this field (it is not part of the
    /// dealloc-routing hot path); the `decommit_empty_segment` reset also
    /// leaves it intact (the physical NUMA binding does not change on
    /// decommit/recommit). Accessed via the field-specific `node_id_of` /
    /// `set_node_id` accessor pair (same `offset_of!` discipline as `bump` and
    /// `live_count`).
    #[cfg_attr(not(feature = "numa-aware"), allow(dead_code))]
    pub node_id: u32,
    /// R12-10 (task #261, `virgin-zero-skip`): owner-only flag recording
    /// whether every byte in this segment's payload `[small_meta_end, bump)`
    /// was made readable EITHER by the segment's own fresh OS reservation OR
    /// by an incremental first-time `commit_pages` grow-on-carve call, with
    /// NO in-place decommit-then-recommit cycle ever having occurred on this
    /// segment's CURRENT registration. `1` (true) means a bump-cursor CARVE
    /// on this segment is OS-zero-guaranteed and `alloc_zeroed` may skip its
    /// explicit `Node::zero` pass for the carved block; `0` (false) means the
    /// carve must be zeroed explicitly, exactly as before this feature
    /// existed.
    ///
    /// **This bit alone does not decide virginity of a SPECIFIC served
    /// block** — see `docs/perf/R11_8_SMALL_VIRGIN_ZERO_SKIP_DESIGN.md` §2's
    /// combined predicate: a block is virgin only if BOTH (a) it was served
    /// by a bump-cursor carve (`carve_block`/`carve_batch`), never a
    /// free-list pop (`pop_free`) — a pop is by construction never virgin,
    /// regardless of this bit's value — AND (b) this bit reads `true` at the
    /// moment of that carve AND (c) `cfg!(not(miri))`. `carve_block` /
    /// `carve_batch` are the only READERS; `reserve_small_segment` (sets
    /// `cfg!(not(miri))` on a genuinely fresh reservation) and
    /// `decommit_empty_segment_impl`'s `release_follows == false` retain-leg
    /// (sets `false`, defensively — see that function's doc: the leg has
    /// zero production callers today, but the bit must fail safe if a future
    /// decommit policy ever re-enables it) are the only WRITERS. Every write
    /// site and every read site runs on the segment's owning thread only —
    /// same owner-only, single-writer discipline as `bump`/`live_count`/
    /// `decommitted` (no cross-thread reader or writer ever touches this
    /// field, so a plain field read/write is race-free).
    ///
    /// **Present in EVERY build's layout** (same discipline as
    /// `committed_payload_end`/`node_id`) — the byte layout of
    /// `SegmentHeader` is identical regardless of feature config. The field
    /// is READ and WRITTEN only under `#[cfg(feature = "virgin-zero-skip")]`;
    /// without that feature it is inert dead data (lint silenced below).
    /// Stored as a `u32` (not a single bit) to match the existing
    /// `live_count`/`decommitted`/`node_id` plain-field-at-`offset_of!`
    /// accessor discipline — the 1-bit payload is not worth a bitfield here.
    #[cfg_attr(not(feature = "virgin-zero-skip"), allow(dead_code))]
    pub payload_virgin: u32,
    /// U31 (OPEN_ITEMS item 90): owner-only sidecar-drain deferral window of
    /// this segment as `small_cur`, two bump offsets in 128-byte units packed
    /// as `start | end << 16` (0 = no window; see `scan_backoff.rs`).
    /// Occupies the final four bytes of the 144-byte header. Never read by a
    /// producer; a stale value only delays drains while this segment can still
    /// carve.
    #[cfg_attr(
        not(all(feature = "alloc-global", feature = "alloc-xthread")),
        allow(dead_code)
    )]
    pub sidecar_defer_window: u32,
}

/// Sentinel for `SegmentHeader::node_id`: "no NUMA node / feature disabled /
/// unsupported platform". Mirrors `alloc_core::numa::NO_NODE` (`u32::MAX`),
/// but declared here (safe code) so the constructors can use it without a
/// conditional import of the `numa` module (which only compiles under
/// `feature = "numa-aware"`). The two constants are by definition equal; a
/// compile-time assert in `SegmentMeta::node_id_of` enforces this.
pub const NO_NODE_RAW: u32 = u32::MAX;

impl SegmentHeader {
    /// Build a fresh small-segment header value (does NOT write it — the
    /// bootstrap writes it through `Node::write_struct`). `bump` is where
    /// payload carving may begin (just past the metadata region).
    ///
    /// The segment starts in the LIVE owner-state bound to `OWNER_ID_NONE`
    /// (not yet stamped with a real heap id); the claim path stamps it when
    /// the segment is bound to a heap.
    ///
    /// `reservation` is stored unchanged, not accessed. This value does not
    /// register or own a mapping; installing it in a live allocator segment
    /// must preserve that segment's reservation and layout invariants.
    #[doc(hidden)]
    pub const fn small(
        segment_id: u32,
        bump: usize,
        reservation: *mut u8,
        reservation_len: usize,
    ) -> Self {
        Self {
            magic: SEGMENT_MAGIC,
            kind: SegmentKind::Small,
            segment_id,
            bump,
            large_size: 0,
            large_align: 0,
            payload_offset: 0,
            span_usable: 0,
            reservation,
            reservation_len,
            owner_state: pack_owner(OWNER_STATE_LIVE, OWNER_ID_NONE, 0),
            // RAD-3 (E2): a fresh segment is not on the empty-segment pool's
            // list yet — both links start null (the "not pooled" sentinel).
            pool_next: core::ptr::null_mut(),
            pool_prev: core::ptr::null_mut(),
            // A fresh small segment has no live blocks and a committed payload.
            live_count: 0,
            decommitted: 0,
            // B1 (R7 Workstream B): the committed-payload frontier. The
            // constructor sets it to 0 (placeholder); the caller
            // (reserve_small_segment) stamps the real value immediately after
            // writing the header via set_committed_payload_end. On the eager
            // path: SEGMENT (full span). On the lazy path: metadata_end +
            // first chunk.
            committed_payload_end: 0,
            // R12-4: inert for Small/Primordial segments — Large-only field
            // (see the field's doc comment).
            reserved_capacity: 0,
            // No advice charge on a fresh header.
            thp_charge: 0,
            // A selection is made only after first-life observation.
            thp_observation: 0,
            // Phase B: NUMA node is unknown at construction time; the caller
            // (reserve_small_segment under numa-aware) stamps the real value
            // immediately after writing the header via set_node_id.
            node_id: NO_NODE_RAW,
            // R12-10 (`virgin-zero-skip`): the constructor sets a PLACEHOLDER
            // (0/false) — the caller (`reserve_small_segment`) stamps the
            // real value (`cfg!(not(miri))`) immediately after writing the
            // header, exactly like `committed_payload_end`'s own placeholder
            // pattern above. Placeholder is `false`, not `true`: if a future
            // caller ever forgets the stamp, the fail-safe default is
            // "never skip the zero pass", not "silently return
            // uninitialised/dirty memory".
            payload_virgin: 0,
            // U31: no deferral window on a fresh header.
            sidecar_defer_window: 0,
        }
    }

    /// Build a large/huge header value. The single allocation will live at
    /// the first page-aligned offset past the header.
    ///
    /// `span_usable` is the segment's PHYSICAL committed usable span
    /// (`n_segments * SEGMENT`) — the caller MUST pass the true physical span
    /// of the underlying OS reservation being used: for a freshly-reserved
    /// segment this is the just-computed `usable`; for a cache-hit reuse of
    /// an existing segment (a smaller request landing in a larger cached
    /// span) this MUST be the cached slot's own `usable_size` (the ORIGINAL
    /// physical span), never recomputed from `size`/`align` (see the field's
    /// doc comment on `SegmentHeader` — bug #134).
    ///
    /// `reserved_capacity` (R12-4) is the segment's total RESERVED VA span
    /// (`>= span_usable`) — see [`reserved_capacity`](Self::reserved_capacity)'s
    /// doc. The caller MUST pass `span_usable` itself (not a larger value)
    /// when the `large-reserved-capacity` feature is off, or when reusing a
    /// cached segment that predates the feature/was reserved without extra
    /// capacity — "reserved == committed" is always a safe, inert value.
    /// Like `span_usable`, this MUST be carried forward verbatim (never
    /// recomputed) on a cache-hit reuse — see the field's doc for the same
    /// bug-#134-shaped rationale.
    ///
    /// `#[allow(clippy::too_many_arguments)]`: this is a plain field-by-field
    /// struct constructor (like `small` beside it) — every
    /// parameter maps 1:1 onto a `SegmentHeader` field with no combinable
    /// substructure, so splitting it into a builder or a parameter struct
    /// would add indirection without reducing the actual information the
    /// caller must supply. R12-4 added the 5th argument
    /// (`reserved_capacity`), crossing clippy's default 7-argument
    /// threshold at 8; the same reasoning applied at every prior addition to
    /// this constructor (R12-3's `span_usable`, before that `segment_id`
    /// etc.).
    ///
    /// `reservation` is stored unchanged, not accessed. This value does not
    /// register or own a mapping; installing it in a live allocator segment
    /// must preserve that segment's reservation and layout invariants.
    #[allow(clippy::too_many_arguments)]
    #[doc(hidden)]
    pub const fn large(
        segment_id: u32,
        size: usize,
        align: usize,
        span_usable: usize,
        reserved_capacity: usize,
        bump: usize,
        reservation: *mut u8,
        reservation_len: usize,
    ) -> Self {
        Self {
            magic: SEGMENT_MAGIC,
            kind: SegmentKind::Large,
            segment_id,
            bump,
            large_size: size,
            large_align: align,
            payload_offset: bump - size,
            span_usable,
            reservation,
            reservation_len,
            owner_state: pack_owner(OWNER_STATE_LIVE, OWNER_ID_NONE, 0),
            // RAD-3 (E2): Large segments never join the small-segment pool —
            // inert, like live_count/decommitted below.
            pool_next: core::ptr::null_mut(),
            pool_prev: core::ptr::null_mut(),
            // Large segments do not use the small-segment decommit bookkeeping
            // (they hold one allocation and are freed wholesale at Drop); these
            // are inert for a Large header.
            live_count: 0,
            decommitted: 0,
            // B1 (R7 Workstream B): inert for Large segments (they hold one
            // allocation and are freed wholesale — no incremental commit).
            committed_payload_end: 0,
            // R12-4: the segment's total reserved VA span (see the field doc
            // and this constructor's doc above).
            reserved_capacity,
            // A fresh mapping carries no advice charge; the owner stamps it
            // after a successful advice.
            thp_charge: 0,
            // A fresh mapping has no first-life observation yet.
            thp_observation: 0,
            // Phase B: same sentinel as small(); the caller (alloc_large under
            // numa-aware) stamps the real value after writing the header.
            node_id: NO_NODE_RAW,
            // R12-10 (`virgin-zero-skip`): inert for Large segments — the
            // virgin-carve skip is Small-only by design (Large already has
            // its own, structurally simpler, per-segment freshness skip via
            // `alloc_large`'s `(ptr, is_fresh)` return — see the design
            // docs' §1 "why Large and Small differ structurally").
            payload_virgin: 0,
            // U31: no deferral window on a fresh header.
            sidecar_defer_window: 0,
        }
    }

    /// Read the header at `base` (segment base, any kind) THROUGH the node
    /// seam. Returns a copy of the header. `base` MUST be a live segment base
    /// with a valid header at offset 0.
    ///
    /// Owner-only fields are copied under the heap lease. The owner identity
    /// word is loaded atomically; physical lifecycle words are disjoint from
    /// this plain snapshot, and producers access only independent sidecars.
    ///
    /// # Safety
    /// `base` must be the aligned base of a live mapped segment with a fully
    /// initialized `SegmentHeader`. The caller must hold the owner/read
    /// permission required by the plain fields in the snapshot. The segment
    /// must not be released until the read completes.
    #[allow(unsafe_code)]
    pub unsafe fn read_at(base: *mut u8) -> Self {
        // Task #280 (`segment-meta-color`): route the raw segment base
        // through the colored metadata anchor (idempotent) so the
        // full-struct copy reads the same colored header the field
        // accessors and `SegmentMeta` see. Feature-off: exactly the
        // pre-feature raw-base read, no helper call.
        #[cfg(feature = "segment-meta-color")]
        {
            Node::read_struct_with_atomic_word::<SegmentHeader>(
                crate::segment::segment_header::MetaColor::colored_meta_anchor(base)
                    as *const SegmentHeader,
                core::mem::offset_of!(SegmentHeader, owner_state),
            )
        }
        #[cfg(not(feature = "segment-meta-color"))]
        {
            Node::read_struct_with_atomic_word::<SegmentHeader>(
                base as *const SegmentHeader,
                core::mem::offset_of!(SegmentHeader, owner_state),
            )
        }
    }
}
