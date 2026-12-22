//! The large-THP knob surface of [`LargeCacheConfig`]: the seven
//! `huge_page_*` builders, the explicit-knob detector and the tuple resolver.
//!
//! Split out of `large_cache_config.rs` in the task-#364 (P410 plumbing)
//! chunk to keep that file under the repository 1000-line code-file guard;
//! the documentation moved here VERBATIM. The opt-in
//! `huge_page_realloc_min_bytes` knob (task #364) is additionally
//! documented through the included fragment referenced on its struct
//! field. Inherent `impl`s may live in any module of the defining crate,
//! so every public path (e.g.
//! `LargeCacheConfig::new(CachedPayloadDecommit::Keep).huge_page_mode(..)`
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
    /// nothing; later differing configs are ignored and counted once in the
    /// THP-tuple conflict counter (`ThpRuntime::conflicts()`,
    /// `AllocStats::thp_tuple_conflicts`, `AllocCore::dbg_thp_tuple_conflicts()`);
    /// that counter is separate from `config_conflicts_total()`, which counts
    /// per-heap re-claim/fallback large-cache/pool policy mismatches; an
    /// identical re-publication adds none. Linux/Android only (Android default `Off`,
    /// unmeasured; Linux measured); no-op on other non-Linux targets; `numa-aware`
    /// excludes the mechanism (`SeferAlloc` setter/getter APIs are absent under it).
    #[must_use]
    #[inline]
    pub const fn huge_page_mode(mut self, mode: LargeThpMode) -> Self {
        self.huge_page_mode = Some(mode);
        self
    }

    /// Smallest requested fresh Large payload size, in bytes (`usize`; default
    /// 8 MiB, `ThpTuple::DEFAULT_MIN_BYTES`), eligible for positive advice.
    /// Stored without validation, rounding, or clamp; `0` admits every
    /// supported fresh request. The advised extent is separately floored to
    /// 2 MiB. `Off` and the origin filter can suppress advice; the outstanding
    /// advised-byte budget is not an RSS cap. Lower thresholds may raise
    /// sparse-workload memory; enable only for a measured dense workload whose
    /// own RSS guard accepts the trade-off. The six-word `u64` codec is exact
    /// on <=64-bit `usize` targets; wider values above `u64::MAX` cannot
    /// round-trip.
    ///
    /// **First config wins whole**: the first heap materialised with any of
    /// the seven large-THP knobs set publishes the whole resolved tuple
    /// process-wide; later differing configs are ignored and counted once in
    /// the THP-tuple conflict counter (`ThpRuntime::conflicts()`,
    /// `AllocStats::thp_tuple_conflicts`, `AllocCore::dbg_thp_tuple_conflicts()`),
    /// which is separate from `config_conflicts_total()` (per-heap
    /// re-claim/fallback large-cache/pool policy mismatches only). An
    /// identical re-publication adds none. A runtime publication supersedes
    /// the first-config tuple for subsequent fresh reservations, and later
    /// runtime publications update that policy (versioned updates, not
    /// THP-tuple conflicts).
    ///
    /// Measured memory price (P415, single AMD EPYC 7763 host per scenario):
    /// at 2/4 MiB thresholds, `large_dense` ran ~13%/~8% faster at unchanged
    /// peak RSS, but sparse `large` ran ~17%/~12% slower with +153/+99 MiB
    /// peak RSS (both violating the memory rule). See
    /// `docs/perf/P415_HUGE_PAGE_SIZE_THRESHOLDS_RESULTS.md`.
    ///
    /// Installed `#[global_allocator]` measurement (P609, task #516): with
    /// this knob alone set to 1 MiB on the `realloc_x2_warm` job,
    /// `sefer_hpbmin1/sefer` was 0.5121 [0.5069; 0.5173], `sefer/mi` 2.8516,
    /// and `sefer_hpbmin1/mi` 1.4602
    /// (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`);
    /// one host per job, installed global allocator layer; the cause of the
    /// residual gap is not established. No default change.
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

    /// Set an optional minimum for fresh `ReallocMove` destinations, in bytes
    /// (`usize` stored as `Option<usize>`; default `None` = inherit the global
    /// requested-size minimum, i.e. today's behavior). Stores `Some(bytes)`
    /// without validation, rounding, or clamp, including valid `Some(0)`;
    /// `None` inherits the global requested-size minimum and `Alloc` keeps
    /// that minimum. The origin filter can make this inert. `Off` suppresses
    /// advice; the advised-byte budget is not an RSS cap. Lower thresholds may
    /// increase sparse memory; enable only for a measured large-buffer realloc
    /// chain and measure your own timing and RSS. The six-word codec is exact
    /// on <=64-bit `usize` targets; wider values above `u64::MAX` cannot
    /// round-trip.
    ///
    /// **First config wins whole**: the first heap materialised with any of
    /// the seven large-THP knobs set publishes the whole resolved tuple
    /// process-wide; later differing configs are ignored and counted once in
    /// the THP-tuple conflict counter (`ThpRuntime::conflicts()`,
    /// `AllocStats::thp_tuple_conflicts`, `AllocCore::dbg_thp_tuple_conflicts()`),
    /// which is separate from `config_conflicts_total()` (per-heap
    /// re-claim/fallback large-cache/pool policy mismatches only). An
    /// identical re-publication adds none. A runtime publication supersedes
    /// the first-config tuple for fresh reservations, and subsequent runtime
    /// publications update that policy (versioned updates, not THP-tuple
    /// conflicts).
    ///
    /// Measured price (P410): peak RSS 7.3 vs 5.3 MiB (+2.0 MiB) in the cold
    /// and warm x2 timing jobs, with guards near zero; instrumented
    /// `realloc_wall_ns/ops` ratios `sefer_rmmin1/sefer` were 0.5748
    /// [0.5624; 0.5876] cold x2, 0.5550 [0.5385; 0.5721] warm x2, and 0.9608
    /// [0.9347; 0.9876] x1p25 (zero advice attempts); single host per job,
    /// direct-call/instrumented limitation. See
    /// `docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md`.
    ///
    /// Installed `#[global_allocator]` measurement (P609, task #516):
    /// `realloc_x2_warm` with `huge_page_block_min_bytes(1 MiB)` only (this
    /// knob unset) gave `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173],
    /// `sefer/mi` 2.8516, and `sefer_hpbmin1/mi` 1.4602
    /// (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`);
    /// the `huge_page_realloc_min_bytes(1 MiB)` arm `sefer_rmmin1/sefer` was
    /// 0.5246 [0.5200; 0.5291] (line 116). One host per job, installed global
    /// allocator layer; the cause of the residual gap is not established.
    /// No default change.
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
