//! `cpu_and_faults`, shared by the G1 wild judge and the P675 judge.

/// Process CPU and page faults so far: `(user_ms, kernel_ms, page_faults)`.
/// Windows: `GetProcessTimes` and `PageFaultCount`; Linux: `/proc/self/stat`
/// (clock ticks of 10 ms, minor faults); zeros elsewhere.
#[cfg(windows)]
pub(crate) fn cpu_and_faults() -> (u64, u64, u64) {
    #[repr(C)]
    #[derive(Default)]
    struct FileTime {
        lo: u32,
        hi: u32,
    }
    #[repr(C)]
    #[derive(Default)]
    struct MemCounters {
        cb: u32,
        page_fault_count: u32,
        rest: [usize; 8],
    }
    extern "system" {
        fn GetCurrentProcess() -> isize;
        fn GetProcessTimes(
            h: isize,
            c: *mut FileTime,
            e: *mut FileTime,
            k: *mut FileTime,
            u: *mut FileTime,
        ) -> i32;
        fn K32GetProcessMemoryInfo(h: isize, p: *mut MemCounters, cb: u32) -> i32;
    }
    let ms = |t: &FileTime| ((u64::from(t.hi) << 32) | u64::from(t.lo)) / 10_000;
    let (mut c, mut e, mut k, mut u) = (
        FileTime::default(),
        FileTime::default(),
        FileTime::default(),
        FileTime::default(),
    );
    let mut m = MemCounters {
        cb: std::mem::size_of::<MemCounters>() as u32,
        ..MemCounters::default()
    };
    // SAFETY: plain Win32 queries on the current process with valid out-pointers.
    unsafe {
        let h = GetCurrentProcess();
        if GetProcessTimes(h, &mut c, &mut e, &mut k, &mut u) == 0
            || K32GetProcessMemoryInfo(h, &mut m, m.cb) == 0
        {
            return (0, 0, 0);
        }
    }
    (ms(&u), ms(&k), u64::from(m.page_fault_count))
}

#[cfg(target_os = "linux")]
pub(crate) fn cpu_and_faults() -> (u64, u64, u64) {
    let Ok(t) = std::fs::read_to_string("/proc/self/stat") else {
        return (0, 0, 0);
    };
    let Some(rest) = t.rsplit_once(')').map(|(_, r)| r) else {
        return (0, 0, 0);
    };
    let f: Vec<u64> = rest
        .split_whitespace()
        .map(|x| x.parse::<u64>().unwrap_or(0))
        .collect();
    // stat fields 10 (minflt), 14 (utime), 15 (stime); `rest` starts at field 3.
    (
        f.get(11).copied().unwrap_or(0) * 10,
        f.get(12).copied().unwrap_or(0) * 10,
        f.get(7).copied().unwrap_or(0),
    )
}

#[cfg(not(any(windows, target_os = "linux")))]
pub(crate) fn cpu_and_faults() -> (u64, u64, u64) {
    (0, 0, 0)
}
