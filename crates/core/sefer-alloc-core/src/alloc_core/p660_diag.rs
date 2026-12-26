// P660 (task #660) — bench-only bounded owner trim + per-heap release
// counters. Second round: measurement surface ONLY (CLAUDE.md
// honesty-in-reporting: no runtime/default behavior changes — every item in
// this file is compiled out unless `bench-internals` is on, and the
// increments it adds to existing release paths sit behind the same gate and
// write plain owner-private fields, never atomics or TLS).
//
// Design: `docs/perf/P660_IDLE_RETENTION.md` ("Candidate and
// preregistration"). The bounded trim mirrors the preregistered candidate:
// flush the calling thread's local batches first (done by the `registry`
// bridge, which owns the magazines), then release whole free units up to a
// byte budget in the order Large cache → idle region runs → empty small
// pool, skipping units larger than the remaining budget. Grants
// (`peak-retention` shares) are returned only by the existing release paths
// themselves — this module never touches `PeakRetentionBudget` directly.
//
// Gate: `all(bench-internals, internals, alloc-decommit)` — the same gate
// the field this module backs (`AllocCore::p660`) carries, and the same
// predicate the `evict`/`region`/`pool` release paths need to exist under.
//
// `dbg_p660_stats()` slot layout (positional, asserted by
// `tests/p660_idle.rs`): `[0..3]` cumulative released bytes per bucket
// (Large cache, region, pool — every reporting path including the bounded
// trim, the full teardown trim and lazy decay), `[3]` cumulative FULL-trim
// release bytes (`trim_for_recycle`), `[4..7]` CURRENT grant bytes per
// bucket (`peak-retention` shares: Large cache, region, pool), `[7]` decay
// hits (Large-cache and pool decay ticks that released), `[8]` pool
// refills (pooled segments taken back into service).

/// Per-heap cumulative P660 release counters. Owner-private single-writer
/// plain `u64`s (the same discipline as `AllocCore::cached_numa_node`): only
/// the owning thread mutates its heap, so no atomic is needed and none is
/// used. Lives inline at the END of `AllocCore` under the gate above; the
/// layout pin `tests/large_region_layout_pin.rs` records the size delta.
#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-decommit"
))]
#[derive(Clone, Copy)]
pub struct P660Diag {
    /// Cumulative bytes released from the Large cache by every path that
    /// reports through [`AllocCore::p660_note_large_release`] — bounded-trim
    /// evictions, full-trim (`evict_all`) releases, and lazy-decay steps
    /// alike.
    pub(in crate::alloc_core) released_large: u64,
    /// Cumulative bytes released from the large-region sidecar (purged idle
    /// pages plus pages that left with unmapped empty regions).
    pub(in crate::alloc_core) released_region: u64,
    /// Cumulative bytes released from the empty-small-segment pool
    /// (whole `SEGMENT` units): bounded budget drain, full-trim
    /// `drain_small_pool`, and per-tick `release_pool_tail` decay alike.
    pub(in crate::alloc_core) released_pool: u64,
    /// Cumulative bytes released by the FULL teardown trim
    /// (`HeapCore::trim_for_recycle`, i.e. `trim_current_thread()` and the
    /// thread-exit path) across all three buckets.
    pub(in crate::alloc_core) full_released: u64,
    /// Lazy-decay steps that actually released Large cache bytes
    /// (`run_decay_slice` with a nonzero release).
    pub(in crate::alloc_core) decay_hits_large: u64,
    /// Pool decay ticks that released one pooled segment
    /// (`release_pool_tail` fired from a `maybe_decay` path).
    pub(in crate::alloc_core) decay_hits_pool: u64,
    /// Pool refills: pooled segments taken back into service
    /// (`unpool_if_present` reuse).
    pub(in crate::alloc_core) refills: u64,
}

#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-decommit"
))]
impl P660Diag {
    pub(in crate::alloc_core) const fn new() -> Self {
        Self {
            released_large: 0,
            released_region: 0,
            released_pool: 0,
            full_released: 0,
            decay_hits_large: 0,
            decay_hits_pool: 0,
            refills: 0,
        }
    }
}

#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-decommit"
))]
impl crate::alloc_core::alloc_core::AllocCore {
    /// Note `bytes` released from the Large cache (any path).
    #[inline]
    pub(in crate::alloc_core) fn p660_note_large_release(&mut self, bytes: usize) {
        self.p660.released_large += bytes as u64;
    }

    /// Note `bytes` released from the large-region sidecar. Callers live in
    /// the `large-region`-gated region retention module.
    #[cfg(feature = "large-region")]
    #[inline]
    pub(in crate::alloc_core) fn p660_note_region_release(&mut self, bytes: usize) {
        self.p660.released_region += bytes as u64;
    }

    /// Note `bytes` released from the empty-small-segment pool.
    #[inline]
    pub(in crate::alloc_core) fn p660_note_pool_release(&mut self, bytes: usize) {
        self.p660.released_pool += bytes as u64;
    }

    /// Note `bytes` released by the FULL teardown trim (all buckets).
    /// `pub` + `doc(hidden)`: the caller lives in `sefer-registry`
    /// (`HeapCore::trim_for_recycle`), cross-crate by design.
    #[inline]
    #[doc(hidden)]
    pub fn dbg_p660_note_full_release(&mut self, bytes: usize) {
        self.p660.full_released += bytes as u64;
    }

    /// Note a lazy Large-decay step that released `bytes` (> 0).
    #[inline]
    pub(in crate::alloc_core) fn p660_note_large_decay(&mut self, bytes: usize) {
        self.p660.decay_hits_large += 1;
        self.p660_note_large_release(bytes);
    }

    /// Note a pool decay tick that released one whole segment.
    #[inline]
    pub(in crate::alloc_core) fn p660_note_pool_decay(&mut self) {
        self.p660.decay_hits_pool += 1;
        self.p660_note_pool_release(crate::alloc_core::os::SEGMENT);
    }

    /// Note a pooled segment being taken back into service.
    #[inline]
    pub(in crate::alloc_core) fn p660_note_refill(&mut self) {
        self.p660.refills += 1;
    }

    /// P660 bounded owner trim: release whole free units up to `budget`
    /// bytes in the preregistered order Large cache → idle region runs →
    /// empty small pool, skipping units larger than the remaining budget.
    /// Returns `[large, region, pool]` bytes released by THIS call.
    ///
    /// Local batches (magazines) are flushed by the caller
    /// (`HeapCore::dbg_p660_bounded_trim` in `registry`) before entering
    /// here, so flushed blocks can empty segments before the pool step.
    /// A `budget` of 0 releases nothing. Grants move only through the
    /// existing release paths' own give-back logic.
    #[doc(hidden)]
    pub fn dbg_p660_bounded_trim(&mut self, budget: usize) -> [usize; 3] {
        let mut left = budget;
        // 1. Large cache: FIFO-oldest whole spans, skipping oversized units.
        let large = self.p660_evict_bounded(left);
        left = left.saturating_sub(large);
        self.p660_note_large_release(large);
        // 2. Idle region runs: release the whole idle set only when it fits
        //    the remaining budget (it is one unit from the caller's
        //    perspective; a partial purge slice is decay's job, not trim's).
        //    The region seam lives in `region_retention.rs`, which only
        //    compiles under `large-region`; without that feature there is no
        //    region sidecar, so the helpers below read/trim a zero region and
        //    the order and semantics of the other buckets are unchanged.
        let mut region = 0usize;
        if left != 0 {
            let idle = self.p660_diag_region_idle_bytes();
            if idle != 0 && idle <= left {
                // No extra note here: `p660_region_trim_bytes` runs the
                // full `region_trim`, whose internals already note the
                // confirmed purged pages and the pages that left with
                // unmapped empty regions into `released_region`
                // (`region_retention.rs`), under the same
                // `bench-internals` + `internals` gate. Noting the
                // returned delta too would double-count.
                region = self.p660_diag_region_trim_bytes();
                left = left.saturating_sub(region);
            }
        }
        // 3. Empty small pool: whole `SEGMENT` units while they fit.
        let pool = self.p660_pool_drain_bounded(left);
        self.p660_note_pool_release(pool);
        [large, region, pool]
    }

    /// P660 cumulative stats; see the module-level slot-layout comment.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_p660_stats(&self) -> [usize; 9] {
        // Slots 4 and 6 (`peak_large_share()` / `pool_grant`) only exist
        // under `peak-retention`; report zeros without it.
        #[cfg(feature = "peak-retention")]
        let (large_grant, pool_grant) = (
            self.peak_large_share(),
            usize::from(self.pool_grant) * crate::alloc_core::os::SEGMENT,
        );
        #[cfg(not(feature = "peak-retention"))]
        let (large_grant, pool_grant) = (0usize, 0usize);
        [
            self.p660.released_large as usize,
            self.p660.released_region as usize,
            self.p660.released_pool as usize,
            self.p660.full_released as usize,
            large_grant,
            self.p660_diag_region_grant_bytes(),
            pool_grant,
            (self.p660.decay_hits_large + self.p660.decay_hits_pool) as usize,
            self.p660.refills as usize,
        ]
    }

    // Region-seam shims: `p660_region_*` are defined in
    // `region_retention.rs`, compiled only under `large-region`. When that
    // feature is off there is no region sidecar to read or trim, so each
    // shim reports a zero region; with it on these are plain pass-throughs
    // (no order or semantic change).
    #[cfg(feature = "large-region")]
    #[inline]
    fn p660_diag_region_idle_bytes(&self) -> usize {
        self.p660_region_idle_bytes()
    }

    #[cfg(not(feature = "large-region"))]
    #[inline]
    fn p660_diag_region_idle_bytes(&self) -> usize {
        0
    }

    #[cfg(feature = "large-region")]
    #[inline]
    fn p660_diag_region_trim_bytes(&mut self) -> usize {
        self.p660_region_trim_bytes()
    }

    #[cfg(not(feature = "large-region"))]
    #[inline]
    fn p660_diag_region_trim_bytes(&mut self) -> usize {
        0
    }

    #[cfg(feature = "large-region")]
    #[inline]
    fn p660_diag_region_grant_bytes(&self) -> usize {
        self.p660_region_grant_bytes()
    }

    #[cfg(not(feature = "large-region"))]
    #[inline]
    fn p660_diag_region_grant_bytes(&self) -> usize {
        0
    }
}
