//! `internals`-gated segment-header introspection of [`AllocCore`] — raw
//! field byte reads/stamps, kind decode tag, size/zero-pass counters, and
//! the virgin-bit probe (mechanical split of the former flat
//! `alloc_core_core_diag.rs`; pure code movement, no behavior changed).

use core::alloc::Layout;

use crate::alloc_core::alloc_core::AllocCore;
use crate::alloc_core::node::Node;
use crate::alloc_core::os;
#[cfg(any(feature = "virgin-zero-skip", feature = "bench-internals"))]
#[allow(unused_imports)] // P2.1: kept for cfg combinations where the consumer is compiled out
use crate::alloc_core::segment_header::SegmentMeta;
#[cfg(feature = "bench-internals")]
use crate::alloc_core::segment_header::{
    next_large_generation, LARGE_STATE_OFF, MAX_LARGE_GENERATION, REMOTE_HEAD_OFF,
    TERMINAL_WORDS_OFF,
};
use crate::alloc_core::segment_header::{SegmentHeader, SegmentKind};
use crate::alloc_core::size_classes::{AllocKind, SizeClasses};

// Task #280 (`segment-meta-color`): colored metadata anchor. Compiled only
// with the feature ON; the feature-off build has no helper and no extra
// calls. SAFETY: address-only arithmetic; dereferenceability is inherited
// from each caller's canonical-base contract.
#[cfg(feature = "segment-meta-color")]
#[inline(always)]
fn colored(base: *mut u8) -> *mut u8 {
    #[allow(unsafe_code)]
    unsafe {
        crate::alloc_core::segment_header::MetaColor::colored_meta_anchor(base)
    }
}

/// Sol-F1 (task #563): `internals`-gated — every other `dbg_*` diagnostic
/// hook in this file. See this file's module doc for the full rationale.
#[cfg(feature = "internals")]
impl AllocCore {
    /// Numeric geometry only, resolved from the owner table's canonical root.
    #[doc(hidden)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub fn large_geometry_for_test(
        &self,
        ptr: *mut u8,
    ) -> Option<(usize, usize, usize, usize, usize)> {
        let base = self.table.canonical_base_of(os::segment_base_of_ptr(ptr))?;
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the mapping stays live through this read (`SegmentHeader::read_at` # Safety).
        let header = unsafe { crate::alloc_core::segment_header::SegmentHeader::read_at(base) };
        if header.kind != SegmentKind::Large {
            return None;
        }
        Some((
            header.reservation.addr(),
            header.reservation_len,
            base.addr(),
            header.payload_offset,
            header.reserved_capacity,
        ))
    }
    /// Test-only layout pin for the atomic region beyond the Copy header.
    #[cfg(feature = "bench-internals")]
    #[doc(hidden)]
    pub fn terminal_header_layout_for_test() -> (usize, usize, usize, usize, usize) {
        (
            core::mem::size_of::<SegmentHeader>(),
            TERMINAL_WORDS_OFF,
            REMOTE_HEAD_OFF,
            LARGE_STATE_OFF,
            crate::alloc_core::segment_header::Layout::page_map_off(),
        )
    }

    /// Test-only atomic snapshot of an owned, registered reservation.
    #[cfg(feature = "bench-internals")]
    #[doc(hidden)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub fn terminal_header_snapshot_for_test(&self, ptr: *mut u8) -> Option<(u32, u64)> {
        let candidate = os::segment_base_of_ptr(ptr);
        let base = self.table.canonical_base_of(candidate)?;
        // SAFETY: `base` is a canonical registered root obtained under the allocator's table/route ownership protocol; the caller keeps the mapping live for every use of the returned metadata view (`SegmentMeta::new` # Safety).
        let snapshot = unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) }
            .terminal_snapshot();
        Some((snapshot.remote_head, snapshot.large_state))
    }

    /// Test-only snapshot through the table's canonical Primordial base.
    #[cfg(feature = "bench-internals")]
    #[doc(hidden)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub fn terminal_primordial_snapshot_for_test(&self) -> Option<(u32, u64)> {
        let base = self.table.base_at(0);
        if base.is_null() {
            return None;
        }
        // SAFETY: `base` is a canonical registered root obtained under the allocator's table/route ownership protocol; the caller keeps the mapping live for every use of the returned metadata view (`SegmentMeta::new` # Safety).
        let snapshot = unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) }
            .terminal_snapshot();
        Some((snapshot.remote_head, snapshot.large_state))
    }

    /// Test-only boundary oracle for the no-wrap cache-generation policy.
    #[cfg(feature = "bench-internals")]
    #[doc(hidden)]
    pub fn terminal_next_generation_for_test(generation: u64) -> Option<u64> {
        assert!(generation <= MAX_LARGE_GENERATION);
        next_large_generation(generation)
    }

    /// Test-only: the advice charge stored in the header of the live Large
    /// mapping that `ptr` points into; `None` for an unowned or non-Large
    /// pointer.
    #[cfg(feature = "bench-internals")]
    #[doc(hidden)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub fn large_thp_charge_for_test(&self, ptr: *mut u8) -> Option<usize> {
        let base = self.table.canonical_base_of(os::segment_base_of_ptr(ptr))?;
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        if unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) }
            != SegmentKind::Large
        {
            return None;
        }
        #[allow(unsafe_code)] // R25-1: scoped unsafe block behind membership + kind guards.
        {
            // SAFETY: `base` is the aligned base of a live owned segment
            // with an initialized header (`canonical_base_of` membership
            // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
            // guard plus the `unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) } == Large` check above); the read
            // follows the owner-only `thp_charge` field discipline.
            // SAFETY: `base` is the aligned base of a live segment with an initialized header; the read follows the owner-only `thp_charge` field discipline.
            Some(unsafe { crate::alloc_core::segment_header::SegmentHeader::thp_charge_at(base) })
        }
    }

    /// TEST-ONLY (L-5, UBFIX-11): read the RAW `kind` discriminant byte of
    /// `ptr`'s segment header (not decoded through `SegmentHeader::kind_at` —
    /// the exact byte at the `kind` field's offset). Lets a test capture the
    /// legitimate byte before corrupting it, and confirm the corruption
    /// actually landed.
    ///
    /// R2-05 (independent src review round 2, task #2007): the raw read below
    /// goes through the table's own STORED (canonical) pointer, not `ptr`'s
    /// caller-derived address — see `SegmentTable::canonical_base_of`'s doc
    /// for why matching an address alone does not grant provenance to read
    /// through it.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_kind_byte_of(&self, ptr: *mut u8) -> u8 {
        let candidate = os::segment_base_of_ptr(ptr);
        let base = self
            .table
            .canonical_base_of(candidate)
            .expect("dbg_kind_byte_of: ptr's segment is not owned by this AllocCore");
        #[cfg(feature = "segment-meta-color")]
        let base = colored(base);
        let off = core::mem::offset_of!(SegmentHeader, kind);
        Node::read_u8(Node::offset(base, off) as *const u8)
    }

    /// TEST-ONLY (L-5, UBFIX-11): overwrite the RAW `kind` discriminant byte
    /// of `ptr`'s segment header with an arbitrary value — including bytes
    /// that are NOT one of the three legitimate `SegmentKind` discriminants
    /// (0/1/2), simulating a corrupted/garbled header byte (a wild write from
    /// an unrelated bug, or the aftermath of an H-1-class defect before its
    /// fix). Used to construct the corrupted-kind scenario exercised by
    /// `kind_at_rejects_corrupt_discriminant` — proves `SegmentHeader::
    /// kind_at`'s strict decode maps any byte outside {0,1,2} to
    /// `SegmentKind::Unknown` rather than silently defaulting to `Small`.
    ///
    /// Mirrors `dbg_stamp_segment_id`'s established test-only field-corruption
    /// pattern (`offset_of!` + `Node::write_*`), applied to the `kind` byte
    /// instead of `segment_id`.
    ///
    /// # Safety
    ///
    /// `ptr` must identify a live, mapped segment owned by this `AllocCore`,
    /// with exclusive access to its header for the stamp and restoration.
    /// The stamped byte is load-bearing metadata. A valid discriminant for
    /// the wrong physical kind can misroute allocator operations and corrupt
    /// payload or metadata. Capture the true byte with
    /// [`dbg_kind_byte_of`](Self::dbg_kind_byte_of) before corrupting it.
    ///
    /// Arbitrary bytes remain permitted for raw-byte strict-decode tests, but
    /// `SegmentHeader.kind` is an enum: only {0, 1, 2, 0xFF} are valid typed
    /// discriminants. Decoding any other byte to `Unknown` via `kind_at` does
    /// NOT make a typed copy of the stored header valid. Restore the segment's
    /// true discriminant before ANY typed header copy, including read-only
    /// [`large_geometry_for_test`](Self::large_geometry_for_test),
    /// [`dbg_unregister`](Self::dbg_unregister),
    /// `dbg_recycle`, teardown, or `AllocCore::drop`.
    /// This obligation also applies on unwinding: do not let `Drop` observe an
    /// invalid byte if an assertion or other operation panics before restore.
    ///
    /// While corrupted, the permitted header observations are the raw-byte
    /// [`dbg_kind_byte_of`](Self::dbg_kind_byte_of) and strict-decode
    /// [`dbg_kind_at_tag`](Self::dbg_kind_at_tag) accessors; address-only
    /// [`dbg_contains_base`](Self::dbg_contains_base) is also permitted.
    /// Read-only status alone does not authorize another metadata accessor.
    /// No allocation, reallocation, or routing operation may consume the
    /// stamped kind before restoration. The sole free-path exception is
    /// [`dealloc`](AllocCore::dealloc) with a byte outside {0, 1, 2}: its
    /// byte-decoded `Unknown` arm is a no-op and does not copy the header.
    /// The allocation remains live after that no-op; restore the true byte
    /// before its actual free or teardown. Neither teardown hook is an
    /// exception to typed validity or to its own `# Safety` contract.
    #[doc(hidden)]
    #[allow(unsafe_code)] // R6-CQ-2: `unsafe fn` boundary (raw metadata write).
    pub unsafe fn dbg_stamp_kind_byte(&self, ptr: *mut u8, raw: u8) {
        let base = self
            .table
            .canonical_base_of(os::segment_base_of_ptr(ptr))
            .expect("dbg_stamp_kind_byte: pointer names an owned segment");
        #[cfg(feature = "segment-meta-color")]
        let base = colored(base);
        let off = core::mem::offset_of!(SegmentHeader, kind);
        Node::write_u8(Node::offset(base, off), raw);
    }

    /// TEST-ONLY (L-5, UBFIX-11): the DECODED `SegmentKind` of `ptr`'s
    /// segment, as `SegmentHeader::kind_at` (the strict decode this task
    /// hardened) resolves it — returned as a small tag so `tests/` (which
    /// cannot see the `pub(crate)` `SegmentKind` enum) can assert on it:
    /// `0` = `Primordial`, `1` = `Small`, `2` = `Large`, `3` = `Unknown` (the
    /// L-5 reject sentinel for any byte outside {0,1,2}). Distinct from
    /// [`dbg_kind_byte_of`](Self::dbg_kind_byte_of), which reads the RAW byte
    /// without going through `kind_at`'s decode at all — this accessor is
    /// what actually proves the decode's behaviour.
    ///
    /// R2-05 (independent src review round 2, task #2007): decodes through
    /// the table's own STORED (canonical) pointer, not `ptr`'s caller-derived
    /// address — see `SegmentTable::canonical_base_of`'s doc.
    #[doc(hidden)]
    #[must_use]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub fn dbg_kind_at_tag(&self, ptr: *mut u8) -> u8 {
        let candidate = os::segment_base_of_ptr(ptr);
        let base = self
            .table
            .canonical_base_of(candidate)
            .expect("dbg_kind_at_tag: ptr's segment is not owned by this AllocCore");
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        match unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) } {
            SegmentKind::Primordial => 0,
            SegmentKind::Small => 1,
            SegmentKind::Large => 2,
            SegmentKind::Unknown => 3,
        }
    }

    /// TEST-ONLY (OPT-G regression): read the `large_size` field from the
    /// header of `ptr`'s segment. Uses a direct field read (same pattern as
    /// `large_size_at` but without the `alloc-xthread` feature gate) so
    /// integration tests can verify the stored value after an in-place realloc.
    ///
    /// R2-05 (independent src review round 2, task #2007): reads through the
    /// table's own STORED (canonical) pointer — see
    /// `SegmentTable::canonical_base_of`'s doc.
    #[doc(hidden)]
    pub fn dbg_large_size_of(&self, ptr: *mut u8) -> usize {
        let candidate = os::segment_base_of_ptr(ptr);
        let base = self
            .table
            .canonical_base_of(candidate)
            .expect("dbg_large_size_of: ptr's segment is not owned by this AllocCore");
        #[cfg(feature = "segment-meta-color")]
        let base = colored(base);
        let off = core::mem::offset_of!(SegmentHeader, large_size);
        Node::read_usize(Node::offset(base, off) as *const usize)
    }

    /// TEST-ONLY (R12-3): read the `span_usable` field from the header of
    /// `ptr`'s segment — the segment's PHYSICAL committed byte span (see
    /// `SegmentHeader::span_usable`'s doc). Same field-read pattern as
    /// `dbg_large_size_of`. Lets integration tests verify the `exact-span-large`
    /// feature actually shrinks the physical reservation below a whole
    /// `SEGMENT` (4 MiB), instead of only inferring it indirectly from RSS.
    ///
    /// R2-05 (independent src review round 2, task #2007): reads through the
    /// table's own STORED (canonical) pointer — see
    /// `SegmentTable::canonical_base_of`'s doc.
    #[doc(hidden)]
    pub fn dbg_span_usable_of(&self, ptr: *mut u8) -> usize {
        let candidate = os::segment_base_of_ptr(ptr);
        let base = self
            .table
            .canonical_base_of(candidate)
            .expect("dbg_span_usable_of: ptr's segment is not owned by this AllocCore");
        #[cfg(feature = "segment-meta-color")]
        let base = colored(base);
        let off = core::mem::offset_of!(SegmentHeader, span_usable);
        Node::read_usize(Node::offset(base, off) as *const usize)
    }

    /// TEST-ONLY (R12-4): read the `reserved_capacity` field from the header
    /// of `ptr`'s segment — the segment's total RESERVED VA span (see
    /// `SegmentHeader::reserved_capacity`'s doc). Same field-read pattern as
    /// `dbg_span_usable_of`. Lets integration tests verify the
    /// `large-reserved-capacity` feature actually reserves extra VA beyond
    /// the committed `span_usable`, and that a growing `realloc` commits
    /// into it without moving the allocation.
    ///
    /// R2-05 (independent src review round 2, task #2007): reads through the
    /// table's own STORED (canonical) pointer — see
    /// `SegmentTable::canonical_base_of`'s doc.
    #[doc(hidden)]
    pub fn dbg_reserved_capacity_of(&self, ptr: *mut u8) -> usize {
        let candidate = os::segment_base_of_ptr(ptr);
        let base = self
            .table
            .canonical_base_of(candidate)
            .expect("dbg_reserved_capacity_of: ptr's segment is not owned by this AllocCore");
        #[cfg(feature = "segment-meta-color")]
        let base = colored(base);
        let off = core::mem::offset_of!(SegmentHeader, reserved_capacity);
        Node::read_usize(Node::offset(base, off) as *const usize)
    }

    /// TEST-ONLY (E2, task W4): the `block_size` of a small class, so the
    /// `refill_n` LUT-vs-formula equivalence test can feed the same input to
    /// both without needing `pub(crate)` access to `SIZE_CLASS_TABLE`.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_block_size(class_idx: usize) -> usize {
        SizeClasses::block_size(class_idx)
    }

    /// TEST-ONLY (E2, task W4): number of small size classes.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_small_class_count() -> usize {
        crate::alloc_core::size_classes::SMALL_CLASS_COUNT
    }

    #[doc(hidden)]
    pub fn dbg_layout_class_for(&self, layout: Layout) -> Option<usize> {
        let size = layout
            .size()
            .max(crate::alloc_core::size_classes::MIN_BLOCK);
        match Self::classify(size, layout.align()) {
            AllocKind::Small { class_idx } => Some(class_idx),
            AllocKind::Large => None,
        }
    }

    /// TEST-ONLY (R9-1, task #221 follow-up): process-wide count of explicit
    /// `Node::zero` passes on the Large-classified `alloc_zeroed` path (both
    /// the `AllocCore` and `HeapCore` faces bump the same counter). Lets
    /// `tests/alloc_zeroed_fresh_large_skip.rs` assert the fresh-reservation
    /// SKIP actually fires (delta 0 on a fresh alloc under a real OS) and that
    /// the explicit zero actually runs where it must (cache hit; any alloc
    /// under miri). Relaxed load — diagnostic only. Reads 0 unless `alloc-stats`
    /// is on (the increment sites are gated); the accessor is always compiled
    /// so callers need no `#[cfg]`.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_large_zero_pass_count() -> u64 {
        crate::alloc_core::alloc_core::counters::LARGE_ZERO_PASS_CALLS
            .load(core::sync::atomic::Ordering::Relaxed)
    }

    /// TEST-ONLY (R12-10, task #261, `virgin-zero-skip`): process-wide count
    /// of explicit `Node::zero` passes on the Small-classified `alloc_zeroed`
    /// path (both the `AllocCore` and `HeapCore` faces bump the same
    /// counter). Mirrors [`dbg_large_zero_pass_count`](Self::dbg_large_zero_pass_count)
    /// exactly. Lets `tests/alloc_zeroed_virgin_small_skip.rs` assert the
    /// virgin-carve SKIP actually fires (delta 0 on a genuinely fresh carve
    /// under a real OS) and that the explicit zero actually runs where it
    /// must (free-list reuse; any alloc under miri). Relaxed load —
    /// diagnostic only. Reads 0 unless BOTH `virgin-zero-skip` AND
    /// `alloc-stats` are on; the accessor is always compiled so callers need
    /// no `#[cfg]`.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_small_zero_pass_count() -> u64 {
        crate::alloc_core::alloc_core::counters::SMALL_ZERO_PASS_CALLS
            .load(core::sync::atomic::Ordering::Relaxed)
    }

    /// TEST-ONLY (R12-10, task #261, `virgin-zero-skip`): read the owner-only
    /// `payload_virgin` bit of `ptr`'s segment, or `None` if `ptr` is foreign
    /// / not a small or primordial segment. Lets tests assert the bit's state
    /// directly (e.g. after a fresh reservation, or after forcing the
    /// decommit-retain regression path with `dbg_force_decommit_retain_for`
    /// under `bench-internals`).
    ///
    /// R2-05 (independent src review round 2, task #2007): reads through the
    /// table's own STORED (canonical) pointer, not `ptr`'s caller-derived
    /// address — see `SegmentTable::canonical_base_of`'s doc.
    #[doc(hidden)]
    #[cfg(feature = "virgin-zero-skip")]
    #[must_use]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub fn dbg_payload_virgin_for(&self, ptr: *mut u8) -> Option<bool> {
        let candidate = os::segment_base_of_ptr(ptr);
        let base = self.table.canonical_base_of(candidate)?;
        if !matches!(
            // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
            unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) },
            SegmentKind::Small | SegmentKind::Primordial
        ) {
            return None;
        }
        // SAFETY: `base` is a canonical registered root obtained under the allocator's table/route ownership protocol; the caller keeps the mapping live for every use of the returned metadata view (`SegmentMeta::new` # Safety).
        Some(
            unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) }
                .payload_virgin_of(),
        )
    }
}
