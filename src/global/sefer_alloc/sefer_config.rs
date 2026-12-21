//! The additive public config wrappers for the `SeferAlloc::with_*_config`
//! constructors: task #388 (P336)'s `SeferConfig` (feature `carve-first`)
//! and task #427 (P481)'s `SeferDenseConfig` (feature `large-dense-levers`).
//!
//! One file carries BOTH wrappers deliberately: each is the same smallest
//! additive shape (`LargeCacheConfig` by value + the new default-off bools)
//! and they are one responsibility — the opt-in configuration wrappers over
//! the GlobalAlloc face. A separate file per wrapper would push
//! `src/global/sefer_alloc` past its 7-entry structure limit (the ratchet
//! forbids growing it); this sibling-cluster exception is documented here
//! per CLAUDE.md's one-file-one-export rule. Compiled per type under its own
//! feature (both default OFF and not in `production`), so a build without
//! either feature has an identical public API surface to pre-#427.
//!
//! Per P395 §6, NO field is added to the public `LargeCacheConfig` or to
//! either wrapper (existing exhaustive struct literals must keep compiling);
//! these are NEW additive wrapper types with NEW additive constructors.
//
// Task P621 S0 (P453 §4.1): the public three-state carve-first mode,
// re-exported from the registry crate so users get
// `sefer_alloc::CarveFirstMode` (exhaustively matchable, NOT
// `#[non_exhaustive]`).
#[cfg(feature = "carve-first")]
pub use sefer_registry::registry::carve_first_flag::CarveFirstMode;

/// Additive, opt-in configuration for `SeferAlloc::with_sefer_config`
/// (task #388). The smallest additive wrapper: the existing
/// `LargeCacheConfig` plus one new bool, `carve_first`, default `false`.
///
/// The `carve_first` bool is a **process-level, first-config-wins** switch
/// for the carve-first small-segment refill prototype (P336): whichever
/// `SeferConfig` publishes first on the cold initialization chain fixes the
/// process-wide value; later instances with a different value are absorbed
/// (and, under `bench-internals`, counted) without reconfiguring anything.
/// It is never stored in, nor read by, `HeapCore`/`AllocCore`/`PerClass`/
/// `Tcache` — the readback lives in the registry crate
/// (`sefer_registry::registry::carve_first_flag`), outside every heap
/// struct, so `HeapCore`'s pinned size (9464/9472) does not grow.
///
/// Default (`SeferConfig::default()`) is byte-identical allocator behavior
/// to `SeferAlloc::new()` / `SeferAlloc::with_config(LargeCacheConfig::DEFAULT)`.
///
/// ```text
/// use sefer_alloc::{SeferAlloc, SeferConfig};
///
/// #[global_allocator]
/// static GLOBAL: SeferAlloc = SeferAlloc::with_sefer_config(
///     SeferConfig::new(), // carve_first defaults to false
/// );
/// ```
#[cfg(feature = "carve-first")]
#[derive(Debug, Clone, Copy)]
pub struct SeferConfig {
    /// The existing large-cache configuration, threaded through the same
    /// cold TLS/fallback chain `SeferAlloc::with_config` already uses.
    pub large_cache: crate::alloc_core::LargeCacheConfig,
    /// The opt-in carve-first prototype switch (P336). `false` (the default)
    /// retains the current refill/retry behavior and count exactly.
    pub carve_first: bool,
}

#[cfg(feature = "carve-first")]
impl SeferConfig {
    /// Defaults: `large_cache == LargeCacheConfig::DEFAULT`,
    /// `carve_first == false`. `const` so a config can be built in a
    /// `#[global_allocator]` static initialiser.
    #[must_use]
    pub const fn new() -> Self {
        Self {
            large_cache: crate::alloc_core::LargeCacheConfig::DEFAULT,
            carve_first: false,
        }
    }

    /// Override the large-cache portion (builder style, `const fn`).
    #[must_use]
    pub const fn large_cache(mut self, large_cache: crate::alloc_core::LargeCacheConfig) -> Self {
        self.large_cache = large_cache;
        self
    }

    /// Override the carve-first switch (builder style, `const fn`).
    #[must_use]
    pub const fn carve_first(mut self, carve_first: bool) -> Self {
        self.carve_first = carve_first;
        self
    }
}

#[cfg(feature = "carve-first")]
impl Default for SeferConfig {
    fn default() -> Self {
        Self::new()
    }
}

/// Additive, opt-in configuration for `SeferAlloc::with_dense_config`
/// (task #427, P481): the existing `LargeCacheConfig` plus the two
/// default-off Large-cache dense-placement handles, each a process-level,
/// first-config-wins bool (whichever config publishes first on the cold
/// initialization chain fixes the process-wide value; later instances with a
/// different value are absorbed and, under `bench-internals`, counted as
/// conflicts, without reconfiguring anything). The flags are never stored
/// in, nor read by, `HeapCore`/`AllocCore` struct state — the cells live in
/// `sefer_alloc_core::alloc_core::large_dense_flags` outside every heap
/// struct, so no heap struct grows. The `carve-first` combination is fully
/// wired, not silently inert: with both features enabled the dense flags
/// publish through the dense-carve TLS-bind sibling and
/// `fallback::with_heap_config_carve_dense` on the same cold chain.
///
/// Default (`SeferDenseConfig::default()`) gives allocator behavior identical
/// to `SeferAlloc::new()` / `with_config(LargeCacheConfig::DEFAULT)`: the
/// default chains settle both config cells to `false` via the if-unset
/// publication after a successful cold bind/fallback materialisation
/// (settling the defaults without counting conflicts), and with both values
/// `false` the allocator issues no OS call and no selector work.
///
/// # The two handles (both default `false`)
///
/// - `prefault_fresh_large` (Handle A): after the normal THP advice, a fresh
///   ORDINARY Large reservation (never a cache hit, never a `ReallocMove`
///   destination) is prefaulted with `madvise(MADV_POPULATE_WRITE)` over
///   EXACTLY the full base pages inside the requested payload — start at
///   the payload offset `hdr_aligned`, length `floor(size / page) * page`;
///   the header prefix before the payload is NOT prefaulted and a partial
///   tail page is NOT widened; a request smaller than one base page skips
///   with no OS call and no counter movement. Supported Linux ONLY —
///   Android is NOT claimed and NOT called by this handle; ANY kernel or
///   platform refusal — including `EINVAL` on pre-5.14 kernels — is
///   silently absorbed and the mapping stays on normal lazy touching. The
///   allocation contract, THP policy, cache and free behavior are unchanged.
/// - `prefer_used_large_prefix` (Handle B): among EQUAL best-fit Large-cache
///   candidates of one heap and the same `usable_size`, the slot with the
///   GREATEST previously issued/requested payload prefix wins the tie
///   (dense placement), instead of the historical first-slot tie-break.
///   While the handle is ON the `large-cache-adaptive` exact-fit early
///   break is suppressed so every equal candidate is considered; while it
///   is OFF the historical first-slot tie-break and early exit are
///   preserved byte-exactly. The history belongs to the cache reservation
///   and resets when that reservation is released. This is ONLY a
///   dense-placement hint: no guarantee that the recorded prefix is
///   touched, resident, or zero. With the handle off, the current
///   first-slot tie behavior is preserved
///   exactly.
///
/// ```text
/// use sefer_alloc::{SeferAlloc, SeferDenseConfig};
///
/// #[global_allocator]
/// static GLOBAL: SeferAlloc = SeferAlloc::with_dense_config(
///     SeferDenseConfig::new()
///         .prefault_fresh_large(true)
///         .prefer_used_large_prefix(true),
/// );
/// ```
#[cfg(feature = "large-dense-levers")]
#[derive(Debug, Clone, Copy)]
pub struct SeferDenseConfig {
    /// The existing large-cache configuration, threaded through the same
    /// cold TLS/fallback chain `SeferAlloc::with_config` already uses.
    pub large_cache: crate::alloc_core::LargeCacheConfig,
    /// Handle A switch: `MADV_POPULATE_WRITE` prefault of fresh ordinary
    /// Large reservations (see the type-level doc). `false` (the default)
    /// retains the current lazy-touch behavior and counter counts exactly.
    pub prefault_fresh_large: bool,
    /// Handle B switch: dense-prefix tie-break among equal best-fit
    /// Large-cache candidates (see the type-level doc). `false` (the
    /// default) retains the current first-slot tie behavior exactly.
    pub prefer_used_large_prefix: bool,
}

#[cfg(feature = "large-dense-levers")]
impl SeferDenseConfig {
    /// Defaults: `large_cache == LargeCacheConfig::DEFAULT`, both handles
    /// `false`. `const` so a config can be built in a `#[global_allocator]`
    /// static initialiser.
    #[must_use]
    pub const fn new() -> Self {
        Self {
            large_cache: crate::alloc_core::LargeCacheConfig::DEFAULT,
            prefault_fresh_large: false,
            prefer_used_large_prefix: false,
        }
    }

    /// Override the large-cache portion (builder style, `const fn`).
    #[must_use]
    pub const fn large_cache(mut self, large_cache: crate::alloc_core::LargeCacheConfig) -> Self {
        self.large_cache = large_cache;
        self
    }

    /// Override the Handle A switch (builder style, `const fn`).
    #[must_use]
    pub const fn prefault_fresh_large(mut self, prefault_fresh_large: bool) -> Self {
        self.prefault_fresh_large = prefault_fresh_large;
        self
    }

    /// Override the Handle B switch (builder style, `const fn`).
    #[must_use]
    pub const fn prefer_used_large_prefix(mut self, prefer_used_large_prefix: bool) -> Self {
        self.prefer_used_large_prefix = prefer_used_large_prefix;
        self
    }
}

#[cfg(feature = "large-dense-levers")]
impl Default for SeferDenseConfig {
    fn default() -> Self {
        Self::new()
    }
}

// ---------------------------------------------------------------------------
// Mechanically MOVED (verbatim, docs included) from `core.rs` (P621 S0): the
// two additive config constructors live beside their config wrapper types in
// this file, which is the one file in this 7-entry directory with room for
// them; `core.rs` needed the headroom for the S0 mode constructor/readback.
// Behavior is unchanged; only the module path of the `impl` block moved.
// ---------------------------------------------------------------------------
#[cfg(feature = "carve-first")]
impl super::core::SeferAlloc {
    /// Task #388 (P336): construct the allocator with the additive public
    /// [`SeferConfig`](crate::SeferConfig) wrapper — the existing
    /// [`LargeCacheConfig`](crate::alloc_core::LargeCacheConfig) plus the
    /// opt-in `carve_first` bool (default `false`).
    ///
    /// ```text
    /// use sefer_alloc::{SeferAlloc, SeferConfig};
    ///
    /// #[global_allocator]
    /// static GLOBAL: SeferAlloc = SeferAlloc::with_sefer_config(
    ///     SeferConfig::new().carve_first(true),
    /// );
    /// ```
    ///
    /// # WARNING — exact P419 price (read before enabling `carve_first`)
    ///
    /// `carve_first: true` opts this process into the **carve-first**
    /// magazine-refill mode designed in
    /// `docs/perf/P419_CARVE_FIRST_FLAG_DESIGN.md` (P336, the prototype it
    /// supersedes, is a **NO-GO as a knob or a default**). The implemented
    /// flag's exact measured price (P419 slot, 12 pairs, four arms, one
    /// host per scenario job; P419 §7.1): **`wild` peak RSS ×1.5996 base,
    /// +72.6 MiB** vs the sefer no-flag arm — still failing the project's
    /// usual +10% / +64 MiB memory band. Absolute candidate `wild` peak
    /// RSS 193.7 MiB vs mimalloc 422.9 MiB (context, not a win claim);
    /// parity with mimalloc was not observed in any small scenario.
    /// `grow64` time vs the default build 0.9267 [0.9018; 0.9523], but
    /// against mimalloc 1.1312 [1.1011; 1.1620] (slower) — no performance
    /// win is claimed for any configuration. The mechanism: the carve runs
    /// BEFORE the discovery pass that also re-uses freed blocks, so blocks
    /// a discovery scan would have handed back are left dead and fresh
    /// ones carved.
    /// This implementation applies the knob fixes P336 demanded:
    /// capacity-miss vs resource-failure distinction, no implicit second
    /// refill after a resource failure, and a single progress-gated rescue
    /// retry. No RSS, time or performance acceptance is claimed; this is
    /// an opt-in prototype behind a default-off, non-production feature.
    ///
    /// # Failure / fallback contract (task #406)
    ///
    /// The internal `CarveFirstOutcome` enum (named as
    /// `sefer_alloc_core::alloc_core::CarveFirstOutcome`) has FOUR variants
    /// mapped to THREE outward response buckets:
    /// `Served(filled)` is a success; `CapacityMiss` (no space in the current
    /// segment) and `PreparedCommitMiss` (room existed, the sidecar prepare
    /// succeeded, but the commit charge failed) both share exactly ONE
    /// ordinary free-before-bump legacy refill — the FIRST legacy refill
    /// after the carve miss, not a guaranteed second refill and not a
    /// guaranteed success: the tagged rescue-retry predicate admits only a
    /// first `CapacityMiss` result, and a sticky commit failure (OOM) in the
    /// tagged legacy tail surfaces to the caller as a null return;
    /// `ResourceFailure` (the sidecar `prepare_range` refused, `Err(())`)
    /// returns null to the caller immediately — no fallthrough, no rescue,
    /// no retry. Two non-rollback caveats: a partial prepare may leave the
    /// prepared sidecar leaf published (zero issued blocks) with its backing
    /// memory held until the ordinary sidecar reset/teardown — an accepted
    /// cost, never rolled back; and `PreparedCommitMiss` is not a literal
    /// no-mutation rollback either — the lazy carve path sets
    /// `decommitted = false` BEFORE the failing `commit_pages`, so the
    /// decommitted flag may conservatively clear (asserted unchanged: no
    /// output, no issued block, no bump, no live/head, no page map, no
    /// committed frontier).
    ///
    /// Scope: the flag is default-off (`new()` / `with_config()` keep
    /// `carve_first == false`), the `production` feature set excludes it, the
    /// genuine lazy-commit fault tests are Windows-only (CI fault rows run on
    /// a windows-latest runner), and the implementation is not covered by the
    /// interpreter-based undefined-behavior checker and does not cover NUMA
    /// topologies.
    ///
    /// # Binding semantics
    ///
    /// Same as [`with_config`](Self::with_config)'s (per-slot / per-thread /
    /// fallback "first to materialise wins"): the large-cache portion threads
    /// through the unchanged cold TLS/fallback chain, and the `carve_first`
    /// bool publishes once, process-wide, first-config-wins (later instances
    /// with a different value are absorbed, and counted under
    /// `bench-internals`, without reconfiguring anything). `new()` and
    /// `with_config()` keep `carve_first == false` and the pre-#388 behavior
    /// exactly. Only present under `carve-first` (which implies
    /// `alloc-global` + `alloc-decommit` + `fastbin`).
    #[cfg(feature = "carve-first")]
    #[must_use]
    pub const fn with_sefer_config(config: crate::global::sefer_alloc::SeferConfig) -> Self {
        Self {
            config: config.large_cache,
            #[cfg(feature = "carve-first")]
            // P621 S0 bool compatibility: `true` -> `Unconditional`,
            // `false` -> `Off` — byte-identical to the legacy publication.
            carve_mode: if config.carve_first {
                sefer_registry::registry::carve_first_flag::CarveFirstMode::Unconditional
            } else {
                sefer_registry::registry::carve_first_flag::CarveFirstMode::Off
            },
            // Task #427: the carve-first wrapper carries no dense handles;
            // both default to false under `large-dense-levers` (an explicit
            // dense config publishes them via `with_dense_config`).
            #[cfg(feature = "large-dense-levers")]
            prefault_fresh_large: false,
            #[cfg(feature = "large-dense-levers")]
            prefer_used_large_prefix: false,
            // Default chain (the carve wrapper carries no dense bools):
            // never publishes explicit false.
            #[cfg(feature = "large-dense-levers")]
            dense_explicit: false,
        }
    }
}

#[cfg(all(feature = "alloc-decommit", feature = "large-dense-levers"))]
impl super::core::SeferAlloc {
    /// Task #427 (P481): construct the allocator with the additive public
    /// [`SeferDenseConfig`](crate::SeferDenseConfig) wrapper — the existing
    /// [`LargeCacheConfig`](crate::alloc_core::LargeCacheConfig) plus the
    /// two default-off Large-cache dense-placement handles
    /// (`prefault_fresh_large`, `prefer_used_large_prefix`).
    ///
    /// ```text
    /// use sefer_alloc::{SeferAlloc, SeferDenseConfig};
    ///
    /// #[global_allocator]
    /// static GLOBAL: SeferAlloc = SeferAlloc::with_dense_config(
    ///     SeferDenseConfig::new()
    ///         .prefault_fresh_large(true)
    ///         .prefer_used_large_prefix(true),
    /// );
    /// ```
    ///
    /// # Handle semantics (both default `false`; see `SeferDenseConfig`'s
    /// doc for the full contract)
    ///
    /// - `prefault_fresh_large` (Handle A): a fresh ORDINARY Large
    ///   reservation is prefaulted with `madvise(MADV_POPULATE_WRITE)` over
    ///   EXACTLY the full base pages inside the requested payload (start at
    ///   the payload offset `hdr_aligned`, length `floor(size/page)*page`;
    ///   no header prefix, no partial tail; a request smaller than one base
    ///   page skips uncounted), AFTER the normal THP advice. Supported
    ///   Linux ONLY — Android is NOT claimed and NOT called by this handle
    ///   (every other target is a counted no-op).
    ///   ANY refusal — unsupported platform, kernel `EINVAL` on pre-5.14
    ///   kernels, validation — is silently absorbed: normal lazy touching
    ///   resumes and the allocation contract, THP policy, cache and free
    ///   behavior are unchanged. Never applies to cache hits or
    ///   `ReallocMove` destinations.
    /// - `prefer_used_large_prefix` (Handle B): among EQUAL best-fit
    ///   Large-cache candidates of one heap and the same `usable_size`, the
    ///   slot with the greatest previously issued/requested payload prefix
    ///   wins the tie. The history belongs to the cache reservation and
    ///   resets when that reservation is released. ONLY a dense-placement
    ///   hint — no guarantee of touched/resident/zero data. Off preserves
    ///   the current first-slot tie behavior exactly.
    ///
    /// # First-config-wins / conflicts
    ///
    /// Each handle publishes once, process-wide, first-config-wins, on the
    /// cold TLS/fallback chain AFTER a successful materialization/bind.
    /// BOTH resolver wirings thread the dense flags: under `not(carve-first)`
    /// through the dense TLS-bind slow path and the dense fallback chain,
    /// and with `carve-first` ALSO enabled through the dense-carve TLS-bind
    /// sibling and `fallback::with_heap_config_carve_dense` (both the
    /// `carve_first` bool — `false`, as this constructor never sets it — and
    /// the two dense handles publish on the same cold chain, so the
    /// combination is fully wired, not silently inert). Later explicit
    /// instances with different values are absorbed and, under
    /// `bench-internals`, counted in `P481_DENSE_CONFIG_CONFLICTS`; passive
    /// readback via `dbg_large_dense_publication` (publication state) /
    /// `dbg_large_dense_readback` (resolved values), counters via
    /// `dbg_large_dense_counters`. `new()` / `with_config()` settle
    /// `(false, false)` via the if-unset default publication (never counted
    /// as conflicts): the FIRST successfully materialized heap fixes the
    /// process-level default, and a later explicit dense config CONFLICTS
    /// against it (absorbed, counted) instead of silently winning.
    ///
    /// Only present under `large-dense-levers` (which implies `alloc-global`
    /// + `alloc-decommit`; NOT in `production`).
    #[cfg(feature = "large-dense-levers")]
    #[must_use]
    pub const fn with_dense_config(config: crate::global::sefer_alloc::SeferDenseConfig) -> Self {
        Self {
            config: config.large_cache,
            prefault_fresh_large: config.prefault_fresh_large,
            prefer_used_large_prefix: config.prefer_used_large_prefix,
            // P621 S0: the dense wrapper carries no mode — pre-P621
            // behavior exactly (`Off`; its bool path is unchanged).
            #[cfg(feature = "carve-first")]
            carve_mode: sefer_registry::registry::carve_first_flag::CarveFirstMode::Off,
            // EXPLICIT `SeferDenseConfig`: conflict-counting first-wins.
            dense_explicit: true,
        }
    }
}

/// Task P621 S0 (plan §3.1(d), P453 §4.1): the additive public carve-first
/// MODE config for [`SeferAlloc::with_carve_config`](super::core::SeferAlloc::with_carve_config) —
/// the existing [`LargeCacheConfig`](crate::alloc_core::LargeCacheConfig)
/// plus one new mode handle, default [`CarveFirstMode::Off`].
///
/// # Mode semantics (frozen by the P621 design)
///
/// - [`CarveFirstMode::Off`] — exactly today's default refill order
///   (ordinary free-before-bump/discovery; no Stage 0, no predictor
///   writes). This is the DEFAULT of `new()`, `with_config()`,
///   `with_sefer_config(SeferConfig::new())` and this wrapper's `new()`.
/// - [`CarveFirstMode::Unconditional`] — exactly today's
///   `SeferConfig::carve_first(true)` path.
/// - [`CarveFirstMode::Conditional`] — the staged conditional carve-first
///   behavior (all-carve-streak predictor, finite non-renewing permission
///   window, segment credit budget); in S0 it is OBSERVE-ONLY: the refill
///   order is unchanged and only the diagnostic predictor/counters move.
///
/// # Bool compatibility
///
/// The legacy `SeferConfig::carve_first(bool)` is UNCHANGED: `true` means
/// `Unconditional`, `false` means `Off`. `new()` / `with_config()` /
/// every `Profile` keep `Off`. The authoritative readback is the MODE
/// readback (`SeferAlloc::dbg_carve_first_mode_readback`); the legacy bool
/// projection maps `Conditional` to `false` (it is not unconditional).
///
/// # First-config-wins and conflicts
///
/// The mode is process-level, first-config-wins: whichever config
/// publishes first on the cold initialization chain settles the value;
/// later same-mode publications are no-ops and a later DIFFERING mode is
/// absorbed and counted in `CARVE_FIRST_CONFIG_CONFLICTS` (under
/// `bench-internals`). That process counter is DISTINCT from the per-heap
/// `config_conflicts_total()` (fallback policy conflicts), which mode
/// publication never touches. Default chains settle `Off` via the
/// if-unset publication after a successful materialization/bind and never
/// count conflicts.
///
/// # Scope
///
/// Only under `feature = "carve-first"` (default OFF, excluded from the
/// `production` bundle); judge-layer measurements do not establish the
/// installed-`#[global_allocator]` layer.
///
/// # When to enable
///
/// Enable (experimentally, off the default path) when the workload matches
/// the growth-with-few-frees shapes where unconditional carve-first was
/// measured neutral-to-better: allocation-dominated growth scenarios
/// (`grow64` candidate/off 0.9113 [0.9044; 0.9183],
/// `docs/perf/P419_CARVE_FIRST_RECHECK_RESULTS_generated.md:22`) with few
/// frees per refill window, so Stage-0 carve prefixes actually serve
/// blocks. In S0, `Conditional` is OBSERVE-ONLY: enabling it does NOT
/// change allocator behavior — it only moves the diagnostic predictor and
/// `CARVE_COND_*` counters (bench-internals), so it is safe to enable for
/// diagnostic collection in any build that carries `bench-internals`.
///
/// # When NOT to enable
///
/// Do NOT enable `Unconditional` (or the legacy `carve_first(true)`) for
/// mixed-reuse or memory-sensitive workloads. P419's `wild` scenario —
/// mixed reuse, many frees — breached BOTH memory gates with carve-first
/// ON: "unconditional wild peak RSS 203147264 B (193.7 MiB), ratio 1.600,
/// +72.7 MiB vs feature-off" (`docs/perf/P419_CARVE_FIRST_RECHECK_RESULTS_generated.md:58`,
/// row `wild | sefer_carve1 (feature_on)`). That is the P419 standing
/// warning: a reuse-heavy phase carves fresh segments that the ordinary
/// refill order would have served from freed blocks, so peak RSS grows
/// past the dual rule (ratio > 1.10 AND delta > 64 MiB vs both
/// comparators). Any build where peak RSS is a budget line
/// (memory-sensitive services) must keep the mode `Off` until a
/// conditional gate with a measured, non-breaching verdict exists (S1/S2
/// + the frozen confirmation slot).
///
/// # Example
///
/// ```text
/// use sefer_alloc::{CarveFirstMode, SeferAlloc, SeferCarveConfig};
///
/// #[global_allocator]
/// static GLOBAL: SeferAlloc = SeferAlloc::with_carve_config(
///     // S0: Conditional is observe-only — allocator behavior is
///     // byte-identical to Off; only the predictor diagnostics move.
///     SeferCarveConfig::new().carve_first_mode(CarveFirstMode::Conditional),
/// );
/// ```
#[cfg(feature = "carve-first")]
#[derive(Debug, Clone, Copy)]
pub struct SeferCarveConfig {
    /// The existing large-cache configuration, threaded through the same
    /// cold TLS/fallback chain `SeferAlloc::with_config` already uses.
    pub large_cache: crate::alloc_core::LargeCacheConfig,
    /// The carve-first mode (see the type-level doc). Default `Off`.
    pub mode: CarveFirstMode,
}

#[cfg(feature = "carve-first")]
impl SeferCarveConfig {
    /// Defaults: `large_cache == LargeCacheConfig::DEFAULT`, mode `Off`.
    /// `const` so a config can be built in a `#[global_allocator]` static
    /// initialiser.
    #[must_use]
    pub const fn new() -> Self {
        Self {
            large_cache: crate::alloc_core::LargeCacheConfig::DEFAULT,
            mode: CarveFirstMode::Off,
        }
    }

    /// Override the large-cache portion (builder style, `const fn`).
    #[must_use]
    pub const fn large_cache(mut self, large_cache: crate::alloc_core::LargeCacheConfig) -> Self {
        self.large_cache = large_cache;
        self
    }

    /// Override the carve-first mode (builder style, `const fn`).
    #[must_use]
    pub const fn carve_first_mode(mut self, mode: CarveFirstMode) -> Self {
        self.mode = mode;
        self
    }
}

#[cfg(feature = "carve-first")]
impl Default for SeferCarveConfig {
    fn default() -> Self {
        Self::new()
    }
}

#[cfg(feature = "carve-first")]
impl super::core::SeferAlloc {
    /// Task P621 S0: construct the allocator with the additive
    /// [`SeferCarveConfig`] — the existing large-cache configuration plus
    /// an explicit carve-first [`CarveFirstMode`]. The config is read at
    /// static-init time (`&'static`), the large-cache portion threads the
    /// unchanged cold TLS/fallback chain, and the mode publishes once,
    /// process-wide, first-config-wins (see the [`SeferCarveConfig`] doc).
    /// The legacy [`SeferConfig`] / `with_sefer_config` bool path is
    /// unchanged (`true` -> `Unconditional`, `false` -> `Off`); `new()` /
    /// `with_config()` default `Off`. Only present under `carve-first`.
    #[must_use]
    pub const fn with_carve_config(config: &'static SeferCarveConfig) -> Self {
        Self {
            config: config.large_cache,
            carve_mode: config.mode,
            #[cfg(feature = "large-dense-levers")]
            prefault_fresh_large: false,
            #[cfg(feature = "large-dense-levers")]
            prefer_used_large_prefix: false,
            #[cfg(feature = "large-dense-levers")]
            dense_explicit: false,
        }
    }
}
