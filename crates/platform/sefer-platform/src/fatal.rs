//! The one sanctioned process terminator (`fatal(msg)`): writes a best-effort
//! static diagnostic and terminates without unwinding.
//!
//! Moved verbatim from `sefer-alloc`'s `alloc_core::platform::fatal` by plan
//! step P1.4 (docs/plans/2026-11-15-workspace-restructure-plan.md); the root
//! crate reaches it through its `alloc_core::fatal` conduit, so all call-site
//! paths are unchanged.
#![allow(unsafe_code)] // Sole reason: writing to the raw stderr descriptor.

///
/// Writes a best-effort static diagnostic and terminates without unwinding.
/// Takes no lock: another thread may hold std's stderr lock while it waits for
/// a lock of the allocator, or for good.
#[cold]
#[inline(never)]
pub fn fatal(msg: &'static [u8]) -> ! {
    write_unlocked(msg);
    std::process::abort()
}

#[cfg(unix)]
fn write_unlocked(msg: &[u8]) {
    use std::io::Write;
    use std::os::fd::FromRawFd;
    // SAFETY: descriptor 2 is only borrowed: `ManuallyDrop` never closes it, and
    // a closed or reused one costs at most the message.
    let mut out = core::mem::ManuallyDrop::new(unsafe { std::fs::File::from_raw_fd(2) });
    let _ = out.write_all(msg);
}

#[cfg(windows)]
fn write_unlocked(msg: &[u8]) {
    use std::io::Write;
    use std::os::windows::io::{AsRawHandle, FromRawHandle};
    // `as_raw_handle` asks the OS and takes no lock.
    let handle = std::io::stderr().as_raw_handle();
    if handle.is_null() {
        return;
    }
    // SAFETY: the process's stderr handle is only borrowed: `ManuallyDrop` never
    // closes it.
    let mut out = core::mem::ManuallyDrop::new(unsafe { std::fs::File::from_raw_handle(handle) });
    let _ = out.write_all(msg);
}

#[cfg(not(any(unix, windows)))]
fn write_unlocked(msg: &[u8]) {
    use std::io::Write;
    let _ = std::io::stderr().write_all(msg);
}
