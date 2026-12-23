//! [`LargeCacheConfig`] — a `const`-buildable configuration type for the
//! per-shard large-segment free-cache (feature = `alloc-decommit`).
//!
//! This replaces the environment-variable parsers that used to live in
//! `alloc_core.rs`. The caller constructs a `LargeCacheConfig` value at
//! compile time (or at runtime — the builder is `const` but not *required*
//! to be) and passes it to `AllocCore::new_with_config` or
//! `SeferAlloc::with_config`. If the caller wants to read from the
//! environment, a CLI flag, or a config file, they do that themselves and
//! pass the resolved values here.
//!
//! ## Default values
//! All knobs except `decommit_cached_payload` use the defaults the old
//! env-var parsers used when no variable was set; `decommit_cached_payload`
//! has NO default and `LargeCacheConfig::new(choice)` requires an explicit
//! [`CachedPayloadDecommit`]:
//!
//! | Knob | Default | Corresponds to old env var |
//! |---|---|---|
//! | `budget_bytes` | `None` (unbounded) | `SEFER_LARGE_CACHE_BUDGET` unset |
//! | `headroom_bytes` | `256 MiB` | `SEFER_LARGE_CACHE_HEADROOM_BYTES` unset |
//! | `decay_interval_ms` | `1000` ms | `SEFER_LARGE_CACHE_DECAY_INTERVAL_MS` unset |
//! | `decay_rate_percent` | `10` % | `SEFER_LARGE_CACHE_DECAY_RATE` unset |
//! | `mode` | `LargeCacheMode::Lazy` | `SEFER_LARGE_CACHE_MODE` unset |
//! | `decommit_cached_payload` | mandatory choice (no default) | new knob (task #536); mandatory since task #544 |
//! | `peak_retention_bytes` | `None` (768 MiB; inert without `peak-retention`) | new knob |
//!
//! ## Builder contract
//!
//! All setter methods are `const fn` so a `LargeCacheConfig` can be built in
//! a `const` context and placed under a `static`. Validation and clamping
//! happen at *resolution* time (inside `AllocCore::new_with_config`), not at
//! build time, so no `Result` is needed and there is nothing to panic on in a
//! `const` context. Per-setter contracts are documented on each method.
//!
//! ## Large-THP handles (task #355 overview)
//!
//! Six pre-existing knobs — `huge_page_mode`, `huge_page_block_min_bytes`,
//! `huge_page_budget_bytes`, `huge_page_gradient`, `huge_page_extent`,
//! `huge_page_origins` — plus the task #364 opt-in
//! `huge_page_realloc_min_bytes` configure THP advice on fresh ordinary Large
//! reservations; unset knobs resolve to `ThpTuple::DEFAULT` (`thp_tuple.rs`):
//! Linux `Always` only under `alloc-decommit`, without `numa-aware`; Android
//! defaults `Off` (code-supported, unmeasured; the runtime setter may submit
//! positive advice); other platforms `Off`; 8 MiB minimum block; unlimited advised-byte budget; `CAUTIOUS` gradient;
//! `PayloadPrefix` extent; `Both` origins.
//!
//! **Process-wide, first explicit config wins.** The heap lifecycle
//! (`lifecycle.rs`) publishes the resolved tuple: a config setting at least
//! one knob publishes the whole tuple, setting none publishes nothing, and
//! a later config never replaces it. A later differing explicit config is
//! ignored and counted once in the THP-tuple conflict counter
//! (`ThpRuntime::conflicts()`, `AllocStats::thp_tuple_conflicts`,
//! `AllocCore::dbg_thp_tuple_conflicts()`), separate from
//! `config_conflicts_total()` (per-heap re-claim/fallback large-cache/pool
//! policy mismatches only); an identical re-publication adds none, and
//! runtime setter publications are versioned updates, not THP-tuple conflicts.
//!
//! **Mechanism** (supported Linux/Android; fresh ordinary Large reservations;
//! derived from `.../alloc_core/mem/advise_fresh_large.rs`): positive advice is
//! `madvise(MADV_HUGEPAGE)`; Linux `Off` attempts `MADV_NOHUGEPAGE`; an
//! otherwise-eligible below-minimum mapping is pinned only on Linux (not
//! Android) when neither cache-compatible usable geometry nor reserved capacity
//! can serve it; the origin filter precedes any advice; extents select the advised range (see
//! `huge_page_extent` / `ThpExtent`); the budget constrains NEW outstanding
//! positive-advice charges, not lifetime submissions (`0` bypasses the ledger;
//! a partial-unknown native outcome can retain its charge); a kernel-backed,
//! touched 2 MiB region may make the whole page resident; `Auto` (CAUTIOUS)
//! learns per-size-group shares from clean no-THP controls; Android shares the
//! cfg path (default `Off`, unmeasured); other non-Linux targets are no-ops;
//! `numa-aware` excludes the mechanism; `SeferAlloc` setter/getter APIs are
//! absent under it.
//! **Measured guidance** — headline numbers as recorded in the P337/P350/
//! P353/P358 reports and their `p3NN_board.md` boards; per-field detail in
//! each field/setter doc. P353 separate arms: `noadv` sparse `large`
//! 0.1464–0.3569, dense ctl 2.2685–2.2826 vs thp slot 1.6354–2.1228; `Off`
//! sparse 0.3231–0.3784, dense 2.2764–2.3012, `vecgrow` 1.5620–1.7498 (P353
//! report, generated verdicts / `vecgrow` paragraph, `p353_board.md`);
//! lowering the 8 MiB gate violates the RSS owner rule on sparse `large`;
//! `Auto`/CAUTIOUS wins sparse `large`, no dense gain (P358, Auto headline,
//! `p358_board.md`); P337/P350 realloc-move-origin results are cited on
//! `huge_page_origins`; no production or installed-global claim is made.

// `LargeCacheMode` lives in the sibling sub-module `alloc_core::large_cache_mode`
// and is re-exported by `alloc_core::mod.rs`.
pub use crate::cached_payload_decommit::CachedPayloadDecommit;
use crate::large_cache_mode::LargeCacheMode;
use crate::policy::large_thp::{LargeThpGradient, LargeThpMode};
use crate::policy::large_thp_runtime::{ThpExtent, ThpOrigins};
// `ThpTuple` is only referenced by the `internals`-gated dbg hook below;
// an unconditional import would be an unused-import warning in a
// production-only build (task #364).
#[cfg(feature = "internals")]
use crate::policy::large_thp_runtime::ThpTuple;
// `SmallSegmentPoolConfig` (Mechanism 2, task #51) lives in the sibling
// sub-module `alloc_core::small_segment_pool_config`. It is carried as a field
// here — both are `alloc-decommit`-gated construction-time knobs threaded
// through the SAME single-config plumbing (see that type's module docs for
// the wiring rationale).
use crate::small_segment_pool_config::SmallSegmentPoolConfig;

#[cfg(feature = "alloc-decommit")]
mod decommit;
#[cfg(feature = "alloc-decommit")]
mod large_dense;
#[cfg(feature = "large-region")]
pub mod large_region;
#[cfg(feature = "alloc-decommit")]
#[path = "large_cache_config/knobs/peak_retention.rs"]
mod peak_retention;
#[cfg(feature = "alloc-decommit")]
mod thp;
#[cfg(feature = "windows-64k-pages")]
pub use crate::windows_64k_pages::DEFAULT_WINDOWS_64K_PAGES_AFTER_SEGMENTS;

// ── Default constants (kept in sync with the old env-parser defaults) ─────────

/// Default headroom: 256 MiB. This is the decay trigger/target for
/// anti-thrashing; FIFO eviction can release whole spans and overshoot it.
pub const DEFAULT_HEADROOM_BYTES: usize = 256 * 1024 * 1024;

/// Default decay interval: 1000 ms (1 second per due interval).
pub const DEFAULT_DECAY_INTERVAL_MS: u64 = 1000;

/// Default decay rate: 10 % per tick, expressed as a percentage.
pub const DEFAULT_DECAY_RATE_PERCENT: u32 = 10;

/// R14-5 (task #290), revised R17-9 (task #326): default byte-budget ceiling
/// applied ONLY when the `large-cache-extended` feature is compiled in AND
/// the caller has not explicitly set
/// [`budget_bytes`](LargeCacheConfig::budget_bytes).
///
/// ## Why this exists
///
/// The base 8-slot cache's own default budget is `None` (unbounded) — with
/// only 8 slots, an unbounded budget is self-limiting in practice (at most 8
/// distinct spans can ever be resident, however large). `large-cache-extended`
/// (R13-7, task #277) raises the slot ceiling to 40 (8 base + 32 sidecar), so
/// the SAME `None` default stops being self-limiting: a working set of 40
/// distinct, individually-large spans can now retain multiples of the
/// committed RSS the base cache could ever hold, with no ceiling at all
/// (Round 13 review finding, `docs/perf/R13_WAVE_SUMMARY.md`: "RSS-удержание
/// ... hard budget отключён ... может временно увеличить retained committed
/// memory примерно в 5× относительно базовых 8 слотов").
///
/// ## The chosen policy (R17-9)
///
/// `large-cache-extended` gets its OWN finite default —
/// **`1 * DEFAULT_HEADROOM_BYTES` (1 × 256 MiB = 256 MiB)** — applied only
/// when `budget_bytes` was never called on this config. This is a **per-heap**
/// ceiling: `AllocCore` is owner-only (neither `Send` nor `Sync`), so a
/// thread-per-core server that runs one `AllocCore` per thread multiplies
/// this default by however many heaps are concurrently exercising
/// `large-cache-extended` with a large, diverse working set — there is no
/// process-wide coordination between heaps (see "Rejected: process-global
/// budget" below). An external review of this exact multiplier (R17-9, task
/// #326) flagged that the previous 5x default (1280 MiB/heap) could total
/// tens of GiB of retained committed memory across many concurrently-active
/// heaps in that topology. `1x` (256 MiB/heap) keeps the SAME order of
/// magnitude as the base cache's own anti-thrashing floor — a caller with a
/// large fleet of heaps under this feature now retains, by default, roughly
/// what a single base-cache heap's decay floor already tolerates per heap,
/// not five times that — while still leaving a genuinely useful non-zero
/// cache (this is a default that trades away some of the wide-working-set
/// hit-rate win measured in `docs/perf/R14_5_LARGE_CACHE_EXTENDED_HARDENING_GATE.md`
/// §6 for a smaller worst-case footprint; a caller who has measured their own
/// workload and wants the larger cache back calls `.budget_bytes(n)`
/// explicitly — see below).
///
/// **Rejected: the original R14-5 5x multiplier.** The previous default
/// (`5 * DEFAULT_HEADROOM_BYTES` = 1280 MiB) mirrored the `40 / 8 = 5x`
/// slot-count ratio the extension itself introduces — a proportional
/// extrapolation from the base cache's informal "self-limiting via slot
/// count" bound, not a measurement of any real workload's needs. That
/// reasoning is still sound for a SINGLE heap in isolation (see
/// `docs/perf/R14_5_LARGE_CACHE_EXTENDED_HARDENING_GATE.md` §3.2, which
/// measured 1280 MiB/heap neutralising an adversarial single-heap RSS
/// scenario), but it does not account for the multi-heap case: the ratio was
/// chosen to make ONE heap's ceiling proportionate to slot count, with no
/// consideration of how many heaps a process might run concurrently. Rather
/// than re-deriving a new ratio from another proportionality argument, this
/// revision drops back to `1x` — the same constant the base cache already
/// uses as its "how much is normal" floor, now doing double duty as the
/// extended cache's ceiling too, which needs no new argument for why THIS
/// particular multiple is the right one.
///
/// **Rejected: process-global budget.** A shared `AtomicUsize`-based
/// reserve/release protocol across all heaps in a process would directly
/// solve the "N heaps × per-heap limit" multiplication this default cannot
/// address — but no such process-wide accounting infrastructure exists
/// anywhere in this crate today to build on (`AllocCore`'s existing
/// diagnostic counters, e.g. `large_cache_hits` in
/// `AllocStats`, are per-heap fields collected by the
/// registry, not a shared atomic; see `src/global/alloc_stats.rs`). Adding
/// one would mean a new global CAS-based protocol, its own loom
/// verification, and new cross-heap contention on a path that is currently
/// heap-local by design — real added surface for a P2 finding on a feature
/// that is opt-in and not part of `production`. Left as a candidate future
/// task if a concrete multi-heap workload demonstrates the per-heap default
/// (even at 1x) is still insufficient in aggregate.
///
/// An explicit `.budget_bytes(n)` call — including `.budget_bytes(0)` (cache
/// disabled) or a value larger than this default — always wins; this
/// constant is a FALLBACK for the unset case only, exactly like every other
/// `resolved_*` default in this module. Explicitly calling
/// `.budget_bytes(usize::MAX)` (or any value `>= DEFAULT_EXTENDED_BUDGET_BYTES`
/// that the caller wants larger) recovers the pre-R14-5 unbounded-by-default
/// behaviour for callers who have measured their own workload and want it.
///
/// Base-cache behaviour (feature `large-cache-extended` OFF) is completely
/// unaffected — `resolved_budget_bytes` only branches on this constant when
/// the feature is compiled in, so the base 8-slot cache's `None`-means-
/// unbounded default is byte-for-byte unchanged (the feature-OFF build in
/// `tests/large_cache_extended_off_no_overflow_capacity.rs` continues to
/// pass with the old unbounded-by-default behaviour; the ON-build coverage
/// for THIS constant lives in
/// `tests/large_cache_extended_budget_before_materialization.rs`).
#[cfg(feature = "large-cache-extended")]
pub const DEFAULT_EXTENDED_BUDGET_BYTES: usize = DEFAULT_HEADROOM_BYTES;

// ── The config type ───────────────────────────────────────────────────────────

/// Compile-time-buildable configuration for the per-shard large-segment
/// free-cache.
///
/// Construct with the [`new`](Self::new) associated function and chain the
/// setter methods (runnable end-to-end form in
/// `tests/sefer_alloc_with_config.rs`):
///
/// ```text
/// use sefer_alloc::{SeferAlloc, CachedPayloadDecommit, LargeCacheConfig, LargeCacheMode};
///
/// const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
///     .budget_bytes(512 * 1024 * 1024)
///     .headroom_bytes(64 * 1024 * 1024)
///     .decay_interval_ms(200)
///     .decay_rate_percent(25)
///     .mode(LargeCacheMode::Lazy);
///
/// #[global_allocator]
/// static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONFIG);
/// ```
///
/// [`LargeCacheConfig::new`] requires the explicit [`CachedPayloadDecommit`]
/// choice: `Keep` is the former `false` value (cached payload stays
/// committed — the measured baseline) and `Release` is the former `true`
/// value (decommit the cached payload at deposit).
///
/// # Source compatibility note (task #332 stage A; extended by task #410;
/// task #544 / P623)
///
/// The new fields `huge_page_extent`, `huge_page_origins` (task #332),
/// `huge_page_realloc_min_bytes` (task #410, `Option<usize>`) and
/// `decommit_cached_payload` (task #536, now `CachedPayloadDecommit`, was
/// `Option<bool>`) are a **source-breaking change** for exhaustive struct
/// literals (naming every field): adding fields to a struct with public
/// fields necessarily breaks them, and the alternatives are worse — encoding
/// the knobs into an existing `Copy`-enum option field is impossible (no
/// spare payload), and private/`#[non_exhaustive]` fields block exhaustive
/// literals from outside the crate entirely (a strictly larger break).
/// Task #544 / P623 additionally makes the cached-payload decommit choice
/// mandatory: `decommit_cached_payload` is now `CachedPayloadDecommit` (was
/// `Option<bool>`), every `LargeCacheConfig` constructor and
/// `SeferAlloc::new` / `AllocCore::new` take the choice explicitly, and
/// `impl Default for LargeCacheConfig`, `LargeCacheConfig::DEFAULT` and
/// the former default-flag constant were removed. Setter-based construction
/// is otherwise unaffected; the change is recorded in the changelog of the
/// release introducing it.
#[cfg(feature = "alloc-decommit")]
#[derive(Copy, Clone, Debug)]
pub struct LargeCacheConfig {
    /// Per-shard hard ceiling on total cached bytes. `None` = unbounded;
    /// `Some(0)` = cache disabled (every deposit is released to the OS
    /// immediately); `Some(n > 0)` = a finite ceiling.
    ///
    /// When set, FIFO eviction fires before admitting a new span that would
    /// push the total above this limit. If the limit is smaller than the span
    /// being freed, the span is released to the OS immediately (not cached).
    pub budget_bytes: Option<usize>,

    /// Anti-thrashing decay trigger/target, not a hard floor: whole-span FIFO
    /// eviction can release below this level. `None` uses the default (256 MiB).
    ///
    /// IdleRelease exception: this field does NOT govern the timed IdleRelease
    /// release (that dispatches before the headroom check), but stays saved
    /// and config-compared on reclaim/fallback.
    pub headroom_bytes: Option<usize>,

    /// Elapsed-time period used to count due decay steps, in milliseconds.
    /// This is not a minimum spacing between invocations: bounded catch-up
    /// can process several due steps in one invocation.
    /// `None` uses the default (1000 ms).
    pub decay_interval_ms: Option<u32>,

    /// Fraction of the excess to release per tick, in integer percent
    /// `[1, 100]`. `None` uses the default (10 %).
    ///
    /// Values outside `[1, 100]` are clamped at resolution time.
    ///
    /// IdleRelease exception: this field does NOT govern the timed IdleRelease
    /// release (which fires once per quiet interval regardless of it), but
    /// stays saved and config-compared on reclaim/fallback.
    pub decay_rate_percent: Option<u32>,

    /// Cache operating mode. `None` uses the default (`Lazy`).
    pub mode: Option<LargeCacheMode>,

    /// Empty-small-segment hysteresis pool config (Mechanism 2, task #51).
    /// Carried here because it is threaded through the SAME construction-time
    /// plumbing as the large-cache knobs; see
    /// [`SmallSegmentPoolConfig`]
    /// for the full rationale. Defaults to `SmallSegmentPoolConfig::DEFAULT`
    /// (pool ENABLED, 4 segments / 16 MiB) — so `production` gets pooling on by
    /// default with no explicit opt-in.
    pub pool: SmallSegmentPoolConfig,

    /// G1-K7: per-heap byte budget of the magazine-depot overflow (blocks
    /// parked above the fixed per-class depot floor). `None` uses
    /// [`DEFAULT_DEPOT_BUDGET_BYTES`]; `Some(0)` disables the overflow.
    pub depot_budget_bytes: Option<usize>,

    /// DZ-3 follow-up: slot count of the per-thread route pin cache of the
    /// foreign-free path. `None` uses [`DEFAULT_PIN_CACHE_SLOTS`]. Resolved
    /// by [`resolved_route_pin_cache_slots`](Self::resolved_route_pin_cache_slots).
    pub route_pin_cache_slots: Option<usize>,

    /// TH-1 follow-up: the small-segment count (process-wide) from which a
    /// newly reserved small segment gets the transparent-huge-page hint.
    /// `None` uses [`DEFAULT_HUGE_PAGE_AFTER_SEGMENTS`]; `Some(0)` never hints.
    /// Resolved by
    /// [`resolved_huge_page_after_segments`](Self::resolved_huge_page_after_segments).
    pub huge_page_after_segments: Option<usize>,

    /// Large-THP advice mode for fresh ordinary Large reservations; `None`
    /// resolves to the `ThpTuple::DEFAULT` mode (`Always` on supported Linux,
    /// `Off` elsewhere; Android default `Off`, unmeasured); see module docs.
    pub huge_page_mode: Option<LargeThpMode>,

    /// Requested-size minimum gate: smallest fresh Large block (bytes,
    /// `usize`; default 8 MiB, `Option<usize>` = `None` resolves to
    /// `ThpTuple::DEFAULT_MIN_BYTES`), eligible for THP advice; stored without
    /// validation/rounding/clamp; `Some(0)` makes every block eligible (NOT
    /// "never" — use `LargeThpMode::Off`); an otherwise-eligible below-minimum
    /// block is pinned `madvise(MADV_NOHUGEPAGE)` only when neither
    /// cache-compatible usable geometry nor reserved capacity can serve it.
    /// Lowering to 2/4 MiB violated the RSS owner rule on sparse `large`
    /// (P353, `p353_board.md`). P415
    /// (`docs/perf/P415_HUGE_PAGE_SIZE_THRESHOLDS_RESULTS.md`, one AMD EPYC
    /// 7763 host per scenario) (Measured): at 2/4 MiB minima `large_dense` ran
    /// about 13%/8% faster than the default at unchanged peak RSS, but sparse
    /// `large` ran about 17%/12% slower with +153/+99 MiB peak RSS — both arms
    /// violate the memory rule there, so no default changed; pick the
    /// threshold from the workload; enable only for a measured dense workload
    /// whose own RSS guard accepts the trade-off. Later differing explicit
    /// configs are ignored and counted in the THP-tuple conflict counter
    /// (`ThpRuntime::conflicts()`, `AllocStats::thp_tuple_conflicts`,
    /// `AllocCore::dbg_thp_tuple_conflicts()`), separate from
    /// `config_conflicts_total()` (per-heap re-claim/fallback large-cache/pool
    /// policy mismatches); identical re-publication adds none. P609 installed
    /// `#[global_allocator]` `realloc_x2_warm` with 1 MiB minimum only:
    /// `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173], `sefer/mi` 2.8516,
    /// `sefer_hpbmin1/mi` 1.4602
    /// (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`);
    /// one host per job, installed global allocator layer; the cause of the
    /// residual gap is not established.
    pub huge_page_block_min_bytes: Option<usize>,

    /// Bound on ADVISED Large bytes, not on RSS; `None` resolves to `0`
    /// (unlimited). Constrains NEW outstanding positive-advice charges, not
    /// lifetime submissions; `0` bypasses the ledger and a partial-unknown
    /// native outcome can retain its charge. Independent of the cache
    /// `budget_bytes` (code-derived from `advise_fresh_large.rs`).
    pub huge_page_budget_bytes: Option<usize>,

    /// Gradient parameters for `LargeThpMode::Auto` — the per-request-size-group
    /// learning estimator; `None` resolves to `LargeThpGradient::CAUTIOUS`;
    /// unused by `Always`/`Off`. P358 at this default: sparse `large` win, no
    /// dense gain (Auto headline, `p358_board.md`).
    pub huge_page_gradient: Option<LargeThpGradient>,

    /// Task #332 stage A: which byte range of a fresh Large mapping is
    /// advised; `None` resolves to `ThpExtent::PayloadPrefix`; rounded to
    /// 2 MiB granules either way. New public field (source-breaking for
    /// exhaustive struct literals — see the struct-level note above).
    pub huge_page_extent: Option<ThpExtent>,

    /// Task #332 stage A: which allocator paths may advise; `None` resolves
    /// to `ThpOrigins::Both`; the filter runs before any advice. New public
    /// field (source-breaking for exhaustive struct literals — see the
    /// struct-level note above).
    pub huge_page_origins: Option<ThpOrigins>,

    #[doc = include_str!("large_cache_config/docs/p410_realloc_min_bytes_field.md")]
    pub huge_page_realloc_min_bytes: Option<usize>,

    #[doc = include_str!("large_cache_config/docs/p619_decommit_cached_payload.md")]
    pub decommit_cached_payload: CachedPayloadDecommit,

    /// `peak-retention`: how many bytes the process may keep above the
    /// `production` limits; `None` = 768 MiB, rounded down to 32 MiB, `0`
    /// off. One ledger serves all heaps and each charges it against its own
    /// value: a heap never raises the total above its value, so the total
    /// never exceeds the largest one. `Release`, an explicit `budget_bytes`
    /// or pool knob, or a headroom below 256 MiB still switch the retention
    /// off; at most 8160 MiB. Inert without the feature.
    pub peak_retention_bytes: Option<usize>,

    /// `large-region`: shared huge-page regions for Large blocks.
    #[cfg(feature = "large-region")]
    pub large_region: large_region::LargeRegionConfig,
    /// `windows-64k-pages`: the ordinary small segment, counted over the
    /// process, from which 64 KiB pages are used; `None` = 33, `0` never.
    #[cfg(feature = "windows-64k-pages")]
    pub windows_64k_pages_after_segments: Option<usize>,
}

/// Default of [`LargeCacheConfig::huge_page_after_segments`]: the very first
/// small segment of the process is the first to get the transparent-huge-page
/// hint.
#[cfg_attr(feature = "numa-aware", allow(dead_code))]
pub const DEFAULT_HUGE_PAGE_AFTER_SEGMENTS: usize = 1;
/// Largest threshold that is stored as is; a larger value means "never".
#[cfg_attr(feature = "numa-aware", allow(dead_code))]
pub const HUGE_PAGE_AFTER_SEGMENTS_MAX: usize = u32::MAX as usize;

/// Default slot count of the per-thread route pin cache.
pub const DEFAULT_PIN_CACHE_SLOTS: usize = 32;
/// Smallest configurable slot count of the route pin cache.
pub const PIN_CACHE_SLOTS_MIN: usize = 4;
/// Largest configurable slot count of the route pin cache (the capacity of
/// the per-thread slot array).
pub const PIN_CACHE_SLOTS_MAX: usize = 64;

/// G1-K7: default depot-overflow budget per heap (1 MiB of parked blocks).
pub const DEFAULT_DEPOT_BUDGET_BYTES: usize = 1024 * 1024;
/// G1-K7: bytes of the smallest full magazine (16 blocks of 16 B); the
/// budget resolves to a multiple of it.
pub const DEPOT_BUDGET_GRAIN: usize = 256;
/// G1-K7: budget ceiling — `(u16::MAX - DEPOT_K_MAX) * 256`, so a class's
/// `PerClass::parked: u16` holds its floor plus the whole overflow even for
/// 16 B blocks (pinned against the registry constants in `state/depot.rs`).
pub const DEPOT_BUDGET_MAX: usize = (u16::MAX as usize - 8) * DEPOT_BUDGET_GRAIN;

#[cfg(feature = "alloc-decommit")]
impl LargeCacheConfig {
    /// Construct a config with every optional knob unset and the mandatory
    /// cached-payload decommit choice set to `choice`.
    ///
    /// Chain setter calls to override individual knobs (runnable form in
    /// `tests/large_cache_config_knobs.rs`):
    ///
    /// ```text
    /// use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, LargeCacheMode};
    /// let cfg = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    ///     .budget_bytes(512 * 1024 * 1024)
    ///     .mode(LargeCacheMode::Lazy);
    /// ```
    #[must_use]
    #[inline]
    pub const fn new(choice: CachedPayloadDecommit) -> Self {
        Self {
            budget_bytes: None,
            headroom_bytes: None,
            decay_interval_ms: None,
            decay_rate_percent: None,
            mode: None,
            pool: SmallSegmentPoolConfig::DEFAULT,
            depot_budget_bytes: None,
            route_pin_cache_slots: None,
            huge_page_after_segments: None,
            huge_page_mode: None,
            huge_page_block_min_bytes: None,
            huge_page_budget_bytes: None,
            huge_page_gradient: None,
            huge_page_extent: None,
            huge_page_origins: None,
            huge_page_realloc_min_bytes: None,
            decommit_cached_payload: choice,
            peak_retention_bytes: None,
            #[cfg(feature = "large-region")]
            large_region: large_region::LargeRegionConfig::new(),
            #[cfg(feature = "windows-64k-pages")]
            windows_64k_pages_after_segments: None,
        }
    }

    /// Set the per-shard byte budget (hard ceiling on total cached bytes).
    ///
    /// When the cache would exceed this limit on a new deposit, the oldest
    /// cached slot is FIFO-evicted before admitting the new span; if `bytes`
    /// is smaller than the incoming span's usable size, the span is released
    /// to the OS immediately.
    ///
    /// `0` is a valid, least-surprising finite ceiling: it means "cache
    /// nothing" — every deposit immediately fails the budget check and the
    /// span is released to the OS instead of cached (large-cache disabled).
    /// This is a stored `Some(0)`, distinct from the default `None`. The
    /// default's RESOLVED meaning is feature-dependent: with
    /// `large-cache-extended` OFF, `None` resolves to unbounded (any span
    /// admissible); with the feature ON, an unset budget resolves to the
    /// FINITE `DEFAULT_EXTENDED_BUDGET_BYTES` (see `resolved_budget_bytes`
    /// and R14-5), so the cache is always budget-bounded there.
    ///
    /// (Before task #136 this method treated `0` as "unlimited" — the
    /// opposite of what `0` suggests; fixed pre-publish, never released.)
    ///
    /// Default: stored `None` — unbounded only with `large-cache-extended`
    /// OFF (see above).
    #[must_use]
    #[inline]
    pub const fn budget_bytes(mut self, bytes: usize) -> Self {
        self.budget_bytes = Some(bytes);
        self
    }

    /// Set the decay headroom target in bytes.
    ///
    /// This is the decay step's trigger/target, NOT a hard floor the cache is
    /// never released below. A tick fires only when cached bytes EXCEED this
    /// level, and then releases `decay_rate_percent` of the excess — but
    /// eviction releases WHOLE FIFO-oldest spans, so a tick can overshoot and
    /// leave the cache BELOW this level, and other paths may take it lower
    /// still (a deposit that fails the budget check evicts to fit; teardown
    /// drains the cache entirely). Higher headroom = more retained memory.
    ///
    /// IdleRelease exception: under the cfg-gated `LargeCacheMode::IdleRelease`
    /// the dispatch early-returns before the sole `run_decay_step`, so this
    /// field does NOT govern that mode's timed release (deliberate floor
    /// override); it stays saved and participates in config comparison on
    /// reclaim/fallback (`live_config_matches`). See `release_after_idle`.
    ///
    /// Default: 256 MiB.
    #[must_use]
    #[inline]
    pub const fn headroom_bytes(mut self, bytes: usize) -> Self {
        self.headroom_bytes = Some(bytes);
        self
    }

    /// Set the elapsed-time period used to count due decay steps, in
    /// milliseconds, measured with a monotonic clock.
    ///
    /// For a nonzero interval, the first eligible call primes the timer.
    /// Subsequent eligible clock checks process `due = min(elapsed / interval, 8)`
    /// steps inline; while excess remains after the batch the timer advances
    /// by `due * interval`, retaining fractional and capped whole-interval
    /// debt. A batch returning the cache to headroom instead sets the timer
    /// to the current time and discards debt; full cache trim resets timer
    /// and stride. Catch-up is not a minimum spacing guarantee while excess
    /// remains; calls at or below headroom leave accounting unchanged (the
    /// first batch after idle can still take up to eight steps — deferred
    /// as V5). See `docs/perf/R34_11_CATCHUP_DECAY_GATE.md` §1 for the
    /// accepted design.
    ///
    /// A value of `0` means "tick on every eligible large alloc/free" (useful
    /// for testing; zero ms is accepted): every event that finds the cache
    /// above its headroom floor decays in that same call — the first eligible
    /// event included (no timer-priming pass) — and the clock-read stride
    /// throttle described on [`LargeCacheMode::Lazy`] is bypassed entirely.
    /// This "tick on every event" zero semantics is a **`Lazy`-only**
    /// behavior: when the resolved mode is `IdleRelease`, an explicit `0` is
    /// clamped to the default interval at config resolution (see the shared
    /// P422 clamp note below and `resolved_decay_interval`), so the resolved
    /// interval is never zero under `IdleRelease`. Higher values mean fewer
    /// due intervals for the same elapsed time;
    /// they do not change the clock-read stride. Default: 1000 ms (1 second).
    #[doc = include_str!("large_cache_config/docs/p422_interval_zero_clamp.md")]
    #[must_use]
    #[inline]
    pub const fn decay_interval_ms(mut self, ms: u32) -> Self {
        self.decay_interval_ms = Some(ms);
        self
    }

    /// Set the fraction of the excess to release per tick, as an integer
    /// percent in `[1, 100]`.
    ///
    /// Values below 1 are clamped to 1; values above 100 are clamped to 100
    /// at resolution time.
    /// - `10` → release 10 % of `(cached − headroom)` per tick (default).
    /// - `100` → flush all excess in a single tick.
    ///
    /// IdleRelease exception: under the cfg-gated `LargeCacheMode::IdleRelease`
    /// the dispatch early-returns before the sole `run_decay_step`, so this
    /// field does NOT govern that mode's timed release; it stays saved and
    /// participates in config comparison on reclaim/fallback
    /// (`live_config_matches`). See `release_after_idle`.
    ///
    /// Default: 10 %.
    #[must_use]
    #[inline]
    pub const fn decay_rate_percent(mut self, pct: u32) -> Self {
        self.decay_rate_percent = Some(pct);
        self
    }

    /// Set the cache operating mode.
    ///
    /// - `LargeCacheMode::Lazy` (default): event-driven — due decay steps
    ///   run inline on a large alloc/free. To limit clock reads, once the
    ///   cache is above headroom and the timer is primed, the clock is
    ///   consulted every 64th such event; each check processes up to eight
    ///   due intervals using the bounded catch-up policy described on
    ///   [`decay_interval_ms`](Self::decay_interval_ms), and remaining debt
    ///   can trigger another batch while excess remains. A batch reaching
    ///   headroom discards debt; full trim resets the timer. A zero
    ///   `decay_interval_ms` bypasses the stride and runs one step on every
    ///   eligible event, the first included. No background thread; idle
    ///   processes pay nothing.
    ///
    /// `LargeCacheMode` is `#[non_exhaustive]`, leaving room for future modes
    /// to be added as a non-breaking change. Today `Lazy` is always
    /// constructible; the cfg-gated `IdleRelease` variant (feature
    /// `large-cache-idle-release`, and only without `large-cache-adaptive`
    /// or `numa-aware`)
    /// is selectable through the cfg-gated builder method
    /// `release_after_idle()`, which is the
    /// preferred (and reviewed) spelling; the stage-2 runtime behaviour
    /// (dispatch to `maybe_idle_release_large_cache`, P422 §9) is
    /// implemented under the enabled feature and the branch does not compile
    /// when the feature is off (see the method's docs).
    ///
    /// Default: `LargeCacheMode::Lazy`.
    #[must_use]
    #[inline]
    pub const fn mode(mut self, m: LargeCacheMode) -> Self {
        self.mode = Some(m);
        self
    }

    #[doc = include_str!("large_cache_config/docs/p422_release_after_idle.md")]
    #[must_use]
    #[inline]
    #[cfg(all(
        feature = "large-cache-idle-release",
        not(feature = "large-cache-adaptive"),
        not(feature = "numa-aware")
    ))]
    pub const fn release_after_idle(mut self) -> Self {
        self.mode = Some(LargeCacheMode::IdleRelease);
        self
    }

    /// Build a config from a [`crate::policy::Profile`] — a small builder
    /// over two independent, named, measured axes
    /// ([`crate::policy::SmallPoolPolicy`] for the small-pool pair,
    /// [`crate::policy::LargeCachePolicy`] for the large-cache
    /// `headroom_bytes`). See [`crate::policy::Profile`]'s own docs for
    /// exactly what each axis sets and the measured gate reports
    /// (R27-3/R27-4/R30-6/R31-1/R31-2) each value is drawn from.
    ///
    /// Equivalent to (illustrative, not a doctest per this project's "no
    /// doctests" rule):
    ///
    /// ```text
    /// use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, Profile, SmallPoolPolicy, SmallSegmentPoolConfig};
    ///
    /// let cfg = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    ///     .headroom_bytes(64 * 1024 * 1024)
    ///     .pool(SmallSegmentPoolConfig::new().pool_segments(8).pool_byte_cap(32 * 1024 * 1024));
    /// // is the same resolved config as:
    /// let cfg2 = LargeCacheConfig::for_profile(Profile::new().small_pool(SmallPoolPolicy::Throughput), CachedPayloadDecommit::Keep);
    /// ```
    ///
    /// Every other knob (`budget_bytes`, `decay_interval_ms`,
    /// `decay_rate_percent`, `mode`) stays at its own built-in default —
    /// chain further setter calls on the result to override them.
    #[must_use]
    #[inline]
    pub const fn for_profile(
        profile: crate::policy::profile::Profile,
        choice: CachedPayloadDecommit,
    ) -> Self {
        profile.to_config(choice)
    }

    /// Set the empty-small-segment hysteresis pool config (Mechanism 2, task
    /// #51). Default: [`SmallSegmentPoolConfig::DEFAULT`] (pool enabled,
    /// 4 segments / 16 MiB). Pass
    /// `SmallSegmentPoolConfig::new().pool_segments(0)` to disable pooling
    /// (immediate release of every empty small segment — the pre-Mechanism-2
    /// behaviour).
    #[must_use]
    #[inline]
    pub const fn pool(mut self, pool: SmallSegmentPoolConfig) -> Self {
        self.pool = pool;
        self
    }

    /// Set the per-thread byte budget of the magazine-depot overflow (G1-K7).
    ///
    /// Each thread's heap keeps freed small blocks (16..1024 B) in its
    /// magazines and a fixed per-class depot (241,408 B at most). When that
    /// fills, up to `bytes` more of freed blocks stay parked in the depot
    /// overflow instead of going back to their segments, so a later burst
    /// of same-class allocations is served by copying pointers rather than
    /// walking free lists. Larger values speed up alloc/free cycles over
    /// large cohorts and hold more memory per thread between bursts; parked
    /// blocks also keep their segments from being released. Unused overflow
    /// decays back over the heap's next cold events; `trim`, thread exit
    /// and slot recycle empty it. Default 1 MiB; `0` disables the overflow;
    /// values are rounded down to 256 B and capped at 16,774,912 B; applied
    /// when the thread's heap is first created (a recycled heap keeps the
    /// budget it was created with — see `config_conflicts_total`).
    /// Behaviour and measurements: README "Depot overflow budget".
    #[must_use]
    #[inline]
    pub const fn depot_budget_bytes(mut self, bytes: usize) -> Self {
        self.depot_budget_bytes = Some(bytes);
        self
    }

    /// Set the number of slots of the per-thread **route pin cache** used by
    /// the foreign-free path (blocks freed on a thread other than the one
    /// that allocated them; needs `alloc-xthread`).
    ///
    /// The cache remembers, per thread, the route descriptors of the owner
    /// segments that thread recently freed into, so a free of such a block
    /// skips the shared directory lookup. It is direct-mapped by segment index
    /// (`(address / 4 MiB) mod slots`): consecutive segments of one owner never
    /// collide, and a producer that frees blocks of up to about half `slots`
    /// owner segments in any order stays on the fast path. Each occupied slot
    /// keeps a route descriptor and its sidecar alive after the segment is
    /// gone — up to about 0.29 MiB per slot worst case (every size class in
    /// use; typically far less) until the slot is reused, swept or the thread
    /// exits: **about `slots × 0.29 MiB` per idle producer thread at most**.
    ///
    /// The value is rounded **down** to a power of two and clamped to
    /// `4..=64`; it never panics. Default 32 (≈ 9.3 MiB worst-case retention).
    ///
    /// **Process-wide, first config wins.** Producer threads usually only
    /// free and never bind a heap, so the value cannot travel with a heap:
    /// the first heap materialised with an explicit config publishes it,
    /// every thread adopts it at its first insert into the cache, a thread
    /// that already received its first insert keeps the count it adopted,
    /// and a different value from a later config is ignored. Build the
    /// `SeferAlloc` static with this value. Behaviour and measurements:
    /// README "Foreign-free route pin cache".
    #[must_use]
    #[inline]
    pub const fn route_pin_cache_slots(mut self, slots: usize) -> Self {
        self.route_pin_cache_slots = Some(slots);
        self
    }

    /// TEST-ONLY: the resolved route-pin-cache slot count of this config.
    #[doc(hidden)]
    #[cfg(feature = "internals")]
    #[must_use]
    #[inline]
    pub const fn dbg_resolved_route_pin_cache_slots(&self) -> usize {
        self.resolved_route_pin_cache_slots()
    }

    /// Resolve the route-pin-cache slot count: default when unset, rounded
    /// down to a power of two, clamped to `PIN_CACHE_SLOTS_MIN..=MAX`.
    /// Callers live only under `alloc-global` (heap-core materialisation and
    /// its live-config check) or `internals` (dbg hook).
    #[must_use]
    #[cfg_attr(
        not(any(feature = "alloc-global", feature = "internals")),
        allow(dead_code)
    )]
    #[inline]
    pub const fn resolved_route_pin_cache_slots(&self) -> usize {
        let n = match self.route_pin_cache_slots {
            Some(v) => v,
            None => DEFAULT_PIN_CACHE_SLOTS,
        };
        let n = if n < PIN_CACHE_SLOTS_MIN {
            PIN_CACHE_SLOTS_MIN
        } else if n > PIN_CACHE_SLOTS_MAX {
            PIN_CACHE_SLOTS_MAX
        } else {
            n
        };
        // Largest power of two not above `n`.
        1usize << (usize::BITS - 1 - n.leading_zeros())
    }

    /// Linux transparent-huge-page hint for growing heaps: the number of
    /// small segments (4 MiB each, counted over the whole process) from
    /// which a **newly reserved** small segment is advised `MADV_HUGEPAGE`.
    /// A heap growing in small blocks pays one page fault per 4 KiB page;
    /// with the hint the kernel can back segments with 2 MiB pages (about
    /// 10× fewer faults while filling, TH-1). The price is memory: a huge
    /// page is committed whole, so a lightly touched segment can hold more
    /// RSS than 4 KiB pages would (measured 136 → 200 MiB peak RSS on one
    /// growth shape). Earlier segments keep 4 KiB pages.
    ///
    /// * Default **1**: the first ORDINARY small-segment reservation of the
    ///   process is hinted (the primordial mapping stays 4 KiB); until
    ///   2026-11-30 the default was 16 (historical CF3), until 2026-12-03 it
    ///   was 4; evidence: RP2 A/B P281 §4.2–4.3 and the existing CHANGELOG
    ///   entry. `0` disables only this hint, not the sidecar/leaf advice.
    /// * `2`+ delay the hint to the N-th reservation; **`0` never hints**
    ///   (RSS-conservative). Values above `u32::MAX` act as `0`.
    /// * No-op on other non-Linux targets (`aligned_vmem::Reservation::advise_huge_pages`
    ///   `madvise(MADV_HUGEPAGE)` cfg arm; Linux measured, Android code-supported), with
    ///   `numa-aware`, and where THP is disabled by the system.
    ///
    /// **Process-wide, first config wins**: the segment count is a process
    /// counter, so the first heap materialised publishes the resolved
    /// config (default included) and a later differing value is ignored.
    /// Build the `SeferAlloc` static with this value.
    #[must_use]
    #[inline]
    pub const fn huge_page_after_segments(mut self, segments: usize) -> Self {
        self.huge_page_after_segments = Some(segments);
        self
    }

    // (task #364) The large-THP knob builders, the explicit-knob detector and
    // the tuple resolver live in the child module `thp` below; their
    // documentation moved verbatim to keep this file under the 1000-line
    // code-file guard. Public paths are unchanged (inherent impl, same
    // crate). `dbg_resolved_thp_tuple` stays here: its reviewed dbg-hook
    // path is pinned in `scripts/dbg-hook-reviewed-surface.mjs`.

    /// TEST-ONLY: the resolved large-THP tuple of this config.
    #[doc(hidden)]
    #[cfg(feature = "internals")]
    #[must_use]
    #[inline]
    pub const fn dbg_resolved_thp_tuple(&self) -> ThpTuple {
        self.resolved_thp_tuple()
    }

    /// TEST-ONLY: the resolved huge-page threshold of this config
    /// (`0` = never hint).
    #[doc(hidden)]
    #[cfg(feature = "internals")]
    #[must_use]
    #[inline]
    pub const fn dbg_resolved_huge_page_after_segments(&self) -> usize {
        self.resolved_huge_page_after_segments()
    }

    /// Resolve the huge-page threshold: default when unset, `0` for "never",
    /// a value above [`HUGE_PAGE_AFTER_SEGMENTS_MAX`] also means "never".
    #[must_use]
    #[cfg_attr(feature = "numa-aware", allow(dead_code))]
    #[inline]
    pub const fn resolved_huge_page_after_segments(&self) -> usize {
        let n = match self.huge_page_after_segments {
            Some(v) => v,
            None => DEFAULT_HUGE_PAGE_AFTER_SEGMENTS,
        };
        if n > HUGE_PAGE_AFTER_SEGMENTS_MAX {
            0
        } else {
            n
        }
    }

    /// TEST-ONLY (G1-K7): the resolved depot-overflow budget of this config.
    #[doc(hidden)]
    #[cfg(feature = "internals")]
    #[must_use]
    #[inline]
    pub const fn dbg_resolved_depot_budget(&self) -> usize {
        self.resolved_depot_budget_bytes()
    }

    /// TEST-ONLY: the resolved `decommit_cached_payload` flag of this config.
    #[doc = include_str!("large_cache_config/docs/p619_decommit_cached_payload.md")]
    #[doc(hidden)]
    #[cfg(feature = "internals")]
    #[must_use]
    #[inline]
    pub const fn dbg_resolved_decommit_cached_payload(&self) -> bool {
        self.resolved_decommit_cached_payload()
    }

    // ── Resolution helpers (pub) ──────────────────────────────────────

    /// Resolve the depot-overflow budget (G1-K7): default when unset, then
    /// capped at [`DEPOT_BUDGET_MAX`] and rounded down to
    /// [`DEPOT_BUDGET_GRAIN`]. Callers live only under `alloc-global`
    /// (heap-core depot budget materialisation and its live-config check)
    /// or `internals` (dbg hook).
    #[must_use]
    #[cfg_attr(
        not(any(feature = "alloc-global", feature = "internals")),
        allow(dead_code)
    )]
    #[inline]
    pub const fn resolved_depot_budget_bytes(&self) -> usize {
        let b = match self.depot_budget_bytes {
            Some(v) => v,
            None => DEFAULT_DEPOT_BUDGET_BYTES,
        };
        let b = if b > DEPOT_BUDGET_MAX {
            DEPOT_BUDGET_MAX
        } else {
            b
        };
        b / DEPOT_BUDGET_GRAIN * DEPOT_BUDGET_GRAIN
    }

    /// Resolve the byte budget. `None` = unbounded (no admission limit).
    ///
    /// R14-5 (task #290): when `large-cache-extended` is compiled in AND the
    /// caller never called [`budget_bytes`](Self::budget_bytes) (the stored
    /// field is `None`), this resolves to
    /// [`DEFAULT_EXTENDED_BUDGET_BYTES`] rather than `None` — see that
    /// constant's doc for the full rationale (RSS-retention hazard the
    /// extension introduces once slot count alone stops being a meaningful
    /// bound). An explicit `.budget_bytes(n)` call (any `n`, including `0`)
    /// always wins over this fallback, exactly like every other resolver in
    /// this module. Base-cache builds (feature OFF) are unaffected: the
    /// stored `None` resolves to `None` exactly as before this task.
    #[must_use]
    #[inline]
    pub const fn resolved_budget_bytes(&self) -> Option<usize> {
        #[cfg(feature = "large-cache-extended")]
        {
            match self.budget_bytes {
                Some(v) => Some(v),
                None => Some(DEFAULT_EXTENDED_BUDGET_BYTES),
            }
        }
        #[cfg(not(feature = "large-cache-extended"))]
        {
            self.budget_bytes
        }
    }

    /// Resolve the headroom floor in bytes. Falls back to the default (256 MiB)
    /// when unset.
    #[must_use]
    #[inline]
    pub const fn resolved_headroom_bytes(&self) -> usize {
        match self.headroom_bytes {
            Some(v) => v,
            None => DEFAULT_HEADROOM_BYTES,
        }
    }

    /// Resolve the decay interval as a `Duration` (default 1 000 ms when unset;
    /// `Duration::ZERO` keeps its Lazy per-event meaning unless the P422 clamp below applies).
    #[doc = include_str!("large_cache_config/docs/p422_interval_zero_clamp.md")]
    #[must_use]
    #[inline]
    pub fn resolved_decay_interval(&self) -> core::time::Duration {
        let ms = match self.decay_interval_ms {
            Some(v) => v as u64,
            None => DEFAULT_DECAY_INTERVAL_MS,
        };
        #[cfg(all(
            feature = "large-cache-idle-release",
            not(feature = "large-cache-adaptive"),
            not(feature = "numa-aware")
        ))]
        let ms = if ms == 0 && self.resolved_mode() == LargeCacheMode::IdleRelease {
            DEFAULT_DECAY_INTERVAL_MS
        } else {
            ms
        };
        core::time::Duration::from_millis(ms)
    }

    /// Resolve the decay rate as basis points. The stored percent value is
    /// clamped to `[1, 100]` and converted (`pct * 100 = basis points`).
    /// Falls back to the default (10 % → 1000 bp) when unset.
    #[must_use]
    #[inline]
    pub const fn resolved_decay_rate_bp(&self) -> u32 {
        let pct = match self.decay_rate_percent {
            Some(p) => p,
            None => DEFAULT_DECAY_RATE_PERCENT,
        };
        // Clamp to [1, 100].
        let clamped = if pct < 1 {
            1
        } else if pct > 100 {
            100
        } else {
            pct
        };
        clamped * 100 // percent → basis points
    }

    /// Resolve the cache operating mode. Falls back to `Lazy` when unset.
    #[must_use]
    #[inline]
    pub const fn resolved_mode(&self) -> LargeCacheMode {
        match self.mode {
            Some(m) => m,
            None => LargeCacheMode::Lazy,
        }
    }

    /// Resolve the empty-small-segment pool config (Mechanism 2, task #51).
    #[must_use]
    #[inline]
    pub const fn resolved_pool(&self) -> SmallSegmentPoolConfig {
        self.pool
    }
}
