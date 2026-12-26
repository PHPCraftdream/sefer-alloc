//! The geometry a Large header must have before its mapping is released, cached
//! or sampled: the header lies next to the user's bytes and may be damaged.

use sefer_policy::policy::large_thp_observation::large_thp_span_geometry::LargeThpSpanGeometry;

use crate::alloc_core::os::SEGMENT;
use crate::alloc_core::segment_header::{align_up, SegmentHeader};

/// Offset of the user block from a Large segment's root.
pub(crate) fn large_payload_offset(align: usize) -> usize {
    if align >= SEGMENT {
        align_up(
            core::mem::size_of::<SegmentHeader>(),
            aligned_vmem::page_size(),
        )
    } else {
        align_up(
            core::mem::size_of::<SegmentHeader>(),
            align.max(aligned_vmem::page_size()),
        )
    }
}

/// Whether `reservation`, `reservation_len`, `span_usable` and `payload_offset`
/// agree with `base` and with each other. Not for region runs.
pub(crate) fn large_header_geometry_ok(base: *mut u8, header: &SegmentHeader) -> bool {
    let page = aligned_vmem::page_size();
    let align = header.large_align;
    if !align.is_power_of_two() {
        return false;
    }
    // At `SEGMENT` alignment and above the root is biased: only page-aligned.
    let base_align = if align < SEGMENT { SEGMENT } else { page };
    // No backend over-reserves more: rounding, alignment slack, biased window.
    let widest = header
        .reserved_capacity
        .saturating_add(align.max(SEGMENT))
        .saturating_add(2 * SEGMENT);
    header.payload_offset == large_payload_offset(align)
        && header.payload_offset < header.span_usable
        && header.span_usable <= header.reserved_capacity
        && header.reservation_len <= widest
        && LargeThpSpanGeometry::validate_owner_geometry(
            header.reservation.addr() as u64,
            header.reservation_len as u64,
            base.addr() as u64,
            header.reserved_capacity as u64,
            page as u64,
            base_align as u64,
        )
        .is_ok()
}
