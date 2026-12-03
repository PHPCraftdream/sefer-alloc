//! Per-segment hot-metadata cache-set "coloring" ([`MetaColor`]), task #280
//! source port of the P221 probe (`docs/perf/P221_SEGMENT_META_COLOR_NULL.md`).
//!
//! Every segment is `SEGMENT` (4 MiB)-aligned and its hot metadata (the
//! `SegmentHeader`, the terminal atomic words, the `BinTable`, the
//! per-granule state bytes) sits at FIXED offsets from the segment base, so
//! with many live segments all of that metadata maps to the same cache sets.
//! With the opt-in `segment-meta-color` feature the metadata anchor moves to
//! `base + ((base >> SEGMENT_SHIFT) & 63) * 64`, derived from the segment
//! base ALONE.
//!
//! ## Convention
//!
//! The `Layout::*_off()` constants stay UNCOLORED (fixed values). The color
//! is added EXACTLY ONCE when converting a raw segment base to the metadata
//! anchor — [`MetaColor::colored_meta_anchor`] — and everything computed
//! afterwards as `anchor + fixed_offset` is automatically colored. Every
//! reader and every writer MUST route a raw segment base through
//! [`MetaColor::colored_meta_anchor`] (directly, or through
//! `SegmentMeta::new` / `SegmentHeader::read_at` / the `*_at` accessors /
//! `StateByte::new`, which do it internally).
//!
//! ## Idempotency
//!
//! [`MetaColor::colored_meta_anchor`] is IDEMPOTENT: a segment base is
//! SEGMENT-aligned while the color is `< COLOR_SPAN <= PAGE`, so adding the
//! color never crosses the segment's own 4 MiB boundary and
//! `anchor(anchor(base)) == anchor(base)`. A caller that anchors twice is a
//! no-op, not a corruption.
//!
//! ## Metadata-space cost
//!
//! Exactly `COLOR_SPAN` (4096 bytes ≈ 0.1% of a 4 MiB segment) per segment:
//! `Layout::small_meta_end()` grows by one page, and the primordial
//! registry/hash/free-list chain starts at `primordial_registry_off() ==
//! small_meta_end()`, so its shift already clears the colored extent —
//! `primordial_meta_end()` deliberately adds NO second `COLOR_SPAN`
//! (pinned by the const assert in `layout_asserts.rs`).
//!
//! ## Feature-off identity
//!
//! With `segment-meta-color` OFF (the default, NOT part of `production`),
//! this module (and the [`MetaColor`] re-export) is not compiled at all and
//! every callsite keeps its pre-feature raw-base expression; every geometry
//! value, layout constant, and behavior is identical to the pre-feature build.
//!
//! Structure rule: sanctioned exception 2 — protocol-constant cluster
//! attached to its one primary type.

/// The per-segment hot-metadata color protocol. A unit type: the color is a
/// pure function of the segment base address, so no state is needed.
pub struct MetaColor;

impl MetaColor {
    /// Number of distinct 64-byte colors.
    pub const NUM_COLORS: usize = 64;

    /// Alignment of one color step: one cache line on every supported target.
    pub const COLOR_ALIGN: usize = 64;

    /// Total metadata-span reserved for coloring:
    /// `NUM_COLORS * COLOR_ALIGN` = 4096 bytes = one `PAGE`.
    pub const COLOR_SPAN: usize = Self::NUM_COLORS * Self::COLOR_ALIGN;

    /// The SEGMENT shift (log2 of the 4 MiB `SEGMENT` constant), derived
    /// from `SEGMENT` itself so a segment-size change moves the color hash
    /// with it rather than silently mis-coloring.
    pub const SEGMENT_SHIFT: u32 = crate::alloc_core::os::SEGMENT.trailing_zeros();

    /// The per-segment metadata color in BYTES (`color * COLOR_ALIGN`),
    /// derived from the segment base alone. SAFE and provenance-free: only
    /// `base.addr()` is read. With the feature OFF this folds to `0`.
    ///
    /// The color is applied ONLY to SEGMENT-aligned bases: biased NUMA Large
    /// roots are not SEGMENT-aligned, and the choke-point layering re-anchors
    /// already-anchored pointers (e.g. `SegmentMeta::header()` ->
    /// `read_at(self.base)`), so the color MUST satisfy
    /// `color_bytes(base + color_bytes(base)) == color_bytes(base)` for EVERY
    /// base. A SEGMENT-aligned base has zero low bits, so its color never
    /// perturbs the `(addr >> SEGMENT_SHIFT) & 63` key; a non-aligned biased
    /// root colors to 0 (uncolored, pre-feature addressing) instead of
    /// risking a double color on a near-boundary low-22-bit value.
    #[inline(always)]
    #[doc(hidden)]
    pub fn color_bytes(base: *mut u8) -> usize {
        #[cfg(feature = "segment-meta-color")]
        {
            let addr = base.addr();
            if addr & (crate::alloc_core::os::SEGMENT - 1) == 0 {
                ((addr >> Self::SEGMENT_SHIFT) & (Self::NUM_COLORS - 1))
                    << Self::COLOR_ALIGN.trailing_zeros()
            } else {
                0
            }
        }
        #[cfg(not(feature = "segment-meta-color"))]
        {
            let _ = base;
            0
        }
    }

    /// Feature-ON counterpart of `AllocCore::alloc_large`'s
    /// `large_payload_offset(align)` — EXACTLY the same arithmetic, with the
    /// header extent taken from [`crate::segment::segment_header::Layout::
    /// colored_meta_end`] (which includes [`MetaColor::COLOR_SPAN`]) instead
    /// of the uncolored `size_of::<SegmentHeader>()`. The feature-off build
    /// keeps its original body verbatim; this lives only on the feature-gated
    /// `MetaColor` so no shared `large_payload_offset` line is cfg'd.
    #[inline(always)]
    pub fn colored_large_payload_offset(align: usize) -> usize {
        let meta_end = crate::segment::segment_header::Layout::colored_meta_end();
        let page = aligned_vmem::page_size();
        let align = if align >= crate::alloc_core::os::SEGMENT {
            page
        } else {
            align.max(page)
        };
        super::align_up(meta_end, align)
    }

    #[inline(always)]
    #[doc(hidden)]
    pub fn colored_field(base: *mut u8, off: usize) -> *mut u8 {
        crate::node::Node::offset(base, Self::color_bytes(base) + off)
    }

    /// The SINGLE canonical anchor every reader/writer converts a raw
    /// segment base through: `base + color_bytes(base)`. All fixed
    /// `Layout::*_off()` offsets are then added to THIS pointer, not to the
    /// raw base. Idempotent (see the module doc).
    ///
    /// Route through the `node` seam (`Node::offset` — computes `base + off`
    /// without dereferencing); no NEW memory access happens here, but the
    /// returned pointer's usability inherits `base`'s.
    ///
    /// # Safety
    ///
    /// `base` must be the aligned base of a live segment whose metadata
    /// region is mapped and owned per the allocator's ownership protocol.
    /// `base.addr() + color_bytes(base)` is dereferenceable exactly as far
    /// as `base` is for the metadata region.
    #[inline(always)]
    #[doc(hidden)]
    #[allow(unsafe_code)] // deliberate unsafe seam — dereferenceability inherits `base`'s.
    pub unsafe fn colored_meta_anchor(base: *mut u8) -> *mut u8 {
        crate::node::Node::offset(base, Self::color_bytes(base))
    }
}

// Compile-time sanity pins for this protocol (safe `const` context).
const _: () = {
    assert!(
        MetaColor::NUM_COLORS >= 64,
        "at least 64 distinct colors required"
    );
    assert!(
        MetaColor::COLOR_ALIGN == 64,
        "one color step == one cache line"
    );
    assert!(MetaColor::COLOR_SPAN.is_power_of_two());
    assert!(MetaColor::COLOR_SPAN <= crate::alloc_core::os::PAGE);
    assert!(crate::alloc_core::os::SEGMENT.is_power_of_two());
    assert!(crate::alloc_core::os::SEGMENT >= MetaColor::COLOR_SPAN);
    assert!(MetaColor::SEGMENT_SHIFT >= 22);
    assert!(1usize << MetaColor::SEGMENT_SHIFT == crate::alloc_core::os::SEGMENT);
    assert!(MetaColor::COLOR_SPAN.is_multiple_of(crate::alloc_core::os::PAGE));
};
