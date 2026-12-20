//! `HugePagePolicy` — the process-wide runtime huge-page policy value the
//! setter publishes (task #343 Stage B v1). Closed fields; every knob has a
//! const accessor. The value mirrors the resolved large-THP tuple, so the
//! fresh Large advice path consumes a snapshot through the exact same
//! [`ThpTuple`] geometry it consumed from the first-config tuple.
//!
//! Platform: the mechanism this value drives exists on supported Linux
//! (the measured target — P353 and P358 reports and their `p353_board.md`
//! / `p358_board.md` boards; all such claims come from named Linux G1 /
//! direct-harness studies, not production), Android (code-supported, default
//! `Off`, unmeasured), and is a no-op on other non-Linux targets; under
//! `numa-aware` the mechanism is excluded (code-derived from `thp_tuple.rs`
//! `ThpTuple::DEFAULT` mode selection).
//!
//! Measurement evidence class: the performance claims attached to these
//! knobs come from the named Linux studies above; the cost of publishing
//! via the runtime setter (`set_huge_page_policy`) and of the versioned
//! publication mechanism itself is NOT measured (task #367) [Not measured].

use crate::large_cache_config::LargeCacheConfig;
use crate::policy::large_thp::{LargeThpGradient, LargeThpMode};
use crate::policy::large_thp_runtime::{ThpExtent, ThpOrigins, ThpTuple};

/// The runtime huge-page policy; see the module doc. Its value equals the
/// default tuple BEFORE explicit publication: `HugePagePolicy::new` itself
/// is pure construction, but publishing that value still advances the
/// runtime version and can override a nondefault first-config tuple for
/// subsequent fresh reservations — publication is not a no-op.
///
/// # Fields (seven knobs, published as one coherent tuple)
///
/// - `mode`: the advice policy (`LargeThpMode`). Default `Always` on
///   supported Linux (with the mechanism's feature gate), `Off` elsewhere.
/// - `min_bytes`: minimum **requested** size of a fresh Large reservation that
///   may receive positive advice (8 MiB by default); this is not RSS. The
///   origin filter runs first, `Off` suppresses positive advice, and the
///   advised-byte budget is not an RSS cap. Its advised extent is separately
///   floored to 2 MiB. Lower thresholds can increase sparse-workload memory.
/// - `budget_bytes`: bound on ADVISED bytes, not RSS; `0` = unlimited
///   (the default). It is an admission ceiling for new advice, never a
///   reset of the running budget ledger.
/// - `gradient`: the Auto learning parameters (`LargeThpGradient`); default
///   `CAUTIOUS`. Only consulted when `mode` is `Auto`.
/// - `extent`: which byte range of a mapping the advice covers; default
///   `PayloadPrefix`.
/// - `origins`: which allocator origins may advise; default `Both`.
/// - `huge_page_realloc_min_bytes`: optional requested-size minimum only for
///   fresh `ReallocMove` destinations; `None` inherits `min_bytes`, `Some(0)`
///   is valid, and ordinary `Alloc` keeps `min_bytes`. An origin filter that
///   excludes moves makes it inactive.
///
/// The first explicit config publishes its whole tuple once; later differing
/// configs are ignored and counted once in `ThpRuntime::conflicts()` /
/// `AllocStats::thp_tuple_conflicts` (separate from `config_conflicts_total()`,
/// which counts per-heap re-claim/fallback large-cache/pool policy
/// mismatches); an identical re-publication adds none. A runtime policy
/// publication supersedes that tuple for subsequent fresh reservations; later
/// runtime publications update the runtime policy (versioned updates, not
/// THP-tuple conflicts). The `ThpTuple` codec packs `usize` as `u64` and saturates on
/// decode: values are exact without threshold rounding on <=64-bit `usize`
/// targets; a hypothetical wider `usize` cannot round-trip values above
/// `u64::MAX`.
///
/// A fresh Large reservation is eligible for positive advice only when its
/// origin passes the filter, its requested size meets the applicable minimum
/// (global, or realloc-specific for a move), positive advice is enabled, and
/// the advised-byte budget admits bytes. `Auto` also uses `gradient`.
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct HugePagePolicy {
    tuple: ThpTuple,
}

impl HugePagePolicy {
    /// The default policy: the same effective settings as an unpublished
    /// process (`Always` on supported Linux / `Off` elsewhere, 8 MiB minimum,
    /// unlimited budget, `CAUTIOUS` gradient, `PayloadPrefix` extent,
    /// `Both` origins). Publishing it still advances the runtime version and
    /// supersedes a nondefault first-config tuple for subsequent fresh
    /// reservations; it is not a no-op.
    pub const fn new() -> Self {
        Self {
            tuple: ThpTuple::DEFAULT,
        }
    }

    /// Resolve a policy from a large-cache configuration, carrying the
    /// config's explicit THP knobs (or their defaults for unset ones) —
    /// the same resolution the first-config publication performs.
    pub const fn from_config(config: LargeCacheConfig) -> Self {
        Self {
            tuple: config.resolved_thp_tuple(),
        }
    }

    /// Builder: set the advice mode.
    pub const fn mode(mut self, mode: LargeThpMode) -> Self {
        self.tuple.mode = mode;
        self
    }

    /// Builder: set the global requested-size minimum (default 8 MiB). It is
    /// stored without validation or rounding and does not bound RSS. Lower
    /// values may increase sparse memory; origin filtering, `Off`, and the
    /// advised-byte budget (not RSS) constrain advice. First config publishes
    /// the whole tuple once; runtime policy publication supersedes it for fresh
    /// reservations, and later runtime publications update that policy. The
    /// codec preserves values on <=64-bit `usize` targets; wider values above
    /// `u64::MAX` cannot round-trip. P415
    /// (`docs/perf/P415_HUGE_PAGE_SIZE_THRESHOLDS_RESULTS.md`, one AMD EPYC
    /// 7763 host per scenario) (Measured): 2/4 MiB minima were about 13%/8%
    /// faster on `large_dense` at unchanged peak RSS, but about 17%/12%
    /// slower on sparse `large` with +153/+99 MiB peak RSS (both arms
    /// violate the memory rule there); pick the threshold from the workload;
    /// enable only for a measured dense workload whose own RSS guard accepts
    /// the trade-off. First-config tuple conflicts are counted in
    /// `ThpRuntime::conflicts()` / `AllocStats::thp_tuple_conflicts` (separate
    /// from `config_conflicts_total()`, which counts per-heap re-claim/fallback
    /// policy mismatches); runtime policy publications update the policy rather
    /// than counting as THP-tuple conflicts. Installed `#[global_allocator]`
    /// measurement (P609, task #516): `realloc_x2_warm` with 1 MiB minimum
    /// only gave `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173], `sefer/mi`
    /// 2.8516, and `sefer_hpbmin1/mi` 1.4602
    /// (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`);
    /// one host per job, installed global allocator layer; the cause of the
    /// residual gap is not established.
    pub const fn min_bytes(mut self, min_bytes: usize) -> Self {
        self.tuple.min_bytes = min_bytes;
        self
    }

    /// Builder: set the advised-byte budget (`0` = unlimited).
    pub const fn budget_bytes(mut self, budget_bytes: usize) -> Self {
        self.tuple.budget_bytes = budget_bytes;
        self
    }

    /// Builder: set the Auto learning gradient.
    pub const fn gradient(mut self, gradient: LargeThpGradient) -> Self {
        self.tuple.gradient = gradient;
        self
    }

    /// Builder: set which byte range of the mapping the advice covers.
    pub const fn extent(mut self, extent: ThpExtent) -> Self {
        self.tuple.extent = extent;
        self
    }

    /// Builder: set which allocator origins may advise.
    pub const fn origins(mut self, origins: ThpOrigins) -> Self {
        self.tuple.origins = origins;
        self
    }

    /// `None` inherits the global minimum; this builder stores `Some(bytes)`
    /// without validation or rounding, including valid `Some(0)`. Applies only
    /// to fresh `ReallocMove` destinations; ordinary Alloc keeps the global
    /// minimum, and an origin filter excluding moves makes this inactive. `Off`
    /// suppresses positive advice; the advised-byte budget is not an RSS cap.
    /// Lower values may increase sparse memory. Runtime publication supersedes
    /// the first-config tuple for fresh reservations; later runtime publications
    /// update that policy. Codec values are exact on <=64-bit `usize` targets;
    /// wider values above `u64::MAX` cannot round-trip. Measured price (P410,
    /// `docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md`) (Measured): at a
    /// 1 MiB minimum, bench peak RSS is 7.3 MiB versus 5.3 MiB for the
    /// default arm (+2.0 MiB) in both `realloc_x2` timing jobs (cold and
    /// warm), with no dual-rule breach and near-zero guard timing; the
    /// setter publication cost itself is not measured (task #367). Builders
    /// store `Some(bytes)`; the policy default (builder not called) is `None`
    /// = inherit the global minimum (today's behavior). First-config tuple
    /// conflicts are counted in `ThpRuntime::conflicts()` /
    /// `AllocStats::thp_tuple_conflicts` (separate from
    /// `config_conflicts_total()`); runtime publications update the policy,
    /// not THP-tuple conflicts. Installed `#[global_allocator]` measurement
    /// (P609, task #516): `realloc_x2_warm` `sefer_hpbmin1/sefer` 0.5121
    /// [0.5069; 0.5173], `sefer/mi` 2.8516, `sefer_hpbmin1/mi` 1.4602
    /// (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`) and
    /// `sefer_rmmin1/sefer` 0.5246 [0.5200; 0.5291] (line 116); one host per
    /// job, installed global allocator layer; the cause of the residual gap is
    /// not established.
    pub const fn huge_page_realloc_min_bytes(mut self, bytes: usize) -> Self {
        self.tuple.huge_page_realloc_min_bytes = Some(bytes);
        self
    }

    /// The advice mode.
    pub const fn mode_value(&self) -> LargeThpMode {
        self.tuple.mode
    }

    /// The global minimum requested size for fresh Large reservations (not
    /// RSS); see [`min_bytes`](Self::min_bytes) for interactions and codec
    /// limits.
    pub const fn min_bytes_value(&self) -> usize {
        self.tuple.min_bytes
    }

    /// The advised-byte budget (`0` = unlimited).
    pub const fn budget_bytes_value(&self) -> usize {
        self.tuple.budget_bytes
    }

    /// The Auto learning gradient.
    pub const fn gradient_value(&self) -> LargeThpGradient {
        self.tuple.gradient
    }

    /// The advised byte-range selection.
    pub const fn extent_value(&self) -> ThpExtent {
        self.tuple.extent
    }

    /// The origin filter.
    pub const fn origins_value(&self) -> ThpOrigins {
        self.tuple.origins
    }

    /// `None` inherits the global requested-size minimum; `Some(0)` is valid. Applies only to fresh `ReallocMove` destinations; Alloc
    /// keeps the global minimum, and an excluding origin filter makes the
    /// override inactive. `Off` suppresses positive advice; the budget is not
    /// an RSS cap. Lower thresholds may increase sparse memory. A runtime
    /// publication supersedes the first-config tuple for fresh reservations;
    /// later runtime publications update the policy. Codec values are exact
    /// on <=64-bit `usize` targets; wider values above `u64::MAX` cannot
    /// round-trip.
    pub const fn huge_page_realloc_min_bytes_value(&self) -> Option<usize> {
        self.tuple.huge_page_realloc_min_bytes
    }

    /// The equivalent resolved tuple, consumed by the fresh Large advice
    /// path. Internal-ish but `pub` for the internals test surface.
    #[doc(hidden)]
    pub const fn as_tuple(&self) -> ThpTuple {
        self.tuple
    }

    /// Build from an explicit tuple; internals/test surface only.
    #[doc(hidden)]
    pub const fn from_tuple(tuple: ThpTuple) -> Self {
        Self { tuple }
    }
}

impl Default for HugePagePolicy {
    fn default() -> Self {
        Self::new()
    }
}
