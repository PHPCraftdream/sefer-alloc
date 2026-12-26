//! [`SmallSegmentPoolConfig`] — a `const`-buildable configuration type for the
//! **empty-small-segment hysteresis pool** (Mechanism 2, feature =
//! `alloc-decommit`).
//!
//! ## What the pool is
//!
//! Without this pool, an eligible empty, non-current Small segment
//! (after own-thread free, owner-side sidecar reclaim, or batched flush)
//! has its whole OS reservation released (`MEM_RELEASE` / `munmap`) and
//! its `SegmentTable` slot recycled, without a separate payload decommit.
//! A workload that churns a working set
//! across a segment boundary (allocate N blocks, free them, reallocate N
//! blocks, …) therefore pays a full OS reserve → carve → release → re-reserve
//! cycle every oscillation — the exact shape the `working_set_cycle` bench
//! reproduces at 1024 B.
//!
//! The pool interposes a bounded, committed hysteresis buffer: when a small
//! segment empties, instead of releasing it, the allocator MAY retain it —
//! still registered in the `SegmentTable`, its pages still COMMITTED, its
//! per-class free lists still populated with the blocks that were just freed.
//!
//! **The pool is a same-class free-list reserve, not a carve reserve.**
//! `reserve_small_segment` (the path taken when no registered segment —
//! pooled included — has a free block of the requested class) ALWAYS
//! performs a genuine fresh OS reservation; it never pops a pooled segment
//! as a carve target, for its own class or any other. Reuse instead happens
//! through the ordinary free-list path: the next allocation of a class the
//! pooled segment already holds free blocks for finds them via
//! `find_segment_with_free` and pops straight out of the segment's own
//! `BinTable` — no OS syscall, no metadata re-init, no page fault for that
//! reuse. A pooled segment therefore only benefits an allocation of a class
//! it already has free blocks for; an allocation of a DIFFERENT class still
//! takes a fresh OS segment while the pooled one sits committed and idle
//! until it is drawn from, decayed, or drained.
//!
//! Pages stay committed the ENTIRE time a segment is pooled — there is NO
//! `os::decommit_pages` / `os::recommit_pages` round-trip for a pooled segment
//! (that "decommit-then-pool" variant was rejected: the whole point is to
//! avoid the syscall/fault cost, and a committed 4 MiB span held briefly is a
//! bounded RSS cost the byte-cap governs).
//!
//! ## Bounded — no permanent pin
//!
//! The pool is a strict, small cap (`pool_segments`, default 4) governed
//! additionally by a byte ceiling (`pool_byte_cap`, default 16 MiB). (Under
//! the `small-pool-adaptive` feature the retention *target* may rise above
//! these baseline defaults, up to the adaptive ceiling — see "Default
//! values" below; the baseline knobs remain as described here.) When a
//! segment empties and the pool is already full, the emptying segment is
//! released immediately (today's behaviour) — the pool never holds MORE than
//! its cap at any instant, mid-scan or otherwise. This bounded retention is
//! what keeps the `regression_c3_unbounded_recycle` guarantee ("no unbounded /
//! permanent pinning of table slots") intact: at most `pool_segments` slots are
//! ever retained (baseline builds; under `small-pool-adaptive`, at most the
//! resolved adaptive ceiling, forced to zero if either baseline knob is 0),
//! and every retained slot is reusable (its free-list blocks
//! are popped by a later same-class `find_segment_with_free` hit — never by
//! `reserve_small_segment`, which always reserves fresh) or drainable
//! (evicted + recycled). See that test for the explicit bounded-retention +
//! eventual-drain proof.
//!
//! ## Default values
//!
//! `SmallSegmentPoolConfig::DEFAULT` (= `SmallSegmentPoolConfig::new()`) enables
//! the pool with the orchestrator's chosen production defaults:
//!
//! | Knob | Default | Meaning |
//! |---|---|---|
//! | `pool_segments` | `4` | retain at most 4 empty small segments |
//! | `pool_byte_cap` | `16 MiB` | …and at most 16 MiB of committed pool RSS |
//!
//! With the `small-pool-adaptive` feature, two further optional knobs exist
//! (`adaptive_pool_segments`, `adaptive_pool_byte_cap`), defaulting (when
//! unset) to the adaptive targets **64 segments / 256 MiB** — a ceiling the
//! adaptive retention aims for, not the baseline cap. The interplay:
//!
//! - The adaptive **effective hard ceiling** is
//!   `min(resolved adaptive_pool_segments, resolved adaptive_pool_byte_cap / SEGMENT)`
//!   — the adaptive target never exceeds it.
//! - That adaptive ceiling is additionally **forced to zero when EITHER
//!   baseline knob resolves to zero**: `.pool_segments(0)` OR
//!   `.pool_byte_cap(0)` disables the pool entirely, even adaptively.
//! - The baseline knobs keep their 4 / 16 MiB defaults, and explicit baseline
//!   `Some(..)` values set the floor of the adaptive target (and raise an unset
//!   ceiling that is lower) — but note: an explicit
//!   `pool_segments` / `pool_byte_cap` does **NOT** bound the adaptive
//!   ceiling; to bound the adaptive
//!   retention you must also set `adaptive_pool_segments` and/or
//!   `adaptive_pool_byte_cap` (or set one baseline knob to `0` to disable the
//!   pool entirely, including adaptively).
//!
//! Setting EITHER knob to `0` disables the pool entirely — every empty small
//! segment is released immediately, byte-for-byte the pre-Mechanism-2 (task
//! #51) behaviour.
//!
//! ## Wiring
//!
//! `SmallSegmentPoolConfig` is carried as a field of
//! [`crate::large_cache_config::LargeCacheConfig`] — both are
//! `alloc-decommit`-gated construction-time knobs threaded through the SAME
//! single-config plumbing (`SeferAlloc::with_config` →
//! `HeapRegistry::claim_lease_with_config` → `HeapCore::new_with_config` →
//! `AllocCore::new_with_config`). Embedding it there (rather than adding a
//! second config parameter through four layers) keeps every existing
//! `with_config(cfg)` caller working unchanged while still honouring the
//! one-file-one-export rule: this file exports exactly
//! `SmallSegmentPoolConfig`; `LargeCacheConfig` merely holds one of them.

/// Compile-time-buildable configuration for the empty-small-segment hysteresis
/// pool (Mechanism 2).
///
/// Construct with [`new`](Self::new) (or the [`DEFAULT`](Self::DEFAULT)
/// constant) and chain the setter methods (runnable form in
/// `tests/small_segment_pool.rs`):
///
/// ```text
/// use sefer_alloc::{LargeCacheConfig, SmallSegmentPoolConfig};
///
/// const POOL: SmallSegmentPoolConfig = SmallSegmentPoolConfig::new()
///     .pool_segments(8)
///     .pool_byte_cap(32 * 1024 * 1024);
///
/// const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep).pool(POOL);
/// ```
#[cfg(feature = "alloc-decommit")]
#[derive(Copy, Clone, Debug)]
#[non_exhaustive]
pub struct SmallSegmentPoolConfig {
    /// Maximum number of empty small segments retained in the pool (the
    /// BASELINE cap; with `small-pool-adaptive` it does not bound the adaptive
    /// retention ceiling — see the adaptive knobs). `None`
    /// uses the default (4). `Some(0)` disables the pool (immediate release —
    /// the pre-Mechanism-2 behaviour). `Some(n > 0)` caps baseline retention at
    /// `n`
    /// segments (subject also to `pool_byte_cap`).
    pub pool_segments: Option<usize>,

    /// Maximum committed bytes held by the pool (the BASELINE cap; with
    /// `small-pool-adaptive` it does not bound the adaptive retention
    /// ceiling). `None` uses the default
    /// (16 MiB). `Some(0)` disables the pool. `Some(n > 0)` caps the pool's
    /// committed RSS; since every small segment is exactly `SEGMENT` bytes, the
    /// effective BASELINE segment cap is `min(pool_segments, pool_byte_cap /
    /// SEGMENT)` (in non-adaptive builds this is the only cap; under
    /// `small-pool-adaptive` the adaptive target is bounded by the independent
    /// adaptive knobs instead).
    pub pool_byte_cap: Option<usize>,

    /// Optional adaptive retention ceiling, in segments. Present only with the
    /// `small-pool-adaptive` feature. Unset resolves to the adaptive default
    /// (64 segments); an explicit `Some(..)`, including `Some(0)`, is honoured
    /// verbatim.
    #[cfg(feature = "small-pool-adaptive")]
    pub adaptive_pool_segments: Option<usize>,

    /// Optional adaptive retention byte ceiling. Present only with the
    /// `small-pool-adaptive` feature. Unset resolves to the adaptive default
    /// (256 MiB); an explicit `Some(..)`, including `Some(0)`, is honoured
    /// verbatim.
    #[cfg(feature = "small-pool-adaptive")]
    pub adaptive_pool_byte_cap: Option<usize>,
}

#[cfg(feature = "alloc-decommit")]
impl Default for SmallSegmentPoolConfig {
    /// Returns [`SmallSegmentPoolConfig::DEFAULT`].
    #[inline]
    fn default() -> Self {
        Self::DEFAULT
    }
}

#[cfg(feature = "alloc-decommit")]
impl SmallSegmentPoolConfig {
    /// Default number of pooled small segments: 4.
    pub const DEFAULT_POOL_SEGMENTS: usize = 4;

    /// Default pool byte ceiling: 16 MiB (= 4 × the 4 MiB `SEGMENT`).
    pub const DEFAULT_POOL_BYTE_CAP: usize = 16 * 1024 * 1024;

    /// Default ADAPTIVE retention ceiling, in segments (only with the
    /// `small-pool-adaptive` feature): 64.
    #[cfg(feature = "small-pool-adaptive")]
    pub const DEFAULT_ADAPTIVE_POOL_SEGMENTS: usize = 64;

    /// Default ADAPTIVE byte ceiling (only with the `small-pool-adaptive`
    /// feature): 256 MiB.
    #[cfg(feature = "small-pool-adaptive")]
    pub const DEFAULT_ADAPTIVE_POOL_BYTE_CAP: usize = 256 * 1024 * 1024;

    /// The default configuration — all fields `None`, so the pool is ENABLED
    /// at the resolved defaults. Equivalent to `SmallSegmentPoolConfig::new()`.
    ///
    /// Resolved values (feature-aware):
    ///
    /// - Baseline cap: **4 segments / 16 MiB** (`DEFAULT_POOL_SEGMENTS` /
    ///   `DEFAULT_POOL_BYTE_CAP`) — the static hard cap in every build WITHOUT
    ///   `small-pool-adaptive`.
    /// - With the `small-pool-adaptive` feature, the unset adaptive fields
    ///   resolve to the adaptive ceiling **64 segments / 256 MiB**
    ///   (`DEFAULT_ADAPTIVE_POOL_SEGMENTS` /
    ///   `DEFAULT_ADAPTIVE_POOL_BYTE_CAP`) — an adaptive ceiling distinct from
    ///   (and above) the baseline cap; the baseline 4 / 16 is NOT the hard cap
    ///   in such builds. The adaptive effective hard ceiling is
    ///   `min(adaptive_pool_segments, adaptive_pool_byte_cap / SEGMENT)`, and
    ///   is forced to zero when EITHER baseline knob resolves to zero.
    ///
    /// This is what `production` gets with no explicit opt-in:
    /// `SeferAlloc::new(CachedPayloadDecommit::Keep)` →
    /// `LargeCacheConfig::new(CachedPayloadDecommit::Keep)` → this `DEFAULT`.
    pub const DEFAULT: Self = Self::new();

    /// Construct a config with every field `None` (pool enabled). Resolved
    /// defaults: baseline cap 4 segments / 16 MiB; with the
    /// `small-pool-adaptive` feature the unset adaptive fields additionally
    /// resolve to the adaptive ceiling 64 segments / 256 MiB (which is a
    /// ceiling above the baseline cap, not the baseline itself).
    #[must_use]
    #[inline]
    pub const fn new() -> Self {
        Self {
            pool_segments: None,
            pool_byte_cap: None,
            #[cfg(feature = "small-pool-adaptive")]
            adaptive_pool_segments: None,
            #[cfg(feature = "small-pool-adaptive")]
            adaptive_pool_byte_cap: None,
        }
    }

    /// Set the maximum number of empty small segments retained in the pool.
    ///
    /// `0` disables the pool (every empty small segment is released
    /// immediately — the pre-Mechanism-2 behaviour). Any `n > 0` is honoured
    /// exactly (RAD-3/E2, task #56: the pool's storage is an intrusive list
    /// threaded through the pooled segments' own headers, not a fixed-size
    /// array, so there is no compile-time upper bound to silently clamp
    /// against) — subject only to [`pool_byte_cap`](Self::pool_byte_cap): the
    /// resolved BASELINE cap is
    /// `min(pool_segments, pool_byte_cap / SEGMENT)`. A very
    /// large `pool_segments` with the default (or a small) byte cap is
    /// therefore still bounded by the byte budget, not by this knob alone.
    ///
    /// With the `small-pool-adaptive` feature (in `production`) the resolved
    /// baseline is the floor of the adaptive target: that many empty segments
    /// stay eligible even right after a decay step, where the default falls back
    /// to one. It does NOT bound the adaptive retention ceiling (and raises an
    /// unset one that is lower): set [`adaptive_pool_segments`](Self::adaptive_pool_segments)
    /// and/or [`adaptive_pool_byte_cap`](Self::adaptive_pool_byte_cap) to bound
    /// that (or pass `0` here to disable the pool entirely, adaptively
    /// included).
    ///
    /// Default: 4.
    #[must_use]
    #[inline]
    pub const fn pool_segments(mut self, n: usize) -> Self {
        self.pool_segments = Some(n);
        self
    }

    /// Set the maximum committed bytes held by the pool.
    ///
    /// `0` disables the pool. Since every small segment is exactly `SEGMENT`
    /// (4 MiB), the effective BASELINE segment cap is
    /// `min(pool_segments, pool_byte_cap / SEGMENT)`.
    ///
    /// With the `small-pool-adaptive` feature this knob does NOT bound the
    /// adaptive retention ceiling; set the `adaptive_pool_*` knobs to bound
    /// that. Passing `0` here disables the pool entirely, adaptively included.
    ///
    /// Default: 16 MiB.
    #[must_use]
    #[inline]
    pub const fn pool_byte_cap(mut self, bytes: usize) -> Self {
        self.pool_byte_cap = Some(bytes);
        self
    }

    /// Set an optional hard ceiling for adaptive retention, in whole segments.
    /// The adaptive feature uses `min(this, u32::MAX)`; when unset it resolves
    /// to the ADAPTIVE default of 64 segments
    /// ([`Self::DEFAULT_ADAPTIVE_POOL_SEGMENTS`]) — the adaptive ceiling, NOT
    /// the baseline `pool_segments`/`pool_byte_cap` cap (4 / 16 MiB). The
    /// adaptive effective hard ceiling is
    /// `min(resolved adaptive_pool_segments, resolved adaptive_pool_byte_cap /
    /// SEGMENT)`, and it is forced to zero when EITHER baseline knob resolves
    /// to zero. Available only with the `small-pool-adaptive` feature.
    #[cfg(feature = "small-pool-adaptive")]
    #[must_use]
    #[inline]
    pub const fn adaptive_pool_segments(mut self, n: usize) -> Self {
        self.adaptive_pool_segments = Some(n);
        self
    }

    /// Set an optional adaptive byte ceiling, independent from the baseline pool byte cap.
    #[cfg(feature = "small-pool-adaptive")]
    #[must_use]
    #[inline]
    pub const fn adaptive_pool_byte_cap(mut self, bytes: usize) -> Self {
        self.adaptive_pool_byte_cap = Some(bytes);
        self
    }

    /// Resolve adaptive byte ceiling. Falls back to the adaptive default
    /// (256 MiB, [`Self::DEFAULT_ADAPTIVE_POOL_BYTE_CAP`]) when unset; an
    /// explicit `Some(bytes)` — including `Some(0)` — is always honoured
    /// verbatim. This is the adaptive TARGET ceiling, independent of the
    /// baseline byte cap; the adaptive effective HARD ceiling is the smaller
    /// of [`resolved_adaptive_pool_segments`](Self::resolved_adaptive_pool_segments)
    /// and this value divided by `SEGMENT`, additionally forced to zero when
    /// EITHER baseline knob resolves to zero (`.pool_segments(0)` or
    /// `.pool_byte_cap(0)` disables the pool even adaptively).
    #[cfg(feature = "small-pool-adaptive")]
    #[must_use]
    #[inline]
    pub const fn resolved_adaptive_pool_byte_cap(&self) -> usize {
        match self.adaptive_pool_byte_cap {
            Some(v) => v,
            None => Self::DEFAULT_ADAPTIVE_POOL_BYTE_CAP,
        }
    }

    /// Resolve adaptive segment ceiling. Falls back to the adaptive default
    /// (64, [`Self::DEFAULT_ADAPTIVE_POOL_SEGMENTS`]) when unset; an explicit
    /// `Some(n)` — including `Some(0)` — is always honoured verbatim. The
    /// adaptive TARGET never exceeds the effective hard ceiling
    /// `min(this value, resolved_adaptive_pool_byte_cap / SEGMENT)`, which is
    /// additionally forced to zero when EITHER baseline knob resolves to zero.
    #[cfg(feature = "small-pool-adaptive")]
    #[must_use]
    #[inline]
    pub const fn resolved_adaptive_pool_segments(&self) -> usize {
        match self.adaptive_pool_segments {
            Some(v) => v,
            None => Self::DEFAULT_ADAPTIVE_POOL_SEGMENTS,
        }
    }

    /// Resolve the segment cap. Falls back to the default (4) when unset.
    #[must_use]
    #[inline]
    pub const fn resolved_pool_segments(&self) -> usize {
        match self.pool_segments {
            Some(v) => v,
            None => Self::DEFAULT_POOL_SEGMENTS,
        }
    }

    /// Resolve the byte cap. Falls back to the default (16 MiB) when unset.
    #[must_use]
    #[inline]
    pub const fn resolved_pool_byte_cap(&self) -> usize {
        match self.pool_byte_cap {
            Some(v) => v,
            None => Self::DEFAULT_POOL_BYTE_CAP,
        }
    }
}
