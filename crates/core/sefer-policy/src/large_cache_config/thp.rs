//! The large-THP knob surface of [`LargeCacheConfig`]: the seven
//! `huge_page_*` builders, the explicit-knob detector and the tuple resolver.
//!
//! Split out of `large_cache_config.rs` in the task-#364 (P410 plumbing)
//! chunk to keep that file under the repository 1000-line code-file guard;
//! the documentation moved here VERBATIM. The opt-in
//! `huge_page_realloc_min_bytes` knob (task #364) is additionally
//! documented through the included fragment referenced on its struct
//! field. Inherent `impl`s may live in any module of the defining crate,
//! so every public path (e.g. `LargeCacheConfig::new().huge_page_mode(..)`
//! and `resolved_thp_tuple()`) is unchanged; only `dbg_resolved_thp_tuple`
//! remains beside the struct (its reviewed dbg-hook path is pinned in
//! `scripts/dbg-hook-reviewed-surface.mjs`).

use super::LargeCacheConfig;
use crate::policy::large_thp::{LargeThpGradient, LargeThpMode};
use crate::policy::large_thp_runtime::{ThpExtent, ThpOrigins, ThpTuple};

// The struct itself is `alloc-decommit`-gated; this module is compiled
// under the same gate via the `mod thp;` declaration.
impl LargeCacheConfig {
    /// Large-allocation THP mode; mechanism, defaults, publication rules and
    /// measured guidance: the module "Large-THP handles" section.
    ///
    /// - `Always`: `madvise(MADV_HUGEPAGE)` on the `huge_page_extent` range
    ///   of every eligible fresh Large reservation; default on supported
    ///   Linux (code-derived from `advise_fresh_large.rs`, module docs).
    /// - `Off`: Linux attempts `madvise(MADV_NOHUGEPAGE)` on eligible blocks
    ///   instead; P353 arm timings: report, generated verdict lines /
    ///   `vecgrow` paragraph, `p353_board.md` (figures in module docs).
    /// - `Auto`: learned per-size-group advice share; explicit opt-in; P358:
    ///   sparse `large` win, no dense gain (Auto headline, `p358_board.md`).
    ///
    /// **First explicit config wins whole**: the first heap materialised with any of the
    /// seven large-THP knobs (the six legacy ones plus the task #364 opt-in
    /// `huge_page_realloc_min_bytes`) publishes the whole resolved tuple; setting none publishes
    /// nothing; later configs are ignored. Linux/Android only (Android default `Off`,
    /// unmeasured; Linux measured); no-op on other non-Linux targets; `numa-aware`
    /// excludes the mechanism (`SeferAlloc` setter/getter APIs are absent under it).
    #[must_use]
    #[inline]
    pub const fn huge_page_mode(mut self, mode: LargeThpMode) -> Self {
        self.huge_page_mode = Some(mode);
        self
    }

    /// Smallest requested fresh Large payload size (default 8 MiB), eligible
    /// for positive advice. Stored without validation/rounding; `0` admits all
    /// supported fresh requests. The advised extent is separately floored to
    /// 2 MiB. `Off` and the origin filter can suppress advice; the outstanding
    /// advised-byte budget is not an RSS cap. Lower thresholds may raise
    /// sparse-workload memory. First config publishes the tuple once; a runtime
    /// publication supersedes it for subsequent fresh reservations, and later
    /// runtime publications update that policy. The six-word `u64` codec is
    /// exact on <=64-bit `usize` targets; wider values above `u64::MAX` cannot
    /// round-trip.
    ///
    /// Measured memory price (P415, single AMD EPYC 7763 host per scenario):
    /// at 2/4 MiB thresholds, `large_dense` ran ~13%/~8% faster at unchanged
    /// peak RSS, but sparse `large` ran ~17%/~12% slower with +153/+99 MiB
    /// peak RSS (both violating the memory rule). See
    /// `docs/perf/P415_HUGE_PAGE_SIZE_THRESHOLDS_RESULTS.md`.
    #[must_use]
    #[inline]
    pub const fn huge_page_block_min_bytes(mut self, bytes: usize) -> Self {
        self.huge_page_block_min_bytes = Some(bytes);
        self
    }

    /// Bound on the bytes **advised** for huge pages — new outstanding
    /// positive-advice charges, NOT resident RSS; it does not bound lifetime
    /// submissions, does not reset the running ledger, and `0` bypasses the
    /// ledger. Default and explicit `0` both mean unlimited. Distinct from
    /// the cache `budget_bytes`. Platform rules as `huge_page_mode`.
    #[must_use]
    #[inline]
    pub const fn huge_page_budget_bytes(mut self, bytes: usize) -> Self {
        self.huge_page_budget_bytes = Some(bytes);
        self
    }

    /// Learning parameters for `LargeThpMode::Auto`: asymmetric-EMA estimator
    /// over per-request-size-group advice shares (presets on
    /// `LargeThpGradient`). Default `CAUTIOUS`; unused by `Always`/`Off`.
    /// P358: sparse `large` win, no dense gain, RSS shrinking (Auto headline,
    /// `p358_board.md`); rules as `huge_page_mode`.
    #[must_use]
    #[inline]
    pub const fn huge_page_gradient(mut self, gradient: LargeThpGradient) -> Self {
        self.huge_page_gradient = Some(gradient);
        self
    }

    /// Which byte range of a fresh Large mapping the THP advice covers
    /// (task #332 stage A). Default `ThpExtent::PayloadPrefix`: mapping base
    /// through `min(payload_end, usable span)`, then 2 MiB granule/budget
    /// clamps; `UsablePrefix` uses the usable span as upper bound (not
    /// guaranteed coverage); rules as `huge_page_mode`.
    #[must_use]
    #[inline]
    pub const fn huge_page_extent(mut self, extent: ThpExtent) -> Self {
        self.huge_page_extent = Some(extent);
        self
    }

    /// Which allocator paths may apply THP advice (task #332 stage A):
    /// fresh allocations, realloc moves, or both. Default `Both`; the filter
    /// runs before any advice, so a disallowed origin never advises
    /// (code-derived from `advise_fresh_large.rs`, module docs). Measured
    /// realloc-move origin (`ReallocMoveOnly`, `PayloadPrefix`, 1 MiB min):
    /// 4 MiB-endpoint ratio 0.554–0.580 cold, 0.503–0.532 warm (P337 report,
    /// Verdict section, `p337_board.md`); zero fresh-advice attempts in all
    /// 504 realloc-move records, moves unknown (P350, `p350_board.md`); rules
    /// as `huge_page_mode`.
    #[must_use]
    #[inline]
    pub const fn huge_page_origins(mut self, origins: ThpOrigins) -> Self {
        self.huge_page_origins = Some(origins);
        self
    }

    /// Set an optional minimum for fresh `ReallocMove` destinations. Stores
    /// `Some(bytes)` without validation/rounding, including valid `Some(0)`;
    /// `None` inherits the global requested-size minimum and Alloc keeps that
    /// minimum. The origin filter can make this inert. `Off` suppresses advice;
    /// the advised-byte budget is not an RSS cap. Lower thresholds may increase
    /// sparse memory. First config publishes the whole tuple once; a runtime
    /// publication supersedes it for fresh reservations, and subsequent runtime
    /// publications update that policy. Codec values are exact on <=64-bit
    /// `usize` targets; wider values above `u64::MAX` cannot round-trip.
    ///
    /// Memory price (P410): peak RSS 7.3 vs 5.3 MiB (+2 MiB) in the cold and
    /// warm x2 timing jobs, with guards near zero; single host per job,
    /// direct-call/instrumented limitation. See
    /// `docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md`.
    #[must_use]
    #[inline]
    pub const fn huge_page_realloc_min_bytes(mut self, bytes: usize) -> Self {
        self.huge_page_realloc_min_bytes = Some(bytes);
        self
    }

    /// `true` when any of the seven large-THP knobs was set explicitly.
    #[must_use]
    // Sole caller is the lifecycle tuple publication, itself compiled out
    // under numa-aware; the internals dbg hook reads the tuple directly.
    #[cfg_attr(feature = "numa-aware", allow(dead_code))]
    #[inline]
    pub const fn has_explicit_thp_knob(&self) -> bool {
        self.huge_page_mode.is_some()
            || self.huge_page_block_min_bytes.is_some()
            || self.huge_page_budget_bytes.is_some()
            || self.huge_page_gradient.is_some()
            || self.huge_page_extent.is_some()
            || self.huge_page_origins.is_some()
            || self.huge_page_realloc_min_bytes.is_some()
    }

    /// Resolve the seven large-THP knobs into one tuple (unset => default;
    /// `huge_page_realloc_min_bytes` resolves to itself — `None` stays
    /// `None`, `Some(0)` stays `Some(0)`).
    #[must_use]
    // Callers: the lifecycle publication (non-NUMA) and the internals
    // dbg_resolved_thp_tuple; the attribute covers rows with neither.
    #[cfg_attr(
        all(feature = "numa-aware", not(feature = "internals")),
        allow(dead_code)
    )]
    #[inline]
    pub const fn resolved_thp_tuple(&self) -> ThpTuple {
        ThpTuple {
            mode: match self.huge_page_mode {
                Some(m) => m,
                None => ThpTuple::DEFAULT.mode,
            },
            min_bytes: match self.huge_page_block_min_bytes {
                Some(n) => n,
                None => ThpTuple::DEFAULT.min_bytes,
            },
            budget_bytes: match self.huge_page_budget_bytes {
                Some(n) => n,
                None => ThpTuple::DEFAULT.budget_bytes,
            },
            gradient: match self.huge_page_gradient {
                Some(g) => g,
                None => ThpTuple::DEFAULT.gradient,
            },
            extent: match self.huge_page_extent {
                Some(e) => e,
                None => ThpTuple::DEFAULT.extent,
            },
            origins: match self.huge_page_origins {
                Some(o) => o,
                None => ThpTuple::DEFAULT.origins,
            },
            huge_page_realloc_min_bytes: self.huge_page_realloc_min_bytes,
        }
    }
}
