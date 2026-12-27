//! One fresh process per P679 sample. Link with --wrap=mmap and --wrap=madvise.
//! Keep System as the global allocator; only direct calls enter the census.

#[cfg(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_env = "gnu",
    target_pointer_width = "64",
    feature = "production",
    feature = "internals",
    feature = "bench-internals",
    not(any(feature = "numa-aware", feature = "exact-span-large"))
))]
fn main() -> std::io::Result<()> {
    judge::run()
}
#[cfg(not(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_env = "gnu",
    target_pointer_width = "64",
    feature = "production",
    feature = "internals",
    feature = "bench-internals",
    not(any(feature = "numa-aware", feature = "exact-span-large"))
)))]
fn main() {
    panic!(
        "requires Linux x86_64 GNU, production + internals + bench-internals without NUMA or exact-span-large"
    );
}

#[cfg(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_env = "gnu",
    target_pointer_width = "64",
    feature = "production",
    feature = "internals",
    feature = "bench-internals",
    not(any(feature = "numa-aware", feature = "exact-span-large"))
))]
mod judge {
    use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};
    use sefer_alloc_core::alloc_core::AllocCore;
    use std::{
        alloc::{GlobalAlloc, Layout},
        cell::Cell,
        ffi::c_void,
        fs::File,
        io::{self, Read, Write},
        path::Path,
    };

    static ALLOC: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);
    const MIB: usize = 1 << 20;
    const SEGMENT: usize = 4 * MIB;
    const HG: i32 = 14;
    const NH: i32 = 15;
    const CAP: usize = 64;
    const READ_CHUNK: usize = 64 * 1024;
    unsafe extern "C" {
        fn syscall(number: i64, ...) -> i64;
        fn getpagesize() -> i32;
        fn madvise(addr: *mut c_void, len: usize, kind: i32) -> i32;
    }
    #[derive(Clone, Copy)]
    struct Event {
        start: usize,
        len: usize,
        kind: i32,
        ok: bool,
    }
    // kind 0: ordinary mmap; -1: other successful mmap. No destructors, heap
    // allocation, errno-changing libc calls or panicking indexing in either hook.
    const EMPTY: Event = Event {
        start: 0,
        len: 0,
        kind: 0,
        ok: false,
    };
    thread_local! {
        static ACTIVE: Cell<bool> = const { Cell::new(false) };
        static COUNT: Cell<usize> = const { Cell::new(0) };
        static EVENTS: [Cell<Event>; CAP] = const { [const { Cell::new(EMPTY) }; CAP] };
    }
    fn log(event: Event) {
        if ACTIVE.get() {
            let i = COUNT.get();
            EVENTS.with(|events| {
                if let Some(slot) = events.get(i) {
                    slot.set(event)
                }
            });
            COUNT.set(i.saturating_add(1));
        }
    }
    #[no_mangle]
    unsafe extern "C" fn __wrap_mmap(
        addr: *mut c_void,
        len: usize,
        prot: i32,
        flags: i32,
        fd: i32,
        offset: i64,
    ) -> *mut c_void {
        // SAFETY: forward the mmap ABI unchanged to Linux x86-64 SYS_mmap.
        let result = unsafe { syscall(9, addr, len, prot, flags, fd, offset) };
        if result != -1 {
            let ordinary = addr.is_null() && prot == 3 && flags == 0x22 && fd == -1 && offset == 0;
            log(Event {
                start: result as usize,
                len,
                kind: if ordinary { 0 } else { -1 },
                ok: true,
            });
        }
        result as *mut c_void
    }
    #[no_mangle]
    unsafe extern "C" fn __wrap_madvise(addr: *mut c_void, len: usize, kind: i32) -> i32 {
        // SAFETY: same arguments as the intercepted call, SYS_madvise on x86-64.
        let result = unsafe { syscall(28, addr, len, kind) };
        if matches!(kind, HG | NH) {
            log(Event {
                start: addr.addr(),
                len,
                kind,
                ok: result == 0,
            });
        }
        result as i32
    }

    struct Target {
        raw: Event,
        base: usize,
        span: usize,
        advice: Event,
    }
    struct Sample {
        targets: Vec<Target>,
        sidecars: Vec<Event>,
        calls: usize,
    }
    type Status<T> = Result<T, &'static str>;
    impl Sample {
        fn allocate(&mut self, layout: Layout) -> Status<bool> {
            COUNT.set(0);
            ACTIVE.set(true);
            // SAFETY: non-zero, valid layout. Deliberately never free: this process
            // exits after one sample, so every returned allocation remains live.
            let ptr = unsafe { ALLOC.alloc(layout) };
            ACTIVE.set(false);
            self.calls += 1;
            if ptr.is_null() {
                return Err("allocation_failure");
            }
            let p = std::hint::black_box(ptr).addr();
            let count = COUNT.get();
            if count > CAP {
                return Err("incomplete_event_overflow");
            }
            let small = layout.size() == 64;
            if count == 0 && small {
                return Ok(false);
            }
            // Production reserve_large_span rounds the header + payload to segments.
            // Both Large layouts have room for the header in the rounding below.
            let span = (layout.size() + 1).next_multiple_of(SEGMENT);
            let mut fresh = None;
            EVENTS.with(|events| {
                let batch = &events[..count];
                for (i, slot) in batch.iter().enumerate() {
                    let raw = slot.get();
                    if raw.kind > 0 {
                        continue;
                    }
                    if !(raw.start..raw.start + raw.len).contains(&p) {
                        if self.sidecars.len() == self.sidecars.capacity() {
                            return Err("incomplete_sidecar_overflow");
                        }
                        self.sidecars.push(raw);
                        continue;
                    }
                    // NUMA is compiled out; only align >= SEGMENT can take reserve_biased.
                    // Require a new ordinary mapping in THIS call, not a cached address.
                    let base = raw.start.next_multiple_of(SEGMENT);
                    if fresh.is_some()
                        || layout.align() != 16
                        || layout.align() >= SEGMENT
                        || raw.kind != 0
                        || raw.len != span + SEGMENT
                        || p < base
                        || p + layout.size() > base + span
                        || !p.is_multiple_of(16)
                    {
                        return Err("incomplete_route");
                    }
                    let mut advice = EMPTY;
                    for a in batch[i + 1..].iter().map(Cell::get) {
                        if a.kind > 0
                            && a.start < raw.start + raw.len
                            && a.start + a.len > raw.start
                        {
                            if advice.kind != 0 || a.start < base || a.start + a.len > base + span {
                                return Err("incomplete_advice");
                            }
                            advice = a;
                        }
                    }
                    fresh = Some(Target {
                        raw,
                        base,
                        span,
                        advice,
                    });
                }
                Ok(())
            })?;
            if let Some(target) = fresh {
                self.targets.push(target);
                Ok(true)
            } else if small {
                Ok(false)
            } else {
                Err("incomplete_not_fresh")
            }
        }
    }

    // Fixed scratch space reused for all proc reads, including intermediate guards.
    fn read<'a>(path: &str, buf: &'a mut [u8]) -> Status<&'a [u8]> {
        let mut f = File::open(path).map_err(|_| "incomplete_open")?;
        let mut n = 0;
        while n < buf.len() {
            // Bounded: `/proc/sys/*` refuses one read of KMALLOC_MAX_SIZE (4 MiB) or more.
            let end = buf.len().min(n + READ_CHUNK);
            let k = f.read(&mut buf[n..end]).map_err(|_| "incomplete_read")?;
            if k == 0 {
                return Ok(&buf[..n]);
            }
            n += k;
        }
        Err("incomplete_buffer_full")
    }
    fn text<'a>(path: &str, buf: &'a mut [u8]) -> Status<&'a str> {
        std::str::from_utf8(read(path, buf)?).map_err(|_| "incomplete_text")
    }
    fn kib(data: &str, key: &str) -> Status<usize> {
        data.lines()
            .find_map(|line| line.strip_prefix(key))
            .and_then(|v| {
                v.split_whitespace()
                    .next()?
                    .parse::<usize>()
                    .ok()?
                    .checked_mul(1024)
            })
            .ok_or("incomplete_memory_stats")
    }
    fn headroom(mem: &str) -> Status<i64> {
        Ok(kib(mem, "CommitLimit:")? as i64 - kib(mem, "Committed_AS:")? as i64)
    }
    struct Limits {
        maps: usize,
        as_limit: usize,
        strict: bool,
        cgroup: Option<usize>,
    }
    impl Limits {
        fn guard(&self, buf: &mut [u8], next: usize) -> Status<()> {
            let rows = read("/proc/self/maps", buf)?
                .iter()
                .filter(|&&b| b == b'\n')
                .count();
            if rows + 1024 + 16 >= self.maps {
                return Err("stop_map_limit");
            }
            let stat = text("/proc/self/status", buf)?;
            let reserve = next + 64 * MIB;
            if kib(stat, "VmSize:")?.saturating_add(reserve) > self.as_limit.min(8 * 1024 * MIB) {
                return Err("stop_address_space");
            }
            if kib(stat, "VmRSS:")? + reserve > 2 * 1024 * MIB {
                return Err("stop_rss");
            }
            let mem = text("/proc/meminfo", buf)?;
            if kib(mem, "MemAvailable:")? < reserve + 512 * MIB {
                return Err("stop_memory");
            }
            if self.strict && headroom(mem)? < reserve as i64 {
                return Err("stop_commit");
            }
            if let Some(limit) = self.cgroup {
                let used: usize = text("/sys/fs/cgroup/memory.current", buf)?
                    .trim()
                    .parse()
                    .map_err(|_| "incomplete_cgroup")?;
                if limit.saturating_sub(used) < reserve + 256 * MIB {
                    return Err("stop_cgroup");
                }
            }
            Ok(())
        }
    }
    fn snapshot(files: &mut [File], buf: &mut [u8]) -> Status<()> {
        for (file, path) in files
            .iter_mut()
            .zip(["/proc/self/maps", "/proc/self/smaps"])
        {
            file.write_all(read(path, buf)?)
                .map_err(|_| "incomplete_snapshot")?;
        }
        Ok(())
    }
    fn measure(
        sample: &mut Sample,
        layout: Layout,
        n: usize,
        limits: &Limits,
        files: &mut [File],
        buf: &mut [u8],
    ) -> Status<()> {
        // Exercise the advice link seam without changing any pages. Missing wrap
        // must not turn a whole population into apparent skipped advice.
        ACTIVE.set(true);
        // SAFETY: empty range; no memory accessed.
        unsafe { madvise(std::ptr::null_mut(), 0, HG) };
        ACTIVE.set(false);
        if COUNT.get() != 1 {
            return Err("incomplete_advice_wrap");
        }
        let small = Layout::from_size_align(64, 16).unwrap();
        limits.guard(buf, 32 * MIB)?;
        // SAFETY: valid nonzero layout. Keep the primordial segment live too.
        if unsafe { ALLOC.alloc(small) }.is_null() {
            return Err("warm_allocation_failure");
        }
        let next = (layout.size() + 1).next_multiple_of(SEGMENT) + SEGMENT;
        limits.guard(buf, next)?;
        snapshot(&mut files[..2], buf)?;
        while sample.targets.len() < n {
            if sample.calls >= (n + 1) * (SEGMENT / 64) {
                return Err("stop_call_budget");
            }
            if sample.allocate(layout)? || sample.calls.is_multiple_of(16384) {
                limits.guard(buf, next)?;
            }
        }
        snapshot(&mut files[2..], buf)
    }

    pub(super) fn run() -> io::Result<()> {
        let args: Vec<_> = std::env::args().collect();
        let [_, pop, num, rep, revision, out] = args.as_slice() else {
            panic!("POP N REP REV OUTDIR")
        };
        let size = match pop.as_str() {
            "small" => 64,
            "large1" => MIB,
            "large16" => 16 * MIB,
            _ => panic!("bad population"),
        };
        let n: usize = num.parse().unwrap();
        assert!(matches!(n, 16 | 64 | 256));
        assert!(matches!(rep.parse::<usize>(), Ok(1..=5)));
        assert!(!revision.is_empty() && !revision.contains(['\t', '\n', '\r']));
        let dir = Path::new(out);
        let mut record = File::create(dir.join("record.tsv"))?;
        let mut files = [
            File::create(dir.join("baseline.maps"))?,
            File::create(dir.join("baseline.smaps"))?,
            File::create(dir.join("live.maps"))?,
            File::create(dir.join("live.smaps"))?,
        ];
        let mut sample = Sample {
            targets: Vec::with_capacity(n),
            sidecars: Vec::with_capacity(4096),
            calls: 0,
        };
        let mut buf = vec![0; 8 * MIB];
        writeln!(
            record,
            "population\t{pop}\nn\t{n}\nrep\t{rep}\nrevision\t{revision}"
        )?;
        let result = (|| -> Status<()> {
            let maps = text("/proc/sys/vm/max_map_count", &mut buf)?
                .trim()
                .parse()
                .map_err(|_| "incomplete_map_limit")?;
            let mode = text("/proc/sys/vm/overcommit_memory", &mut buf)?
                .trim()
                .parse::<u8>()
                .map_err(|_| "incomplete_overcommit")?;
            let as_str = text("/proc/self/limits", &mut buf)?
                .lines()
                .find_map(|l| l.strip_prefix("Max address space"))
                .and_then(|s| s.split_whitespace().next())
                .ok_or("incomplete_rlimit")?;
            let as_limit = if as_str == "unlimited" {
                usize::MAX
            } else {
                as_str.parse().map_err(|_| "incomplete_rlimit")?
            };
            writeln!(
                record,
                "max_map_count\t{maps}\novercommit\t{mode}\nrlimit_as\t{as_str}"
            )
            .map_err(|_| "incomplete_metadata")?;
            let cgroup = if Path::new("/sys/fs/cgroup/memory.max").exists() {
                match text("/sys/fs/cgroup/memory.max", &mut buf)?.trim() {
                    "max" => None,
                    s => Some(s.parse().map_err(|_| "incomplete_cgroup")?),
                }
            } else {
                None
            };
            let limits = Limits {
                maps,
                as_limit,
                strict: mode == 2,
                cgroup,
            };
            // SAFETY: libc getpagesize has no arguments or preconditions.
            let page = unsafe { getpagesize() };
            let commit = headroom(text("/proc/meminfo", &mut buf)?)?;
            let kernel = text("/proc/sys/kernel/osrelease", &mut buf)?.trim();
            writeln!(
                record,
                "kernel\t{kernel}\npage_size\t{page}\ncommit_headroom\t{commit}"
            )
            .map_err(|_| "incomplete_metadata")?;
            let thp = text("/sys/kernel/mm/transparent_hugepage/enabled", &mut buf)?.trim();
            writeln!(record, "thp\t{thp}").map_err(|_| "incomplete_metadata")?;
            measure(
                &mut sample,
                Layout::from_size_align(size, 16).unwrap(),
                n,
                &limits,
                &mut files,
                &mut buf,
            )
        })();
        let tuple = AllocCore::dbg_thp_tuple();
        writeln!(
            record,
            "advice_threshold\t{}\nadvice_budget\t{}\nsmall_after_segments\t{}\ncalls\t{}",
            tuple.min_bytes,
            tuple.budget_bytes,
            AllocCore::dbg_huge_page_after_segments(),
            sample.calls
        )?;
        for t in sample.targets {
            let a = t.advice;
            let kind = match a.kind {
                HG => "hg",
                NH => "nh",
                _ => "none",
            };
            let outcome = if a.kind == 0 {
                "skipped"
            } else if a.ok {
                "accepted"
            } else {
                "refused"
            };
            writeln!(
                record,
                "target\t{}\t{}\t{}\t{}\t1\t{kind}\t{}\t{}\t{outcome}",
                t.raw.start,
                t.raw.start + t.raw.len,
                t.base,
                t.base + t.span,
                a.start,
                a.start + a.len
            )?;
        }
        for s in sample.sidecars {
            writeln!(record, "sidecar\t{}\t{}", s.start, s.start + s.len)?;
        }
        writeln!(record, "status\t{}", result.err().unwrap_or("ok"))
    }
}
