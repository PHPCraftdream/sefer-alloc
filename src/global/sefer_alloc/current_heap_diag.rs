//! Diagnostics of the calling thread's own heap, one block per opt-in feature.

/// `peak-retention` diagnostics of the calling thread's heap: the limits its
/// config resolved to and what it holds on the process budget.
#[cfg(all(
    feature = "peak-retention",
    feature = "bench-internals",
    feature = "internals"
))]
impl crate::global::SeferAlloc {
    /// `(on, pool limit in segments, pool share, Large share, Large held,
    /// configured limit)`; `None` without a bound owner heap, without claiming one.
    #[doc(hidden)]
    #[must_use]
    #[allow(unsafe_code)] // reads the calling thread's own heap.
    pub fn dbg_current_peak_retention(&self) -> Option<(bool, usize, usize, usize, usize, usize)> {
        let heap = crate::global::tls_heap::current_for_trim()?;
        // SAFETY: current_for_trim yields only this thread's live owned HeapCore.
        unsafe { Some((*heap).dbg_peak_retention()) }
    }
}

/// `dense-large-huge` diagnostics of the calling thread's heap.
#[cfg(all(
    feature = "dense-large-huge",
    feature = "bench-internals",
    feature = "internals"
))]
impl crate::global::SeferAlloc {
    /// Gate state and counters; `None` without a bound owner heap, without
    /// claiming one.
    #[doc(hidden)]
    #[must_use]
    #[allow(unsafe_code)] // reads the calling thread's own heap.
    pub fn dbg_current_dense_large_gate(
        &self,
    ) -> Option<crate::alloc_core::dense_large_gate_stats::DenseLargeGateStats> {
        let heap = crate::global::tls_heap::current_for_trim()?;
        // SAFETY: current_for_trim yields only this thread's live owned HeapCore.
        unsafe { Some((*heap).dbg_dense_large_gate()) }
    }
}

/// `large-region` diagnostics of the calling thread's heap.
#[cfg(all(
    feature = "large-region",
    feature = "bench-internals",
    feature = "internals"
))]
impl crate::global::SeferAlloc {
    /// Values in force and region counters; `None` without a bound owner heap,
    /// without claiming one.
    #[doc(hidden)]
    #[must_use]
    #[allow(unsafe_code)] // reads the calling thread's own heap.
    pub fn dbg_current_large_region(&self) -> Option<crate::alloc_core::LargeRegionStats> {
        let heap = crate::global::tls_heap::current_for_trim()?;
        // SAFETY: current_for_trim yields only this thread's live owned HeapCore.
        unsafe { Some((*heap).dbg_large_region()) }
    }
}

/// #704 bounded-ingress diagnostics of the calling thread's heap.
#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-global",
    feature = "alloc-xthread",
    not(feature = "numa-aware")
))]
impl crate::global::SeferAlloc {
    #[doc(hidden)]
    #[must_use]
    #[allow(unsafe_code)] // dereferences only this thread's current live heap.
    pub fn dbg_current_segment_id(&self, ptr: *mut u8) -> Option<u32> {
        let heap = crate::global::tls_heap::current_for_trim()?;
        // SAFETY: current_for_trim yields only this thread's live owned HeapCore.
        unsafe { Some((*heap).dbg_segment_id_of(ptr)) }
    }
}

/// #674 slow-path diagnostics of the calling thread's heap.
#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-global"
))]
impl crate::global::SeferAlloc {
    /// `ingress_keep` — this heap's per-heap non-atomic slow-path counter;
    /// `None` without a bound owner heap.
    #[doc(hidden)]
    #[must_use]
    #[allow(unsafe_code)] // reads the calling thread's own heap.
    pub fn dbg_current_ingress_keep_passes(&self) -> Option<u64> {
        let heap = crate::global::tls_heap::current_for_trim()?;
        // SAFETY: current_for_trim yields only this thread's live owned HeapCore.
        unsafe { Some((*heap).dbg_ingress_keep_passes()) }
    }
}
