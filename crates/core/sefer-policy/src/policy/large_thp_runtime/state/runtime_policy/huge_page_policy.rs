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
/// # Fields (seven knobs, in one tuple: six legacy + the task #364 opt-in)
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
/// Task #364 adds the opt-in `huge_page_realloc_min_bytes` knob
/// (`Option<usize>`, default `None`): it travels in the same tuple, the same
/// builder/accessor surface and the same versioned publication as the six
/// knobs above; `Some(0)` is a valid zero minimum (no validation error —
/// deliberate), and conversion/truncation follow the tuple codec.
///
/// All seven travel together in one versioned publication: a snapshot is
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

    /// Builder: set the task #364 realloc-move minimum in bytes. Stores
    /// `Some(bytes)` — including `Some(0)`, a valid zero minimum with no
    /// validation error; there is deliberately no builder for `None` (do not
    /// call this to leave the knob unset). First-wins semantics: a setter
    /// publication carries this value in the versioned seqlock snapshot and
    /// supersedes the first-config tuple wholesale for subsequent fresh
    /// reservations.
    pub const fn huge_page_realloc_min_bytes(mut self, bytes: usize) -> Self {
        self.tuple.huge_page_realloc_min_bytes = Some(bytes);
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

    /// The task #364 realloc-move minimum: `None` when the knob was never
    /// set, `Some(bytes)` otherwise (`Some(0)` = valid zero minimum). Exact
    /// codec readback: the value is returned as stored in the tuple — when a
    /// snapshot reached this policy through the `ThpTuple`
    /// `pack`/`try_unpack` codec, it is the saturating `to_usize` decode of
    /// packed word `w5` guarded by the word-0 presence flag, which is exact
    /// wherever `usize` fits in 64 bits.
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
