//! `getrusage(RUSAGE_SELF)` phase snapshots for the p313 fault probe.
//! Linux-only real reads (glibc layout); off-Linux degrades to zeros, which
//! the caller maps to JSON nulls per the rp2 convention.

#[cfg(target_os = "linux")]
mod imp {
    use std::os::raw::c_long;

    #[repr(C)]
    struct TimeVal {
        tv_sec: c_long,
        tv_usec: c_long,
    }
    /// Linux `struct rusage`: two timevals then 14 `long`s; `.2[4]` is
    /// `ru_minflt`, `.2[5]` is `ru_majflt` (glibc layout).
    #[repr(C)]
    struct RUsage(TimeVal, TimeVal, [c_long; 14]);
    const RUSAGE_SELF: i32 = 0; // RUSAGE_SELF on Linux
    extern "C" {
        fn getrusage(who: i32, usage: *mut RUsage) -> i32;
    }

    /// All-threads snapshot: (minflt, majflt, utime_us, stime_us).
    pub fn snapshot() -> (u64, u64, u64, u64) {
        // SAFETY: all-`c_long` POD (no references, no niches); glibc
        // overwrites every field.
        let mut u: RUsage = unsafe { core::mem::zeroed() };
        // SAFETY: `&mut u` is valid, writable, and glibc-laid-out.
        let rc = unsafe { getrusage(RUSAGE_SELF, &mut u) };
        assert_eq!(rc, 0, "getrusage failed");
        let utime_us = u.0.tv_sec as u64 * 1_000_000 + u.0.tv_usec.max(0) as u64;
        let stime_us = u.1.tv_sec as u64 * 1_000_000 + u.1.tv_usec.max(0) as u64;
        (
            u.2[4].max(0) as u64,
            u.2[5].max(0) as u64,
            utime_us,
            stime_us,
        )
    }
}

#[cfg(not(target_os = "linux"))]
mod imp {
    /// Off-Linux: JSON null per the rp2 convention.
    pub fn snapshot() -> (u64, u64, u64, u64) {
        (0, 0, 0, 0)
    }
}

pub use imp::snapshot;
