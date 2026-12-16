use super::SeferAlloc;

impl SeferAlloc {
    #[cfg(all(
        any(p597_fd, p597_fd_mag),
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_p597_fd_counts(&self) -> (u64, u64, u64, u64, u64, u64, u64, u64) {
        let fd = crate::registry::heap_core::dbg_p597_fd_counts();
        (
            fd.0,
            fd.1,
            fd.2,
            fd.3,
            fd.4,
            fd.5,
            sefer_alloc_core::alloc_core::alloc_core::P597_DIRECTORY_NONEMPTY
                .load(core::sync::atomic::Ordering::Relaxed),
            sefer_alloc_core::alloc_core::alloc_core::P597_DIRECTORY_EMPTY
                .load(core::sync::atomic::Ordering::Relaxed),
        )
    }
}
