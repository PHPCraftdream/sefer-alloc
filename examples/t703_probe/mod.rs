//! T704 per-call process probe shared by the T703 ingress sweep harness
//! (`examples/t703_ingress.rs`): page-FAULT counters only, read OUTSIDE
//! the timed window, once before and once after EVERY timed owner call.
//! Linux (64-bit only): `getrusage(RUSAGE_SELF)`; the reported value is
//! `ru_minflt + ru_majflt` (minor + major page faults since process
//! start). Windows: `K32GetProcessMemoryInfo` out of KERNEL32 (not the
//! psapi import library) on the current process pseudo-handle; the
//! reported value is `PROCESS_MEMORY_COUNTERS::PageFaultCount` since
//! process start. Both FFI calls ASSERT success — a failed probe aborts
//! the process instead of silently reporting deltas of 0. The CALLER
//! differences two snapshots around one call — a delta, never an
//! absolute. Deliberately NOT an RSS probe: per-call resident-set
//! deltas are not observable from these APIs (`ru_maxrss` is a
//! monotonic peak, `WorkingSetSize` moves for reasons unrelated to the
//! call), so RSS is not reported. Unsupported targets (the sweep runs
//! on Linux x86_64/aarch64 and Windows runners only) return `None`, so
//! the harness reports `longest_faults` BLANK there — never a fake 0.

#[cfg(all(target_os = "linux", target_pointer_width = "64"))]
mod imp {
    // Minimal `getrusage` FFI: no libc crate (the harness's only FFI).
    #[repr(C)]
    struct TimeVal {
        tv_sec: i64,
        tv_usec: i64,
    }
    // Linux `struct rusage` (glibc, `sys/resource.h`); field order fixed.
    #[repr(C)]
    struct RUsage {
        ru_utime: TimeVal,
        ru_stime: TimeVal,
        ru_maxrss: i64,
        ru_ixrss: i64,
        ru_idrss: i64,
        ru_isrss: i64,
        ru_minflt: i64,
        ru_majflt: i64,
        ru_nswap: i64,
        ru_inblock: i64,
        ru_oublock: i64,
        ru_msgsnd: i64,
        ru_msgrcv: i64,
        ru_nsignals: i64,
        ru_nvcsw: i64,
        ru_nivcsw: i64,
    }
    extern "C" {
        fn getrusage(who: i32, usage: *mut RUsage) -> i32;
    }
    /// Minor + major faults since process start (`RUSAGE_SELF` = 0).
    /// A failed call is a hard error, never a silent 0.
    pub fn page_faults() -> Option<u64> {
        // SAFETY: `getrusage` writes through the valid `RUsage` pointer;
        // `RUSAGE_SELF` (0) is the calling process's resource tally.
        let mut ru: RUsage = unsafe { core::mem::zeroed() };
        let ret = unsafe { getrusage(0, &mut ru) };
        assert_eq!(ret, 0, "t703_probe: getrusage(RUSAGE_SELF) failed");
        let minflt = u64::try_from(ru.ru_minflt.max(0)).unwrap_or(0);
        let majflt = u64::try_from(ru.ru_majflt.max(0)).unwrap_or(0);
        Some(minflt + majflt)
    }
}

#[cfg(windows)]
mod imp {
    // `PROCESS_MEMORY_COUNTERS`; only `PageFaultCount` is read.
    #[repr(C)]
    struct ProcessMemoryCounters {
        cb: u32,
        page_fault_count: u32,
        peak_working_set: usize,
        working_set: usize,
        quota_peak_paged_pool: usize,
        quota_paged_pool: usize,
        quota_peak_non_paged_pool: usize,
        quota_non_paged_pool: usize,
        page_file_usage: usize,
        peak_page_file_usage: usize,
        private_usage: usize,
    }
    // `K32GetProcessMemoryInfo` is exported by kernel32.dll (Win7+); link
    // kernel32 directly — no psapi import library.
    #[link(name = "kernel32")]
    extern "system" {
        fn K32GetProcessMemoryInfo(
            process: isize,
            counters: *mut ProcessMemoryCounters,
            cb: u32,
        ) -> i32;
    }
    /// `PageFaultCount` since process start. A failed call is a hard
    /// error, never a silent 0.
    pub fn page_faults() -> Option<u64> {
        // SAFETY: the counters struct is valid and `cb` is its exact size;
        // the pseudo-handle `-1` is the calling process.
        let mut c: ProcessMemoryCounters = unsafe { core::mem::zeroed() };
        c.cb = core::mem::size_of::<ProcessMemoryCounters>() as u32;
        let ret = unsafe { K32GetProcessMemoryInfo(-1, &mut c, c.cb) };
        assert_ne!(ret, 0, "t703_probe: K32GetProcessMemoryInfo failed");
        Some(u64::from(c.page_fault_count))
    }
}

#[cfg(not(any(all(target_os = "linux", target_pointer_width = "64"), windows)))]
mod imp {
    /// Unsupported target: `None` (the harness reports `longest_faults`
    /// BLANK — the sweep does not run here, and a fake 0 is never
    /// reported).
    pub fn page_faults() -> Option<u64> {
        None
    }
}

pub use imp::page_faults;
