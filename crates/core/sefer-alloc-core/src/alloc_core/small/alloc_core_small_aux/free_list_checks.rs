//! `hardened`: what the small free-list pop and drain paths require of a node
//! and of its continuation before using either.

use crate::alloc_core::alloc_core::AllocCore;
use crate::alloc_core::node::Node;
use crate::alloc_core::os::SEGMENT;
use crate::alloc_core::segment_header::FREE_LIST_NULL;
use crate::alloc_core::size_classes::SizeClasses;
use crate::alloc_core::state_byte::StateByte;

impl AllocCore {
    #[inline(always)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub(in crate::alloc_core) fn valid_free_node(
        segment: *mut u8,
        off: u32,
        class_idx: usize,
    ) -> bool {
        let offset = off as usize;
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        let meta = unsafe { crate::alloc_core::segment_header::SegmentMeta::new(segment) };
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        let start =
            match unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(segment) } {
                crate::alloc_core::segment_header::SegmentKind::Primordial => {
                    crate::alloc_core::segment_header::Layout::primordial_meta_end()
                }
                crate::alloc_core::segment_header::SegmentKind::Small => {
                    crate::alloc_core::segment_header::Layout::small_meta_end()
                }
                _ => return false,
            };
        let size = SizeClasses::block_size(class_idx);
        offset >= start
            && offset < SEGMENT
            && offset.is_multiple_of(size)
            && offset
                .checked_add(size)
                .is_some_and(|end| end <= meta.bump_of() && end <= SEGMENT)
            // SAFETY: The guards bound off in the live, owner-held segment.
            && unsafe { meta.state_byte().read(off) } == StateByte::encode(class_idx, StateByte::FREE)
    }

    #[cold]
    #[inline(never)]
    pub(in crate::alloc_core) fn free_list_corrupted() -> ! {
        // Corrupt allocator-owned state cannot be recovered as an OOM; abort deliberately skips unwinding, destructors, and the panic hook.
        crate::alloc_core::fatal::fatal(
            b"sefer-alloc: hardened: Small free-list corruption detected; aborting\n",
        )
    }
    /// A bump cursor below the metadata would carve blocks over the header.
    #[inline(always)]
    #[allow(unsafe_code)]
    pub(in crate::alloc_core) fn require_carve_floor(segment: *mut u8, bump: usize) {
        // SAFETY: `segment` is a live segment of this owner with an
        // initialized header.
        let kind = unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(segment) };
        let floor = if kind == crate::alloc_core::segment_header::SegmentKind::Primordial {
            crate::alloc_core::segment_header::Layout::primordial_meta_end()
        } else {
            crate::alloc_core::segment_header::Layout::small_meta_end()
        };
        if bump < floor {
            crate::alloc_core::fatal::fatal(
                b"sefer-alloc: hardened: bump cursor below the segment metadata; aborting\n",
            );
        }
    }

    #[inline(always)]
    pub(in crate::alloc_core) fn free_continuation(
        segment: *mut u8,
        off: u32,
        class_idx: usize,
        next: *mut u8,
    ) -> u32 {
        if next.is_null() {
            return FREE_LIST_NULL;
        }
        let next_off =
            Node::continuation_offset(segment, next).unwrap_or_else(|| Self::free_list_corrupted());
        if next_off == off || !Self::valid_free_node(segment, next_off, class_idx) {
            Self::free_list_corrupted();
        }
        next_off
    }
}
