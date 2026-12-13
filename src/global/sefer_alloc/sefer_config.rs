//! Task #388 (P336) — the additive public `SeferConfig` type and the
//! `SeferAlloc::with_sefer_config` constructor. Compiled ONLY under
//! `feature = "carve-first"` (default OFF and not in `production`), so a
//! build without the feature has an identical public API surface to
//! pre-#388.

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
