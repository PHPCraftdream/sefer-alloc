//! [`LargeCacheMode`] — the operating-mode enum for the per-shard large-segment
//! free-cache (feature = `alloc-decommit`).
//!
//! Extracted verbatim from `alloc_core.rs` (task #27, one-export-per-file
//! maintainability split). This is a self-contained data enum — no methods, no
//! private helpers — referenced by [`crate::large_cache_config::LargeCacheConfig`]
//! (its `mode` field/setter), by the `AllocCore` shard's `large_cache_mode`
//! field, and by the `dbg_large_cache_mode` test seam. Re-exported at the crate
//! root as `sefer_alloc::LargeCacheMode` via `alloc_core::mod.rs` and `lib.rs`.

/// The large-cache operating mode.
///
/// `Lazy` is the default and the mode with implemented behaviour.
///
/// The enum is marked `#[non_exhaustive]` as a deliberate forward-compatibility
/// seam: a real future background-scavenger implementation can add the
/// corresponding variant(s) (e.g. a `Background` mode that visits idle shards
/// on a timer) as a *non-breaking* addition rather than another breaking
/// change. Earlier pre-1.0 revisions of this enum carried `Background`/`Both`
/// variants that were never implemented — they silently degraded to `Lazy` and
/// were later briefly made to panic, which itself conflicted with the crate's
/// never-panics entry-point guarantee (the panic was reachable lazily through
/// `GlobalAlloc::alloc`). Removing them outright ("make invalid states
/// unrepresentable"; see `docs/reviews/2026-07-12-round3-remediation-plan.md`,
/// решение №2) closes that gap at the type level. Set via
/// [`LargeCacheConfig::mode`].
///
/// [`LargeCacheConfig::mode`]: crate::large_cache_config::LargeCacheConfig::mode
#[cfg(feature = "alloc-decommit")]
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
#[non_exhaustive]
pub enum LargeCacheMode {
    /// Default: Phase 2 lazy decay only. No background thread. Identical to
    /// pre-Phase-3 behaviour; all existing tests continue to pass unchanged.
    Lazy,

    /// Opt-in owner-idle-release mode (task #391; design
    /// `docs/perf/P416_LARGE_CACHE_GRADUAL_RELEASE_DESIGN.md` §4, notes
    /// `docs/perf/P422_IDLE_RELEASE_IMPLEMENTATION_NOTES.md` §1–§3, runtime
    /// decisions §9).
    /// Compiled only under
    /// `all(feature = "large-cache-idle-release", not(feature =
    /// "large-cache-adaptive"), not(feature = "numa-aware"))`
    /// — off by default and never part of `production` (which implies
    /// `large-cache-adaptive`, so production builds cannot select it);
    /// unavailable under both excluded combinations
    /// (`large-cache-idle-release` + `large-cache-adaptive`, and
    /// `large-cache-idle-release` + `numa-aware`).
    /// Select via `LargeCacheConfig::new(CachedPayloadDecommit::Keep).release_after_idle()` (the sole
    /// opt-in handle; do not construct the variant directly — the constructor
    /// is the reviewed spelling). No public config field is added; this
    /// variant is encoded entirely in the existing `mode` field.
    ///
    /// ## Scope
    ///
    /// **Per-heap/per-shard owner caches plus one shared fallback
    /// exception.** The policy operates on the owning
    /// thread's private `AllocCore` Large cache: each owner heap applies
    /// the policy to its own cached spans independently. Exception: when a
    /// `SeferAlloc` falls back to the process-shared fallback heap, the
    /// requesting allocator's config is passed to that fallback
    /// (`SeferAlloc::with_fallback_heap` → `fallback::with_heap_config` →
    /// `HeapCore::new_with_config`), so this mode may apply there too, and
    /// the first materialized resolved
    /// policy wins process-wide — later requests reuse it, mismatched
    /// resolved policies do not replace it and increment the conflict
    /// counter (see `src/global/sefer_alloc/core.rs` and
    /// `crates/core/sefer-registry/src/fallback.rs`). This shared-fallback
    /// exception is distinct from the registry owner-cache maintenance
    /// pass: registry maintenance never takes over a live owner's private
    /// cache.
    ///
    /// ## Owner-event limitation (no autonomous release)
    ///
    /// Release is **idle-triggered but owner-event-driven**: it fires on the
    /// first eligible Large allocator operation (alloc/free/reclaim on the
    /// owning thread) *after* a full quiet interval (the existing
    /// `decay_interval_ms`, default 1000 ms). A live owner that receives no
    /// calls releases nothing — no background thread, worker, maintenance
    /// takeover, or poll hook exists for this mode (P416 §5; the registry
    /// maintenance pass never takes over a live owner's private cache). With no
    /// subsequent owner operation, cached spans are retained indefinitely.
    /// For a known request-phase boundary, the existing explicit
    /// `trim_current_thread()` full trim is the simpler alternative.
    ///
    /// ## Whole-span policy and floor override
    ///
    /// Each qualifying event releases **at most one** FIFO-oldest cached
    /// span, as a **whole reservation** — never a partial unmap/decommit.
    /// Code-verified dispatch shape: under this mode
    /// `maybe_decay_large_cache` takes an early return into the idle policy
    /// BEFORE the sole `run_decay_step`, so `headroom_bytes` and
    /// `decay_rate_percent` do NOT govern the timed release: the headroom
    /// target is deliberately overridden and the eviction runs even when
    /// cached bytes are at or below the configured
    /// `headroom_bytes`/budget floor (P416 §2 "Important floor interaction";
    /// idle alone reclaims 0 KiB under `Lazy` — R29-13). FIFO eviction under
    /// budget pressure is a separate mechanism, not this timed release. The
    /// two fields remain saved in the config and participate in config
    /// comparison on reclaim/fallback (`live_config_matches`), they are only
    /// inert for this mode's timed release. The timestamp is
    /// refreshed whether a victim existed or not, so another release needs a
    /// fresh full quiet interval plus a later owner event; the policy never
    /// loops or drains (admission-pressure FIFO eviction and `Lazy` decay
    /// keep their separate, unchanged behaviour).
    ///
    /// ## `decay_interval_ms == 0` resolution-time clamp (not a runtime conflict)
    ///
    /// An explicitly zero interval is clamped at config resolution: ordinary
    /// configs resolve `0` to [`DEFAULT_DECAY_INTERVAL_MS`] when the resolved
    /// mode is `IdleRelease` (see `resolved_decay_interval` and the shared
    /// P422 clamp doc included by `decay_interval_ms`), so a normal resolved
    /// config never presents a zero interval here. The runtime interval-zero
    /// guard/counter is defensive only — reachable via direct internal/debug
    /// override (e.g. the `dbg_set_decay_config` debug seam), not via a
    /// normal builder config — and is NOT rejected and does NOT panic:
    /// configuration is infallible by contract (P422 §8, item 2). Under
    /// that defensive path the idle policy never evicts and only
    /// primes/refreshes the timer per event. The mode retains its idle
    /// limitation: with no subsequent owner operation, nothing is released.
    ///
    /// ## Measured cost and benefit (P422; opt-in, no default conclusion)
    ///
    /// Releasing a span returns committed memory to the OS (RSS retention
    /// benefit after quiet intervals) at a measured post-idle phase cost:
    /// P422's instrumented judge (the G1 idle judge WITHOUT
    /// `#[global_allocator]`, not a production measurement) showed the first
    /// post-pause 8 MiB operation at 0.63–0.98 ms/op across the three
    /// treatments vs 0.13–0.14 ms/op for their same-profile `Lazy` controls,
    /// alongside a confirmed benefit of 4–8 MiB of usable cache bytes
    /// returned per confirmed idle release and a lower net RSS change of the
    /// whole paired operation (−3.80/−7.56/−7.56 MiB =
    /// −1.63/−1.71/−1.71%; that delta is the RSS change of the whole
    /// operation, not a released-byte count). The 12 MiB gauge decrease
    /// remaining after subtracting the idle-released usable bytes from
    /// each treatment's ck2→ck3 decline (treatment: default 228→212 MiB,
    /// a 16 MiB drop with 4 MiB idle release; cache1g/cache2g 432→412,
    /// a 20 MiB drop with 8 MiB idle release; controls: 228→216 and
    /// 432→420, 12 MiB drops with zero idle release; `total_slots`
    /// unchanged) is consistent with, and strongly supports, a cache hit
    /// in both treatment and control; the whole-run `run_seg_reserved_delta`
    /// totals are identical between paired arms and the treatments'
    /// `run_seg_released_delta` is exactly one greater, matching the pairs
    /// without an extra reservation — but those are whole-run totals, not
    /// operation-window counters, so a fresh reserve during the post-pause
    /// operation is not isolated and is not definitively excluded; the
    /// latency difference is compatible with the synchronous whole-span
    /// release happening inside the same instrumented allocate+touch
    /// operation (the Linux release path reaches `munmap`); no syscall
    /// share or causal time decomposition is
    /// asserted, and `p381_large_cache_hits_delta = 0` for idle-arm
    /// records is NOT hit evidence (`examples/g1_wild_judge/diag.rs:396-402`
    /// maps the idle arms via `_ => 0`). (P416 §9 "Reuse and phase cost"
    /// is the principal trade,
    /// not an implementation detail). Whole-span granularity means the
    /// released amount can be more or less than any byte target. Progress is
    /// bounded: draining a large retained cache takes many qualifying
    /// events/intervals. See
    /// `docs/perf/P422_IDLE_RELEASE_RESULTS.md`
    /// for the full paired evidence; no default conclusion is drawn and the
    /// mode stays strictly opt-in.
    ///
    /// ## Build-matrix exclusions and stage-2 status
    ///
    /// Excluded under `large-cache-adaptive` (its learned-target decay timer
    /// reuses the same `last_decay_tick`/mode-dispatch state this mode
    /// reinterprets; the interaction is unreviewed — P416 §9, P422 §3/§8) and
    /// also cfg-excluded under `numa-aware` (distinct reservation path; the THP
    /// runtime release ledger is cfg-excluded there, so a THP-accounting
    /// claim would be false — P416 §6). **Stage 2 (task #391) is
    /// implemented**: under the enabled feature a stored `IdleRelease`
    /// resolved mode is dispatched at the decay decision point to
    /// `maybe_idle_release_large_cache` (P422 §9); with the feature off the
    /// branch and runtime module do not compile. THP budget semantics are
    /// unchanged: the mapping's charge returns only after a confirmed whole
    /// native release.
    #[cfg(all(
        feature = "large-cache-idle-release",
        not(feature = "large-cache-adaptive"),
        not(feature = "numa-aware")
    ))]
    IdleRelease,
}
