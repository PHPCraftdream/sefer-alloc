//! `internals`-gated segment-table/registry introspection of [`AllocCore`] —
//! node-id/page-map probes, table counts, hash-diagnostic delegations, and
//! the teardown test seams (`dbg_unregister`/`dbg_recycle`); also home to the
//! P496 read-only route probes under their own exact predicate (mechanical
//! split of the former flat `alloc_core_core_diag.rs`; pure code movement,
//! no behavior changed).

use crate::alloc_core::alloc_core::AllocCore;
#[cfg(feature = "internals")]
use crate::alloc_core::os;
#[cfg(all(feature = "internals", feature = "page-map-diag"))]
use crate::alloc_core::segment_header::SegmentKind;
#[cfg(any(feature = "numa-aware", feature = "page-map-diag"))]
#[cfg(feature = "page-map-diag")]
#[allow(unused_imports)] // P2.1: kept for cfg combinations where the consumer is compiled out
use crate::alloc_core::segment_header::SegmentMeta;
#[cfg(feature = "internals")]
use sefer_segment::segment::segment_header::SegmentHeader;

/// Sol-F1 (task #563): `internals`-gated — every other `dbg_*` diagnostic
/// hook in this file. See this file's module doc for the full rationale.
#[cfg(feature = "internals")]
impl AllocCore {
    /// TEST-ONLY (Phase B/C): the NUMA `node_id` stored in `ptr`'s segment
    /// header, or `None` if `ptr` is foreign. Returns `u32::MAX` (`NO_NODE_RAW`)
    /// for a segment that was not bound to a specific NUMA node (e.g. on a
    /// non-NUMA platform, or when `numa-aware` is off). The field is present in
    /// EVERY build's layout (layout-stable across feature configs); this accessor
    /// is only compiled under `numa-aware` because the test that reads it is also
    /// gated on that feature.
    ///
    /// R2-05 (independent src review round 2, task #2007): reads through the
    /// table's own STORED (canonical) pointer, not `ptr`'s caller-derived
    /// address — see `SegmentTable::canonical_base_of`'s doc.
    #[doc(hidden)]
    #[cfg(feature = "numa-aware")]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub fn dbg_node_id_for(&self, ptr: *mut u8) -> Option<u32> {
        let candidate = os::segment_base_of_ptr(ptr);
        let base = self.table.canonical_base_of(candidate)?;
        // SAFETY: `base` is a canonical registered root obtained under the allocator's table/route ownership protocol; the caller keeps the mapping live for every use of the returned metadata view (`SegmentMeta::new` # Safety).
        Some(unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) }.node_id_of())
    }

    /// TEST-ONLY (Phase 13.3): reveal the size class `page_map` would assign
    /// to `ptr`'s page, so the counterfactual test for "own-thread dealloc
    /// derives the class from `Layout`, not `page_map`" can prove it is
    /// non-vacuous. Returns `None` if `ptr` is foreign, the segment is not
    /// small/primordial, or the page is uncarved. `page_map` class derivation
    /// remains a pure read so the test can prove the Layout and page-map
    /// classes genuinely differ on a mixed-class page.
    /// `#[doc(hidden)] pub` per the established test-only surface.
    ///
    /// R12-11 (task #262): gated behind `page-map-diag` — this is the ONLY
    /// reader of `PageMap::class_of` in the whole codebase, and `PageMap` is
    /// only maintained (written) under that same feature. See
    /// `PageMap`'s struct doc / the feature's `Cargo.toml` doc.
    ///
    /// R2-05 (independent src review round 2, task #2007): reads through the
    /// table's own STORED (canonical) pointer, not `ptr`'s caller-derived
    /// address — see `SegmentTable::canonical_base_of`'s doc. The
    /// `page_idx` computation below still legitimately uses the caller's
    /// `ptr` (only for arithmetic against the two addresses — not a
    /// dereference), matching `base`'s address since both denote the same
    /// segment.
    #[doc(hidden)]
    #[cfg(feature = "page-map-diag")]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub fn dbg_page_map_class_for(&self, ptr: *mut u8) -> Option<usize> {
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
        let meta = unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) };
        let page_idx = (ptr as usize - base as usize) / crate::alloc_core::os::PAGE;
        meta.page_map().class_of(page_idx)
    }

    /// TEST-ONLY (Phase 13.3): the size class the own-thread `dealloc` SHOULD
    /// derive from `layout` (i.e. what `Self::classify` resolves to). Returns
    /// `None` for a Large layout. Exposed so the counterfactual test can
    /// compare the Layout-derived class against the `page_map`-derived class
    /// on a mixed-class page and prove the two genuinely differ (otherwise
    /// the test would be vacuous).
    /// TEST-ONLY (task #135): the segment table's high-water slot count (see
    /// `SegmentTable::count`). Used by `tests/segment_table_o1.rs` to verify
    /// the O(1) free-list actually recycles vacated indices instead of
    /// letting the high-water mark grow unbounded.
    #[doc(hidden)]
    pub fn dbg_table_count(&self) -> u32 {
        self.table.count()
    }

    /// Cold independent slot census plus exact-index agreement.
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    pub fn dbg_active_kind_census(&self) -> (usize, usize, bool) {
        self.table.active_kind_census()
    }

    /// Counts attempted hot Large route-slot probes before `base_at`.
    #[doc(hidden)]
    #[cfg(all(feature = "bench-internals", feature = "alloc-xthread"))]
    pub fn dbg_large_sidecar_slot_inspections() -> u64 {
        crate::alloc_core::alloc_core::sidecar_drain::LARGE_SIDECAR_SLOT_INSPECTIONS
            .load(core::sync::atomic::Ordering::Relaxed)
    }

    /// TEST-ONLY (task #135): public wrapper over `AllocCore::contains_base`
    /// for integration tests (which cannot see the `pub(crate)` version, nor
    /// the `pub(crate)` `os::segment_base_of_ptr` needed to derive a segment
    /// base from an arbitrary in-segment pointer). Takes any pointer
    /// previously returned by `alloc`/`alloc_large` (not necessarily the
    /// segment base itself) and derives the base internally, matching the
    /// convention of the other `dbg_*_for` accessors in this file.
    #[doc(hidden)]
    pub fn dbg_contains_base(&self, ptr: *mut u8) -> bool {
        self.table
            .canonical_base_of(os::segment_base_of_ptr(ptr))
            .is_some()
    }

    /// R23-6 (task #375) DIAGNOSTIC ONLY: process-wide high-water mark of
    /// hash-slot probe steps any SINGLE `SegmentTable::hash_remove` call has
    /// taken since the last [`AllocCore::dbg_reset_hash_remove_max_scan_steps`]
    /// — see
    /// `segment_table::HASH_REMOVE_MAX_SCAN_STEPS`
    /// for the full rationale. Deterministic replacement for the wall-clock
    /// "no single dealloc is a dramatic outlier" check in
    /// `tests/regression_segment_table_tombstone_rebuild.rs`. Reads 0 unless
    /// `alloc-stats` is on.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_hash_remove_max_scan_steps() -> u64 {
        crate::alloc_core::segment_table::HASH_REMOVE_MAX_SCAN_STEPS
            .load(core::sync::atomic::Ordering::Relaxed)
    }

    /// R23-6 (task #375): reset the high-water mark read by
    /// [`AllocCore::dbg_hash_remove_max_scan_steps`] to 0. Test hook only —
    /// lets a measurement window (e.g. one wave of a threshold-boundary test)
    /// start clean instead of accumulating across the whole process.
    #[doc(hidden)]
    pub fn dbg_reset_hash_remove_max_scan_steps() {
        // Same operation as the crate's `reset_hash_remove_max_scan_steps`
        // (which is not reexported): reset the shared high-water atomic.
        crate::alloc_core::segment_table::HASH_REMOVE_MAX_SCAN_STEPS
            .store(0, core::sync::atomic::Ordering::Relaxed);
    }

    /// oxx R2-06 (independent src review round 2): relaxed snapshot of
    /// [`SEGMENT_RECYCLE_UNVERIFIED_BASE_TOTAL`](
    ///     sefer_segment::segment::segment_table::SEGMENT_RECYCLE_UNVERIFIED_BASE_TOTAL)
    /// — see that static's doc comment for the full rationale. Always
    /// compiled; stays at 0 unless `SegmentTable::recycle`'s not-a-member
    /// branch is ever actually taken (caller corruption / double-recycle,
    /// never a normal decommit → recycle call).
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_recycle_unverified_base_total() -> u64 {
        crate::alloc_core::segment_table::SEGMENT_RECYCLE_UNVERIFIED_BASE_TOTAL
            .load(core::sync::atomic::Ordering::Relaxed)
    }

    /// MEASUREMENT-ONLY (R23-3, task #372): thin delegation to
    /// `SegmentTable::dbg_hash_contains_only` — see that method's doc comment
    /// for why this exists (isolating Tier-2's cost deterministically,
    /// since the Tier-1 direct-mapped cache's hit/miss behaviour depends on
    /// OS-assigned segment addresses, not on anything a benchmark controls).
    /// Takes an already-computed segment BASE (unlike `dbg_contains_base`,
    /// which derives it from an arbitrary in-segment pointer) so
    /// `benches/perf_gate_iai.rs` can pair it with the SAME
    /// `dbg_segment_base_of_ptr`-derived base its other probe arms already
    /// use, keeping every probe arm's shape identical apart from which
    /// tier of `contains_base` each one measures.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_hash_contains_only(&self, base: *mut u8) -> bool {
        self.table.dbg_hash_contains_only(base)
    }

    /// TEST-ONLY (N9-v3): read-only — does the one-entry last-segment memo
    /// in `SegmentTable` currently hold `ptr`'s segment base? Address
    /// compare only, nothing is dereferenced. Pins WHICH site arms the memo
    /// (`tests/b4_micro_n9_memo_fill_policy.rs`). Requires `bench-internals`.
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_segment_memo_holds(&self, ptr: *mut u8) -> bool {
        self.table.memo_holds(os::segment_base_of_ptr(ptr))
    }

    /// MEASUREMENT-ONLY (R32-10, task #501, F2): process-wide count of
    /// mutable `SegmentTable::canonical_base_of_mut` lookups that HIT the
    /// Tier-1 direct-mapped `own_cache` (including `contains_base`) — see
    /// `CONTAINS_BASE_TIER1_HITS`'s
    /// own doc for the full rationale (the missing path-activation oracle
    /// `docs/perf/OPEN_ITEMS.md` item 1's own text left as an open clause).
    /// Reads 0 unless `bench-internals` is on.
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_contains_base_tier1_hits() -> u64 {
        crate::alloc_core::alloc_core::counters::CONTAINS_BASE_TIER1_HITS
            .load(core::sync::atomic::Ordering::Relaxed)
    }

    /// MEASUREMENT-ONLY (R32-10, task #501, F2): the Tier-2-fallback
    /// complement of [`AllocCore::dbg_contains_base_tier1_hits`] — see
    /// `CONTAINS_BASE_TIER1_MISSES`'s
    /// own doc. Reads 0 unless `bench-internals` is on.
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_contains_base_tier1_misses() -> u64 {
        crate::alloc_core::alloc_core::counters::CONTAINS_BASE_TIER1_MISSES
            .load(core::sync::atomic::Ordering::Relaxed)
    }

    /// MEASUREMENT-ONLY (WILD-2): process-wide count of own-thread small frees
    /// accepted by the lane's second chance (memo miss, exact-base `own_cache`
    /// hit). Reads 0 unless `bench-internals` is on.
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_lane_second_chance_hits() -> u64 {
        crate::alloc_core::alloc_core::counters::LANE_SECOND_CHANCE_HITS
            .load(core::sync::atomic::Ordering::Relaxed)
    }

    /// MEASUREMENT-ONLY (R32-10, task #501, F2): reset both
    /// `CONTAINS_BASE_TIER1_HITS`
    /// and
    /// `CONTAINS_BASE_TIER1_MISSES`
    /// to 0. Test/bench hook only — lets a measurement window start from a
    /// clean count instead of accumulating across the whole process
    /// lifetime, mirroring [`AllocCore::dbg_reset_hash_remove_max_scan_steps`]'s
    /// established reset-hook convention.
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    pub fn dbg_reset_contains_base_tier1_counters() {
        crate::alloc_core::alloc_core::counters::CONTAINS_BASE_TIER1_HITS
            .store(0, core::sync::atomic::Ordering::Relaxed);
        crate::alloc_core::alloc_core::counters::CONTAINS_BASE_TIER1_MISSES
            .store(0, core::sync::atomic::Ordering::Relaxed);
    }

    // --- B4-M (P1-2) bench-internals observer counters (S1 / X-null).
    // --- All process-wide, Relaxed, `bench-internals`-gated
    // --- (see each counter's doc in `alloc_core/counters.rs`).

    /// MEASUREMENT-ONLY (B4-M P1-2): magazine-refill events — see
    /// `counters::S1_REFILL_EVENTS`. Reads 0 unless `bench-internals` is on.
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_s1_refill_events() -> u64 {
        crate::alloc_core::alloc_core::counters::S1_REFILL_EVENTS
            .load(core::sync::atomic::Ordering::Relaxed)
    }

    /// MEASUREMENT-ONLY (B4-M P1-2): MAG state-byte writes by the substrate
    /// refill — see `counters::S1_MAG_BYTE_WRITES`. Reads 0 unless
    /// `bench-internals` is on.
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_s1_mag_byte_writes() -> u64 {
        crate::alloc_core::alloc_core::counters::S1_MAG_BYTE_WRITES
            .load(core::sync::atomic::Ordering::Relaxed)
    }

    /// MEASUREMENT-ONLY (B4-M P1-2): null frees stopped at
    /// `publish_foreign`'s tail guard — see `counters::XNULL_NULL_TAIL_GUARD`.
    /// Reads 0 unless `bench-internals` is on.
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_xnull_null_tail_guard() -> u64 {
        crate::alloc_core::alloc_core::counters::XNULL_NULL_TAIL_GUARD
            .load(core::sync::atomic::Ordering::Relaxed)
    }

    // --- Task #362: per-thread canonical/bank lookup diagnostic observers
    // --- (delegations to `sefer_segment::support::counters_impl::lookup_diag`;
    // --- pure `Cell` thread-local state, no atomics, no unsafe, no allocator
    // --- metadata writes; every bump is a no-op unless the diagnostic has
    // --- been enabled on the current thread).

    /// MEASUREMENT-ONLY (task #362): activate the per-thread canonical/bank
    /// lookup diagnostic for the CURRENT thread. Read the snapshot only
    /// AFTER the measured region is stopped.
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    pub fn dbg_lookup_diag_enable() {
        sefer_segment::support::counters_impl::lookup_diag::enable();
    }

    /// MEASUREMENT-ONLY (task #362): deactivate the per-thread diagnostic
    /// (counters are kept; see [`Self::dbg_lookup_diag_reset`]).
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    pub fn dbg_lookup_diag_disable() {
        sefer_segment::support::counters_impl::lookup_diag::disable();
    }

    /// MEASUREMENT-ONLY (task #362): whether the diagnostic is active on the
    /// current thread.
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_lookup_diag_active() -> bool {
        sefer_segment::support::counters_impl::lookup_diag::active()
    }

    /// MEASUREMENT-ONLY (task #362): zero the current thread's diagnostic
    /// counters (activation state unchanged).
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    pub fn dbg_lookup_diag_reset() {
        sefer_segment::support::counters_impl::lookup_diag::reset();
    }

    /// MEASUREMENT-ONLY (task #362): read the current thread's diagnostic
    /// counters without clearing them.
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_lookup_diag_snapshot(
    ) -> sefer_segment::support::counters_impl::lookup_diag::LookupDiagSnapshot {
        sefer_segment::support::counters_impl::lookup_diag::snapshot()
    }

    /// MEASUREMENT-ONLY (task #362): read-and-clear the current thread's
    /// diagnostic counters (starts the next measurement window from zero).
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_lookup_diag_take(
    ) -> sefer_segment::support::counters_impl::lookup_diag::LookupDiagSnapshot {
        sefer_segment::support::counters_impl::lookup_diag::take()
    }

    // --- Task #362: FLUSH-specific per-thread lookup window (delegations
    // --- to `sefer_segment::support::counters_impl::flush_lookup_diag`).
    // --- Same conventions as the mechanism-wide accessors above, but the
    // --- counters cover ONLY the magazine flush candidate lookup call site
    // --- (`with_flush_lookup` window); a window records nothing unless the
    // --- per-thread mechanism diagnostic has been activated. Reset for each
    // --- scenario BEFORE the timer, take AFTER it stops.

    /// MEASUREMENT-ONLY (task #362): zero the current thread's
    /// flush-scoped lookup counters (call together with
    /// [`Self::dbg_lookup_diag_reset`] before the measured region).
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    pub fn dbg_flush_lookup_reset() {
        sefer_segment::support::counters_impl::flush_lookup_diag::reset();
    }

    /// MEASUREMENT-ONLY (task #362): read the current thread's flush-scoped
    /// lookup counters without clearing them.
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_flush_lookup_snapshot(
    ) -> sefer_segment::support::counters_impl::flush_lookup_diag::FlushLookupDiagSnapshot {
        sefer_segment::support::counters_impl::flush_lookup_diag::snapshot()
    }

    /// MEASUREMENT-ONLY (task #362): read-and-clear the current thread's
    /// flush-scoped lookup counters (call only after the measured region is
    /// stopped).
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_flush_lookup_take(
    ) -> sefer_segment::support::counters_impl::flush_lookup_diag::FlushLookupDiagSnapshot {
        sefer_segment::support::counters_impl::flush_lookup_diag::take()
    }

    // --- P611 C1: `flush-mix` overflow-flush diagnostic counters
    // --- (delegations to
    // --- `sefer_segment::support::counters_impl::flush_mix_diag`).
    // --- Reset BEFORE the measured window, take AFTER it stops.

    /// MEASUREMENT-ONLY (P611 C1): zero the current thread's `flush-mix`
    /// overflow-flush counters.
    #[doc(hidden)]
    #[cfg(all(feature = "flush-mix", feature = "bench-internals"))]
    pub fn dbg_flush_mix_reset() {
        sefer_segment::support::counters_impl::flush_mix_diag::reset();
    }

    /// MEASUREMENT-ONLY (P611 C1): read the current thread's `flush-mix`
    /// overflow-flush counters without clearing them.
    #[doc(hidden)]
    #[cfg(all(feature = "flush-mix", feature = "bench-internals"))]
    #[must_use]
    pub fn dbg_flush_mix_snapshot(
    ) -> sefer_segment::support::counters_impl::flush_mix_diag::FlushMixDiagSnapshot {
        sefer_segment::support::counters_impl::flush_mix_diag::snapshot()
    }

    /// MEASUREMENT-ONLY (P611 C1): read-and-clear the current thread's
    /// `flush-mix` overflow-flush counters.
    #[doc(hidden)]
    #[cfg(all(feature = "flush-mix", feature = "bench-internals"))]
    #[must_use]
    pub fn dbg_flush_mix_take(
    ) -> sefer_segment::support::counters_impl::flush_mix_diag::FlushMixDiagSnapshot {
        sefer_segment::support::counters_impl::flush_mix_diag::take()
    }

    /// MEASUREMENT-ONLY (task #362): B4 U31 class-cursor DISCOVERY scan
    /// activation count — see `counters::B4_U31_DISCOVERY_SCANS`. Reads 0
    /// unless `bench-internals` is on. Exposed so the g1 wild judge can
    /// report discovery activation per run without any new increment site.
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_b4_u31_discovery_scans() -> u64 {
        crate::alloc_core::B4_U31_DISCOVERY_SCANS.load(core::sync::atomic::Ordering::Relaxed)
    }

    /// TEST-ONLY (task #135): read the stamped `segment_id` field of `ptr`'s
    /// segment (field-specific read, mirrors what
    /// `SegmentTable::unregister`/`recycle` now use internally for their O(1)
    /// slot lookup).
    ///
    /// R2-05 (independent src review round 2, task #2007): the guard below
    /// now returns (not just checks) the table's own STORED (canonical)
    /// pointer, and the header read goes through THAT pointer, not `ptr`'s
    /// caller-derived address — see `SegmentTable::canonical_base_of`'s doc.
    #[doc(hidden)]
    pub fn dbg_segment_id_of(&self, ptr: *mut u8) -> u32 {
        let candidate = os::segment_base_of_ptr(ptr);
        // R2-3: release-surviving membership guard (replaces a debug-only
        // debug_assert! that compiled out in release, leaving the raw header
        // read unguarded). This module carries no #![allow(unsafe_code)] of
        // its own (deny(unsafe_code)-clean; the crate's forbid(unsafe_code)
        // does not apply here since this file only exists under `alloc-core`
        // — see src/lib.rs, oxx R2-07), so the heap_registry-style
        // `unsafe fn` discipline does not apply — a real runtime guard is
        // the soundness fix here.
        let base = self
            .table
            .canonical_base_of(candidate)
            .expect("dbg_segment_id_of: ptr's segment is not owned by this AllocCore");
        #[allow(unsafe_code)] // R25-1: scoped unsafe block behind the R2-3 runtime guard.
        {
            // SAFETY: `base` is the aligned base of a live segment owned by
            // this `AllocCore` (the `canonical_base_of` membership guard
            // above) with an initialized header; the read follows the
            // write-once `segment_id` field discipline.
            unsafe { SegmentHeader::segment_id_at(base) }
        }
    }

    /// TEST-ONLY (task #135): overwrite the stamped `segment_id` field of
    /// `ptr`'s segment (field-specific write). Used to construct the
    /// corrupted-id scenario exercised by
    /// `unregister_defends_against_mismatched_segment_id`.
    ///
    /// # Safety
    ///
    /// The stamped `segment_id` is load-bearing allocator metadata:
    /// `SegmentTable`'s O(1) slot lookup indexes `slots[segment_id]` with it
    /// (`unregister` / `recycle` / the hash/own-cache probes behind
    /// `contains_base`), so an `id` inconsistent with the segment's true slot
    /// can make a later lookup land on the WRONG slot — corrupting the O(1)
    /// lookup for BOTH the stamped segment and the segment whose id was
    /// borrowed. This has the same raw-metadata safety boundary as
    /// [`dbg_unregister`](Self::dbg_unregister) and
    /// [`dbg_recycle`](Self::dbg_recycle), the unsafe teardown hooks below:
    /// `#[doc(hidden)]` only hides from generated docs, it does NOT
    /// restrict Rust reachability, so a fully-safe call could overwrite the
    /// field with an arbitrary value (round5 `code_quality_review` R6-CQ-2,
    /// CRITICAL). The `contains_base_ro` assert below only proves the segment
    /// BELONGS to this `AllocCore`; it does NOT preserve the field's invariant.
    ///
    /// The caller must hold exclusive access to the segment header.
    /// The caller must also guarantee that, between this stamp and the field being
    /// restored to the segment's true `segment_id`, NO safe
    /// `alloc` / `dealloc` / `realloc` / `Drop` call routes the segment on the
    /// stamped value — i.e. one of:
    ///
    /// - the stamped `id` is restored to the segment's true value (captured
    ///   beforehand via [`dbg_segment_id_of`](Self::dbg_segment_id_of)) before
    ///   any further allocator operation touches the segment; OR
    /// - the segment is consumed ONLY by a `#[doc(hidden)]` test-only teardown
    ///   seam ([`dbg_unregister`](Self::dbg_unregister) /
    ///   [`dbg_recycle`](Self::dbg_recycle)) whose `slots[id] == base`
    ///   defensive guard rejects the corrupted id as a no-op / defensive tail
    ///   and does NOT route on the stamped field being correct.
    #[doc(hidden)]
    #[allow(unsafe_code)] // R6-CQ-2: `unsafe fn` boundary (raw metadata write).
    pub unsafe fn dbg_stamp_segment_id(&self, ptr: *mut u8, id: u32) {
        let base = self
            .table
            .canonical_base_of(os::segment_base_of_ptr(ptr))
            .expect("dbg_stamp_segment_id: pointer names an owned segment");
        // SAFETY: `base` is the aligned base of a live owned segment with an
        // initialized header; the test-only stamp contract (see `# Safety`)
        // governs the field's temporary corruption window.
        unsafe { SegmentHeader::set_segment_id_at(base, id) };
    }

    /// TEST-ONLY (task #135): directly invoke `SegmentTable::unregister` for
    /// `ptr`'s segment, for a public integration test (which cannot call the
    /// `pub(crate)` version). Exercises the O(1) `segment_id`-indexed lookup
    /// and its defensive `slots[id] == base` guard in isolation from any
    /// surrounding dealloc bookkeeping (the caller is responsible for
    /// whatever cleanup the test scenario needs afterwards).
    ///
    /// # Safety
    ///
    /// `ptr` MUST be a valid, live allocation pointer whose segment is owned by
    /// this `AllocCore`; the segment must remain mapped and exclusively owned
    /// during this call. The hook resolves the table's canonical root before
    /// mutation, but address membership does not establish typed validity.
    /// `unregister` copies a typed `SegmentHeader`: every value-bearing field
    /// must be valid, and `kind` must be restored to the segment's true
    /// discriminant before calling, including after `dbg_stamp_kind_byte`.
    /// A deliberately mismatched numeric `segment_id` is permitted for the
    /// defensive-lookup test; it does not permit an invalid enum byte.
    /// The caller remains responsible for cleanup after unregistering.
    #[doc(hidden)]
    #[cfg_attr(
        not(any(feature = "alloc-decommit", feature = "alloc-xthread")),
        allow(dead_code)
    )]
    #[allow(unsafe_code)] // task #101 / R4-MS-3: `unsafe fn` boundary.
    pub unsafe fn dbg_unregister(&mut self, ptr: *mut u8) {
        if let Some(base) = self.table.canonical_base_of(os::segment_base_of_ptr(ptr)) {
            self.table.unregister(base);
        }
    }

    /// TEST-ONLY (L-3, UBFIX-11): directly invoke `SegmentTable::recycle` for
    /// `ptr`'s segment, for a public integration test (which cannot call the
    /// `pub(crate)` version). Exercises the O(1) `segment_id`-indexed slot
    /// lookup AND its defensive mismatch tail (`slots[id] != base` /
    /// `id >= count`) in isolation — mirrors `dbg_unregister`'s role for
    /// `SegmentTable::unregister`. The caller is responsible for constructing
    /// whatever corrupted-`segment_id` scenario the test needs beforehand
    /// (e.g. via `dbg_stamp_segment_id`) and for any cleanup afterwards.
    ///
    /// # Safety
    ///
    /// After this call returns, `ptr`'s segment's OS reservation has been
    /// released (defensive tail) or released-and-slot-NULLed (main path) —
    /// either way the caller MUST NOT dereference `ptr`/`base` afterwards.
    ///
    /// `ptr` MUST be a valid, live allocation pointer whose segment is owned by
    /// this `AllocCore`; the segment must remain mapped and exclusively owned
    /// until release. The hook resolves the table's canonical root before
    /// release, but address membership does not establish typed validity.
    /// `recycle` copies a typed `SegmentHeader`: every value-bearing field
    /// must be valid, and `kind` must be restored to the segment's true
    /// discriminant before calling, including after `dbg_stamp_kind_byte`.
    /// A deliberately mismatched numeric `segment_id` is permitted for the
    /// defensive-lookup test; it does not permit an invalid enum byte. The
    /// reservation pointer/length must still describe the owned OS reservation
    /// to be released, with no outstanding accesses when release occurs.
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    #[allow(unsafe_code)] // task #101 / R4-MS-3: `unsafe fn` boundary.
    pub unsafe fn dbg_recycle(&mut self, ptr: *mut u8) {
        let Some(base) = self.table.canonical_base_of(os::segment_base_of_ptr(ptr)) else {
            return;
        };
        // R7-A2: clear directory bits before the slot is recycled.
        #[cfg(feature = "alloc-segment-directory")]
        {
            // SAFETY: `base` is the aligned base of a live owned segment
            // with an initialized header (table member pre-recycle).
            let slot_idx = unsafe { SegmentHeader::segment_id_at(base) } as usize;
            self.clear_segment_directory(slot_idx);
        }
        // B4 §11: the slot is about to be recycled — drop any class cursor
        // naming it (a released segment must never stay a discovery hint).
        // SAFETY: `base` is the aligned base of a live owned segment with an
        // initialized header (table member pre-recycle).
        let cursor_slot = unsafe { SegmentHeader::segment_id_at(base) } as usize;
        self.invalidate_class_cursor_for_slot(cursor_slot);
        self.table.recycle(base);
    }

    /// R12-14 (task #265) TEST-ONLY: the process-wide cap on simultaneously
    /// live segments (`segment_table::MAX_SEGMENTS`). Lets a multi-workload
    /// test (e.g. a fixed allocation count fanned out across several NUMA
    /// nodes) size itself so the TOTAL segment demand it generates stays
    /// within capacity, instead of hardcoding a per-node allocation count
    /// that was only ever measured safe under one feature combination — a
    /// class whose per-segment block density varies sharply across the
    /// feature matrix (e.g. `SegmentLayout::SMALL_MAX`, which is one block
    /// per segment under `medium-classes-wide` vs. ~16 under `production`)
    /// can silently overflow this cap when the same literal count is reused
    /// under a denser feature combination it was never tuned for.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_max_segments() -> usize {
        crate::alloc_core::segment_table::MAX_SEGMENTS
    }
}

/// P496 (task #436): PURE read-only route-outcome probes for the
/// `bench-internals` own-heap observer (`HeapCore::dbg_p496_route_probe`).
/// Both delegate to the segment table's counter-free exact-base reads; no
/// memo/cache/bank write and no diagnostic counter traffic.
#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    not(feature = "hardened")
))]
impl AllocCore {
    /// Exact-base `own_cache` slot hit: `cached key == key` AND
    /// `cached root address == key`.
    #[doc(hidden)]
    #[inline(always)]
    pub fn tier1_own_cache_exact(&self, key: usize) -> bool {
        self.table.own_cache_exact_read(key)
    }

    /// Exact-base bank slot hit: `stored == !key` AND `root address == key`.
    #[doc(hidden)]
    #[inline(always)]
    pub fn tier1_bank_exact(&self, key: usize) -> bool {
        self.table.bank_exact_read(key)
    }
}
