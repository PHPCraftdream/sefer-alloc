//! P381 (task continuation) MEASUREMENT-ONLY `HeapCore` large-cache config
//! readback hooks: `dbg_large_cache_effective_budget` and
//! `dbg_large_cache_adaptive`. Pure code-movement sibling of `queries.rs`
//! (which had grown past 1000 lines); no behavior changed.

use crate::registry::heap_core::HeapCore;

impl HeapCore {
    /// P381 (task continuation) MEASUREMENT-ONLY: thin delegation to
    /// `AllocCore::dbg_large_cache_effective_budget` — exposed at the
    /// `HeapCore` level (same delegation pattern as `dbg_large_cache_used`
    /// above) so the P381 passive runtime-config readback (driven through
    /// the real `#[global_allocator]`, which only ever has a `HeapCore` in
    /// hand) can distinguish the SAVED large-cache byte budget from the
    /// EFFECTIVE admission budget: under `large-cache-adaptive` production
    /// builds a caller-unset budget resolves to `Some(256 MiB)` saved but
    /// `None` effective (the adaptive policy owns admission). Read-only
    /// `&self`; does NOT mutate allocator state. Gated `bench-internals` +
    /// `internals` (matching the delegated accessor's own gate exactly).
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_large_cache_effective_budget(&self) -> Option<usize> {
        self.core.dbg_large_cache_effective_budget()
    }

    /// P381 (task continuation) MEASUREMENT-ONLY: thin delegation to
    /// `AllocCore::dbg_large_cache_adaptive` — exposed at the `HeapCore`
    /// level (same delegation pattern as the siblings above) so the P381
    /// passive runtime-config readback can report the currently ACTIVE
    /// extension slot count. `None` when the extension sidecar has not
    /// materialised. Read-only `&self`; does NOT mutate allocator state.
    /// Gated `bench-internals` + `internals` + `large-cache-adaptive`
    /// (matching the delegated accessor's own gate exactly).
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "large-cache-adaptive",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_large_cache_adaptive(&self) -> Option<(usize, usize, usize, u64, usize)> {
        self.core.dbg_large_cache_adaptive()
    }

    /// P422 (task #391) MEASUREMENT-ONLY: thin delegation to
    /// `AllocCore::dbg_large_cache_mode` — exposed at the `HeapCore` level
    /// (same delegation pattern as the siblings above) so the P422
    /// idle-protocol passive read-back can verify the RESOLVED large-cache
    /// operating mode (`Lazy` / `IdleRelease`) of the calling thread's own
    /// live heap through the real `#[global_allocator]` (`SeferAlloc` has no
    /// heap pointer of its own and resolves via `current_for_trim`). Returns
    /// the enum by value; read-only `&self`; does NOT mutate allocator
    /// state. Narrowly gated `bench-internals` + `internals` +
    /// `alloc-decommit` + `large-cache-idle-release` +
    /// `not(large-cache-adaptive)` + `not(numa-aware)` (the idle-protocol
    /// read-back only; outside that conjunction the resolved mode is always
    /// `Lazy` and no feature-off runtime surface changes).
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "internals",
        feature = "large-cache-idle-release",
        not(feature = "large-cache-adaptive"),
        not(feature = "numa-aware")
    ))]
    #[must_use]
    pub fn dbg_large_cache_mode(&self) -> sefer_alloc_core::alloc_core::LargeCacheMode {
        self.core.dbg_large_cache_mode()
    }
    /// TEST-ONLY (P619): thin delegation to
    /// `AllocCore::dbg_decommit_cached_payload` — the resolved
    /// `decommit_cached_payload` flag for this heap. Read-only `&self`.
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_decommit_cached_payload(&self) -> bool {
        self.core.dbg_decommit_cached_payload()
    }

    /// TEST-ONLY (P619): process-wide count of Large payload decommit wrapper
    /// calls at the Large-cache deposit sites, immediately before
    /// `os::decommit_pages`; not confirmed OS syscalls. Read-only.
    #[doc(hidden)]
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_large_payload_decommit_count() -> u64 {
        crate::alloc_core::AllocCore::dbg_large_payload_decommit_count()
    }

    /// Forwards [`AllocCore::dbg_peak_retention`](crate::alloc_core::AllocCore).
    #[doc(hidden)]
    #[cfg(all(
        feature = "peak-retention",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_peak_retention(&self) -> (bool, usize, usize, usize, usize, usize) {
        self.core.dbg_peak_retention()
    }

    /// Forwards [`AllocCore::dbg_large_region`](crate::alloc_core::AllocCore).
    #[cfg(all(
        feature = "large-region",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_large_region(&self) -> crate::alloc_core::LargeRegionStats {
        self.core.dbg_large_region()
    }

    /// Forwards [`AllocCore::dbg_dense_large_gate`](crate::alloc_core::AllocCore).
    #[doc(hidden)]
    #[cfg(all(
        feature = "dense-large-huge",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_dense_large_gate(
        &self,
    ) -> crate::alloc_core::dense_large_gate_stats::DenseLargeGateStats {
        self.core.dbg_dense_large_gate()
    }

    /// #674 BENCH-ONLY: thin delegation to `AllocCore::dbg_ingress_keep_passes`
    /// — this heap's `ingress_keep` counter, read-only `&self`. Gated
    /// `bench-internals` + `internals` (the delegated accessor's own gate).
    #[doc(hidden)]
    #[cfg(all(feature = "bench-internals", feature = "internals"))]
    #[must_use]
    pub fn dbg_ingress_keep_passes(&self) -> u64 {
        self.core.dbg_ingress_keep_passes()
    }
}
