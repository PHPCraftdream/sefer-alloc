use sefer_registry::registry;

use crate::global::tls_heap::current_for_trim;
#[cfg(all(feature = "bench-internals", feature = "internals"))]
use crate::global::tls_heap::CurrentHeap;
use crate::global::AllocStats;

use super::core::cache_hit_totals;
use super::SeferAlloc;

#[cfg(all(
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "internals"
))]
/// P381 passive runtime snapshot of the calling thread's own heap's
/// large-cache configuration and gauges.
///
/// This is diagnostic readback, not a configuration input. `saved_budget` is
/// the byte budget the heap RESOLVED to (its own `large-cache-extended`
/// default of 256 MiB when the caller did not set one);
/// `effective_budget` is the budget a Large deposit is checked against
/// RIGHT NOW — under `large-cache-adaptive` production builds a
/// caller-unset budget resolves to `Some(256 MiB)` saved but `None`
/// effective (the adaptive policy owns admission), so the two fields are
/// reported SEPARATELY and must be asserted individually; never collapse
/// them into a single "resolved" value.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct LargeCacheRuntimeConfig {
    /// Saved (resolved) byte budget; `None` means unbounded.
    pub saved_budget: Option<usize>,
    /// Byte budget a Large deposit is checked against right now; `None`
    /// means the adaptive policy owns admission (caller-unset budget).
    pub effective_budget: Option<usize>,
    /// Minimum retained capacity, in bytes, preserved by decay.
    pub headroom_bytes: usize,
    /// Fraction of retained cache capacity removed per decay step, in basis
    /// points.
    pub decay_rate_bp: u32,
    /// Idle interval between decay steps, in milliseconds.
    pub decay_interval_ms: u64,
    /// Fixed allocation reuse factor used by the large cache.
    pub reuse_factor: usize,
    /// Currently active EXTENSION slots (`None` when the extension sidecar
    /// has not materialised or the `large-cache-adaptive` feature is off).
    pub active_slots: Option<usize>,
    /// Combined base+extension addressable slot count (8 before extension
    /// materialisation, 40 once it has).
    pub total_slots: usize,
    /// Running used-bytes sum across the cache slots (gauge, not a counter).
    pub cached_used: usize,
    /// P619: resolved `decommit_cached_payload` flag for this heap.
    pub decommit_cached_payload: bool,
}

#[cfg(all(feature = "internals", feature = "bench-internals"))]
impl SeferAlloc {
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_fallback_lock_spin_transition(spins: u32) -> (u32, bool) {
        crate::global::fallback::dbg_fallback_lock_spin_transition(spins)
    }

    /// Process-wide count of Small payload-decommit wrapper calls on the retain
    /// path immediately before `os::decommit_pages`; not confirmed OS syscalls.
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_small_payload_decommit_count() -> u64 {
        registry::HeapCore::dbg_small_payload_decommit_count()
    }

    /// Process-wide count of Large payload-decommit wrapper calls at the
    /// Large-cache deposit sites immediately before `os::decommit_pages`;
    /// not confirmed OS syscalls.
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_large_payload_decommit_count() -> u64 {
        registry::HeapCore::dbg_large_payload_decommit_count()
    }

    /// B4 collapse diagnosis (docs/perf/B4_MT_COLLAPSE_DIAGNOSIS): snapshot of
    /// the slow-path observers added for this investigation. Order is
    /// positional and pinned by the probe; see the B4_* statics in
    /// `alloc_core::alloc_core::counters`.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_b4_collapse_counters() -> [u64; 7] {
        use crate::alloc_core::{
            B4_DIRECTORY_LOOKUPS, B4_FIND_SEGMENT_CALLS, B4_FOREIGN_PUBLISH_OK, B4_SCAN_CALLS,
            B4_SCAN_WORDS, B4_SHARD_LOCK_SPINS, B4_SHARD_LOCK_YIELDS,
        };
        use core::sync::atomic::Ordering;
        [
            B4_FIND_SEGMENT_CALLS.load(Ordering::Relaxed),
            B4_SCAN_CALLS.load(Ordering::Relaxed),
            B4_SCAN_WORDS.load(Ordering::Relaxed),
            B4_FOREIGN_PUBLISH_OK.load(Ordering::Relaxed),
            B4_DIRECTORY_LOOKUPS.load(Ordering::Relaxed),
            B4_SHARD_LOCK_SPINS.load(Ordering::Relaxed),
            B4_SHARD_LOCK_YIELDS.load(Ordering::Relaxed),
        ]
    }

    /// B4 U31 trigger observer (OPEN_ITEMS item 90): [0] = routed Small
    /// scans past route validation, ALL sites (`B4_U31_SCAN_SEGMENTS`), [1] =
    /// of those, scans whose `Entry.refs` equaled the base value 1 — a
    /// SECONDARY slice snapshotting CURRENT holders (base), NOT evidence of
    /// "no pins published since the previous scan" (`publish_small` returns
    /// `refs` to base on release) (`B4_U31_SCAN_HOLDERS_BASE`), [2] =
    /// discovery scans whose ENTIRE routed segment scan found no nonzero
    /// pending word (fired from `U31NoPendingObserver`, NOT from
    /// `changed_classes == 0` — see `B4_U31_SCAN_NO_PENDING`), [3] =
    /// discovery scans (`drain_segment_sidecar`) — the exact same set as
    /// [2]; upper bound of the U31 skip benefit is [2]/[3]
    /// (`B4_U31_DISCOVERY_SCANS`). Diagnostic only (Relaxed).
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_b4_u31_scan_counters() -> [u64; 4] {
        use crate::alloc_core::{
            B4_U31_DISCOVERY_SCANS, B4_U31_SCAN_HOLDERS_BASE, B4_U31_SCAN_NO_PENDING,
            B4_U31_SCAN_SEGMENTS,
        };
        use core::sync::atomic::Ordering;
        [
            B4_U31_SCAN_SEGMENTS.load(Ordering::Relaxed),
            B4_U31_SCAN_HOLDERS_BASE.load(Ordering::Relaxed),
            B4_U31_SCAN_NO_PENDING.load(Ordering::Relaxed),
            B4_U31_DISCOVERY_SCANS.load(Ordering::Relaxed),
        ]
    }

    /// U31 activation oracle: routed linear scans whose sidecar drains were
    /// deferred by the owner's window (`B4_U31_DEFERRED_SCANS`). Diagnostic
    /// only (Relaxed).
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_b4_u31_deferred_scans() -> u64 {
        crate::alloc_core::B4_U31_DEFERRED_SCANS.load(core::sync::atomic::Ordering::Relaxed)
    }

    /// B4 §11 test-only: this thread's current heap's discovery-cursor slot
    /// for `class_idx` (`None` = no heap bound or no cursor recorded).
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_class_cursor_slot_for_current_thread(class_idx: usize) -> Option<usize> {
        if let Some(heap) = current_for_trim() {
            // SAFETY: `heap` is non-null and points to a live `HeapCore` in a
            // registry slot owned by THIS thread (same single-writer
            // invariant `alloc`/`dealloc` rely on) — `current_for_trim`
            // only returns `Some` for an already-bound own-thread slot.
            #[allow(unsafe_code)]
            unsafe {
                return (*heap).dbg_class_cursor_slot(class_idx);
            }
        }
        None
    }

    /// B4 §11: snapshot of the per-class discovery-cursor observers.
    /// Positional: [0] = cursor probes that served a block (hits), [1] =
    /// cursor probes that did not (misses; never a trusted negative).
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_b4_cursor_counters() -> [u64; 2] {
        use crate::alloc_core::{B4_CURSOR_HITS, B4_CURSOR_MISSES};
        use core::sync::atomic::Ordering;
        [
            B4_CURSOR_HITS.load(Ordering::Relaxed),
            B4_CURSOR_MISSES.load(Ordering::Relaxed),
        ]
    }

    /// Snapshot this owner's live allocation's original OS release token.
    ///
    /// # Safety
    /// `ptr` is the exact start of a live allocation in this thread's current
    /// heap. No conflicting owner borrow or segment retirement may occur.
    #[doc(hidden)]
    #[allow(unsafe_code)]
    pub unsafe fn dbg_current_reservation_for_test(
        &self,
        ptr: *mut u8,
    ) -> Option<(usize, usize, usize)> {
        use crate::global::tls_heap::{current_for_dealloc, CurrentHeapForDealloc};

        let CurrentHeapForDealloc::Own(heap) = current_for_dealloc() else {
            return None;
        };
        // SAFETY: `Own` identifies this thread's live heap; the caller
        // guarantees a live allocation with no conflicting borrow or retirement.
        unsafe { (*heap).dbg_reservation_for_test(ptr) }
    }

    /// M-C oracle (Ph4c, receipt open question M-C): process-wide
    /// `(full_ingress_drain_calls, ingress_records_consumed)` counters of the
    /// strict trim-path drain ([`crate::AllocCore::drain_sidecar_ingress`] — the
    /// `trim_for_recycle` / re-claim pass; the bounded worker step and the
    /// Large hot/rescue scans are NOT counted). `trim_for_recycle` performs
    /// EXACTLY ONE full drain pass per trim, so:
    /// - `drain_calls` delta = 1 across a single trim / re-claim — a mutant
    ///   consuming ingress twice in one trim yields 2, a suppressed trim
    ///   yields 0, both red under
    ///   `tests/r11_ph4c_ingress_consume_exactly_once_oracle.rs`;
    /// - `records_consumed` delta = the number of pending publications —
    ///   distinguishing "exactly one trim consumed exactly the pending set"
    ///   from "no trim ran" (delta 0, the idempotence blindness the receipt
    ///   documented).
    /// MEASUREMENT-ONLY: both counters are pure relaxed-atomic numeric
    /// observers under `bench-internals`; no production logic reads them.
    /// `#[doc(hidden)]` — not part of the public API (the established
    /// test-only export pattern documented in `src/lib.rs`).
    #[doc(hidden)]
    #[cfg(all(feature = "alloc-global", feature = "alloc-xthread"))]
    #[must_use]
    pub fn dbg_sidecar_ingress_stats(&self) -> (u64, u64) {
        use crate::alloc_core::{SIDECAR_INGRESS_DRAIN_CALLS, SIDECAR_INGRESS_RECORDS_CONSUMED};
        use core::sync::atomic::Ordering;
        (
            SIDECAR_INGRESS_DRAIN_CALLS.load(Ordering::Relaxed),
            SIDECAR_INGRESS_RECORDS_CONSUMED.load(Ordering::Relaxed),
        )
    }

    /// Ph4c mutant catcher #12: process-wide count of BOUNDED background
    /// maintenance ingress steps (`HeapCore::background_maintenance_step` —
    /// exactly one per maintained registry slot in
    /// [`crate::registry::HeapRegistry::maintenance_pass`]).
    ///
    /// Why a separate counter: the bounded step is cursor-idempotent, so
    /// `dbg_sidecar_ingress_stats` (which counts ONLY the full trim-path
    /// drain) cannot distinguish one ingress step from two on the maintenance
    /// path. This counter can: a mutant that calls
    /// `MaintenanceLease::with_core` twice per maintained slot doubles the
    /// delta and goes red under
    /// `tests/r11_ph4c_ingress_consume_exactly_once_oracle.rs`.
    /// MEASUREMENT-ONLY (pure relaxed atomic, `bench-internals`-gated);
    /// no production logic reads it. `#[doc(hidden)]` — not public API.
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-global",
        feature = "alloc-xthread",
        feature = "bench-internals"
    ))]
    #[must_use]
    pub fn dbg_background_ingress_step_calls(&self) -> u64 {
        crate::alloc_core::BACKGROUND_INGRESS_STEP_CALLS.load(core::sync::atomic::Ordering::Relaxed)
    }

    /// R1-01 (P1-box / item 164) test-only path-activation oracle: how many
    /// frees hit the `cnt == cap < TCACHE_CAP` branch of the small-free
    /// tcache route (the O(1) swap-top: magazine-top block flushed, current
    /// block parked in its slot). See `R1_01_CAP_ROUTE_FREES` in
    /// `registry::heap_core::diag::counters`. Process-global, monotone,
    /// measurement-only (relaxed); `#[doc(hidden)]` — not public API.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_r1_01_cap_route_frees() -> u64 {
        registry::heap_core::dbg_r1_01_cap_route_frees()
    }

    /// P422 (task #391) MEASUREMENT-ONLY passive read-back of the RESOLVED
    /// large-cache operating mode of the CALLING thread's own already-bound
    /// heap; `None` when the thread has no live heap. Fills the gap recorded
    /// in `examples/g1_wild_judge/idle_diag.rs`'s module docs: the passive
    /// [`LargeCacheRuntimeConfig`] carries budget/headroom/decay gauges but
    /// no mode field, so an idle-protocol run could previously verify the
    /// resolved `IdleRelease` mode only indirectly (through the release-cause
    /// oracle). `AllocCore::dbg_large_cache_mode` exists on the core but is
    /// not reachable from `SeferAlloc` without a heap pointer; this observer
    /// resolves through the SAME `current_for_trim` no-binding contract as
    /// [`Self::dbg_current_large_cache_runtime_config`] and returns the enum
    /// by value.
    ///
    /// PURE OBSERVER / reviewed-surface rationale (registered in
    /// `scripts/dbg-hook-reviewed-surface.mjs`'s `PURE_OBSERVERS`): identical
    /// shape to the sibling runtime-config observer — one transient shared
    /// read of the core through the pointer `current_for_trim` already
    /// returned, one read-only `&self` accessor, plain enum return, no
    /// pointer stored/bound/exposed, no mutation. Narrowly gated
    /// `alloc-decommit` + `internals` + `bench-internals` +
    /// `large-cache-idle-release` + `not(large-cache-adaptive)` +
    /// `not(numa-aware)`: it exists only for the idle-protocol read-back
    /// (outside that conjunction the resolved mode is always `Lazy` and the
    /// feature-off runtime surface stays untouched).
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "internals",
        feature = "bench-internals",
        feature = "large-cache-idle-release",
        not(feature = "large-cache-adaptive"),
        not(feature = "numa-aware")
    ))]
    #[must_use]
    // Resolved directly through the core crate (not `crate::LargeCacheMode`):
    // the root re-export in `lib.rs` is gated `alloc-core` + `alloc-decommit`,
    // but this observer's cfg (idle + non-adaptive) is a strict subset of
    // rows where the root name is otherwise consistent — the core path keeps
    // the diagnostic compiling in idle-enabled non-adaptive configs without
    // widening the stable public surface.
    pub fn dbg_current_large_cache_mode(
        &self,
    ) -> Option<sefer_alloc_core::alloc_core::large_cache_mode::LargeCacheMode> {
        let heap = current_for_trim()?;
        // SAFETY: same single-writer invariant as
        // `dbg_current_large_cache_runtime_config` — `heap` is non-null and
        // points to a live `HeapCore` in a registry slot owned by THIS
        // thread; the read below is a read-only `&self` diagnostic accessor
        // and the pointer is used transiently, never stored or handed out.
        #[allow(unsafe_code)]
        unsafe {
            Some((*heap).dbg_large_cache_mode())
        }
    }

    /// P381 (task continuation) MEASUREMENT-ONLY passive observer: runtime
    /// large-cache configuration + gauges snapshot of the CALLING thread's
    /// own already-bound heap; `None` when the thread has no live heap.
    /// See [`LargeCacheRuntimeConfig`] for the saved-vs-effective budget
    /// distinction this exists to expose.
    ///
    /// PASSIVE RESOLUTION (the whole point): resolves via
    /// `tls_heap::current_for_trim`, which reports "no live heap yet" as
    /// `None` instead of materialising one — unlike the sibling
    /// `dbg_current_large_cache_*` accessors built on `current_heap()`, this
    /// observer can never bind a registry slot or publish config as a side
    /// effect of being read, so it is safe to call before a run's timer and
    /// immediately after it without perturbing the measurement. On `None`,
    /// callers must encode the absence (JSON `null`), not a fabricated `0`.
    ///
    /// PURE OBSERVER / reviewed-surface rationale (listed in
    /// `scripts/dbg-hook-reviewed-surface.mjs`'s `PURE_OBSERVERS`): the body
    /// takes ONE shared read of the core through the pointer
    /// `current_for_trim` already returns (its documented contract: the
    /// calling thread's live own `HeapCore`, same single-writer invariant
    /// `alloc`/`dealloc` rely on), calls only `&self` read-only accessors,
    /// and returns plain numbers — no raw pointer is exposed by the signature
    /// (the existing `current_for_trim` remains the only pointer-returning
    /// `pub` API; this method does not add another), the pointer is never
    /// stored or bound anywhere, and nothing is mutated. Gated
    /// `alloc-decommit` + `bench-internals` + `internals` (the delegated
    /// accessors' gates; house rule for the `dbg_*` SeferAlloc surface).
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    #[must_use]
    pub fn dbg_current_large_cache_runtime_config(&self) -> Option<LargeCacheRuntimeConfig> {
        const LARGE_CACHE_REUSE_FACTOR_RESOLVED: usize = 2;

        let heap = current_for_trim()?;
        // SAFETY: `heap` is non-null and points to a live `HeapCore` in a
        // registry slot owned by THIS thread — `current_for_trim` only
        // returns `Some` for an already-bound own-thread slot (the same
        // single-writer invariant `alloc`/`dealloc` and `trim_current_thread`
        // rely on), and we are ON that thread. The reads below are all
        // read-only `&self` diagnostic accessors; the pointer is used
        // transiently for these calls only and is not stored, bound, or
        // handed out, and no allocator state is mutated.
        #[allow(unsafe_code)]
        unsafe {
            let (rate_bp, interval_ms, headroom) = (*heap).dbg_decay_config();
            let decommit_cached_payload = (*heap).dbg_decommit_cached_payload();
            #[cfg(feature = "large-cache-adaptive")]
            let active_slots = (*heap).dbg_large_cache_adaptive().map(|a| a.4);
            #[cfg(not(feature = "large-cache-adaptive"))]
            let active_slots = None;
            Some(LargeCacheRuntimeConfig {
                saved_budget: (*heap).dbg_large_cache_budget(),
                effective_budget: (*heap).dbg_large_cache_effective_budget(),
                headroom_bytes: headroom,
                decay_rate_bp: rate_bp,
                decay_interval_ms: interval_ms,
                reuse_factor: LARGE_CACHE_REUSE_FACTOR_RESOLVED,
                active_slots,
                total_slots: (*heap).dbg_large_cache_total_slots(),
                cached_used: (*heap).dbg_large_cache_used(),
                decommit_cached_payload,
            })
        }
    }
}

impl SeferAlloc {
    /// A cheap, process-wide diagnostic snapshot of this allocator's internal
    /// counters — cache hits, Large cross-thread retirements, dropped frees,
    /// and segment/heap totals. See [`AllocStats`] for what each field means and
    /// which feature flags it depends on.
    ///
    /// **Cost.** Without `alloc-stats` (the default — it is not part of
    /// `production`), `stats()` is O(1): a fixed handful of relaxed atomic
    /// loads, no locks, no allocation, and no segment or heap walk. The two
    /// hit counters (`tcache_hits` / `large_cache_hits`) are compile-time zero
    /// here — their aggregating slot walks are compiled out entirely under
    /// `not(alloc-stats)`, since the per-hit increments they would sum are
    /// themselves absent. Safe to call on a metrics-scrape hot path.
    ///
    /// WITH `alloc-stats`, the two hit counters are aggregated by a walk over
    /// all MINTED registry slots (`0..count`, the high-water mark of slots
    /// ever claimed) — each slot costs one Acquire load of
    /// `HeapSlot::initialised`, skipped immediately if `false`, else one
    /// further Relaxed atomic load of that slot's counter; still no locks and
    /// no segment walk, only registry slot metadata is touched, never segment
    /// payloads. When both counters are compiled in (`alloc-decommit` +
    /// `fastbin`, both present under `production`), this is a SINGLE fused
    /// walk (#1986) — one pass over the slot array summing both counters,
    /// not two independent passes. `stats()` is then
    /// O(minted-slot-count) for those two fields; every other field remains
    /// a single relaxed load. Still safe to poll periodically — just no
    /// longer O(1) with `alloc-stats` on.
    ///
    /// The counters are **process-wide**, not per-`SeferAlloc`-instance: if a
    /// process installs more than one `SeferAlloc` (unusual, but not
    /// forbidden), every instance's `stats()` reads the same process-global
    /// totals.
    ///
    /// ```text
    /// use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};
    ///
    /// #[global_allocator]
    /// static GLOBAL: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);
    ///
    /// fn report() {
    ///     let stats = GLOBAL.stats();
    ///     println!(
    ///         "segments live ~= {}, tcache hits = {}, dropped/unroutable frees = {}",
    ///         stats
    ///             .segments_reserved_total
    ///             .saturating_sub(stats.segments_released_total),
    ///         stats.tcache_hits,
    ///         stats.foreign_or_unroutable_frees,
    ///     );
    /// }
    /// ```
    ///
    /// Runnable form: `tests/sefer_alloc_examples.rs`.
    #[must_use]
    pub fn stats(&self) -> AllocStats {
        // #1986: fuse the two hit-counter registry walks into one pass when
        // both are compiled in (`alloc-decommit` + `fastbin`, both present
        // under `production`) — halves the per-slot walk `stats()` does
        // under `alloc-stats`. Each counter's own feature gate is preserved
        // exactly; the combined helper fuses the walk only when both apply.
        let (tcache_hits, large_cache_hits) = cache_hit_totals();

        AllocStats {
            large_cache_hits,

            #[cfg(feature = "alloc-decommit")]
            decommit_calls: crate::alloc_core::AllocCore::decommit_count(),
            #[cfg(not(feature = "alloc-decommit"))]
            decommit_calls: 0,

            large_xthread_reclaimed: crate::alloc_core::LARGE_REMOTE_RETIREMENTS
                .load(core::sync::atomic::Ordering::Relaxed),

            tcache_hits,

            segments_reserved_total: crate::alloc_core::AllocCore::segments_reserved_total(),
            segments_released_total: crate::alloc_core::AllocCore::segments_released_total(),

            heaps_claimed_high_water: registry::heaps_claimed_high_water() as u64,

            // Dropped-free counter (see `FOREIGN_OR_UNROUTABLE_FREES`).
            foreign_or_unroutable_frees: crate::alloc_core::AllocCore::foreign_or_unroutable_frees(
            ),

            #[cfg(feature = "alloc-decommit")]
            config_conflicts: registry::config_conflicts_total(),
            #[cfg(not(feature = "alloc-decommit"))]
            config_conflicts: 0,

            #[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
            thp_tuple_conflicts:
                crate::alloc_core::policy::large_thp_runtime::ThpRuntime::conflicts(),
            #[cfg(not(all(feature = "alloc-decommit", not(feature = "numa-aware"))))]
            thp_tuple_conflicts: 0,
        }
    }

    /// Trim the CALLING thread's own heap back to a comparable empty-ish
    /// baseline: flush every tcache class's magazine, drain the
    /// small-segment hysteresis pool, and evict the entire large cache.
    /// Call this when the calling thread KNOWS a burst/phase has ended
    /// (e.g. after finishing a batch of request handling, before an
    /// expected idle period) and wants its retained memory released to the
    /// OS now, rather than waiting for the next allocation-driven decay
    /// tick or thread-exit.
    ///
    /// This does NOT tear down the thread's TLS binding or recycle its
    /// registry slot — the thread keeps using the SAME heap afterward. The
    /// next allocation after this call takes the normal cold
    /// reserve-a-fresh-segment / re-populate-the-large-cache path instead
    /// of reusing whatever this call just released.
    ///
    /// A true no-op — claims NO registry slot and touches no allocator
    /// state — on a thread that has never allocated, on a thread whose TLS
    /// binding is torn down (`TORN`, mid-teardown), and on a thread whose
    /// TLS storage is already destroyed. **Fixed post-R31-10 (task #492):**
    /// an earlier version of this method resolved via the alloc-side
    /// `current_heap`, which — for a freshly-bound,
    /// never-allocated thread — would itself claim a fresh registry slot
    /// and bind an (empty) per-thread heap (`global::tls_heap::finish_bind`)
    /// purely as a side effect of asking "is there anything to trim?",
    /// exactly as an ordinary first allocation would. That was harmless
    /// (the slot's `LeaseReleaseGuard` was armed, so it still recycled correctly
    /// at thread exit) but wasteful: a monitoring/housekeeping routine that
    /// calls `trim_current_thread()` speculatively across many threads —
    /// some of which never allocate — would claim a registry slot for every
    /// one of them regardless. This method now resolves via
    /// `tls_heap::current_for_trim`, a
    /// **passive** resolver that reports "no live heap yet" instead of
    /// binding one, so a thread with nothing to trim claims nothing.
    ///
    /// Cost: O(table high-water + issued Small bitmap words + detached records +
    /// live tcache classes + pooled segments + cached large spans) for THIS
    /// thread only. The sidecar sweep never waits for producer quiescence.
    /// On a thread with no bound heap, cost is a single passive TLS read (no bind,
    /// no OS call). Safe to
    /// call from a hot request handler's cold "end of batch" branch; NOT
    /// intended to be called on every allocation (it defeats the
    /// warm-cache/warm-pool amortization this project's whole
    /// small-pool/large-cache design exists to provide — see the design
    /// doc, `docs/design/R30_7_TRIM_SCAVENGE_API_DESIGN.md` §4.3, for the
    /// mis-use hazard this creates).
    ///
    /// Design: `docs/design/R30_7_TRIM_SCAVENGE_API_DESIGN.md` (R30-7,
    /// task #456). Measured value proposition (benefit side):
    /// `docs/perf/R31_10_TRIM_CURRENT_THREAD_RSS_GATE.md`. Measured cost
    /// side (trim latency + next-burst cold-start cost): the same report's
    /// later "Cost side" section (task #492).
    /// # Terminal route publications
    ///
    /// Available with `alloc-global`, including without `fastbin` or
    /// `alloc-decommit`: terminal sidecar publications completed before entry
    /// are logically retired before return. Each word is cut once; concurrent
    /// post-cut publications can wait for the next call. Reservation release
    /// still follows the build's cache/decommit policy.
    ///
    /// Foreign frees publish through route-directory pins into terminal
    /// sidecars; the owner performs a bounded cut per word and reclaims the
    /// detached records without waiting for producers. This is not autonomous
    /// ownerless reclamation. Trim still skips fallback.
    pub fn trim_current_thread(&self) {
        if let Some(heap) = current_for_trim() {
            // SAFETY: `heap` is non-null and points to a live `HeapCore` in a
            // registry slot owned by THIS thread (same single-writer
            // invariant `alloc`/`dealloc` above rely on) — `current_for_trim`
            // only returns `Some` for an already-bound own-thread slot.
            #[allow(unsafe_code)]
            unsafe {
                (*heap).trim_for_recycle()
            };
        }
    }

    /// Read-only strict-trim counter plus this owned heap's independent word geometry.
    #[doc(hidden)]
    #[cfg(all(feature = "bench-internals", feature = "internals"))]
    pub fn dbg_prf01_strict_words_visited(&self) -> (u64, u64, u64, u64) {
        if let Some(heap) = current_for_trim() {
            // SAFETY: current_for_trim yields only this thread's live owned HeapCore.
            #[allow(unsafe_code)]
            let counts = unsafe { (*heap).dbg_prf01_strict_words_visited() };
            counts
        } else {
            (0, 0, 0, 0)
        }
    }

    /// P419 TEST-ONLY observer: pre-op state `((bump, live, head, frontier),
    /// magazine_count, depot_len)` of this thread's latest carve-first
    /// candidate refill (thread-local snapshot from Stage-0 entry), only when
    /// it belongs to `class_idx`; a match consumes it, else `None`. Safe cell read.
    #[doc(hidden)]
    #[rustfmt::skip]
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        feature = "internals",
        feature = "bench-internals"
    ))]
    #[must_use]
    #[allow(clippy::type_complexity)]
    pub fn dbg_current_carve_first_state_for_test(
        class_idx: usize,
    ) -> Option<((usize, u32, u32, usize), u16, usize)> {
        registry::HeapCore::dbg_take_carve_first_state_snapshot_for_test(class_idx)
    }

    /// Bench-only bounded ingress step on this thread's live owner HeapCore.
    /// Same production maintenance implementation as the worker, without
    /// acquiring a FREE-slot lease or changing owner lifecycle.
    #[doc(hidden)]
    #[cfg(all(feature = "bench-internals", feature = "internals"))]
    pub fn dbg_background_maintenance_current_thread(&self, budget: usize) -> (usize, usize) {
        if let Some(heap) = current_for_trim() {
            // SAFETY: current_for_trim returns only this thread's live owned core;
            // the bounded step is the same exclusive owner mutation as alloc/dealloc.
            #[allow(unsafe_code)]
            unsafe {
                (*heap).background_maintenance_step(budget)
            }
        } else {
            (0, 0)
        }
    }

    /// TEST/BENCH-ONLY alias for
    /// [`trim_current_thread`](Self::trim_current_thread).
    ///
    /// **Why this exists.** `benches/global_alloc.rs`'s `criterion_main!`
    /// invokes all registered `benchmark_group()` functions in the SAME
    /// process, on the SAME thread. Every `SeferAlloc::new(...)` call inside
    /// each group resolves to the SAME underlying per-thread `HeapCore` (TLS
    /// caches the first-claimed heap for the thread's lifetime — see
    /// `global::tls_heap`'s fast path), so segment high-water marks, tcache
    /// occupancy, the small-segment pool, and the large cache from an
    /// EARLIER group are still resident when a LATER group starts. Calling
    /// this hook between `benchmark_group()` calls resets that shared state
    /// to a comparable baseline without paying for a fresh subprocess per
    /// group (cargo bench harness re-init, criterion setup) on every one of
    /// the 7 groups this bench registers.
    ///
    /// `#[doc(hidden)]` — not part of the public API; the established
    /// test-only export pattern documented in `src/lib.rs`'s `#[doc(hidden)]`
    /// notes.
    ///
    /// **Deliberately UNCONDITIONAL, not a bare `alloc-decommit`-gated
    /// delegation to [`trim_current_thread`](Self::trim_current_thread)**
    /// (fixed post-R31-10/task #474 — an independent review, R32, caught
    /// that an earlier version of this hook, gated purely on
    /// `alloc-decommit`, silently stopped flushing tcache magazines under
    /// `alloc-global + fastbin` builds that don't also enable
    /// `alloc-decommit`: `HeapCore::trim_for_recycle`'s own body flushes
    /// tcache under `fastbin` independently of `alloc-decommit`, so gating
    /// the WHOLE call on `alloc-decommit` silently dropped real work in that
    /// configuration — exactly the class of regression
    /// `benches/global_alloc.rs`'s cross-group isolation depends on this
    /// hook for). This body calls `trim_for_recycle` directly, in every
    /// feature configuration `HeapCore` compiles under, so it always
    /// performs whatever subset of the trim work that build actually
    /// supports (see [`trim_current_thread`](Self::trim_current_thread)'s
    /// own body for the identical logic the public method uses when
    /// `alloc-decommit` is enabled).
    ///
    /// I5 (task #583, `docs/reviews/2026-08-05-wave3-h1h8-remediation-readonly-review.md`
    /// finding F5): gated `bench-internals` + `internals` — this hook has no
    /// production caller (CLAUDE.md's benchmark-hook rule 2), and was found
    /// reachable from a plain `--features production` downstream build with
    /// neither gate present, the same class of gap Sol-F1/H2 close for
    /// `AllocCore::dbg_*`. This gate is orthogonal to the "deliberately
    /// UNCONDITIONAL" note above: that note is about NOT gating the BODY on a
    /// mechanism feature like `alloc-decommit` (which previously caused a
    /// real regression by silently skipping trim work); it says nothing
    /// about ACCESS to the method itself, which this `#[cfg]` controls.
    #[doc(hidden)]
    #[cfg(all(feature = "bench-internals", feature = "internals"))]
    pub fn dbg_trim_current_thread(&self) {
        if let CurrentHeap::Own(heap) = self.current_heap() {
            // SAFETY: `heap` is non-null and points to a live `HeapCore` in a
            // registry slot owned by THIS thread (same single-writer
            // invariant `alloc`/`dealloc` above rely on) — `current_heap()`
            // just resolved it for the calling thread.
            #[allow(unsafe_code)]
            unsafe {
                (*heap).trim_for_recycle()
            };
        }
    }

    /// R31-4 (task #487) MEASUREMENT-ONLY: whether the CALLING thread's own
    /// heap's large-cache extension sidecar has materialised. A gate driving
    /// the real `#[global_allocator]` (e.g.
    /// `examples/_shared/r31_3_large_cache_extended_narrow_ab_workload.rs`)
    /// only ever has a `SeferAlloc`/`HeapCore` in hand, never a bare
    /// `AllocCore` — this is the same in-run materialisation-oracle evidence
    /// [`AllocCore::dbg_large_cache_extension_materialised`](crate::AllocCore::dbg_large_cache_extension_materialised)
    /// gives a bare-`AllocCore` caller, resolved for the calling thread's own
    /// bound heap via [`current_heap`](SeferAlloc::current_heap) (never claims a
    /// NEW slot — reads back whatever heap this thread already resolved to,
    /// binding one via the normal first-touch path if this is the very first
    /// call on this thread). Returns `false` on the fallback heap (TLS torn
    /// down, or the registry is exhausted) — there is no per-thread slot to
    /// report on. `#[doc(hidden)]` — not part of the public API; the
    /// established test-only export pattern documented in `src/lib.rs`'s
    /// `#[doc(hidden)]` notes. `bench-internals`-gated (no production caller
    /// → CLAUDE.md's benchmark-hook rule 2), additionally gated on
    /// `large-cache-extended` (matching the delegated `HeapCore`/`AllocCore`
    /// methods' own gate — the sidecar does not exist otherwise).
    ///
    /// H2 (task #572): additionally gated `internals` — a hard transitive
    /// compile dependency, since this delegates to
    /// `HeapCore::dbg_large_cache_extension_materialised`, moved behind
    /// `internals` (`alloc_core/large/alloc_core_large_cache.rs`'s module doc).
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "large-cache-extended",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_current_large_cache_extension_materialised(&self) -> bool {
        if let CurrentHeap::Own(heap) = self.current_heap() {
            // SAFETY: `heap` is non-null and points to a live `HeapCore` in a
            // registry slot owned by THIS thread (same single-writer
            // invariant `alloc`/`dealloc` rely on) — `current_heap()` just
            // resolved it for the calling thread. `dbg_large_cache_extension_materialised`
            // is a read-only `&self` accessor.
            #[allow(unsafe_code)]
            unsafe {
                (*heap).dbg_large_cache_extension_materialised()
            }
        } else {
            false
        }
    }

    /// R31-4 (task #487) MEASUREMENT-ONLY: the CALLING thread's own heap's
    /// current combined base+extension addressable large-cache slot count (8
    /// if the extension has not materialised, 40 once it has). Same
    /// current-thread-resolution shape as
    /// [`dbg_current_large_cache_extension_materialised`](Self::dbg_current_large_cache_extension_materialised)
    /// immediately above — see that method's doc for the full rationale.
    /// Returns `0` on the fallback heap (TLS torn down, or the registry is
    /// exhausted) — there is no per-thread slot to report on; `0` is
    /// distinguishable from every real resolved value (always `8` or `40`).
    /// `#[doc(hidden)]` — not part of the public API. `bench-internals`-gated
    /// (no production caller → CLAUDE.md's benchmark-hook rule 2). Unlike
    /// [`dbg_current_large_cache_extension_materialised`](Self::dbg_current_large_cache_extension_materialised),
    /// NOT additionally gated on `large-cache-extended` — matching
    /// [`HeapCore::dbg_large_cache_total_slots`](crate::registry::HeapCore::dbg_large_cache_total_slots)'s
    /// own gate exactly (it reads `8` when the extension feature/sidecar is
    /// absent).
    ///
    /// H2 (task #572): additionally gated `internals` — a hard transitive
    /// compile dependency, since this delegates to
    /// `HeapCore::dbg_large_cache_total_slots`, moved behind `internals`
    /// (`alloc_core/large/alloc_core_large_cache.rs`'s module doc).
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_current_large_cache_total_slots(&self) -> usize {
        if let CurrentHeap::Own(heap) = self.current_heap() {
            // SAFETY: `heap` is non-null and points to a live `HeapCore` in a
            // registry slot owned by THIS thread — same justification as
            // `dbg_current_large_cache_extension_materialised` above.
            #[allow(unsafe_code)]
            unsafe {
                (*heap).dbg_large_cache_total_slots()
            }
        } else {
            0
        }
    }

    /// R31-4 (task #487) MEASUREMENT-ONLY: the CALLING thread's own heap's
    /// resolved large-cache byte budget (`None` = unbounded, base cache;
    /// `Some(n)` = the finite ceiling this heap resolved at first
    /// materialisation — e.g. 256 MiB, `large-cache-extended`'s R17-9
    /// default). Same current-thread-resolution shape as
    /// [`dbg_current_large_cache_extension_materialised`](Self::dbg_current_large_cache_extension_materialised)
    /// above — see that method's doc for the full rationale. Returns `None`
    /// on the fallback heap (TLS torn down, or the registry is exhausted) —
    /// indistinguishable from a real unbounded resolution by design (this
    /// hook is meant for a gate that has already established, via its own
    /// `CurrentHeap::Own`-only workload shape, that it is running on a real
    /// per-thread slot, not the fallback). `#[doc(hidden)]` — not part of the
    /// public API. `bench-internals`-gated (no production caller →
    /// CLAUDE.md's benchmark-hook rule 2).
    ///
    /// H2 (task #572): additionally gated `internals` — a hard transitive
    /// compile dependency, since this delegates to
    /// `HeapCore::dbg_large_cache_budget`, moved behind `internals`
    /// (`alloc_core/large/alloc_core_large_cache.rs`'s module doc).
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_current_large_cache_budget(&self) -> Option<usize> {
        if let CurrentHeap::Own(heap) = self.current_heap() {
            // SAFETY: `heap` is non-null and points to a live `HeapCore` in a
            // registry slot owned by THIS thread — same justification as
            // `dbg_current_large_cache_extension_materialised` above.
            #[allow(unsafe_code)]
            unsafe {
                (*heap).dbg_large_cache_budget()
            }
        } else {
            None
        }
    }

    /// R31-8 (task #488) MEASUREMENT-ONLY: the CALLING thread's own heap's
    /// current large-cache running-used-bytes sum (thin delegation to
    /// [`HeapCore::dbg_large_cache_used`](crate::registry::HeapCore::dbg_large_cache_used),
    /// which itself delegates to
    /// [`AllocCore::dbg_large_cache_used`](crate::AllocCore::dbg_large_cache_used)).
    /// Same current-thread-resolution shape as
    /// [`dbg_current_large_cache_extension_materialised`](Self::dbg_current_large_cache_extension_materialised)
    /// above — see that method's doc for the full rationale. Returns `0` on
    /// the fallback heap (TLS torn down, or the registry is exhausted) —
    /// indistinguishable from a real empty cache, same caveat as
    /// [`dbg_current_large_cache_total_slots`](Self::dbg_current_large_cache_total_slots)'s
    /// `0` sentinel. Added for the R31-8 narrow-gate re-measurement's
    /// matched-state proof (CLAUDE.md's per-arm state-matching evidence
    /// rule): both arms must show the same resident large-cache used-bytes
    /// total immediately before the timed region is trusted. `#[doc(hidden)]`
    /// — not part of the public API. `bench-internals`-gated (no production
    /// caller → CLAUDE.md's benchmark-hook rule 2).
    ///
    /// H2 (task #572): additionally gated `internals` — a hard transitive
    /// compile dependency, since this delegates to
    /// `HeapCore::dbg_large_cache_used`, moved behind `internals`
    /// (`alloc_core/large/alloc_core_large_cache.rs`'s module doc).
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_current_large_cache_used_bytes(&self) -> usize {
        if let CurrentHeap::Own(heap) = self.current_heap() {
            // SAFETY: `heap` is non-null and points to a live `HeapCore` in a
            // registry slot owned by THIS thread — same justification as
            // `dbg_current_large_cache_extension_materialised` above.
            #[allow(unsafe_code)]
            unsafe {
                (*heap).dbg_large_cache_used()
            }
        } else {
            0
        }
    }

    /// CF-A MEASUREMENT-ONLY: the CALLING thread's own heap's RESOLVED small-segment
    /// pool cap — `min(pool_segments, pool_byte_cap / SEGMENT)` after clamping
    /// (thin delegation to [`HeapCore::dbg_pool_cap`](crate::registry::HeapCore::dbg_pool_cap)).
    /// Returns zero unless this thread already has an owner heap; this passive
    /// observation does not bind the thread or claim a heap. Diagnostic-only.
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_current_pool_cap(&self) -> usize {
        if let Some(heap) = current_for_trim() {
            // SAFETY: current_for_trim yields only this thread's live owned HeapCore.
            #[allow(unsafe_code)]
            unsafe {
                (*heap).dbg_pool_cap()
            }
        } else {
            0
        }
    }

    /// Process-wide total of actual pooled-segment unlink/reuse events; returns 0
    /// unless this allocator already has a bound owner heap. The bound heap gates
    /// access only—the observed counter is process-wide, not heap-local.
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_current_small_pool_reuses(&self) -> u64 {
        if let Some(heap) = current_for_trim() {
            // SAFETY: current_for_trim yields only this thread's live owned HeapCore.
            #[allow(unsafe_code)]
            unsafe {
                (*heap).dbg_small_pool_reuses()
            }
        } else {
            0
        }
    }
    /// Current-thread pooled-segment count for the measurement window; returns
    /// 0 without an already-bound owner heap, without claiming one.
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_current_pooled_count(&self) -> usize {
        if let Some(heap) = current_for_trim() {
            // SAFETY: current_for_trim yields only this thread's live owned HeapCore.
            #[allow(unsafe_code)]
            unsafe {
                (*heap).dbg_pooled_count()
            }
        } else {
            0
        }
    }

    /// Current-thread resolved adaptive pool ceiling; returns 0 without an
    /// already-bound owner heap, without claiming one.
    #[doc(hidden)]
    #[cfg(all(
        feature = "small-pool-adaptive",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_current_adaptive_pool_ceiling(&self) -> usize {
        if let Some(heap) = current_for_trim() {
            // SAFETY: current_for_trim yields only this thread's live owned HeapCore.
            #[allow(unsafe_code)]
            unsafe {
                (*heap).dbg_adaptive_pool_ceiling()
            }
        } else {
            0
        }
    }

    /// G1-K7 MEASUREMENT-ONLY: the calling thread's own heap's depot budget
    /// `(resolved, effective)` and overflow counters (see
    /// `HeapCore::dbg_depot_overflow`) — the R26-4 read-back through the real
    /// `#[global_allocator]` path. `None` on the fallback heap.
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "fastbin",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_current_depot_overflow(&self) -> Option<((usize, usize), [u64; 11])> {
        if let CurrentHeap::Own(heap) = self.current_heap() {
            // SAFETY: `heap` is non-null and points to a live `HeapCore` in a
            // registry slot owned by THIS thread — same justification as
            // `dbg_current_large_cache_extension_materialised` above.
            #[allow(unsafe_code)]
            unsafe {
                Some(((*heap).dbg_depot_budget(), (*heap).dbg_depot_overflow()))
            }
        } else {
            None
        }
    }

    /// #381 (task #363) MEASUREMENT-ONLY: process-wide count of Large-cache
    /// hits on the confirmed cache-hit path of `alloc_large` (the best-fit
    /// scan found a slot AND `begin_large_reuse` succeeded; the
    /// fallback-to-slow-path branch does not count). This is the
    /// `bench-internals` diagnostic counter
    /// (`AllocCore::dbg_p381_large_cache_hits`), NOT the `alloc-stats`
    /// `stats().large_cache_hits` metric — the production benchmark does not
    /// enable `alloc-stats`, whose per-hit increments would be compiled out.
    /// Monotone and process-wide (all threads' heaps): the judge reads
    /// before/after DELTAS. The bound heap gates access only — the same
    /// passive `current_for_trim` resolution as
    /// [`dbg_current_small_pool_reuses`](Self::dbg_current_small_pool_reuses)
    /// — returning `0` on a thread with no live owner heap; `0` is
    /// indistinguishable from "no hits yet", same sentinel caveat as that
    /// method. Never influences allocator decisions. `#[doc(hidden)]` — not
    /// public API. Gated `bench-internals` + `alloc-decommit` (the counter's
    /// own gate) and additionally `internals` (house rule for the
    /// `dbg_*` SeferAlloc export surface; also a transitive gate of the
    /// delegated `AllocCore` accessor's enclosing `internals` impl).
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_current_p381_large_cache_hits(&self) -> u64 {
        if current_for_trim().is_some() {
            crate::alloc_core::AllocCore::dbg_p381_large_cache_hits()
        } else {
            0
        }
    }
}
