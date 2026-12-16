/// P597: actual directory bitmap empty-to-nonempty transitions.
#[cfg(all(any(p597_fd, p597_fd_mag), feature = "bench-internals"))]
#[doc(hidden)]
pub static P597_DIRECTORY_NONEMPTY: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);
/// P597: actual directory bitmap nonempty-to-empty transitions.
#[cfg(all(any(p597_fd, p597_fd_mag), feature = "bench-internals"))]
#[doc(hidden)]
pub static P597_DIRECTORY_EMPTY: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);
