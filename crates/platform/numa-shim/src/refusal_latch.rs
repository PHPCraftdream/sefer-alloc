//! Remembers an `mbind(2)` refusal that will not change: `EPERM` (a seccomp
//! filter) or `ENOSYS` (no NUMA support). Later requests then skip the
//! reserve, `mbind`, release round trip.

use core::sync::atomic::{AtomicI32, Ordering};

const EPERM: i32 = 1;
const ENOSYS: i32 = 38;

/// The remembered errno; `0` while nothing is remembered.
static REFUSED: AtomicI32 = AtomicI32::new(0);

/// The remembered refusal, rebuilt without allocating.
pub(crate) fn remembered() -> Option<std::io::Error> {
    match REFUSED.load(Ordering::Relaxed) {
        0 => None,
        code => Some(std::io::Error::from_raw_os_error(code)),
    }
}

/// Records a permanent refusal and hands the error back.
pub(crate) fn note(err: std::io::Error) -> std::io::Error {
    if let Some(code @ (EPERM | ENOSYS)) = err.raw_os_error() {
        REFUSED.store(code, Ordering::Relaxed);
    }
    err
}
