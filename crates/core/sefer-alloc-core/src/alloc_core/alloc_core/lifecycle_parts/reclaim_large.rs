//! P619 pure move: `reclaim_large_segment` split out of `alloc_core_large.rs` to
//! keep that file under the 1000-line code-file guard. No behavior changed
//! except the P619 deposit-time payload decommit call.

use crate::alloc_core::alloc_core::release_large_mapping;
use crate::alloc_core::alloc_core::AllocCore;
#[cfg(feature = "alloc-decommit")]
use crate::alloc_core::alloc_core::CachedLarge;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
use crate::alloc_core::config::policy::large_thp_runtime::ThpRuntime;
use crate::alloc_core::fatal::fatal;
use crate::alloc_core::large::reservation_state::LargeReservationState;
#[cfg(feature = "alloc-decommit")]
use crate::alloc_core::node::Node;
#[cfg(feature = "alloc-decommit")]
use crate::alloc_core::os::SEGMENT;
use crate::alloc_core::segment_header::{SegmentHeader, SegmentMeta};

impl AllocCore {
    /// Reclaim a Large/huge segment that was freed by a REMOTE thread (0.3.0,
    /// task A1). `base` MUST be a currently-registered `Large`-kind segment
    /// base owned by this `AllocCore` — its header's `magic`/`kind` are still
    /// intact (a cross-thread free never zeroes them; only the OWNER's
    /// own-thread `dealloc` does that, on the path this function replaces for
    /// the remote case).
    ///
    /// Removes `base` from the segment table (freeing its slot for reuse —
    /// this is the fix for the permanent `SegmentTable` slot pin described in
    /// the A1 bug) and either:
    /// - (`alloc-decommit`) deposits the reservation into `large_cache`, same
    ///   admission policy as the own-thread large-dealloc path, so a
    ///   same-size `alloc_large` can reuse it without an OS round-trip; or
    /// - (no `alloc-decommit`) releases the OS reservation immediately via
    ///   `os::release_segment`, matching the own-thread path's behaviour
    ///   without the cache (own-thread `dealloc` there only zeroes the magic
    ///   and defers the release to `Drop`; here there is no `Drop` moment to
    ///   defer to mid-lifetime, and deferring would re-introduce the leak —
    ///   the slot must be freed NOW so `SegmentTable` capacity is not
    ///   permanently consumed by a segment nobody can address any more, since
    ///   we already removed it from the table above).
    ///
    /// Called by the `HeapCore` terminal large-sidecar-ingress drain
    /// (`drain_large_sidecar_ingress`) on the owner's
    /// `alloc_large` slow-path, once per queued base.
    #[cfg(feature = "alloc-xthread")]
    // Sole caller (`retire_large_route`, alloc_core/sidecar_drain.rs), live only
    // under all(feature = "alloc-global", feature = "alloc-xthread").
    #[cfg_attr(
        not(all(feature = "alloc-global", feature = "alloc-xthread")),
        allow(dead_code)
    )]
    #[allow(unsafe_code)] // R25-1: item-scoped; owner-reclaim unsafe blocks below.
    pub(crate) fn reclaim_large_segment(&mut self, base: *mut u8) {
        // `dense-large-huge`: judge the watched block before any mapping leaves.
        #[cfg(feature = "dense-large-huge")]
        self.dense_gate.settle();
        // SAFETY: forwarded owner-exclusive live-segment/table contract (P2.1 facade).
        #[allow(unsafe_code)]
        let terminal_meta = unsafe { SegmentMeta::new(base) };
        let state = LargeReservationState::new(terminal_meta.large_state_atomic());
        // The sidecar has transferred one consume obligation. This physical
        // owner-only lifecycle credit is claimed once, never producer-mutated.
        let Some(generation) = state.claim_live() else {
            fatal(b"large: live claim credit missing\n");
        };
        #[cfg(feature = "large-region")]
        if let Some(at) = self.region_run_at(base) {
            self.region_release_run(base, at, &state, generation);
            return;
        }
        // SAFETY: `base` is the live registered large segment being reclaimed
        // under this owner's exclusive lifecycle step; header read only.
        let hdr = unsafe { SegmentHeader::read_at(base) };
        // A foreign realloc may have copied this mapping's payload without
        // updating its owner-only token. Consume remote controls conservatively;
        // only the owner-free path may sample a live token.
        #[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
        {
            // SAFETY (both blocks): live Large segment reclaimed under exclusive owner lifecycle.
            let token = unsafe { SegmentHeader::thp_observation_at(base) };
            if token != 0 {
                let () = unsafe { SegmentHeader::set_thp_observation_at(base, 0) };
                // Stage B #343: stale-policy decode + accounting in one place.
                ThpRuntime::note_remote_reclaim_token(token, hdr.large_size);
            }
        }
        // Remove from the table FIRST (frees the slot for reuse regardless of
        // which branch below runs) — mirrors the own-thread cache-deposit
        // ordering in `dealloc`'s Large branch.
        // SAFETY: forwarded owner-exclusive live-segment/table contract (P2.1 facade).
        #[allow(unsafe_code)]
        unsafe {
            self.table.unregister(base)
        };

        #[cfg(feature = "alloc-decommit")]
        {
            self.maybe_decay_large_cache();
            // R6-T31: pool decay tick on the same cold cadence as the large cache.
            self.maybe_decay_small_pool();
            // See the own-thread `dealloc` Large branch above (bug #134): the
            // physical usable span is read from the header's stable
            // `span_usable` field, not recomputed from `large_size`/
            // `large_align` (which can be stale-small after a cache-hit
            // reuse). R12-4: `reserved_capacity` is carried forward the same
            // way (never recomputed) — see `CachedLarge::reserved_capacity`'s
            // doc. The field is present in every build's layout (inert,
            // equal to `span_usable`, when the feature is off), so this read
            // needs no `#[cfg]` split.
            let usable_size = hdr.span_usable;
            let reserved_capacity = hdr.reserved_capacity;

            // R13-7 (task #277): free-slot search spans the combined
            // base+extension index space; R14-5 (task #290, review @fm P3):
            // budget-before-materialisation pre-check — both mirror
            // `AllocCore::dealloc`'s Large branch (`alloc_core.rs`); see
            // `large_cache_deposit_budget_infeasible`'s doc for rationale.
            self.large_cache_note_free(usable_size);
            let mut admitted: Option<usize> = None;
            // `large-region`: as in the own-thread free.
            #[cfg(feature = "large-region")]
            let replaced = self.region_refuses_cache(usable_size);
            #[cfg(not(feature = "large-region"))]
            let replaced = false;
            if hdr.large_align < SEGMENT
                && !replaced
                && !self.large_cache_deposit_budget_infeasible(usable_size)
            {
                loop {
                    let free_slot = self.large_cache_find_free_slot();
                    let budget_ok = self
                        .large_cache_effective_budget()
                        .is_none_or(|budget| self.large_cache_used_bytes + usable_size <= budget);
                    if let Some(idx) = free_slot {
                        if budget_ok && self.large_cache_peak_admits(idx, usable_size, base) {
                            admitted = Some(idx);
                            break;
                        }
                    } else if budget_ok
                        && self.large_cache_try_grow_slots(self.large_cache_used_bytes, usable_size)
                    {
                        continue; // J14: the learned target opened more slots
                    }
                    if !self.evict_oldest_noting_gone() {
                        break;
                    }
                }
            }

            if let Some(slot_idx) = admitted {
                // The segment is removed from the active table before cache
                // publication. Its legacy magic field is cleared atomically
                // as owner-side lifecycle state; foreign frees use route
                // descriptors and sidecars rather than reading this header.
                let magic_off = core::mem::offset_of!(SegmentHeader, magic);
                Node::atomic_u32_at(base, magic_off)
                    .store(0, core::sync::atomic::Ordering::Release);
                if !state.cache_consumed(generation) {
                    fatal(b"large: consumed cache transition failed\n");
                }
                // P619: payload decommit while keeping the slot.
                if self.decay_config.decommit_cached_payload {
                    crate::alloc_core::alloc_core::decommit_cached_large_payload(
                        hdr.reservation,
                        base.addr() - hdr.reservation.addr(),
                        hdr.payload_offset,
                        usable_size,
                    );
                }
                let seq = self.large_cache_seq;
                self.large_cache_seq = self.large_cache_seq.wrapping_add(1);
                self.large_cache_slot_set(
                    slot_idx,
                    CachedLarge {
                        // A: `NonNull` root (null niche) + byte delta back
                        // to the reservation start.
                        base: core::ptr::NonNull::new(base)
                            .unwrap_or_else(|| fatal(b"large: cached base null\n")),
                        reservation_back: base.addr() - hdr.reservation.addr(),
                        reservation_len: hdr.reservation_len,
                        usable_size,
                        reserved_capacity,
                        seq,
                        // P481 Handle B dense history (`payload_prefix`).
                        #[cfg(feature = "large-dense-levers")]
                        payload_prefix: hdr.large_size as u64,
                    },
                );
                self.large_cache_used_bytes += usable_size;
                return;
            }
            if hdr.large_align < SEGMENT && !replaced {
                self.large_cache_note_gone(usable_size); // J14: refused under pressure
            }
        }

        // No `alloc-decommit` cache (or cache admission declined): release
        // the OS reservation immediately. The slot is already unregistered
        // above, so there is no dangling table entry pointing at unmapped
        // memory.
        if !state.release_consumed(generation) {
            fatal(b"large: consumed release failed\n");
        }
        release_large_mapping(hdr.thp_charge, hdr.reservation, hdr.reservation_len);
    }
}
