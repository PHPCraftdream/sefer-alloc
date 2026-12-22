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
/// `SeferConfig::new(CachedPayloadDecommit::Keep)` reproduces the previous
/// default allocator behavior (byte-identical to
/// `SeferAlloc::new(CachedPayloadDecommit::Keep)` /
/// `SeferAlloc::with_config(LargeCacheConfig::new(CachedPayloadDecommit::Keep))`).
///
/// ```text
/// use sefer_alloc::{CachedPayloadDecommit, SeferAlloc, SeferConfig};
///
/// #[global_allocator]
/// static GLOBAL: SeferAlloc = SeferAlloc::with_sefer_config(
///     SeferConfig::new(CachedPayloadDecommit::Keep).carve_first(true),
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
    /// `large_cache == LargeCacheConfig::new(choice)`, `carve_first ==
    /// false`; `choice` is the mandatory explicit cached-payload decommit
    /// selection. `const` so a config can be built in a
    /// `#[global_allocator]` static initialiser.
    #[must_use]
    pub const fn new(choice: crate::alloc_core::CachedPayloadDecommit) -> Self {
        Self {
            large_cache: crate::alloc_core::LargeCacheConfig::new(choice),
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
/// `SeferDenseConfig::new(CachedPayloadDecommit::Keep)` gives allocator
/// behavior identical to `SeferAlloc::new(CachedPayloadDecommit::Keep)` /
/// `with_config(LargeCacheConfig::new(CachedPayloadDecommit::Keep))`: the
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
/// use sefer_alloc::{CachedPayloadDecommit, SeferAlloc, SeferDenseConfig};
///
/// #[global_allocator]
/// static GLOBAL: SeferAlloc = SeferAlloc::with_dense_config(
///     SeferDenseConfig::new(CachedPayloadDecommit::Keep)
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
    /// `large_cache == LargeCacheConfig::new(choice)`, both handles `false`;
    /// `choice` is the mandatory explicit cached-payload decommit selection.
    /// `const` so a config can be built in a `#[global_allocator]` static
    /// initialiser.
    #[must_use]
    pub const fn new(choice: crate::alloc_core::CachedPayloadDecommit) -> Self {
        Self {
            large_cache: crate::alloc_core::LargeCacheConfig::new(choice),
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

// ---------------------------------------------------------------------------
// Mechanically MOVED (verbatim, docs included) from `core.rs` (P621 S0): the
// additive dense config constructor lives beside its config wrapper type in
// this file, which is the one file in this 7-entry directory with room for
// it; `core.rs` needed the headroom for the S0 mode constructor/readback.
// Behavior is unchanged; only the module path of the `impl` block moved.
// ---------------------------------------------------------------------------
#[cfg(all(feature = "alloc-decommit", feature = "large-dense-levers"))]
impl super::core::SeferAlloc {
    /// Task #427 (P481): construct the allocator with the additive public
    /// [`SeferDenseConfig`](crate::SeferDenseConfig) wrapper — the existing
    /// [`LargeCacheConfig`](crate::alloc_core::LargeCacheConfig) plus the
    /// two default-off Large-cache dense-placement handles
    /// (`prefault_fresh_large`, `prefer_used_large_prefix`).
    ///
    /// ```text
    /// use sefer_alloc::{CachedPayloadDecommit, SeferAlloc, SeferDenseConfig};
    ///
    /// #[global_allocator]
    /// static GLOBAL: SeferAlloc = SeferAlloc::with_dense_config(
    ///     SeferDenseConfig::new(CachedPayloadDecommit::Keep)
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
    /// `dbg_large_dense_counters`. `new(choice)` / `with_config(config)` settle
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
///   writes). This is the default of `new(choice)`, `with_config(config)`,
///   `with_sefer_config(SeferConfig::new(choice))` and this wrapper's `new(choice)`.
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
/// `Unconditional`, `false` means `Off`. `new(choice)` / `with_config(config)` /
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
/// use sefer_alloc::{CarveFirstMode, CachedPayloadDecommit, SeferAlloc, SeferCarveConfig};
///
/// #[global_allocator]
/// static GLOBAL: SeferAlloc = SeferAlloc::with_carve_config(
///     // S0: Conditional is observe-only — allocator behavior is
///     // byte-identical to Off; only the predictor diagnostics move.
///     SeferCarveConfig::new(CachedPayloadDecommit::Keep)
///         .carve_first_mode(CarveFirstMode::Conditional),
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
    /// `large_cache == LargeCacheConfig::new(choice)`, mode `Off`; `choice`
    /// is the mandatory explicit cached-payload decommit selection. `const`
    /// so a config can be built in a `#[global_allocator]` static initialiser.
    #[must_use]
    pub const fn new(choice: crate::alloc_core::CachedPayloadDecommit) -> Self {
        Self {
            large_cache: crate::alloc_core::LargeCacheConfig::new(choice),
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
impl super::core::SeferAlloc {
    /// Task P621 S0: construct the allocator with the additive
    /// [`SeferCarveConfig`] — the existing large-cache configuration plus
    /// an explicit carve-first [`CarveFirstMode`]. The config is read at
    /// static-init time (`&'static`), the large-cache portion threads the
    /// unchanged cold TLS/fallback chain, and the mode publishes once,
    /// process-wide, first-config-wins (see the [`SeferCarveConfig`] doc).
    /// The legacy [`SeferConfig`] / `with_sefer_config` bool path is
    /// unchanged (`true` -> `Unconditional`, `false` -> `Off`); `new(choice)` /
    /// `with_config(config)` default `Off`. Only present under `carve-first`.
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

    /// S0b (P621) TEST-ONLY: row-major snapshot of the conditional-mode 3x66
    /// streak histogram (row 0 first). Relaxed diagnostics only.
    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_carve_cond_hist_snapshot() -> [u64; 198] {
        sefer_registry::registry::carve_first_flag::dbg_carve_cond_hist_snapshot()
    }

    /// S0b (P621) TEST-ONLY: the provisional conditional-carve threshold L0.
    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_carve_cond_streak_l0() -> u32 {
        sefer_registry::registry::heap_core::dbg_carve_cond_streak_l0()
    }
}

#[cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "internals"
))]
impl super::core::SeferAlloc {
    /// Task #555 (P622 D0) TEST-ONLY: per-state segment accounting
    /// (`SegmentStateReconciliation`) of the heap bound to the CURRENT
    /// thread, or `None` when this thread has no bound `HeapCore` (normal
    /// before the first allocation). Read-only diagnostics snapshot; never
    /// gates allocator behavior; the census is taken from the caller's
    /// thread, so only that thread's own heap is observed.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_current_segment_state_reconciliation(
        &self,
    ) -> Option<crate::alloc_core::SegmentStateReconciliation> {
        let heap = crate::global::tls_heap::current_for_trim()?;
        // SAFETY: `current_for_trim` yields only a non-null pointer to the
        // live `HeapCore` owned by THIS thread (its contract, same shape as
        // `dbg_carve_cond_streak_for_current_thread` above); the pointer is
        // dereferenced only for the duration of this read and no reference
        // outlives the call.
        #[allow(unsafe_code)]
        unsafe {
            Some((*heap).dbg_segment_state_reconciliation())
        }
    }
}
