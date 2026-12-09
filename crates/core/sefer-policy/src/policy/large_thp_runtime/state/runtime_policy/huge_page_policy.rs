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

use crate::large_cache_config::LargeCacheConfig;
use crate::policy::large_thp::{LargeThpGradient, LargeThpMode};
use crate::policy::large_thp_runtime::{ThpExtent, ThpOrigins, ThpTuple};

/// The runtime huge-page policy; see the module doc. Its value equals the
/// default tuple BEFORE explicit publication: `HugePagePolicy::new` itself
/// is pure construction, but publishing that value still advances the
/// runtime version and can override a nondefault first-config tuple for
/// subsequent fresh reservations — publication is not a no-op.
///
/// # Fields (six knobs, in one tuple)
///
/// - `mode`: the advice policy (`LargeThpMode`). Default `Always` on
///   supported Linux (with the mechanism's feature gate), `Off` elsewhere.
/// - `min_bytes`: smallest fresh Large request (bytes) eligible for advice;
///   default 8 MiB (`ThpTuple::DEFAULT_MIN_BYTES`). Only fresh Large
///   reservations consult this; existing mappings are never revisited.
/// - `budget_bytes`: bound on ADVISED bytes, not RSS; `0` = unlimited
///   (the default). It is an admission ceiling for new advice, never a
///   reset of the running budget ledger.
/// - `gradient`: the Auto learning parameters (`LargeThpGradient`); default
///   `CAUTIOUS`. Only consulted when `mode` is `Auto`.
/// - `extent`: which byte range of a mapping the advice covers; default
///   `PayloadPrefix`.
/// - `origins`: which allocator origins may advise; default `Both`.
///
/// All six travel together in one versioned publication: a snapshot is
/// coherent across the whole tuple, so a reader never observes a partial
/// update. Interplay in brief — a fresh Large reservation is advised only
/// when `origins` includes its path, its size meets `min_bytes`, and the
/// advised-byte budget still admits it; `Auto` additionally steers via
/// `gradient`.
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
