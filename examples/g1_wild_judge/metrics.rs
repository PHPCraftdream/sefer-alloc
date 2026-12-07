//! Platform memory/CPU metrics helpers and the `WJ_SEGMODEL` counting
//! diagnostics for the G1 wild judge (extracted verbatim from
//! `enabled.rs`; no behavior change).

/// Linux: anonymous memory the kernel backs with transparent huge pages
/// (`AnonHugePages` of `/proc/self/smaps_rollup`), in bytes; 0 elsewhere.
pub(crate) fn anon_huge_bytes() -> u64 {
    std::fs::read_to_string("/proc/self/smaps_rollup")
        .ok()
        .and_then(|t| {
            t.lines()
                .find(|l| l.starts_with("AnonHugePages:"))
                .and_then(|l| l.split_whitespace().nth(1)?.parse::<u64>().ok())
        })
        .map_or(0, |kb| kb * 1024)
}

/// The largest unified sample seen so far (see [`observe_anon_huge_peak`]).
pub(crate) static ANON_HUGE_PEAK: std::sync::atomic::AtomicU64 =
    std::sync::atomic::AtomicU64::new(0);

/// Record one sampled `anon_huge_bytes` observation into the peak atomic
/// (Relaxed RMW; the value shares no payload with other atomics). Called by
/// the common sampler (`smaps::sample`) with the SAME observed value used for
/// snapshot selection, so `anon_huge_peak` and the smaps snapshot can never
/// disagree.
pub(crate) fn observe_anon_huge_peak(bytes: u64) {
    // `fetch_max(Relaxed)` counts observations in this measurement example
    // (monotonic max; Relaxed suffices — see module doc above).
    ANON_HUGE_PEAK.fetch_max(bytes, std::sync::atomic::Ordering::Relaxed);
}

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

/// `WJ_SEGMODEL=1`: replays the small-block free stream through models of the own-thread free
/// lane (segment memo, then `own_cache`, then a hash probe that fills the cache) for several
/// cache shapes. Counts only; no timing. Blocks up to 1 KiB count as small; a segment is
/// 4 MiB aligned, its key is `address >> 22`.
pub(crate) struct SegVariant {
    name: &'static str,
    mask: usize,
    fold: bool,
    cache: Vec<usize>,
    memo: usize,
    memo_hits: u64,
    cache_hits: u64,
    hash_probes: u64,
}

impl SegVariant {
    fn new(name: &'static str, size: usize, fold: bool) -> Self {
        Self {
            name,
            mask: size - 1,
            fold,
            cache: vec![usize::MAX; size],
            memo: usize::MAX,
            memo_hits: 0,
            cache_hits: 0,
            hash_probes: 0,
        }
    }
    fn on_free(&mut self, k: usize) {
        if self.memo == k {
            self.memo_hits += 1;
            return;
        }
        let i = (if self.fold { k ^ (k >> 4) } else { k }) & self.mask;
        if self.cache[i] == k {
            self.cache_hits += 1;
            self.memo = k;
        } else {
            self.hash_probes += 1;
            self.cache[i] = k;
        }
    }
}

pub(crate) struct SegModel {
    variants: Vec<SegVariant>,
    keys: std::collections::BTreeSet<usize>,
    small: u64,
}

impl SegModel {
    pub(crate) fn new() -> Self {
        Self {
            variants: vec![
                SegVariant::new("16", 16, false),
                SegVariant::new("16fold", 16, true),
                SegVariant::new("32", 32, false),
                SegVariant::new("32fold", 32, true),
                SegVariant::new("64", 64, false),
                SegVariant::new("64fold", 64, true),
            ],
            keys: std::collections::BTreeSet::new(),
            small: 0,
        }
    }
    pub(crate) fn on_free(&mut self, p: *mut u8, size: usize) {
        if size > 1024 {
            return;
        }
        let k = (p as usize) >> 22;
        self.small += 1;
        self.keys.insert(k);
        for v in &mut self.variants {
            v.on_free(k);
        }
    }
    pub(crate) fn json(&self) -> String {
        let odd = self.keys.iter().filter(|k| *k & 1 == 1).count();
        let mut slots = [false; 16];
        for k in &self.keys {
            slots[k & 15] = true;
        }
        let v: Vec<String> = self
            .variants
            .iter()
            .map(|v| {
                format!(
                    "[\"{}\",{},{},{}]",
                    v.name, v.memo_hits, v.cache_hits, v.hash_probes
                )
            })
            .collect();
        format!(
            ",\"segmodel\":{{\"small\":{},\"distinct\":{},\"odd\":{},\"slots16\":{},\"v\":[{}]}}",
            self.small,
            self.keys.len(),
            odd,
            slots.iter().filter(|s| **s).count(),
            v.join(",")
        )
    }
}
