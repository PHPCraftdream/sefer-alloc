//! P617 std-only process counter reader for the installed-`#[global_allocator]`
//! judge (design `docs/perf/P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_DESIGN.md`
//! section 1.1/1.3/1.5).
//!
//! Reads `/proc/self/stat` fields 10 (`minflt`), 12 (`majflt`), 14 (`utime`)
//! and 15 (`stime`) into a fixed stack buffer (one discarded warm read is
//! performed by the judge before the baseline so the reader's own stack pages
//! and buffers are already resident), and (Linux only, `extern "C"`, no new
//! dependency) samples `clock_gettime(CLOCK_THREAD_CPUTIME_ID)` and
//! `clock_gettime(CLOCK_PROCESS_CPUTIME_ID)` for fine total CPU time.
//!
//! Fail-closed: on Linux a `/proc/self/stat` open/read/parse failure returns
//! `Err` (the judge exits 2, never fabricating a zero). Off Linux the reader
//! returns `Ok(None)` so every field is emitted as JSON `null`. A
//! `clock_gettime` error yields `None` for that CPU field (JSON `null`).

/// One snapshot of the process counters read outside the timed region.
#[derive(Clone, Copy)]
pub struct Snapshot {
    pub faults_minor: u64,
    pub faults_major: u64,
    pub utime_ticks: u64,
    pub stime_ticks: u64,
    pub thread_cpu_ns: Option<u64>,
    pub process_cpu_ns: Option<u64>,
}

/// Read the current process snapshot. Off Linux returns `Ok(None)`; on Linux
/// returns `Err` on any read/parse failure and `Ok(Some(..))` on success.
pub fn sample() -> Result<Option<Snapshot>, String> {
    #[cfg(target_os = "linux")]
    {
        read_linux().map(Some)
    }
    #[cfg(not(target_os = "linux"))]
    {
        Ok(None)
    }
}

#[cfg(target_os = "linux")]
const PROC_STAT_BUF: usize = 1024;

#[cfg(target_os = "linux")]
fn read_linux() -> Result<Snapshot, String> {
    use std::io::Read;

    let mut file = std::fs::File::open("/proc/self/stat")
        .map_err(|err| format!("proc_stats: open /proc/self/stat failed: {err}"))?;
    let mut buf = [0u8; PROC_STAT_BUF];
    let mut len = 0usize;
    loop {
        if len == buf.len() {
            return Err("proc_stats: /proc/self/stat exceeds the fixed stack buffer".to_string());
        }
        match file.read(&mut buf[len..]) {
            Ok(0) => break,
            Ok(n) => len += n,
            Err(err) => return Err(format!("proc_stats: read /proc/self/stat failed: {err}")),
        }
    }
    let text = std::str::from_utf8(&buf[..len])
        .map_err(|err| format!("proc_stats: /proc/self/stat is not UTF-8: {err}"))?;
    let mut snapshot = parse_stat(text)?;
    snapshot.thread_cpu_ns = clock_ns(CLOCK_THREAD_CPUTIME_ID);
    snapshot.process_cpu_ns = clock_ns(CLOCK_PROCESS_CPUTIME_ID);
    Ok(snapshot)
}

#[cfg(target_os = "linux")]
fn parse_stat(text: &str) -> Result<Snapshot, String> {
    let close = text
        .rfind(')')
        .ok_or_else(|| "proc_stats: /proc/self/stat has no comm terminator".to_string())?;
    let rest = text
        .get(close + 1..)
        .ok_or_else(|| "proc_stats: malformed /proc/self/stat tail".to_string())?;
    let fields: Vec<&str> = rest.split_whitespace().collect();
    // After `)` the tokens start at field 3 (state): field 10 minflt is index
    // 7, field 12 majflt index 9, field 14 utime index 11, field 15 stime 12.
    if fields.len() < 13 {
        return Err(format!(
            "proc_stats: /proc/self/stat has {} tokens after comm, need >= 13",
            fields.len()
        ));
    }
    let parse = |idx: usize, name: &str| -> Result<u64, String> {
        fields[idx]
            .parse::<u64>()
            .map_err(|err| format!("proc_stats: field {name} is not an unsigned integer: {err}"))
    };
    Ok(Snapshot {
        faults_minor: parse(7, "minflt")?,
        faults_major: parse(9, "majflt")?,
        utime_ticks: parse(11, "utime")?,
        stime_ticks: parse(12, "stime")?,
        thread_cpu_ns: None,
        process_cpu_ns: None,
    })
}

#[cfg(target_os = "linux")]
const CLOCK_PROCESS_CPUTIME_ID: i32 = 2;
#[cfg(target_os = "linux")]
const CLOCK_THREAD_CPUTIME_ID: i32 = 3;

#[cfg(target_os = "linux")]
#[repr(C)]
struct Timespec {
    tv_sec: i64,
    tv_nsec: i64,
}

#[cfg(target_os = "linux")]
unsafe extern "C" {
    fn clock_gettime(clk_id: i32, tp: *mut Timespec) -> i32;
}

#[cfg(target_os = "linux")]
fn clock_ns(clk_id: i32) -> Option<u64> {
    let mut ts = Timespec {
        tv_sec: 0,
        tv_nsec: 0,
    };
    // SAFETY: `ts` is a valid, writable `Timespec` on this stack frame and
    // `clk_id` is one of the two CPU-clock constants defined in this module;
    // glibc's `clock_gettime` writes `ts` and returns 0 on success.
    let rc = unsafe { clock_gettime(clk_id, &mut ts) };
    if rc != 0 || ts.tv_sec < 0 || ts.tv_nsec < 0 || ts.tv_nsec >= 1_000_000_000 {
        return None;
    }
    let sec = u64::try_from(ts.tv_sec).ok()?;
    let nsec = u64::try_from(ts.tv_nsec).ok()?;
    sec.checked_mul(1_000_000_000)?.checked_add(nsec)
}
