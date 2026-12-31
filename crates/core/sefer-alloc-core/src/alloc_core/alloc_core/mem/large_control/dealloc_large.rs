//! The free of a Large block: the claim by its owner, then the one path every
//! freed span takes into the Large cache or back to the OS.

#[cfg(feature = "alloc-decommit")]
use super::super::CachedLarge;
use super::{large_header_geometry_ok, release_large_mapping};
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
use crate::alloc_core::alloc_core::observe_large_control;
use crate::alloc_core::alloc_core::AllocCore;
use crate::alloc_core::fatal::fatal;
use crate::alloc_core::large::reservation_state::LargeReservationState;
#[cfg(feature = "alloc-decommit")]
use crate::alloc_core::node::Node;
#[cfg(feature = "alloc-decommit")]
use crate::alloc_core::os;
use crate::alloc_core::segment_header::SegmentHeader;
#[cfg(feature = "alloc-decommit")]
use core::ptr::NonNull;

impl AllocCore {
    #[cold]
    #[inline(never)]
    #[cfg_attr(
        not(any(feature = "misuse-checks", debug_assertions)),
        allow(unused_variables)
    )]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub(super) fn dealloc_large_at_base(&mut self, ptr: *mut u8, base: *mut u8) {
        #[cfg(any(feature = "misuse-checks", debug_assertions))]
        // SAFETY: `base` came from the table/route ownership protocol above
        // (foreign/unroutable pointers already returned); it is this
        // instance's canonical live reservation root with table membership
        // resolved, valid for the full header read; `ptr` is never
        // dereferenced.
        if unsafe { Self::reject_large_interior_free(base, ptr) } {
            crate::alloc_core::state_byte::StateByte::shadow_reject(
                b"sefer-alloc: misuse check rejected a Large free of an interior pointer in safe mode\n",
            );
            Self::note_rejected_free();
            // R6-T55: a local interior reject is caller misuse, not a routing
            // failure — internal reject counter, never the public
            // `foreign_or_unroutable_frees`.
            #[cfg(any(feature = "internals", feature = "bench-internals"))]
            crate::alloc_core::LOCAL_REJECT_FREES
                .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            return;
        }
        #[cfg(feature = "dense-large-huge")]
        self.dense_gate.settle();
        // LIVE carries this instance's sole credit until the owner
        // claims it. A failed claim must not unregister or unmap it.
        // SAFETY: `base` is a canonical registered root obtained under the allocator's table/route ownership protocol; the caller keeps the mapping live for every use of the returned metadata view (`SegmentMeta::new` # Safety).
        let terminal_meta = unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) };
        let state = LargeReservationState::new(terminal_meta.large_state_atomic());
        let Some(generation) = state.claim_live() else {
            fatal(b"mem_impl: large live credit missing on free\n");
        };
        #[cfg(feature = "large-region")]
        if let Some(at) = self.region_run_at(base) {
            self.region_release_run(base, at, &state, generation);
            return;
        }
        #[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
        observe_large_control(base);
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the mapping stays live through this read (`SegmentHeader::read_at` # Safety).
        let header = unsafe { SegmentHeader::read_at(base) };
        // SAFETY: forwarded owner-exclusive live-segment/table contract (P2.1 facade).
        unsafe { self.table.unregister(base) };
        self.cache_or_release_large(base, &header, &state, generation);
    }

    /// The end of every Large free, own or foreign: the span goes into the
    /// Large cache or back to the OS at once (an `AllocCore` in a registry slot
    /// lives as long as the process, so nothing may wait for `Drop`).
    ///
    /// The caller claimed the live credit `generation` and unregistered `base`;
    /// `header` was read before that.
    #[cfg_attr(not(feature = "alloc-decommit"), allow(unused_variables))]
    pub(in crate::alloc_core) fn cache_or_release_large(
        &mut self,
        base: *mut u8,
        header: &SegmentHeader,
        state: &LargeReservationState<'_>,
        generation: u64,
    ) {
        // Before the cache or the OS trusts it.
        if !large_header_geometry_ok(base, header) {
            fatal(b"large: corrupted block header (geometry) on free\n");
        }
        #[cfg(feature = "alloc-decommit")]
        {
            // Decay ticks on every Large free; the pool shares the cadence.
            self.maybe_decay_large_cache();
            self.maybe_decay_small_pool();

            // The physical span comes from `span_usable`, never from
            // `large_size`/`large_align`: a reused span can serve a smaller
            // request (bug #134). `reserved_capacity` is carried over likewise.
            let usable_size = header.span_usable;
            let cache_eligible = header.large_align < os::SEGMENT;
            // Only cache-eligible alignments were credited at alloc; an
            // ineligible free must not debit the adaptive live ledger.
            if cache_eligible {
                self.large_cache_note_free(usable_size);
            }
            // `large-region`: while regions serve `Auto`, smaller spans leave.
            #[cfg(feature = "large-region")]
            let replaced = self.region_refuses_cache(usable_size);
            #[cfg(not(feature = "large-region"))]
            let replaced = false;
            let cacheable = cache_eligible && !replaced;
            if cacheable {
                if let Some(slot) = self.large_cache_admit(usable_size) {
                    self.large_cache_deposit(slot, base, header, state, generation);
                    return;
                }
                self.large_cache_note_gone(usable_size); // J14: refused under pressure
            }
        }
        if !state.release_consumed(generation) {
            fatal(b"large: consumed release failed\n");
        }
        release_large_mapping(
            header.thp_charge,
            header.reservation,
            header.reservation_len,
        );
    }

    /// A free cache slot for a span of `usable_size` bytes. Both limits hold
    /// for every deposit, a slot and the byte budget; while one of them fails,
    /// the oldest entry by `CachedLarge::seq` leaves.
    #[cfg(feature = "alloc-decommit")]
    fn large_cache_admit(&mut self, usable_size: usize) -> Option<usize> {
        // Before the search: a span that never fits must not materialise the
        // slot extension.
        if self.large_cache_deposit_budget_infeasible(usable_size) {
            return None;
        }
        loop {
            let free_slot = self.large_cache_find_free_slot(usable_size);
            let budget_ok = self
                .large_cache_effective_budget()
                .is_none_or(|budget| self.large_cache_used_bytes + usable_size <= budget);
            if let Some(idx) = free_slot {
                if budget_ok && self.large_cache_peak_admits(idx, usable_size) {
                    return Some(idx);
                }
            } else if budget_ok
                && self.large_cache_try_grow_slots(self.large_cache_used_bytes, usable_size)
            {
                continue; // J14: the learned target opened more slots
            }
            if !self.evict_oldest_noting_gone() {
                return None;
            }
        }
    }

    /// Put the unregistered span into the free `slot`, which then owns the
    /// reservation.
    #[cfg(feature = "alloc-decommit")]
    fn large_cache_deposit(
        &mut self,
        slot: usize,
        base: *mut u8,
        header: &SegmentHeader,
        state: &LargeReservationState<'_>,
        generation: u64,
    ) {
        // Only the `magic` word, atomically (UBFIX-6): a stale remote free may
        // read this header at the same time.
        let magic_off = core::mem::offset_of!(SegmentHeader, magic);
        Node::atomic_u32_at(base, magic_off).store(0, core::sync::atomic::Ordering::Release);
        if !state.cache_consumed(generation) {
            fatal(b"large: consumed cache transition failed\n");
        }
        let reservation_back = base.addr() - header.reservation.addr();
        // P619: the payload pages leave, the slot stays (the platform gate is
        // in the helper).
        if self.decay_config.decommit_cached_payload {
            crate::alloc_core::alloc_core::decommit_cached_large_payload(
                header.reservation,
                reservation_back,
                header.payload_offset,
                header.span_usable,
            );
        }
        let seq = self.large_cache_seq;
        self.large_cache_seq = self.large_cache_seq.wrapping_add(1);
        self.large_cache_slot_set(
            slot,
            CachedLarge {
                base: NonNull::new(base).unwrap_or_else(|| fatal(b"large: cached base null\n")),
                reservation_back,
                reservation_len: header.reservation_len,
                usable_size: header.span_usable,
                reserved_capacity: header.reserved_capacity,
                seq,
            },
        );
        self.large_cache_used_bytes += header.span_usable;
    }
}
