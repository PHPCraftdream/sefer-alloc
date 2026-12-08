//! `HugePagePolicy` — the process-wide runtime huge-page policy value the
//! setter publishes (task #343 Stage B v1). Closed fields; every knob has a
//! const accessor. The value mirrors the resolved large-THP tuple, so the
//! fresh Large advice path consumes a snapshot through the exact same
//! [`ThpTuple`] geometry it consumed from the first-config tuple.

use crate::large_cache_config::LargeCacheConfig;
use crate::policy::large_thp::{LargeThpGradient, LargeThpMode};
use crate::policy::large_thp_runtime::{ThpExtent, ThpOrigins, ThpTuple};

/// The runtime huge-page policy; see the module doc. The default is exactly
/// the resolved default tuple, so a policy published from
/// [`HugePagePolicy::new`] changes nothing.
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct HugePagePolicy {
    tuple: ThpTuple,
}

impl HugePagePolicy {
    /// The default policy: the same values an unpublished process uses.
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

    /// Builder: set the minimum eligible fresh Large request size in bytes.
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

    /// The advice mode.
    pub const fn mode_value(&self) -> LargeThpMode {
        self.tuple.mode
    }

    /// The minimum eligible fresh Large request size in bytes.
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
