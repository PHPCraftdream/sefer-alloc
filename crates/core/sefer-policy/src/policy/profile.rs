//! [`Profile`] — a small builder over two independent,
//! named, measured axes ([`SmallPoolPolicy`] and
//! [`LargeCachePolicy`]) that together resolve to a
//! [`LargeCacheConfig`] (feature = `alloc-decommit`).
//!
//! ## Why this exists
//!
//! R27-3/R27-4 (small-pool retention/latency) and R30-6 (large-cache
//! headroom hit-rate/latency) each measured a genuine latency-vs-RSS trade
//! on one knob pair. Both trades were previously reachable only as
//! hand-assembled builder recipes buried in README prose (R29-2, task
//! #433) — a caller had to know both knobs existed, know they must move
//! together (the R27-1 no-op trap, `docs/perf/OPEN_ITEMS_ARCHIVE.md`'s
//! 2026-07-28 R27-1 note: `pool_segments` alone is silently clamped by
//! `pool_byte_cap` via `min(pool_segments, pool_byte_cap / SEGMENT)`), and
//! separately track down the large-cache `headroom_bytes` knob.
//!
//! ## R31-9 (task #473): why this is two axes, not three bundled presets
//!
//! The original R30-7 (task #456) shape shipped one flat, closed enum —
//! `Profile::{Rss, Balanced, Throughput}` — that bundled the small-pool
//! choice and the large-cache choice into a single named value per
//! combination actually measured. Two defects were found in that shape:
//!
//! 1. **`Profile::Rss` did not bound RSS.** `headroom_bytes` is an eventual
//!    decay FLOOR, not an admission limit — `budget_bytes` stays `None`
//!    (unbounded) unless set explicitly, decay is event-driven, and idle
//!    alone never reclaims (R29-13: exactly 0 KiB reclaimed across 36/36
//!    idle-window arms). A burst could leave far more than `headroom_bytes`
//!    resident per heap indefinitely, yet the variant's own name promised an
//!    "RSS" outcome. Fixed by dropping the `Rss` name entirely: the low
//!    large-cache-headroom choice is now
//!    [`LargeCachePolicy::LowHeadroom`],
//!    whose own doc states plainly that it is a decay floor, not a cap, and
//!    points to [`LargeCacheConfig::budget_bytes`]
//!    for an actual admission
//!    ceiling.
//! 2. **The old `Profile::Throughput` silently lowered the large-cache
//!    window from 256 MiB to 64 MiB with no same-regime evidence** — at the
//!    time it shipped, R30-6's only benefit-side measurement was AT the 64
//!    MiB boundary (a burst that rounds to exactly 64 MiB), not beyond it.
//!    R31-1 (task #464) has since measured beyond that boundary and found a
//!    real, reproducible 12.5-percentage-point large-cache hit-rate cost
//!    (87.5 % vs 100.0 %) once burst occupancy genuinely exceeds 64 MiB —
//!    the exact regime a workload literally named "throughput" is likely to
//!    hit. Splitting the axes means a caller who wants ONLY the small-pool
//!    latency win ([`SmallPoolPolicy::Throughput`])
//!    no longer has to also
//!    accept the large-cache narrowing as a package deal — and the large
//!    cache's policies
//!    ([`LargeCachePolicy::LowHeadroom`] /
//!    [`LargeCachePolicy::Trimmed64MiB`] /
//!    [`LargeCachePolicy::Default`])
//!    are named and documented for what they measurably cost, not what a
//!    "Throughput"-branded bundle implied.
//!
//! Splitting into two independent axes also fixes the underlying structural
//! problem: bundling meant evidence from ONE workload (small-pool
//! single-thread teardown churn, or large-cache burst/idle) silently set
//! policy for the OTHER, unrelated tier. [`Profile`] now composes
//! [`SmallPoolPolicy`] and
//! [`LargeCachePolicy`] independently — any of the
//! 2×4 combinations is directly constructible, each axis documents its own
//! citations, and a future measured axis value can be added to ONE axis
//! without touching the other.
//!
//! ## R31-3/task #491: `LargeCachePolicy::DiverseTurnover` — a named,
//! explicitly opt-in policy for `large-cache-extended`
//!
//! R31-3 (task #466) re-verified `large-cache-extended`'s turnover win on
//! current `HEAD` (hit rate 33.3 % → 100 %, `t = 127.776`, sign 20/20) and
//! ALSO closed two open questions in the opposite direction: a real,
//! reproducible narrow-working-set scan cost (task #488, `t` up to −13.5),
//! and a per-heap (not process-wide) RSS retention ceiling that scales
//! LINEARLY with concurrently-active heap count (~248 MiB/heap × N heaps,
//! no cross-heap coordination — `AllocCore` is owner-only, neither `Send`
//! nor `Sync`). Task #491 weighed building a process-wide shared budget to
//! bound the multi-heap total and explicitly declined: it would be a new
//! cross-heap synchronization point on a path that has none today, and its
//! own contention cost would need the same measurement rigor as every other
//! perf claim in this crate — a second gate-report-sized undertaking with
//! no standing evidence yet to justify building speculatively (see
//! `docs/perf/OPEN_ITEMS.md` item 30's `large-cache-extended` sub-thread and
//! `LargeCachePolicy::DiverseTurnover`'s own doc comment for the full
//! evidence trail). Instead, task #491 shipped `DiverseTurnover` as a named,
//! explicitly opt-in axis value that states all three costs/benefits inline
//! — a caller choosing it is choosing a measured trade, not getting a
//! silent default change. **The `DiverseTurnover` axis value remains OUT of
//! `production`: even though the `large-cache-extended` Cargo feature is
//! transitively in `production`'s feature graph (via
//! `large-cache-adaptive`, which implies it), `production` does not select
//! `LargeCachePolicy::DiverseTurnover` — its large-cache retention is the
//! learned adaptive mechanism, not the extended turnover policy — and
//! `Profile::DEFAULT` remains
//! `LargeCachePolicy::Default` — this is additive, not a default change.**
//!
//! The low-level [`LargeCacheConfig`] /
//! [`SmallSegmentPoolConfig`] builders
//! remain the full-control escape hatch — [`Profile`] is a convenience
//! layer over them, not a replacement:
//! `LargeCacheConfig::new(CachedPayloadDecommit::Keep).headroom_bytes(n)…`
//! and `SmallSegmentPoolConfig::new().pool_segments(n)…` are always
//! available for exact manual tuning outside the named axis values.
use super::large_cache_policy::LargeCachePolicy;
use super::small_pool_policy::SmallPoolPolicy;
use crate::cached_payload_decommit::CachedPayloadDecommit;
use crate::large_cache_config::LargeCacheConfig;
use crate::small_segment_pool_config::SmallSegmentPoolConfig;

/// A small builder composing the two independent, named, measured
/// configuration axes: [`SmallPoolPolicy`] (small-segment-pool retention)
/// and [`LargeCachePolicy`] (large-cache headroom).
///
/// Construct with [`Profile::new`] (equivalent to
/// [`Profile::DEFAULT`] — both axes at `Default`) and chain
/// [`small_pool`](Self::small_pool) /
/// [`large_cache`](Self::large_cache) to opt into a measured, named
/// alternative on either axis independently. Consume via
/// [`LargeCacheConfig::for_profile`] or `SeferAlloc::with_profile`;
/// both are `const fn`, so a profile can be installed directly in a
/// `#[global_allocator]` `static` initialiser (illustrative, not a doctest
/// per this project's "no doctests" rule):
///
/// ```text
/// use sefer_alloc::{
///     CachedPayloadDecommit, LargeCachePolicy, Profile, SeferAlloc, SmallPoolPolicy,
/// };
///
/// #[global_allocator]
/// static GLOBAL: SeferAlloc = SeferAlloc::with_profile(
///     Profile::new()
///         .small_pool(SmallPoolPolicy::Throughput)
///         .large_cache(LargeCachePolicy::Trimmed64MiB),
///     CachedPayloadDecommit::Keep,
/// );
/// ```
///
/// `Profile` never selects the cached-payload decommit choice; pass
/// `CachedPayloadDecommit::{Keep, Release}` explicitly to `to_config(choice)` /
/// `for_profile(profile, choice)` / `SeferAlloc::with_profile(profile, choice)`.
///
/// For exact manual control beyond these named axis points, the low-level
/// builders remain fully available: [`LargeCacheConfig::new`] +
/// [`SmallSegmentPoolConfig::new`] (via [`LargeCacheConfig::pool`]) —
/// `Profile` is a convenience layer over them, not a replacement. Note
/// that under the `small-pool-adaptive` feature (in `production` since
/// task #282), explicit `pool_segments` / `pool_byte_cap` values govern
/// ONLY the baseline cap — they do NOT bound the pool's adaptive
/// retention ceiling, which is controlled independently by
/// `adaptive_pool_segments` / `adaptive_pool_byte_cap`. To also bound the
/// adaptive ceiling, set those adaptive knobs (or set a baseline knob to
/// `0`, which disables the pool entirely).
///
/// # Scope — what a `Profile` does and does not touch
///
/// A profile selects exactly two independent config axes — the
/// small-segment-pool pair and the large-cache headroom — and nothing else.
/// It does NOT alter the huge-page tuple: the `LargeCacheConfig` THP knobs
/// (mode, minimum bytes, budget, gradient, extent, origins) and the
/// process-wide runtime huge-page policy setter are entirely separate from
/// this type; constructing or installing a profile leaves the config's THP
/// fields unset and never resets or rewrites the active process-wide huge
/// page policy or its publication state. The two axes remain independently
/// settable: all eight 2x4 (SmallPoolPolicy x LargeCachePolicy)
/// combinations are constructible, and setting one axis never changes the
/// other.
///
/// Defaults: `Profile::new` / `Profile::DEFAULT` put both axes at
/// `Default` (`SmallPoolPolicy::Default` = 4 segments / 16 MiB baseline
/// cap; `LargeCachePolicy::Default` = the 256 MiB headroom floor), which
/// resolve to the same small-pool/headroom values as `SeferAlloc::new`'s
/// configuration; the cached-payload decommit choice is supplied separately
/// and is not part of `Profile`.
///
/// # Measurement warning — huge-page evidence does NOT transfer
///
/// The measurements cited for these two axes (small-pool teardown churn;
/// large-cache burst/idle hit-rate and latency) are the only evidence
/// behind profile selection. No THP / huge-page advice measurement applies
/// to a profile choice: the huge-page control studies found mode/threshold
/// trade-offs that depend on workload shape and in several arms failed the
/// per-cell RSS owner rule (P353 report `docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md`,
/// its board `docs/perf/p353/p353_board.md`, and the P358 report
/// `docs/perf/P358_G1_AUTO_USABLE_PREFIX.md`), and none of that
/// evidence measured `Profile` or either of its axes. Do not pick a
/// profile because of huge-page expectations; configure the huge-page
/// tuple or the runtime setter directly instead. As everywhere in this
/// crate, the cited studies are named Linux G1 / direct-harness runs, not
/// production measurements.
#[cfg(feature = "alloc-decommit")]
#[derive(Copy, Clone, Debug, PartialEq, Eq, Hash)]
pub struct Profile {
    small_pool: SmallPoolPolicy,
    large_cache: LargeCachePolicy,
}

#[cfg(feature = "alloc-decommit")]
impl Default for Profile {
    /// Returns [`Profile::DEFAULT`].
    #[inline]
    fn default() -> Self {
        Self::DEFAULT
    }
}

#[cfg(feature = "alloc-decommit")]
impl Profile {
    /// Both axes at `Default` — the same small-pool/headroom values as
    /// `SeferAlloc::new`'s configuration (the cached-payload decommit choice
    /// is supplied separately and is not part of `Profile`). Equivalent to
    /// [`Profile::new`].
    pub const DEFAULT: Self = Self::new();

    /// Construct a profile with both axes at their `production` defaults
    /// (`SmallPoolPolicy::Default` + `LargeCachePolicy::Default` — the
    /// same small-pool/headroom values `SeferAlloc::new` uses; the
    /// cached-payload decommit choice is supplied separately and is not part
    /// of `Profile`). For the small pool
    /// this sets the BASELINE knobs to `(4, 16 MiB)` — these are baseline
    /// values, not a total-retention bound: `Profile::to_config` sets only
    /// the baseline fields, and under the `small-pool-adaptive` feature
    /// (in `production` since task #282) the adaptive retention target
    /// may additionally grow to 64 segments / 256 MiB (its own independent
    /// knobs, left at their defaults here). Chain
    /// [`small_pool`](Self::small_pool) / [`large_cache`](Self::large_cache)
    /// to opt into a named alternative on either axis.
    #[must_use]
    #[inline]
    pub const fn new() -> Self {
        Self {
            small_pool: SmallPoolPolicy::Default,
            large_cache: LargeCachePolicy::Default,
        }
    }

    /// Set the small-segment-pool axis. See [`SmallPoolPolicy`] for what
    /// each value sets and the measured gate reports it is drawn from.
    ///
    /// Default: `SmallPoolPolicy::Default`.
    #[must_use]
    #[inline]
    pub const fn small_pool(mut self, policy: SmallPoolPolicy) -> Self {
        self.small_pool = policy;
        self
    }

    /// Set the large-cache-headroom axis. See [`LargeCachePolicy`] for what
    /// each value sets, the measured gate reports it is drawn from, and —
    /// importantly — why this is a decay floor, not an RSS bound.
    ///
    /// Default: `LargeCachePolicy::Default`.
    #[must_use]
    #[inline]
    pub const fn large_cache(mut self, policy: LargeCachePolicy) -> Self {
        self.large_cache = policy;
        self
    }

    /// Small-pool segment count for the currently-set [`SmallPoolPolicy`].
    #[must_use]
    const fn pool_segments(self) -> usize {
        match self.small_pool {
            SmallPoolPolicy::Default => SmallSegmentPoolConfig::DEFAULT_POOL_SEGMENTS,
            SmallPoolPolicy::Throughput => 8,
        }
    }

    /// Small-pool byte cap for the currently-set [`SmallPoolPolicy`].
    #[must_use]
    const fn pool_byte_cap(self) -> usize {
        match self.small_pool {
            SmallPoolPolicy::Default => SmallSegmentPoolConfig::DEFAULT_POOL_BYTE_CAP,
            SmallPoolPolicy::Throughput => 32 * 1024 * 1024,
        }
    }

    /// Large-cache headroom, in bytes, for the currently-set
    /// [`LargeCachePolicy`].
    #[must_use]
    const fn headroom_bytes(self) -> usize {
        match self.large_cache {
            LargeCachePolicy::LowHeadroom => 16 * 1024 * 1024,
            LargeCachePolicy::Trimmed64MiB => 64 * 1024 * 1024,
            LargeCachePolicy::Default => crate::large_cache_config::DEFAULT_HEADROOM_BYTES,
            // Same numeric floor as `Default` — see `DiverseTurnover`'s own
            // doc comment for why this variant's real effect comes from the
            // `large-cache-extended` Cargo feature (a compile-time slot-count
            // change `Profile` cannot express), not from a different
            // `headroom_bytes` value.
            LargeCachePolicy::DiverseTurnover => crate::large_cache_config::DEFAULT_HEADROOM_BYTES,
        }
    }

    /// Resolve this profile into a concrete [`LargeCacheConfig`], setting
    /// only the small-pool pair and the large-cache headroom from the two
    /// axes' currently-set policies. The mandatory `CachedPayloadDecommit`
    /// choice is passed through to `LargeCacheConfig::new(choice)` and is
    /// never chosen by `Profile` itself. Equivalent to, and used by,
    /// [`LargeCacheConfig::for_profile`].
    #[must_use]
    #[inline]
    pub const fn to_config(self, choice: CachedPayloadDecommit) -> LargeCacheConfig {
        // An axis left at its default writes nothing: any explicit pool or
        // headroom setting switches `peak-retention` and `large-region` off.
        let mut config = LargeCacheConfig::new(choice);
        if !matches!(
            self.large_cache,
            LargeCachePolicy::Default | LargeCachePolicy::DiverseTurnover
        ) {
            config = config.headroom_bytes(self.headroom_bytes());
        }
        if !matches!(self.small_pool, SmallPoolPolicy::Default) {
            config = config.pool(
                SmallSegmentPoolConfig::new()
                    .pool_segments(self.pool_segments())
                    .pool_byte_cap(self.pool_byte_cap()),
            );
        }
        config
    }
}
