//! Direct Linux FFI declarations for the p318 first-touch probe: `mmap`,
//! `madvise`, `munmap`, and `getrusage(RUSAGE_SELF)`. No libc crate —
//! `extern "C"` declarations against the platform C runtime, mirroring the
//! p313 `rusage.rs` pattern. Off-Linux, every function returns the
//! explicit failure sentinel; the example dies before any use.

/// `MADV_HUGEPAGE` (THP advice: prefer huge pages for this range).
pub const MADV_HUGEPAGE: i32 = 14;
/// `MADV_NOHUGEPAGE` (THP advice: never huge pages for this range).
pub const MADV_NOHUGEPAGE: i32 = 15;
/// `MAP_FAILED` as seen through `*mut u8` (max, i.e. -1 cast).
pub const MAP_FAILED: *mut u8 = usize::MAX as *mut u8;

#[cfg(target_os = "linux")]
mod imp {
    use std::os::raw::{c_int, c_long, c_void};

    /// `PROT_READ | PROT_WRITE`.
    const PROT_READ_WRITE: c_int = 0x1 | 0x2;
    /// `MAP_PRIVATE | MAP_ANONYMOUS`.
    const MAP_PRIVATE_ANONYMOUS: c_int = 0x02 | 0x20;
    /// `RUSAGE_SELF` on Linux.
    const RUSAGE_SELF: c_int = 0;

    #[repr(C)]
    struct TimeVal {
        tv_sec: c_long,
        tv_usec: c_long,
    }

    /// Linux `struct rusage` (glibc layout): two timevals then 14 `c_long`s.
    /// `.2[4]` is `ru_minflt`, `.2[5]` is `ru_majflt`.
    #[repr(C)]
    struct RUsage(TimeVal, TimeVal, [c_long; 14]);

    extern "C" {
        #[link_name = "mmap"]
        fn c_mmap(
            addr: *mut c_void,
            length: usize,
            prot: c_int,
            flags: c_int,
            fd: c_int,
            offset: i64,
        ) -> *mut c_void;
        #[link_name = "munmap"]
        fn c_munmap(addr: *mut c_void, length: usize) -> c_int;
        #[link_name = "madvise"]
        fn c_madvise(addr: *mut c_void, length: usize, advice: c_int) -> c_int;
        #[link_name = "getrusage"]
        fn c_getrusage(who: c_int, usage: *mut RUsage) -> c_int;
    }

    pub fn mmap_anon(length: usize) -> *mut u8 {
        // SAFETY: `length > 0` (callers guarantee it), fd/offset are unused
        // for `MAP_ANONYMOUS`, and the return is either a valid mapping base
        // or the `MAP_FAILED` sentinel (checked by the caller).
        let p = unsafe {
            c_mmap(
                std::ptr::null_mut(),
                length,
                PROT_READ_WRITE,
                MAP_PRIVATE_ANONYMOUS,
                -1,
                0,
            )
        };
        p as *mut u8
    }

    pub fn munmap(addr: *mut u8, length: usize) -> bool {
        // SAFETY: `addr` came from a successful `mmap` of exactly `length`
        // bytes and has not been freed since; `munmap` releases the whole
        // original mapping range.
        unsafe { c_munmap(addr as *mut c_void, length) == 0 }
    }

    pub fn madvise(addr: *mut u8, length: usize, advice: i32) -> bool {
        // SAFETY: `addr..addr+length` lies inside a live `mmap` region owned
        // by this process; page-aligned per `madvise(2)` requirements
        // (mapping base and 2 MiB-aligned inner region, both page multiples).
        unsafe { c_madvise(addr as *mut c_void, length, advice as c_int) == 0 }
    }

    /// (minflt, majflt) all-threads snapshot via `getrusage(RUSAGE_SELF)`.
    pub fn faults() -> (u64, u64) {
        // SAFETY: all-`c_long` POD (no references, no niches); glibc
        // overwrites every field.
        let mut u: RUsage = unsafe { core::mem::zeroed() };
        // SAFETY: `&mut u` is valid, writable, correctly laid out for glibc.
        let rc = unsafe { c_getrusage(RUSAGE_SELF, &mut u) };
        assert_eq!(rc, 0, "getrusage failed");
        (u.2[4].max(0) as u64, u.2[5].max(0) as u64)
    }
}

#[cfg(not(target_os = "linux"))]
mod imp {
    pub fn mmap_anon(_length: usize) -> *mut u8 {
        super::MAP_FAILED
    }
    pub fn munmap(_addr: *mut u8, _length: usize) -> bool {
        false
    }
    pub fn madvise(_addr: *mut u8, _length: usize, _advice: i32) -> bool {
        false
    }
    pub fn faults() -> (u64, u64) {
        (0, 0)
    }
}

pub use imp::{faults, madvise, mmap_anon, munmap};
