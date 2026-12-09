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
}
