//! Bench/diagnostic static counter bank of [`AllocCore`](crate::alloc_core::alloc_core::AllocCore) (mechanical split of
//! the former flat `alloc_core.rs`; pure code movement, no behavior changed).
//!
//! Every static here is ALWAYS compiled (so the `dbg_*` accessors have a
//! stable definition regardless of feature set); the per-event INCREMENTS
//! live at their call sites and are feature-gated there. The path-parity
//! re-exports for cross-module consumers live in the parent `mod.rs`.

use crate::alloc_core::medium_promotion_reachable;

/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): calls of the small
/// free-segment discovery entry (`find_segment_with_free`).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_FIND_SEGMENT_CALLS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): sidecar scan passes
/// (`drain_segment_sidecar` reaching the routed scan).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_SCAN_CALLS: core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);

/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): total bitmap words
/// scanned by sidecar scans (scan-width cost proxy).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_SCAN_WORDS: core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);

/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): foreign frees that
/// successfully published through the pinned terminal route.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_FOREIGN_PUBLISH_OK: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// B4 U31 trigger observer (owner-drain skip, OPEN_ITEMS item 90): routed
/// Small sidecar scans that reached a live route slot (`scan_small_from`
/// past base/sidecar validation). Denominator of the "holders == base"
/// fraction.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use sefer_segment::support::counters_impl::B4_U31_SCAN_SEGMENTS;

/// B4 U31 trigger observer: SECONDARY slice of [`B4_U31_SCAN_SEGMENTS`] —
/// scans whose route `Entry.refs` equaled the base value 1 (owner reference
/// only) at the moment of the scan. This is a snapshot of CURRENT holders
/// (base), NOT evidence that no pins were published since the previous
/// scan: `RoutePin::publish_small` publishes and immediately releases its
/// pin, so `refs` returns to base even with nonempty pending bits. For the
/// U31 upper bound of skippable scans see
/// [`B4_U31_SCAN_NO_PENDING`] / [`B4_U31_DISCOVERY_SCANS`].
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use sefer_segment::support::counters_impl::B4_U31_SCAN_HOLDERS_BASE;

/// B4 U31 trigger observer: of [`B4_U31_SCAN_SEGMENTS`], discovery scans
/// (`drain_segment_sidecar`) whose ENTIRE routed segment scan found no
/// nonzero pending word (every visited bitmap word was zero; a zero-word
/// scan range counts vacuously). Upper bound of the U31 skip benefit: such
/// a scan could not have reclaimed anything even without the scan. Fired
/// from `U31NoPendingObserver`, NOT from the `changed_classes == 0`
/// branch: a nonzero word whose records are all already FREE/MAG in the
/// state byte yields zero changed classes while pending bits existed
/// (`alloc_core_small_reclaim.rs:52-58`).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_U31_SCAN_NO_PENDING: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// B4 U31 trigger observer: discovery scans (`drain_segment_sidecar`), the
/// exact same set of scans over which [`B4_U31_SCAN_NO_PENDING`] is
/// counted — denominator of the U31 upper bound
/// `B4_U31_SCAN_NO_PENDING / B4_U31_DISCOVERY_SCANS` ("how many of the
/// discovery scans were empty"). Segments scanned by NON-discovery paths
/// (strict trim, bounded step — they have their own observers) are NOT in
/// this set: that is the DEFINITION of this limit. The broader all-sites
/// denominator ([`B4_U31_SCAN_SEGMENTS`], with the `holders == base`
/// numerator [`B4_U31_SCAN_HOLDERS_BASE`]) is a different measurement.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_U31_DISCOVERY_SCANS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// U31 activation oracle: routed linear scans that skipped their sidecar
/// drains because the owner's deferral window was open (`scan_backoff.rs`).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_U31_DEFERRED_SCANS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): route-directory
/// lookups (`RouteDirectory::lookup`).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use sefer_segment::support::counters_impl::B4_DIRECTORY_LOOKUPS;

/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): shard-lock
/// acquisitions that lost the first CAS (contended acquisitions).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use sefer_segment::support::counters_impl::B4_SHARD_LOCK_SPINS;

/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): shard-lock
/// `yield_now` rounds taken while waiting on a held lock.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use sefer_segment::support::counters_impl::B4_SHARD_LOCK_YIELDS;

/// B4 §11 residual-discovery-storm fix: per-class discovery-cursor probes that
/// SERVED at least one block (scalar pop or magazine batch drain) from the
/// remembered segment's bin, replacing a full discovery scan.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_CURSOR_HITS: core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);

/// B4 §11: per-class discovery-cursor probes that did NOT serve a block (stale
/// cursor invalidated, or a validated segment whose bin read empty — never a
/// trusted negative; the caller falls through to the ordinary discovery scan).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_CURSOR_MISSES: core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);

// ── P371 slow-path decision-point events (P395 §5.1; Relaxed, bench-only) ──
/// P371: scalar cursor probe served the alloc with no discovery call.
#[cfg(feature = "bench-internals")]
pub static P371_CURSOR_HIT_ALLOC_COMPLETED: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);
/// P371: magazine cursor hit and the refill finished with no later discovery.
#[cfg(feature = "bench-internals")]
pub static P371_CURSOR_HIT_REFILL_COMPLETED: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);
/// P371: magazine cursor hit, discovery still invoked later in the SAME refill.
#[cfg(feature = "bench-internals")]
pub static P371_CURSOR_HIT_FOLLOWED_BY_DISCOVERY: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);
/// P371: scalar cursor-present miss whose `Ok(None)` fell into discovery.
#[cfg(feature = "bench-internals")]
pub static P371_CURSOR_MISS_THEN_DISCOVERY_SCALAR: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);
/// P371: magazine cursor-present miss whose empty drain fell into discovery.
#[cfg(feature = "bench-internals")]
pub static P371_CURSOR_MISS_THEN_DISCOVERY_MAGAZINE: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);
/// P371: magazine `Err(())` short refill (`return filled`, no scan).
#[cfg(feature = "bench-internals")]
pub static P371_CURSOR_MISS_SHORT_REFILL: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);
/// P371: scalar `Err(())` propagated with NO discovery call (not the magazine short refill).
#[cfg(feature = "bench-internals")]
pub static P371_CURSOR_MISS_SCALAR_ERROR_PROPAGATED: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);
/// P371: scalar no-cursor fast path (not counted by hits or misses).
#[cfg(feature = "bench-internals")]
pub static P371_NO_CURSOR_THEN_DISCOVERY_SCALAR: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);
/// P371: magazine no-cursor fast path (not counted by hits or misses).
#[cfg(feature = "bench-internals")]
pub static P371_NO_CURSOR_THEN_DISCOVERY_MAGAZINE: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);
/// P371: direct `find_segment_with_free_forced` rescue calls outside the counted wrapper.
#[cfg(feature = "bench-internals")]
pub static P371_FIND_IMPL_FORCED_RESCUE_CALLS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// P371 refill cursor-event window: pending hit/miss EVENT COUNTS (u64), ACCUMULATIVE across
/// refill iterations (field writes only). Each counter is bounded by the arbitrary-`out`-slice
/// length of the refill paths (incl. test/internals callers; `<= isize::MAX` on supported
/// <=64-bit targets), so `u64` cannot overflow; the exit Drop adds pending hits (misses are
/// discarded); Err short-refill keeps hits; discovery adds EACH pending count.
#[doc(hidden)]
#[derive(Default)]
#[cfg(feature = "bench-internals")]
pub struct P371MagCursorWindow(pub u64, pub u64);

/// P371: one direct forced-rescue call at a production callsite, outside the counted wrapper.
#[cfg(feature = "bench-internals")]
pub fn note_p371_forced_rescue() {
    P371_FIND_IMPL_FORCED_RESCUE_CALLS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
}

/// Completed Large terminal obligations, including cache admission or release.
/// Cross-crate boundary (P2.2): read by the root crate's
/// `global/sefer_alloc/diag.rs` aggregator through the re-exported module tree.
#[cfg(feature = "alloc-global")]
#[doc(hidden)]
pub static LARGE_REMOTE_RETIREMENTS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// TEST-ONLY (Phase 35): process-wide M6-decommit invocation counter. Bumped in
/// `decommit_empty_segment_impl` (the shared decommit body); read by the soak
/// test via `AllocCore::dbg_decommit_count`. Diagnostic only (relaxed).
#[cfg(feature = "alloc-decommit")]
pub(in crate::alloc_core) static DECOMMIT_CALLS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Process-wide number of pooled Small segments reused, across all `AllocCore`
/// instances. Diagnostic only; tests and G1 use before/after deltas (single-heap
/// workloads). Relaxed ordering is sufficient because this is observational.
#[cfg(all(
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "internals"
))]
pub(in crate::alloc_core) static DBG_SMALL_POOL_REUSES: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Process-wide count of Small payload decommit wrapper calls on the retain path,
/// immediately before `os::decommit_pages`; not confirmed OS syscalls. Unlike
/// `DECOMMIT_CALLS`, release-followed metadata resets do not increment it.
#[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
pub(in crate::alloc_core) static SMALL_PAYLOAD_DECOMMITS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// #381 (task #363) BENCH-ONLY: process-wide Large-cache HIT counter, bumped
/// EXACTLY on the confirmed cache-hit path of `AllocCore::alloc_large`
/// (best-fit scan found a slot, the slot was taken, and
/// `begin_large_reuse` succeeded — the `begin_large_reuse`-failure fallback
/// to `alloc_large_slow` does NOT count). Entirely independent of the
/// `alloc-stats` `large_cache_hits` per-heap counter (that one's increments
/// are compiled out without `alloc-stats`, which the production benchmark
/// does not enable — hence this separate diagnostic). `bench-internals` +
/// `alloc-decommit` gated like [`SMALL_PAYLOAD_DECOMMITS`]; diagnostic only
/// (Relaxed, one `fetch_add` site), never read by allocator logic. Read via
/// `AllocCore::dbg_p381_large_cache_hits` /
/// `SeferAlloc::dbg_current_p381_large_cache_hits`.
#[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
pub(in crate::alloc_core) static P381_LARGE_CACHE_HITS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// `AllocCore::maybe_decay_large_cache`'s fast-path guard — counts calls that
/// passed the `large_cache_used_bytes <= headroom_bytes` early-exit and
/// therefore reached the `std::time::Instant::now()` read. Bumped only when
/// `bench-internals` is on (a plain `alloc-decommit` production build never
/// touches this counter, matching the R30-8 CLAUDE.md convention: this is a
/// measurement-only instrument, not a production code-path change). Read via
/// `AllocCore::dbg_maybe_decay_guard_passed_count`. Diagnostic only
/// (Relaxed, like `DECOMMIT_CALLS`).
#[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
pub(in crate::alloc_core) static MAYBE_DECAY_GUARD_PASSED: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// R32-8 (task #499, F9): process-wide override switch used ONLY by the F9
/// clock-read-cost A/B probe (`examples/r32_8_large_cache_decay_clock_read_ab_gate.rs`)
/// to isolate `maybe_decay_large_cache`'s `Instant::now()` cost from the
/// headroom/hit-rate effect. When `true`, `maybe_decay_large_cache` skips its
/// `large_cache_used_bytes <= headroom_bytes` fast-path early-exit and always
/// proceeds to the clock read, REGARDLESS of whether the cache is above or
/// below headroom — i.e. it forces the "guard fails" cost shape onto a
/// workload that would otherwise take the "guard passes" fast exit. This lets
/// two runs at the IDENTICAL `headroom_bytes` (so hit rate is structurally
/// unchanged — R31-1's headroom-changes-hit-rate confound is impossible by
/// construction, since headroom is not touched) differ ONLY in whether the
/// clock read executes. `bench-internals`-gated: never reachable in a plain
/// `production` build, so this cannot affect real allocator behavior.
/// Default `false` (the real guarded behavior). Diagnostic/test-only
/// (Relaxed) — no ordering obligation, matches `DECOMMIT_CALLS`.
#[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
pub(in crate::alloc_core) static FORCE_DECAY_CLOCK_READ: core::sync::atomic::AtomicBool =
    core::sync::atomic::AtomicBool::new(false);

/// R32-10 (task #501, F2): process-wide path-activation oracle for
/// `SegmentTable::canonical_base_of_mut`'s Tier-1 direct-mapped `own_cache`
/// (including `contains_base` callers) — counts calls that HIT the
/// `OWN_CACHE_SIZE`-entry cache without falling through to the Tier-2
/// `hash_find` open-addressing probe. Read-only `canonical_base_of` lookups
/// are not counted. Paired with
/// [`CONTAINS_BASE_TIER1_MISSES`] (which counts the complementary fall-
/// through case), this is the counter
/// `docs/perf/SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md` finding F2 and
/// `docs/perf/OPEN_ITEMS.md` item 1's own last-open clause ("Tier-2-hash-
/// probe-heavy workloads might show `contains_base` > 8.8% (open, not a
/// proven floor)") both name as never having been built: R23-3 §1.3 could
/// only measure Tier-2's cost in isolation via a bypass hook
/// (`SegmentTable::dbg_hash_contains_only`), never observe HOW OFTEN real
/// production traffic actually falls through to it. Bumped only when
/// `bench-internals` is on (matching `MAYBE_DECAY_GUARD_PASSED`'s
/// convention: a plain production build never touches this counter, so it
/// cannot affect real allocator behavior or add overhead to a release
/// build). Read via
/// [`AllocCore::dbg_contains_base_tier1_hits`](crate::alloc_core::alloc_core::AllocCore::dbg_contains_base_tier1_hits).
/// Diagnostic only (Relaxed, like `DECOMMIT_CALLS`).
#[cfg(feature = "bench-internals")]
pub(crate) use sefer_segment::support::counters_impl::CONTAINS_BASE_TIER1_HITS;

/// R32-10 (task #501, F2): the Tier-2-fallback complement of
/// [`CONTAINS_BASE_TIER1_HITS`] — counts mutable canonical lookups whose Tier-1
/// `own_cache` probe MISSED and therefore fell through to the Tier-2
/// `hash_find` open-addressing probe (regardless of whether that Tier-2
/// probe itself found `base` or not — this counts ROUTING, i.e. which tier
/// did the work, not membership). `tier1_hit_rate = hits / (hits + misses)`
/// is the quantity item 1's open clause and F2's own text both ask for.
/// Same gating/ordering/read-accessor convention as
/// [`CONTAINS_BASE_TIER1_HITS`].
#[cfg(feature = "bench-internals")]
pub(crate) use sefer_segment::support::counters_impl::CONTAINS_BASE_TIER1_MISSES;

/// WILD-2: own-thread small frees accepted by the lane's second chance (memo
/// miss, exact-base `own_cache` hit, same acceptance steps as the memo lane).
/// The path-activation oracle of the WILD-2 judge runs. Bumped only under
/// `bench-internals`, with [`tier1_bump`]; read via
/// [`AllocCore::dbg_lane_second_chance_hits`](crate::alloc_core::alloc_core::AllocCore::dbg_lane_second_chance_hits).
#[cfg(feature = "bench-internals")]
pub(in crate::alloc_core) static LANE_SECOND_CHANCE_HITS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// DZ-2: bump a Tier-1 counter without a locked RMW. These counters sit on
/// every own-thread free; `fetch_add` (`lock inc` on x86, ~20 cycles) made
/// `bench-internals` builds' free path 40 % slower than `production`
/// (`docs/perf/DZ2_BENCH_INTERNALS_HOT_COUNTER.md`). Exact for a single
/// thread; concurrent bumps from different threads may lose counts, which
/// every reader tolerates (each test serializes and reads its own delta).
#[cfg(feature = "bench-internals")]
#[inline(always)]
// P2.1: consumers moved behind cfg combinations that compile this out under
// wider feature sets; the wrapper is retained verbatim for those cfgs.
#[allow(dead_code)]
pub(crate) fn tier1_bump(counter: &core::sync::atomic::AtomicU64) {
    sefer_segment::support::counters_impl::tier1_bump(counter)
}

/// TEST-ONLY (R9-1, task #221 follow-up): process-wide count of EXPLICIT
/// `Node::zero` passes on the Large-classified `alloc_zeroed` path — bumped
/// at both consumers of `alloc_large`'s freshness signal
/// ([`AllocCore::alloc_zeroed`](crate::alloc_core::alloc_core::AllocCore::alloc_zeroed) and `HeapCore::alloc_zeroed`) each time they
/// actually zero (i.e. the fresh-reservation skip did NOT fire). Read via
/// [`AllocCore::dbg_large_zero_pass_count`](crate::alloc_core::alloc_core::AllocCore::dbg_large_zero_pass_count). This is the seam that makes
/// `tests/alloc_zeroed_fresh_large_skip.rs` sensitive to the OPTIMIZATION
/// itself, not just the safety contract: with an unconditional memset
/// reintroduced, the fresh-path tests observe a nonzero delta and go red
/// (byte-content assertions alone cannot distinguish "skipped because
/// OS-zeroed" from "zeroed redundantly"). Diagnostic only (Relaxed, like
/// `DECOMMIT_CALLS`); the increment sits on a path already doing multi-KiB
/// zeroing or a fresh OS reservation, so its cost is noise.
///
/// Reads 0 unless `alloc-stats` is on — the per-event increments (in
/// [`AllocCore::alloc_zeroed`](crate::alloc_core::alloc_core::AllocCore::alloc_zeroed) and `HeapCore::alloc_zeroed`) are gated behind
/// `alloc-stats`, matching the established convention for diagnostic counters
/// (`WASTED_DIRTY_DRAINS`, `FOREIGN_OR_UNROUTABLE_FREES`); the static itself is
/// always compiled so [`AllocCore::dbg_large_zero_pass_count`](crate::alloc_core::alloc_core::AllocCore::dbg_large_zero_pass_count) has a stable
/// definition regardless of the feature set.
// R6-T16: written by alloc-stats / build-cfg-gated sites, read by the
// internals diag accessors; suppressed exactly where both are absent.
/// Cross-crate boundary (P2.2): incremented by the root crate's
/// `registry/heap_core/alloc/hot.rs` zero-pass bookkeeping.
#[cfg_attr(
    not(any(feature = "alloc-stats", feature = "internals")),
    allow(dead_code)
)]
#[doc(hidden)]
pub static LARGE_ZERO_PASS_CALLS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// TEST-ONLY (R12-10, task #261, `virgin-zero-skip`): process-wide count of
/// EXPLICIT `Node::zero` passes on the Small-classified `alloc_zeroed` path —
/// bumped at both consumers of [`AllocCore::alloc_small_with_virgin`](crate::alloc_core::alloc_core::AllocCore::alloc_small_with_virgin)'s
/// freshness signal ([`AllocCore::alloc_zeroed`](crate::alloc_core::alloc_core::AllocCore::alloc_zeroed) and `HeapCore::alloc_zeroed`)
/// each time they actually zero (i.e. the virgin-carve skip did NOT fire).
/// Read via [`AllocCore::dbg_small_zero_pass_count`](crate::alloc_core::alloc_core::AllocCore::dbg_small_zero_pass_count). Mirrors
/// [`LARGE_ZERO_PASS_CALLS`] exactly — this is the seam that makes
/// `tests/alloc_zeroed_virgin_small_skip.rs` sensitive to the OPTIMIZATION
/// itself, not just the safety contract: with an unconditional memset
/// reintroduced (the virgin-skip silently disabled), the fresh-carve tests
/// would observe a nonzero delta and go red — byte-content assertions alone
/// cannot distinguish "skipped because OS-zeroed" from "zeroed redundantly"
/// (the same reasoning `LARGE_ZERO_PASS_CALLS`'s doc states).
///
/// Reads 0 unless BOTH `virgin-zero-skip` AND `alloc-stats` are on — the
/// per-event increments are gated behind `alloc-stats` (matching
/// `LARGE_ZERO_PASS_CALLS`'s convention); the static itself is always
/// compiled (regardless of `virgin-zero-skip`) so
/// [`AllocCore::dbg_small_zero_pass_count`](crate::alloc_core::alloc_core::AllocCore::dbg_small_zero_pass_count) has a stable definition across
/// every feature set — a build without `virgin-zero-skip` simply never
/// increments it (the Small `alloc_zeroed` arm always zeroes explicitly
/// there, so the counter would read as "every alloc_zeroed counted", which
/// is not the diagnostic's intent) — the increment call sites are
/// additionally gated on `virgin-zero-skip` so the counter reads exactly 0 in
/// a build without the feature, keeping its behaviour indistinguishable from
/// "the feature doesn't exist" absent explicit opt-in.
// R6-T16: written by alloc-stats / build-cfg-gated sites, read by the
// internals diag accessors; suppressed exactly where both are absent.
/// Cross-crate boundary (P2.2): incremented by the root crate's
/// `registry/heap_core/alloc/hot.rs` zero-pass bookkeeping.
#[cfg_attr(
    not(any(feature = "alloc-stats", feature = "internals")),
    allow(dead_code)
)]
#[doc(hidden)]
pub static SMALL_ZERO_PASS_CALLS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// STAGE-1 DIAGNOSTIC ONLY (R21-2, task #351,
/// `docs/perf/R20_3_INPLACE_MEDIUM_GROW_DESIGN.md` §6.1/§8 step 1):
/// process-wide count of times [`AllocCore::realloc_inplace_fast_path_known_base`](crate::alloc_core::alloc_core::AllocCore::realloc_inplace_fast_path_known_base)
/// reaches a cross-class Small/Primordial grow attempt that OPT-H (a
/// **proposed, NOT YET IMPLEMENTED** in-place tail-of-segment grow mechanism —
/// see the design doc) would need to evaluate: `old_class`/`new_class` both
/// resolve to Some, `new_class != old_class`, and
/// `block_size(new_class) > block_size(old_class)` (design §2.1 precondition
/// 1). This is the Stage-1 hit-rate DENOMINATOR. Paired with
/// [`OPT_H_HITS`] (the numerator: how often ALL SIX preconditions hold).
///
/// **This counter has ZERO effect on allocator behavior.** No grow action is
/// taken here — the call site that increments this counter still falls
/// through to `None` exactly as before this counter existed, letting the
/// caller's existing promotion/move-leg path run unchanged. Only observation.
///
/// Read via [`AllocCore::dbg_opt_h_attempts`](crate::alloc_core::alloc_core::AllocCore::dbg_opt_h_attempts). Reads 0 unless `alloc-stats` is
/// on — the per-event increment is gated behind `alloc-stats`, matching
/// [`LARGE_ZERO_PASS_CALLS`]'s convention; the static itself is always
/// compiled so the accessor has a stable definition regardless of the rest of
/// the feature set. Relaxed ordering — a diagnostic count, not a
/// synchronization primitive.
// R6-T16: written by alloc-stats / build-cfg-gated sites, read by the
// internals diag accessors; suppressed exactly where both are absent.
#[cfg_attr(
    not(any(feature = "alloc-stats", feature = "internals")),
    allow(dead_code)
)]
pub(crate) static OPT_H_ATTEMPTS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// STAGE-1 DIAGNOSTIC ONLY (R21-2, task #351): process-wide count of times
/// the cross-class Small/Primordial grow attempts counted by
/// [`OPT_H_ATTEMPTS`] additionally satisfy ALL SIX of OPT-H's preconditions
/// (`docs/perf/R20_3_INPLACE_MEDIUM_GROW_DESIGN.md` §2.1): growing cross-class
/// (already implied, since this is only ever incremented alongside
/// `OPT_H_ATTEMPTS`), Small/Primordial segment kind (already implied by the
/// call site), tail-adjacency (`off + block_size(old_class) ==
/// meta.bump_of()`), new-class alignment (`off % block_size(new_class) ==
/// 0`), segment capacity (`off + block_size(new_class) <= SEGMENT`), and the
/// lazy-commit frontier (trivially satisfied when
/// `primordial-lazy-commit`/`small-segment-lazy-commit` are both off; see the
/// call site's own comment for why a tail-adjacent block's frontier is always
/// already sufficient when those features are on). This is the Stage-1
/// hit-rate NUMERATOR — the fraction `OPT_H_HITS / OPT_H_ATTEMPTS` is the hit
/// rate the design's CONDITIONAL-GO trigger (§9) is measured against.
///
/// **This counter has ZERO effect on allocator behavior**, exactly like
/// [`OPT_H_ATTEMPTS`] — incrementing it does NOT cause an in-place grow; the
/// call site still falls through to `None` unconditionally. By construction,
/// `OPT_H_HITS` is only ever incremented in the same call where
/// `OPT_H_ATTEMPTS` was also incremented (the six-precondition check is
/// nested inside the precondition-1 check that bumps `OPT_H_ATTEMPTS`), so
/// `OPT_H_HITS <= OPT_H_ATTEMPTS` always holds.
///
/// Read via [`AllocCore::dbg_opt_h_hits`](crate::alloc_core::alloc_core::AllocCore::dbg_opt_h_hits). Reads 0 unless `alloc-stats` is on
/// (same gating convention as [`OPT_H_ATTEMPTS`]). Relaxed ordering.
// R6-T16: written by alloc-stats / build-cfg-gated sites, read by the
// internals diag accessors; suppressed exactly where both are absent.
#[cfg_attr(
    not(any(feature = "alloc-stats", feature = "internals")),
    allow(dead_code)
)]
pub(crate) static OPT_H_HITS: core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);

// ===========================================================================
// R34-23 (task #542) — realloc in-place vs move-leg path-activation counters
// ===========================================================================
//
// Three process-wide counters that let a realloc gate report (R34-23,
// `docs/perf/R34_23_REALLOC_AND_VEC_GATE.md`) PROVE which code path each
// realloc took — the single shared detection function
// [`AllocCore::realloc_inplace_fast_path_known_base`] is the ONLY place these
// are bumped, so `inplace_large + inplace_small + decline` == the number of
// reallocs that reached the fast-path detection (i.e. every non-null realloc
// on a registered segment). This is the path-activation oracle CLAUDE.md's
// R30-8 rule requires: a gate judging the in-place Large grow MUST report per-
// arm evidence that the in-place path actually fired, not just that the config
// resolved correctly.
//
// Same convention as [`OPT_H_ATTEMPTS`]: the statics are ALWAYS compiled (so
// the `dbg_reloc_*` accessors have a stable definition), the per-event
// INCREMENT is gated behind `alloc-stats` (zero cost in plain `production`),
// and reads are Relaxed (diagnostic only). Reads 0 unless `alloc-stats` is on.

/// R34-23 path-activation oracle: process-wide count of Large→Large in-place
/// realloc grows that succeeded via OPT-G (committed-span path OR the
/// `large-reserved-capacity` reserved-VA path). Bumped at BOTH `return
/// Some(ptr)` sites in [`AllocCore::realloc_inplace_fast_path_known_base`](crate::alloc_core::alloc_core::AllocCore::realloc_inplace_fast_path_known_base)'s Large branch.
/// Read via [`AllocCore::dbg_reloc_inplace_large_count`](crate::alloc_core::alloc_core::AllocCore::dbg_reloc_inplace_large_count).
// R6-T16: written by alloc-stats / build-cfg-gated sites, read by the
// internals diag accessors; suppressed exactly where both are absent.
#[cfg_attr(
    not(any(feature = "alloc-stats", feature = "internals")),
    allow(dead_code)
)]
pub(crate) static RELOC_INPLACE_LARGE_CALLS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// R34-23 path-activation oracle: process-wide count of Small/Primordial
/// same-class in-place reallocs that succeeded via OPT-F (the block stayed in
/// its own size class, no copy). Bumped at the `return Some(ptr)` site in the
/// Small branch. Read via [`AllocCore::dbg_reloc_inplace_small_count`](crate::alloc_core::alloc_core::AllocCore::dbg_reloc_inplace_small_count).
// R6-T16: written by alloc-stats / build-cfg-gated sites, read by the
// internals diag accessors; suppressed exactly where both are absent.
#[cfg_attr(
    not(any(feature = "alloc-stats", feature = "internals")),
    allow(dead_code)
)]
pub(crate) static RELOC_INPLACE_SMALL_CALLS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// R34-23 path-activation oracle: process-wide count of reallocs where the
/// in-place fast paths DECLINED (returned `None`), forcing the caller's
/// move-leg (alloc-new + copy + dealloc-old). Bumped at every `None` return in
/// [`AllocCore::realloc_inplace_fast_path_known_base`](crate::alloc_core::alloc_core::AllocCore::realloc_inplace_fast_path_known_base): Large-grow-doesn't-fit,
/// Small-cross-class, and other-kind. Read via
/// [`AllocCore::dbg_reloc_fastpath_decline_count`](crate::alloc_core::alloc_core::AllocCore::dbg_reloc_fastpath_decline_count). By construction
/// `inplace_large + inplace_small + decline == total_fast_path_calls`.
// R6-T16: written by alloc-stats / build-cfg-gated sites, read by the
// internals diag accessors; suppressed exactly where both are absent.
#[cfg_attr(
    not(any(feature = "alloc-stats", feature = "internals")),
    allow(dead_code)
)]
pub(crate) static RELOC_FASTPATH_DECLINE_CALLS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

// ===========================================================================
// R29-5 (task #436) — promotion-frequency / copied-byte distribution counters
// ===========================================================================
//
// Stage-1 diagnostic counters for the medium→Large realloc-promotion path
// (`try_promote_to_large`, `src/registry/heap_core_free.rs`). These answer the
// R22-16 remap-instead-of-copy design's "victim" question (does the promotion
// memcpy actually move enough bytes, often enough, for an OS-level `mremap` to
// have a real victim?) — `docs/perf/R29_5_PROMOTION_FREQUENCY_GATE.md`.
//
// Mirrors the OPT_H_ATTEMPTS/OPT_H_HITS convention exactly: the statics are
// ALWAYS compiled (so the `dbg_promotion_*` accessors have a stable definition
// regardless of feature set), but the per-event INCREMENT is gated behind
// `bench-internals` (NOT `production` — per CLAUDE.md's benchmark-hook rule #2:
// a hook with no production caller defaults to `bench-internals`, not a
// production-composition feature). Note the promotion path itself is only
// compiled under `medium-classes` (also not in `production`), so under plain
// `--features production` neither the path nor any counter increment exists —
// zero behavior change, zero surface. Reads 0 unless `bench-internals` is on.
//
// A promotion event increments exactly ONE bucket of the byte histogram, keyed
// by the number of bytes the promotion copy moved (`old_layout.size()` at the
// `try_promote_to_large` copy site). The buckets are fixed-width powers-of-two
// (see `promotion_byte_bucket`) so the SHAPE of the distribution is preserved,
// not just an aggregate — the design's upside scales with copied bytes, so the
// shape matters for the verdict (R29-5's anti-p-hacking guard), not just the
// total.

/// DIAGNOSTIC (R29-5, task #436): process-wide count of successful
/// medium→Large realloc promotions (`try_promote_to_large` returning `Some`)
/// since process start. Read via [`AllocCore::dbg_promotion_count`](crate::alloc_core::alloc_core::AllocCore::dbg_promotion_count). Relaxed
/// ordering — a diagnostic count, not a synchronization primitive. Reads 0
/// unless `bench-internals` is on.
// R6-T16: written by alloc-stats / build-cfg-gated sites, read by the
// internals diag accessors; suppressed exactly where both are absent.
/// Cross-crate boundary (P2.2): incremented by the root crate's
/// `registry/heap_core/free/realloc.rs` medium-promotion path.
#[cfg_attr(
    not(any(feature = "alloc-stats", feature = "internals")),
    allow(dead_code)
)]
#[doc(hidden)]
pub static PROMOTION_COUNT: core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);

/// DIAGNOSTIC (R29-5): cumulative bytes copied by all promotions counted by
/// [`PROMOTION_COUNT`] (sum of `old_layout.size()` per event). `sum / count`
/// is the mean copied bytes per promotion. Read via
/// Read via
/// [`AllocCore::dbg_promotion_bytes_sum`](crate::alloc_core::alloc_core::AllocCore::dbg_promotion_bytes_sum). Relaxed.
// R6-T16: written by alloc-stats / build-cfg-gated sites, read by the
// internals diag accessors; suppressed exactly where both are absent.
// Cross-crate boundary (P2.2): `#[doc(hidden)] pub` so the root crate's
// re-export is legal (E0364); hidden from docs.
#[cfg_attr(
    not(any(feature = "alloc-stats", feature = "internals")),
    allow(dead_code)
)]
#[doc(hidden)]
pub static PROMOTION_BYTES_SUM: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// DIAGNOSTIC (R29-5): smallest `old_layout.size()` ever copied by a single
/// promotion. Updated via `fetch_min` per event. Read via
/// [`AllocCore::dbg_promotion_bytes_min`](crate::alloc_core::alloc_core::AllocCore::dbg_promotion_bytes_min). Relaxed. Initial `u64::MAX` reads
/// as "no promotion has occurred yet" — the accessor maps that to 0.
// R6-T16: written by alloc-stats / build-cfg-gated sites, read by the
// internals diag accessors; suppressed exactly where both are absent.
// Cross-crate boundary (P2.2): `#[doc(hidden)] pub` so the root crate's
// re-export is legal (E0364); hidden from docs.
#[cfg_attr(
    not(any(feature = "alloc-stats", feature = "internals")),
    allow(dead_code)
)]
#[doc(hidden)]
pub static PROMOTION_BYTES_MIN: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(u64::MAX);

/// DIAGNOSTIC (R29-5): largest `old_layout.size()` ever copied by a single
/// promotion. Updated via `fetch_max` per event. Read via
/// [`AllocCore::dbg_promotion_bytes_max`](crate::alloc_core::alloc_core::AllocCore::dbg_promotion_bytes_max). Relaxed.
// R6-T16: written by alloc-stats / build-cfg-gated sites, read by the
// internals diag accessors; suppressed exactly where both are absent.
// Cross-crate boundary (P2.2): `#[doc(hidden)] pub` so the root crate's
// re-export is legal (E0364); hidden from docs.
#[cfg_attr(
    not(any(feature = "alloc-stats", feature = "internals")),
    allow(dead_code)
)]
#[doc(hidden)]
pub static PROMOTION_BYTES_MAX: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// DIAGNOSTIC (R29-5): per-bucket histogram of bytes copied per promotion
/// (one increment per event in exactly one bucket, per `promotion_byte_bucket`).
/// Read via [`AllocCore::dbg_promotion_bytes_hist`](crate::alloc_core::alloc_core::AllocCore::dbg_promotion_bytes_hist). The buckets are:
/// `[0,4KiB) [4KiB,16KiB) [16KiB,64KiB) [64KiB,128KiB) [128KiB,256KiB)
/// [256KiB,512KiB) [512KiB,1MiB) [1MiB,∞)`. Relaxed.
// R6-T16: written by alloc-stats / build-cfg-gated sites, read by the
// internals diag accessors; suppressed exactly where both are absent.
// Cross-crate boundary (P2.2): `#[doc(hidden)] pub` so the root crate's
// re-export is legal (E0364); hidden from docs.
#[cfg_attr(
    not(any(feature = "alloc-stats", feature = "internals")),
    allow(dead_code)
)]
#[doc(hidden)]
pub static PROMOTION_BYTES_HIST: [core::sync::atomic::AtomicU64; 8] = [
    core::sync::atomic::AtomicU64::new(0),
    core::sync::atomic::AtomicU64::new(0),
    core::sync::atomic::AtomicU64::new(0),
    core::sync::atomic::AtomicU64::new(0),
    core::sync::atomic::AtomicU64::new(0),
    core::sync::atomic::AtomicU64::new(0),
    core::sync::atomic::AtomicU64::new(0),
    core::sync::atomic::AtomicU64::new(0),
];

medium_promotion_reachable! {
    /// DIAGNOSTIC (R29-5): the histogram-bucket index for a given copied-byte
    /// count, matching the [`PROMOTION_BYTES_HIST`] bucket layout documented
    /// above. Cross-crate boundary (P2.2): `#[doc(hidden)] pub` so the root
    /// crate's re-export is legal (E0364); the single increment site
    /// (`try_promote_to_large`)
    /// and the accessor agree on bucket boundaries by construction. Gated on
    /// `bench-internals` (unlike the statics above, which stay always-compiled
    /// so the always-available `dbg_promotion_*` accessors have a stable
    /// definition) **AND** on `try_promote_to_large`'s own reachability
    /// predicate (R6-T20: generated by the `medium_promotion_reachable!` macro; the
    /// `bench-internals` term rides as an ordinary `#[cfg]` attribute inside the
    /// invocation): this function's ONLY caller is the
    /// `bench-internals`-gated increment site inside that function, so under any
    /// feature combination where `try_promote_to_large` itself does not compile
    /// (plain `production`, which lacks `bench-internals`; but ALSO
    /// `--all-features`, where `exact-span-large` + `large-reserved-capacity` +
    /// `numa-aware` are simultaneously on and the macro's `any(...)` term
    /// evaluates false) this has zero callers and would otherwise be `dead_code`
    /// (caught by `cargo clippy --all-features -- -D warnings`, a real CI
    /// matrix row, after the narrower `bench-internals`-only gate here missed
    /// it — R29-13/task #444 zero-trust review).
    #[cfg(feature = "bench-internals")]
    #[doc(hidden)]
    #[must_use]
    pub const fn promotion_byte_bucket(bytes: usize) -> usize {
        let b = bytes as u64;
        // [0,4KiB)=0 [4KiB,16KiB)=1 [16KiB,64KiB)=2 [64KiB,128KiB)=3
        // [128KiB,256KiB)=4 [256KiB,512KiB)=5 [512KiB,1MiB)=6 [1MiB,∞)=7
        const KIB: u64 = 1024;
        if b < 4 * KIB {
            0
        } else if b < 16 * KIB {
            1
        } else if b < 64 * KIB {
            2
        } else if b < 128 * KIB {
            3
        } else if b < 256 * KIB {
            4
        } else if b < 512 * KIB {
            5
        } else if b < 1024 * KIB {
            6
        } else {
            7
        }
    }
}

/// Process-wide count of frees dropped because address-only lookup found no
/// matching live route or the pinned terminal sidecar rejected publication.
/// Not an exhaustive invalid-free or layout-mismatch detector; callers still
/// must provide a current allocation and exact layout. Local (own-thread)
/// no-op rejections — interior Large frees, double-free oracles, hardened
/// layout/kind rejects — are NOT counted here (R6-T55); they live in
/// [`LOCAL_REJECT_FREES`]. Surfaced as
/// `AllocStats::foreign_or_unroutable_frees`
/// via `AllocCore::foreign_or_unroutable_frees`.
///
/// `HeapCore::publish_foreign` increments route-rejection branches
/// unconditionally. Standalone `AllocCore::dealloc` counts its rejected
/// foreign branch when `alloc-stats` is enabled.
///
/// A healthy program keeps this at `0`. Relaxed: diagnostic only.
// R6-T16: bumped by the alloc-xthread/alloc-stats publish paths and read by
// the AllocStats backing accessor; suppressed where all are absent.
/// Cross-crate boundary (P2.2): incremented by the root crate's
/// `registry/heap_core_xthread/routing.rs` publish_foreign path.
#[cfg_attr(
    not(any(
        feature = "alloc-xthread",
        feature = "alloc-stats",
        feature = "internals"
    )),
    allow(dead_code)
)]
#[cfg(feature = "alloc-core")]
#[doc(hidden)]
pub static FOREIGN_OR_UNROUTABLE_FREES: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// R6-T55 (R6-CR-10): process-wide count of LOCAL frees rejected as counted
/// no-ops — an interior-address Large free rejected on the owner's own path
/// (`AllocCore::dealloc_large_at_base`, the `small_free_guard` Large pre-route)
/// and the guard chain's `RejectNoOp` outcomes (M2 double-free oracles,
/// hardened layout/kind violations). Deliberately NOT part of
/// `AllocStats::foreign_or_unroutable_frees`:
/// that public field stays a pure route-health signal (lookup miss or rejected
/// terminal publication), exactly as its doc reads — counting the local
/// interior Large reject there mixed routing health with caller misuse
/// (R6-CR-10). Increments are gated behind `internals`/`bench-internals`
/// (measurement-only, the `CONTAINS_BASE_TIER1_HITS` convention); a plain
/// `production` build counts local rejects nowhere. Read via
/// `AllocCore::dbg_local_reject_frees`. Relaxed: diagnostic only.
/// Cross-crate boundary (P2.2): incremented by the root crate's
/// `registry/heap_core/free/dealloc_own_base.rs` guard chain.
#[cfg(feature = "alloc-core")]
#[cfg_attr(
    not(any(feature = "internals", feature = "bench-internals")),
    allow(dead_code)
)]
#[doc(hidden)]
pub static LOCAL_REJECT_FREES: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

// TEST/DIAGNOSTIC-ONLY (task D1 → 0.4.x task #133): large-cache HIT
// counter. Originally a single process-wide `static AtomicU64`, bumped by
// EVERY heap's `alloc_large` cache-hit path — a contended `lock xadd` on a
// path that is architecturally per-heap (each `AllocCore` lives inside one
// `HeapCore`, which lives on one thread's registry slot). Under MT this
// counter's cache line ping-ponged across cores on every large-cache hit —
// directly on the hot path of the crate's flagship workload (large-object
// churn, e.g. shamir-db), perf regression #133.
//
// Fix: the counter is now a PER-HEAP field (`AllocCore::large_cache_hits`,
// see below), incremented only by its owning `AllocCore`'s (and therefore
// that heap's owning thread's) own calls — never shared with another
// heap's cache line. It stays an `AtomicU64` (Relaxed) rather than a plain
// `u64` because the process-global VIEW
// (`registry::heap_registry::large_cache_hits_total`, aggregated into
// `SeferAlloc::stats()`) reads every live heap's counter from whatever
// thread calls `stats()` — a plain `u64` written by the owner and read by
// a different thread without synchronisation would be a data race (UB);
// `Relaxed` on both sides is sound for a diagnostic counter with no
// ordering requirement (the same pattern as `DBG_LARGE_XTHREAD_RECLAIMED`
// and the new `HeapCore::tcache_hits`), and needs no `unsafe` — safe-Rust
// atomics all the way, consistent with this module carrying no
// `#![allow(unsafe_code)]` of its own (the crate's `forbid(unsafe_code)`
// applies only without `experimental`/`alloc-core`; this file only exists
// under `alloc-core`, so it is `deny(unsafe_code)`-clean here, not
// `forbid`-clean — see `src/lib.rs`, oxx R2-07).
//
// TASK W3 (0.3.0) — the counter STORAGE moved out of `AllocCore` and into the
// owning `HeapSlot` (`HeapSlot::large_cache_hits`), closing a formal aliasing
// gap: the process-wide aggregator (`large_cache_hits_total`) used to
// materialise a shared `&HeapCore`/`&AllocCore` (`(*heap_ptr).core
// .dbg_large_cache_hits()`) over a struct the OWNING thread concurrently holds
// a protected `&mut` into — a foreign-read of a protected `Unique`, UB under
// Stacked Borrows. The counter now lives in the `Sync` slot; the owner reaches
// it through a SAFE `Option<&'static AtomicU64>` handle (a raw pointer would
// be a hard `deny(unsafe_code)` error — this module carries no
// `#![allow(unsafe_code)]`; the crate's `forbid(unsafe_code)` does not apply
// here, since this file only exists under `alloc-core` — see `src/lib.rs`,
// oxx R2-07), planted when the active lease binds. See `HeapSlot::large_cache_hits`.
#[cfg(feature = "alloc-decommit")]
pub(in crate::alloc_core) type LargeCacheHitCounter = core::sync::atomic::AtomicU64;

/// B4-M (P1-2): magazine-refill event counter — bumped once per
/// `AllocCore::refill_class_bump_impl` call whose `issue_state` is
/// [`StateByte::MAG`](crate::alloc_core::state_byte::StateByte::MAG)
/// (i.e. only magazine refills; batch-API refills commit LIVE and are not
/// counted). Companion of [`S1_MAG_BYTE_WRITES`]. Read via
/// `AllocCore::dbg_s1_refill_events`. `bench-internals`-gated (the
/// `CONTAINS_BASE_TIER1_HITS` convention): never reachable in a plain
/// production build. Relaxed: diagnostic only.
#[cfg(feature = "bench-internals")]
pub(crate) static S1_REFILL_EVENTS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// B4-M (P1-2): count of MAG state-byte writes performed by the substrate
/// refill itself — `try_drain_freelist_batch` and `try_carve_batch` add their
/// committed block count once per call when `issue_state == MAG` (equal to
/// one per `meta.state_byte().write(.., MAG)`). Under S1 the retained
/// magazine blocks' MAG bytes are written HERE; the full-revert mutant (drain
/// LIVE + the old `finish_magazine_refill` MAG loop) drives this to 0 for the
/// same end-state bytes, which is what
/// `tests/b4_micro_s1_refill_mag_bytes.rs` pins. Companion of
/// [`S1_REFILL_EVENTS`]. Same gating/ordering convention.
#[cfg(feature = "bench-internals")]
pub(crate) static S1_MAG_BYTE_WRITES: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// B4-M (P1-2): null frees that reached `HeapCore::publish_foreign`'s null
/// tail guard (`if ptr.is_null() { return; }`) — the X-null no-op oracle.
/// Counted inside the null branch only, so non-null frees pay nothing even
/// under `bench-internals`. Relaxed: diagnostic only.
/// Cross-crate boundary (P2.2): incremented by the root crate's
/// `registry/heap_core_xthread/routing.rs` publish path.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static XNULL_NULL_TAIL_GUARD: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

// ── Task #366: realloc observability (bench-internals only) ──────────────────
//
// Process-wide Relaxed diagnostic counters for the `GlobalAlloc::realloc`
// face. Storage itself is gated `bench-internals`: each `REALLOC_*` static
// below is `#[cfg(feature = "bench-internals")]`, so ordinary builds neither
// read nor write them and no
// non-cfg branch is added to any hot path. Ordering is Relaxed everywhere: a
// diagnostic count, never a synchronization primitive.

/// DIAGNOSTIC (task #366): process-wide count of realloc API calls with a
/// non-null `ptr` (null-`ptr` realloc is an alloc request, not a resize).
/// Counted at the two non-overlapping entry points — `HeapCore::realloc` and
/// `AllocCore::realloc` (the latter never delegates from the former) — plus
/// the `exact-object-proto` root bypass, so each API call counts exactly once.
/// Read via `SeferAlloc::dbg_realloc_counters`. Relaxed.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static REALLOC_CALLS: core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);

/// DIAGNOSTIC (task #366): successful IN-PLACE GROWTHS — `OPT-F` same-class
/// Small carve and `OPT-G` Large grow-in-span / reserved-capacity commit,
/// counted only when strictly growing (`new_size > old_layout.size()`);
/// same-size in-place resizes and same-class Small shrinks are NOT counted.
/// These are NOT moves and never contribute to [`REALLOC_MOVE_BYTES`].
/// Relaxed.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static REALLOC_INPLACE_OK: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// DIAGNOSTIC (task #366): successful moves whose fresh destination block is
/// Small (a known-class `alloc_with_class` destination). Relaxed.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static REALLOC_MOVE_DEST_SMALL: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// DIAGNOSTIC (task #366): successful moves whose fresh destination is a
/// Large mapping carved through the dedicated move helper with
/// `ReservationOrigin::ReallocMove` (move legs and the Small→Large
/// promotion — the promotion's destination is a fresh `ReallocMove`-origin
/// Large mapping by construction). Relaxed.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static REALLOC_MOVE_DEST_LARGE_REALLOC_MOVE: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// DIAGNOSTIC (task #366): successful moves whose fresh destination came
/// from the ordinary `alloc` route and therefore carries
/// `ReservationOrigin::Alloc` — exactly the `exact-object-proto` narrow
/// realloc path, which is outside the `ThpOrigins` realloc-move contract
/// (see `global_alloc.rs`'s proto comment). Relaxed.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static REALLOC_MOVE_DEST_LARGE_ALLOC: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// DIAGNOSTIC (task #392): successful-move ORIGIN total for
/// `ReservationOrigin::ReallocMove` destinations — every successful move
/// whose fresh destination was carved through the dedicated move helpers
/// (`alloc_large_move_leg` / the Small→Large promotion), counted across BOTH
/// destination classes. Small/ReallocMove is derivable as this value minus
/// [`REALLOC_MOVE_DEST_LARGE_REALLOC_MOVE`]. Relaxed.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static REALLOC_MOVE_ORIGIN_REALLOC_MOVE: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// DIAGNOSTIC (task #392): successful-move ORIGIN total for
/// `ReservationOrigin::Alloc` destinations — every successful move whose
/// fresh destination came from the ordinary `alloc` route (the
/// `exact-object-proto` narrow path only), counted across BOTH destination
/// classes. Small/Alloc is derivable as this value minus
/// [`REALLOC_MOVE_DEST_LARGE_ALLOC`]. Relaxed.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static REALLOC_MOVE_ORIGIN_ALLOC: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// DIAGNOSTIC (task #366): cumulative bytes copied by all successful moves
/// counted by the three `REALLOC_MOVE_*` statics — `min(old, new)` on the
/// move legs, the promotion's actual copied size (`old_layout.size()`, which
/// is `min(old, new)` for its grow-only precondition). In-place successes
/// contribute nothing. Failed allocations and in-place growth are never
/// counted here (increments sit at the copy sites, after the destination
/// allocation succeeded). Relaxed.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static REALLOC_MOVE_BYTES: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// Increment helper (task #366/#392): one successful move of `copied` bytes
/// to a Small (`large_dest == false`) or Large (`true`) destination carved
/// through the ReallocMove-origin move route. `#[inline]` so the
/// bench-internals increment compiles to the same fetch_adds a hand-written
/// site would produce; the single call site per move leg keeps the leg
/// bodies untouched.
#[cfg(feature = "bench-internals")]
#[inline]
pub fn note_realloc_move(large_dest: bool, copied: u64) {
    use core::sync::atomic::Ordering;
    if large_dest {
        REALLOC_MOVE_DEST_LARGE_REALLOC_MOVE.fetch_add(1, Ordering::Relaxed);
    } else {
        REALLOC_MOVE_DEST_SMALL.fetch_add(1, Ordering::Relaxed);
    }
    REALLOC_MOVE_ORIGIN_REALLOC_MOVE.fetch_add(1, Ordering::Relaxed);
    REALLOC_MOVE_BYTES.fetch_add(copied, Ordering::Relaxed);
}

/// Shared destination predicate (task #392): does a fresh destination of
/// `new_size`/`align` classify as Large under the allocator's normal
/// size-class predicate — the exact `classify(size.max(MIN_BLOCK), align)`
/// call `alloc_realloc_move` (and `alloc`) performs
/// (`SizeClasses::class_for(..)` returning `None` ⇔ Large)?
#[cfg(feature = "bench-internals")]
#[inline]
fn realloc_move_dest_is_large(new_size: usize, align: usize) -> bool {
    crate::alloc_core::size_classes::SizeClasses::class_for(
        new_size.max(crate::alloc_core::size_classes::MIN_BLOCK),
        align,
    )
    .is_none()
}

/// Increment helper (task #392): one successful move leg at an
/// `AllocCore`-substrate copy site (the `AllocCore::realloc` move in
/// `mem_impl.rs`) whose fresh destination was carved by `alloc_realloc_move`:
/// a Large destination there carries `ReservationOrigin::ReallocMove` by
/// construction, so the classification routes it to the ReallocMove-origin
/// slot, Small to the Small slot. This move helper itself never bumps
/// [`REALLOC_CALLS`]; call-count ownership sits at the non-overlapping
/// `HeapCore::realloc` / `AllocCore::realloc` entry points plus the
/// `exact-object-proto` root bypass, so a `SeferAlloc` realloc flowing
/// through this leg is never double-counted.
#[cfg(feature = "bench-internals")]
#[inline]
pub fn note_realloc_move_classified(new_size: usize, align: usize, copied: u64) {
    note_realloc_move(realloc_move_dest_is_large(new_size, align), copied);
}

/// Increment helper (task #392): one successful move whose fresh destination
/// came from the ordinary `alloc` route (`ReservationOrigin::Alloc` — the
/// `exact-object-proto` narrow path only): a destination classifying Large
/// under the allocator's normal size-class predicate counts in the
/// Alloc-origin Large slot, otherwise in the Small slot — regardless of the
/// raw `new_size` magnitude.
#[cfg(feature = "bench-internals")]
#[inline]
pub fn note_realloc_move_alloc_dest(new_size: usize, align: usize, copied: u64) {
    use core::sync::atomic::Ordering;
    if realloc_move_dest_is_large(new_size, align) {
        REALLOC_MOVE_DEST_LARGE_ALLOC.fetch_add(1, Ordering::Relaxed);
    } else {
        REALLOC_MOVE_DEST_SMALL.fetch_add(1, Ordering::Relaxed);
    }
    REALLOC_MOVE_ORIGIN_ALLOC.fetch_add(1, Ordering::Relaxed);
    REALLOC_MOVE_BYTES.fetch_add(copied, Ordering::Relaxed);
}

/// Increment helper (task #366): one realloc API call attempt (non-null
/// `ptr`), counted at the non-overlapping entry points (`HeapCore::realloc`,
/// `AllocCore::realloc`, and the `exact-object-proto` root bypass) so each
/// API call counts exactly once without double-counting the normal
/// `SeferAlloc` → `HeapCore` route.
#[cfg(feature = "bench-internals")]
#[inline]
pub fn note_realloc_call() {
    REALLOC_CALLS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
}

/// Increment helper (task #366): one successful in-place GROWTH (OPT-F /
/// OPT-G / reserved-capacity commit success arm with strict growth, i.e.
/// `new_size > old_layout.size()`). Callers gate on strict growth before
/// calling; same-size and shrink outcomes must NOT reach this.
#[cfg(feature = "bench-internals")]
#[inline]
pub fn note_realloc_inplace_ok() {
    REALLOC_INPLACE_OK.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
}
