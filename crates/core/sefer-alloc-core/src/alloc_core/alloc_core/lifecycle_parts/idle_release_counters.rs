//! P422/task #391 IdleRelease diagnostic statics, mechanically split out of
//! [`counters`](super::counters) (pure code movement, no behavior changed) to
//! keep `counters.rs` within the `verify-structure-limits` line budget.
//!
//! Every static here is cfg-gated with the same predicate as at its former
//! location; the path-parity re-exports at the pre-split path
//! (`alloc_core::alloc_core`) live in the parent `mod.rs`.

/// P422/task #391 — bench-internals path-activation oracle for the opt-in
/// `LargeCacheMode::IdleRelease` policy (feature `large-cache-idle-release`,
/// only without `large-cache-adaptive`/`numa-aware`): count of qualifying
/// owner events on which the idle policy EVICTED one FIFO-oldest whole cached
/// span (elapsed >= quiet interval; `evict_one_oldest` found a victim and the
/// native release attempt was issued). This is an ATTEMPTED-release counter:
/// native confirmation lives only in the bench-internals AdviceCapture
/// RELEASED event tagged with `AdviceReleaseCause::IDLE_RELEASE` (whose
/// `confirmed` flag reports the OS outcome separately). The idle counter and
/// the cause tag must be read together; neither alone proves a native
/// release. Never read by allocator logic; zero/untouched in every other
/// build (the whole increment site is cfg-excluded without the idle feature).
/// Read via `AllocCore::dbg_large_cache_idle_release_count`.
#[cfg(all(
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub(in crate::alloc_core) static LARGE_CACHE_IDLE_RELEASES: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// P422/task #391 — bench-internals diagnostic for the defensive
/// IdleRelease × `decay_interval_ms == 0` path (P416 §4.1
/// line 58; P422 §2 rule 5, §8 item 2). This is deliberately NOT
/// `config_conflicts_total`: that counter's contract is re-claim/fallback
/// policy mismatch only (first-wins materialization) and never records
/// such conflicts, so a
/// NEW bench-internals counter is used instead (P422 §8 item 2). Ordinary
/// builder config never produces a resolved zero interval under
/// IdleRelease — `resolved_decay_interval()` clamps it at config
/// resolution — so this path is reachable only via direct internal/debug
/// overrides that bypass resolution. Under this defensive override, the
/// runtime zero quiet interval is treated fail-closed:
/// the idle policy NEVER evicts in that configuration (it primes/refreshes
/// the activity timer only, so it cannot degenerate into "evict on every
/// event"); every owner event observed under the override increments this
/// counter. Process-wide static (outside `HeapCore`; no layout change).
/// Read via `AllocCore::dbg_large_cache_idle_interval_zero_conflicts`.
#[cfg(all(
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub(in crate::alloc_core) static LARGE_CACHE_IDLE_INTERVAL_ZERO_CONFLICTS:
    core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);
