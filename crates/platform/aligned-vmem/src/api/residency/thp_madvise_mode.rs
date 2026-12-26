//! `thp_madvise_mode` — whether huge pages are given only where advised, the
//! precondition for reading residency as what the program touched.

/// `true` iff the host's transparent-huge-page mode reads `[madvise]`; `false`
/// for `always`, `never`, unreadable, miri, and every target but Linux (Android
/// included). Does not allocate.
#[must_use]
pub fn thp_madvise_mode() -> bool {
    #[cfg(all(target_os = "linux", not(miri)))]
    {
        read_is_madvise(b"/sys/kernel/mm/transparent_hugepage/enabled\0")
    }
    #[cfg(not(all(target_os = "linux", not(miri))))]
    {
        false
    }
}

/// Raw `open`/`read`/`close`: nothing here can call the global allocator.
#[cfg(all(target_os = "linux", not(miri)))]
fn read_is_madvise(path: &[u8]) -> bool {
    use core::ffi::{c_char, c_int, c_void};
    #[cfg(any(target_arch = "sparc", target_arch = "sparc64"))]
    const O_CLOEXEC: c_int = 0x40_0000;
    #[cfg(not(any(target_arch = "sparc", target_arch = "sparc64")))]
    const O_CLOEXEC: c_int = 0x8_0000;
    extern "C" {
        fn open(path: *const c_char, flags: c_int, ...) -> c_int;
        fn read(fd: c_int, buf: *mut c_void, count: usize) -> isize;
        fn close(fd: c_int) -> c_int;
    }
    let mut text = [0u8; 64];
    // SAFETY: `path` is NUL-terminated; `O_RDONLY` is 0.
    let fd = unsafe { open(path.as_ptr().cast(), O_CLOEXEC) };
    if fd < 0 {
        return false;
    }
    // SAFETY: `fd` is open and `text` is writable for its whole length.
    let n = unsafe { read(fd, text.as_mut_ptr().cast(), text.len()) };
    // SAFETY: `fd` is ours and closed once.
    unsafe { close(fd) };
    usize::try_from(n).is_ok_and(|n| text[..n].windows(9).any(|w| w == b"[madvise]"))
}
