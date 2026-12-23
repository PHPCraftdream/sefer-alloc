//! P619 pure move: `dealloc_large_at_base` split out of `mem_impl.rs` to
//! keep that file under the 1000-line code-file guard. No behavior changed
//! except the P619 deposit-time payload decommit call.

#[cfg(feature = "alloc-decommit")]
use super::super::CachedLarge;
use super::release_large_mapping;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
use crate::alloc_core::alloc_core::observe_large_control;
use crate::alloc_core::alloc_core::AllocCore;
use crate::alloc_core::fatal::fatal;
#[cfg(feature = "alloc-decommit")]
use crate::alloc_core::node::Node;
#[cfg(feature = "alloc-decommit")]
use crate::alloc_core::os;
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
        let state = crate::alloc_core::large::reservation_state::LargeReservationState::new(
            terminal_meta.large_state_atomic(),
        );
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
        // Large/huge: the segment is being freed. The full header read
        // here is on the cold Large path (one allocation per segment,
        // rare), so the dependent-load cost does not matter.
        // OPT-E (alloc-decommit): if the segment is small enough to
        // cache AND a free slot exists, deposit it into the large_cache so
        // the next alloc_large of a compatible size can reuse it without an
        // OS round-trip. Payload decommit follows the resolved
        // `decommit_cached_payload` flag below.
        //
        // Without alloc-decommit (or when the cache admission is
        // declined): the OS reservation is released EAGERLY, right
        // here — NOT deferred to `Drop` (task #125; see the release
        // branches below for the full rationale). `unregister(base)`
        // runs first so `Drop`'s `table.bases()` walk never sees
        // `base` again — no double-free of the reservation.
        //
        // Phase 2: run a lazy decay tick on large free (same cheap
        // Instant check as on the alloc path).
        #[cfg(feature = "alloc-decommit")]
        {
            self.maybe_decay_large_cache();
            // R6-T31: pool decay tick on the same cold cadence as the large cache.
            self.maybe_decay_small_pool();
        }

        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the mapping stays live through this read (`SegmentHeader::read_at` # Safety).
        let stale = unsafe { crate::alloc_core::segment_header::SegmentHeader::read_at(base) };

        #[cfg(feature = "alloc-decommit")]
        {
            // The physical usable span is read from the header's
            // stable `span_usable` field — NOT recomputed from
            // `large_size`/`large_align`. Bug #134: on a cache-hit
            // reuse the header's logical size/align can be smaller
            // than the segment's actual physical footprint (the OS
            // reservation is reused as-is for a smaller request), so
            // recomputing "usable size" from size/align here
            // under-reports the true span and corrupts the
            // large-cache byte-budget accounting. `span_usable` starts
            // at the initial committed span and can grow after successful
            // incremental commit under `large-reserved-capacity`.
            // Cache accounting carries the current committed span,
            // never a reconstruction from logical size/align. R12-4:
            // `reserved_capacity` is carried forward the same way
            // (never recomputed) — see `CachedLarge::reserved_capacity`'s
            // doc. The field is present in every build's layout
            // (inert, equal to `span_usable`, when the feature is
            // off), so this read needs no `#[cfg]` split.
            let usable_size = stale.span_usable;
            let reserved_capacity = stale.reserved_capacity;

            // Phase 1 large-cache admission: byte-budget enforcement.
            //
            // Strategy:
            //   1. Find a free slot (None). If none is free, try FIFO eviction.
            //   2. Check that depositing this span would not exceed the budget
            //      (if one is set). If the budget would overflow, evict the
            //      oldest occupied slot to make room. If eviction still can't
            //      satisfy the budget (budget < usable_size), skip caching.
            //   3. Deposit into the (now-free) slot.
            //
            // FIFO definition (task D1): the "oldest" slot is the
            // occupied one with the smallest insertion `seq`, found via
            // `oldest_occupied_slot` (a seq-based min-by scan) — NOT slot
            // index 0. Each deposit stamps `large_cache_seq` into
            // `CachedLarge::seq`, so eviction picks the true FIFO-oldest
            // entry regardless of slot order. This holds for any
            // LARGE_CACHE_SLOTS (currently 8), not just the old 2-slot
            // minimal implementation that happened to fill slots in order.
            // Two independent admission constraints: (1) there must be a
            // free slot, (2) the byte-budget (if set) must accommodate
            // `usable_size`. Either failing means we evict the oldest and
            // retry. Bug #94 history: an earlier version short-circuited
            // `try_evict_to_fit` to `true` when budget=None and missed
            // the "slots full" case entirely, silently releasing every
            // span beyond the first two to the OS. The loop below treats
            // both constraints uniformly.
            //
            // R13-7 (task #277): "free slot" now searches the COMBINED
            // base+extension index space via `large_cache_find_free_slot`
            // (base 8 first, then the lazily-materialised
            // `large-cache-extended` sidecar once the base is full) —
            // the byte-budget check is UNCHANGED and remains the
            // primary control regardless of how many slots exist.
            //
            // R14-5 (task #290, review finding @fm P3): budget
            // feasibility is checked BEFORE ever calling
            // `large_cache_find_free_slot` — a deposit this large can
            // NEVER fit under the configured budget (even against a
            // fully-evicted cache), so there is no point paying for a
            // sidecar materialisation (a real OS page reservation) to
            // go looking for a free slot the budget will reject
            // regardless. See `large_cache_deposit_budget_infeasible`'s
            // doc for the exact rationale and its scope (this is a
            // single-deposit-vs-budget check, not a full feasibility
            // predictor for the eviction loop below).
            self.large_cache_note_free(usable_size);
            let mut admitted: Option<usize> = None;
            // `large-region`: while regions serve `Auto`, smaller spans leave.
            #[cfg(feature = "large-region")]
            let replaced = self.region_refuses_cache(usable_size);
            #[cfg(not(feature = "large-region"))]
            let replaced = false;
            if stale.large_align < os::SEGMENT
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
                    // Either no free slot, or budget would overflow → evict
                    // the oldest entry and retry. If the cache is already
                    // empty there is nothing more we can do.
                    if !self.evict_oldest_noting_gone() {
                        break;
                    }
                }
            }

            if admitted.is_none() && !replaced && stale.large_align < os::SEGMENT {
                self.large_cache_note_gone(usable_size); // J14: refused under pressure
            }
            if let Some(slot_idx) = admitted {
                // With the default `decommit_cached_payload = false` the
                // payload pages stay COMMITTED in the cache (no decommit on
                // deposit). When the resolved flag is ON and the platform
                // query `Reservation::decommit_reclaims_and_zeroes()` is
                // true, the payload range is decommitted below, after the
                // table unregister and lifecycle transition and before slot
                // publication: Linux re-faults zero pages lazily on a hit,
                // Windows recommits the payload range on a hit (falling back
                // to a fresh mapping if the OS refuses); Darwin/BSD/interpreter/mock
                // are no-ops.
                //
                // NULL the table slot WITHOUT releasing the OS reservation.
                // The cached entry owns the reservation; AllocCore::drop
                // releases it explicitly from the large_cache array.
                // SAFETY: forwarded owner-exclusive live-segment/table contract (P2.1 facade).
                #[allow(unsafe_code)]
                unsafe {
                    self.table.unregister(base)
                };
                // Zero the magic: the atomic store updates owner-side
                // cached-header state. Foreign frees resolve route
                // descriptors and sidecars, not reservation headers.
                //
                // UBFIX-6 (M-2, docs/reviews/2026-07-10-ub-audit-final-
                // synthesis.md): this used to be `hdr_zero = stale;
                // hdr_zero.magic = 0; Node::write_struct(base, hdr_zero)`
                // — a non-atomic FULL-STRUCT write that raced with
                // the remote defensive field reads that existed when
                // this fix landed (`magic_at`/`kind_at`/
                // `large_size_at`/`span_usable_at`; `magic_at` has
                // since been removed and the foreign path now resolves
                // addresses through the route directory — those reads
                // could observe a live header concurrently with this owner
                // write under a stale/duplicate remote free — misuse of
                // the `GlobalAlloc` contract the defensive reads exist to
                // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the mapping stays live through this read (`SegmentHeader::read_at` # Safety).
                // survive without UB). `stale` is a fresh `unsafe { crate::alloc_core::segment_header::SegmentHeader::read_at(base) }`
                // taken just above, so every OTHER field of `hdr_zero`
                // is byte-identical to what is already in memory — the
                // full-struct write's only REAL effect was zeroing
                // `magic`. Restoring this file's own §11 discipline
                // ("remote-readable field ⇒ atomic single-word access",
                // the same pattern `SegmentMeta::owner_state_atomic`
                // already uses for cross-thread owner-state reads): write only the
                // `magic` field, through an `&AtomicU32` view at its
                // `offset_of!` offset, so a concurrent remote
                // `kind_at`/`large_size_at`/`span_usable_at`
                // read never races a torn/non-atomic store — those other
                // three fields are untouched here, so no write to them is
                // needed at all.
                let magic_off =
                    core::mem::offset_of!(crate::alloc_core::segment_header::SegmentHeader, magic);
                Node::atomic_u32_at(base, magic_off)
                    .store(0, core::sync::atomic::Ordering::Release);
                if !state.cache_consumed(generation) {
                    fatal(b"mem_impl: consumed cache transition failed\n");
                }
                // P619: payload decommit while keeping the slot (the platform
                // gate and the bench-internals counter live in the helper).
                if self.decay_config.decommit_cached_payload {
                    crate::alloc_core::alloc_core::decommit_cached_large_payload(
                        stale.reservation,
                        base.addr() - stale.reservation.addr(),
                        stale.payload_offset,
                        usable_size,
                    );
                }
                // Deposit into cache and update the byte-budget counter.
                let seq = self.large_cache_seq;
                self.large_cache_seq = self.large_cache_seq.wrapping_add(1);
                self.large_cache_slot_set(
                    slot_idx,
                    CachedLarge {
                        base: NonNull::new(base)
                            .unwrap_or_else(|| fatal(b"mem_impl: cached base null\n")),
                        reservation_back: base.addr() - stale.reservation.addr(),
                        reservation_len: stale.reservation_len,
                        usable_size,
                        reserved_capacity,
                        seq,
                        // Task #427 (P481, Handle B): dense-prefix history.
                        #[cfg(feature = "large-dense-levers")]
                        payload_prefix: stale.large_size as u64,
                    },
                );
                self.large_cache_used_bytes += usable_size;
                return;
            }
            // Not admitted (no free slot after eviction, or budget too small):
            // release the OS reservation EAGERLY right now rather than
            // deferring to `AllocCore::drop` (task #125 / same leak
            // class as A1/#114). In the Phase 12.5 shard model, the
            // per-thread `AllocCore` living in a registry slot is
            // effectively never dropped mid-process (the slot is
            // recycled between threads, but the `AllocCore` itself
            // persists) — "defer release to Drop" is therefore a
            // PERMANENT leak of both the OS reservation and the
            // `SegmentTable` slot on the own-thread admission-reject
            // path, eventually exhausting `MAX_SEGMENTS` and forcing
            // `alloc_large` to return null. `unregister` FIRST (frees
            // the slot for reuse; mirrors `reclaim_large_segment`'s
            // ordering), THEN release — Drop's `table.bases()` walk
            // will no longer see `base`, so there is no double-free.
            // SAFETY: forwarded owner-exclusive live-segment/table contract (P2.1 facade).
            #[allow(unsafe_code)]
            unsafe {
                self.table.unregister(base)
            };
            if !state.release_consumed(generation) {
                fatal(b"mem_impl: consumed release failed\n");
            }
            release_large_mapping(stale.thp_charge, stale.reservation, stale.reservation_len);
        }
        #[cfg(not(feature = "alloc-decommit"))]
        {
            // No large-cache at all: every own-thread large free must
            // release eagerly for the same reason as the
            // admission-reject branch above (task #125) — deferring
            // to `Drop` leaks the reservation AND the `SegmentTable`
            // slot for the remaining process lifetime.
            // SAFETY: base is the live, owner-exclusive Large segment being released
            // through the terminal funnel; the caller proved it in this branch.
            #[allow(unsafe_code)]
            unsafe {
                self.table.unregister(base)
            };
            if !state.release_consumed(generation) {
                fatal(b"mem_impl: consumed release failed\n");
            }
            release_large_mapping(stale.thp_charge, stale.reservation, stale.reservation_len);
        }
    }
}
