//! P422/task #391 — `LargeCacheMode::IdleRelease` runtime: opt-in
//! owner-idle-release policy for the Large cache (design
//! `docs/perf/P416_LARGE_CACHE_GRADUAL_RELEASE_DESIGN.md` §4.2, notes
//! `docs/perf/P422_IDLE_RELEASE_IMPLEMENTATION_NOTES.md` §2/§3).
//!
//! Compiled ONLY under
//! `all(feature = "alloc-decommit", feature = "large-cache-idle-release", not(feature = "large-cache-adaptive"), not(feature = "numa-aware"))`
//! — the mode variant itself is cfg-excluded under the adaptive/numa
//! combinations (the exclusions and their rationale live in the stage-1
//! flag/API chunk and P422 §3), so a resolved `IdleRelease` mode cannot even
//! exist in those builds and no defensive runtime gating beyond this module
//! cfg is needed. WITHOUT the idle feature this whole module does not exist:
//! the `maybe_decay_large_cache` dispatch that calls into it is `#[cfg]`-ed
//! out at the exact same predicate, so the default `Lazy` path keeps its
//! pre-existing machine code unchanged (the strict zero-cost requirement;
//! the enabled-mode `Lazy` dispatch compare is a separate, documented cost).
//!
//! Semantics (P416 §4.2, verbatim obligations):
//! 1. `last_decay_tick: Option<Instant>` is REUSED as the last-Large-activity
//!    timestamp, mode-exclusive: only when the resolved mode is
//!    `IdleRelease`. The first eligible owner event ARMS it (prime only, no
//!    eviction); every Large alloc/free/reclaim refreshes it. No new
//!    `HeapCore`/`AllocCore` field, no per-entry timestamps.
//! 2. Elapsed < quiet interval (`decay_config.decay_interval`, the existing
//!    `decay_interval_ms`) → refresh the timestamp and return without
//!    eviction: only uninterrupted quiet qualifies.
//! 3. Elapsed >= interval → attempt EXACTLY ONE FIFO-oldest whole cached
//!    reservation release (`evict_one_oldest`), regardless of headroom/budget
//!    — the deliberate floor override (P416 §2 "Important floor interaction").
//!    Never a partial unmap/decommit, never a loop or drain: one victim
//!    maximum per qualifying event. The THP charge returns only inside the
//!    existing confirmed-native-release code (`release_large_mapping`), which
//!    this path reuses unchanged.
//! 4. The timestamp is refreshed to `now` whether a victim existed or not:
//!    another release requires a fresh full quiet interval plus a later owner
//!    event. Admission-pressure FIFO eviction and `Lazy` decay are separate
//!    mechanisms and are untouched.
//! 5. `decay_interval_ms == 0` is NOT a documented runtime conflict for
//!    `IdleRelease`: `LargeCacheConfig::resolved_decay_interval` clamps an
//!    explicit zero to the default interval at resolution time (an ordinary,
//!    non-const, infallible fn — see P422's interval-zero clamp), so the
//!    runtime zero branch below is DEFENSIVE ONLY: it can be reached solely
//!    by direct internal/debug overrides that bypass resolution. Configuration
//!    remains infallible by contract (there is no config `Result`), and
//!    `config_conflicts_total`'s contract is re-claim/fallback policy
//!    mismatch only. In that defensive branch the conflict NEVER evicts (it
//!    must not inherit Lazy's "tick on every operation" meaning and return
//!    every span); the activity timer is primed/refreshed as usual and every
//!    owner event observed under the zero interval increments the bench-
//!    internals diagnostic `LARGE_CACHE_IDLE_INTERVAL_ZERO_CONFLICTS` (never
//!    a shared production counter, never a panic).
//! 6. Dispatch shape (code-verified): the caller
//!    (`maybe_decay_large_cache`) early-returns into this policy BEFORE the
//!    sole `run_decay_step`, so `headroom_bytes` and `decay_rate_percent`
//!    do NOT govern the timed release below (deliberate floor override;
//!    rule 3). FIFO eviction under budget pressure is a separate mechanism;
//!    the two config fields stay saved and participate in config comparison
//!    on reclaim/fallback (`live_config_matches`).

// Bench-internals counters: cfg-matched to the statics' own predicate (they
// do not exist without `bench-internals`).
#[cfg(all(
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
use crate::alloc_core::alloc_core::{
    LARGE_CACHE_IDLE_INTERVAL_ZERO_CONFLICTS, LARGE_CACHE_IDLE_RELEASES,
};
use crate::alloc_core::large_cache_mode::LargeCacheMode;

impl super::super::alloc_core::AllocCore {
    /// Idle-policy tick at the existing `maybe_decay_large_cache` decision
    /// point (called ONLY from the idle-mode dispatch there; the `Lazy`
    /// fast-path/stride/catch-up machinery below that dispatch is untouched).
    ///
    /// Unlike `Lazy`, this path reads the clock on EVERY eligible owner
    /// event (no headroom fast-exit, no R32-8 stride throttle): the idle
    /// rule "elapsed < interval → refresh and return" needs a real elapsed
    /// reading per event, and the deliberate floor override means the
    /// headroom guard would wrongly suppress releases below target. That
    /// clock-read cost exists only when the opt-in mode is selected at
    /// runtime (and the whole module only exists with the opt-in feature).
    #[cfg(feature = "alloc-decommit")]
    pub(in crate::alloc_core) fn maybe_idle_release_large_cache(&mut self) {
        debug_assert!(matches!(self.large_cache_mode, LargeCacheMode::IdleRelease));
        let now = std::time::Instant::now();
        let interval = self.decay_config.decay_interval;
        // Rule 5: interval-zero is unreachable via resolved configs (the
        // resolver clamps explicit zero to the default for IdleRelease), so
        // this branch is defensive-only (direct internal/debug overrides):
        // fail-closed diagnostic, never evict.
        // Checked BEFORE the first-event timer-arming early return so the
        // conflict diagnostic increments on EVERY owner event, including the
        // very first one (which would otherwise return below without ever
        // reaching this check). Timer priming semantics are identical.
        if interval.is_zero() {
            self.last_decay_tick = Some(now);
            #[cfg(feature = "bench-internals")]
            LARGE_CACHE_IDLE_INTERVAL_ZERO_CONFLICTS
                .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            return;
        }
        let Some(tick) = self.last_decay_tick else {
            // Rule 1: first eligible event arms the timer; no eviction.
            self.last_decay_tick = Some(now);
            return;
        };
        // Rule 2: still quiet — refresh the activity timestamp and return.
        if now.duration_since(tick) < interval {
            self.last_decay_tick = Some(now);
            return;
        }
        // Rules 3+4: a full quiet interval elapsed on a qualifying owner
        // event. Refresh the timestamp FIRST-AND-ALWAYS (victim or not), then
        // attempt exactly one FIFO-oldest whole-span eviction, even at or
        // below the headroom/budget floor. `evict_one_oldest` performs one
        // bounded FIFO victim selection and the full lifecycle release
        // (cached generation transition → whole native release → THP charge
        // returned only on confirmed release); `false` means the cache was
        // already empty — never a loop, never a partial release.
        self.last_decay_tick = Some(now);
        #[cfg(feature = "bench-internals")]
        {
            if self.evict_one_oldest_tagged(aligned_vmem::AdviceReleaseCause::IDLE_RELEASE) {
                LARGE_CACHE_IDLE_RELEASES.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            }
        }
        #[cfg(not(feature = "bench-internals"))]
        {
            self.evict_one_oldest();
        }
    }

    /// TEST/DIAGNOSTIC-ONLY (P422/task #391): process-wide count of
    /// IdleRelease policy evictions ATTEMPTED (one FIFO-oldest whole cached
    /// span per qualifying owner event after a full quiet interval). Not a
    /// confirmed-native-release count: pair it with the bench-internals
    /// AdviceCapture RELEASED events tagged
    /// `aligned_vmem::AdviceReleaseCause::IDLE_RELEASE`, whose `confirmed`
    /// flag reports the OS outcome (attempted / confirmed / failed-unknown
    /// stay distinct; the THP ledger refunds success-only in the existing
    /// confirmed-release code). Zero in every other build.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_large_cache_idle_release_count() -> u64 {
        LARGE_CACHE_IDLE_RELEASES.load(core::sync::atomic::Ordering::Relaxed)
    }

    /// TEST/DIAGNOSTIC-ONLY (P422/task #391): process-wide count of owner
    /// events observed under the defensive IdleRelease ×
    /// `decay_interval_ms == 0` path — reachable only via direct
    /// internal/debug overrides that bypass config resolution (e.g.
    /// `dbg_set_decay_config`), not via ordinary builder config
    /// (fail-closed: the idle policy never evicts in that configuration —
    /// it only primes/refreshes the activity timer, so it cannot degenerate
    /// into "evict on every event"). This is
    /// a NEW bench-internals diagnostic, NOT `config_conflicts_total`,
    /// whose re-claim/fallback mismatch contract cannot record such
    /// conflicts (P422 §8, item 2). This accessor only exists in builds with
    /// the internals + bench-internals + idle-release feature conjunction;
    /// within such a build it counts events only under the direct override
    /// above, and it remains zero in every non-conflicting IdleRelease
    /// configuration.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "bench-internals")]
    #[must_use]
    pub fn dbg_large_cache_idle_interval_zero_conflicts() -> u64 {
        LARGE_CACHE_IDLE_INTERVAL_ZERO_CONFLICTS.load(core::sync::atomic::Ordering::Relaxed)
    }
}
