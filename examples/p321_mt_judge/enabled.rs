//! p321_mt_judge — first-phase (`time`|`oracle`) multi-thread judge for the #321
//! standard-benchmark-coverage slot (§4, §6 xfer-fixed-v1 / hoard-write-v1,
//! §7.2/4/5/6 of docs/research/321_standard_benchmark_coverage.md). Direct-call
//! shape like p313_fault_probe: ONE static `GlobalAlloc` per arm (`sefer` = the
//! plain production `SeferAlloc::new()`; `mi`; `sys`), reached through identical
//! `#[inline(never)]` shims; NO `#[global_allocator]` anywhere, so harness
//! bookkeeping goes to `System`. CLI (each applicable flag exactly once;
//! unknown/duplicate/missing/irrelevant flags exit 2): `--case
//! xmalloc|cache-scratch|cache-thrash --variant remote|local|queue|native-layout|
//! line-isolated --shape fixed64|mixed (xmalloc only) --threads 1|2|4|8|16 --bytes
//! 1|8|16 (cache only) --arm sefer|mi|sys --seed 1|3|...|31 --mode time|oracle
//! --cell-id <64 lowercase hex>`.
//!
//! Workloads (§6 exactly): xmalloc = 262144 payloads / batch 256 / bounded
//! preallocated queues (8 batches/lane); batch b → producer b%P, consumer b%C;
//! seed permutes IDs within batches and the byte pattern, never the size list
//! (fixed64 = 64, mixed = the exact 17-size list); first min(size,128) bytes
//! written, sentinel read before free; local returns objects for producer-side
//! free, remote frees consumer-side, queue moves IDs only (zero allocator
//! calls); T=1 serial local baseline (remote rejected). cache-scratch/thrash =
//! 1024 rounds/worker; scratch: coordinator gifts freed by the named worker
//! then alloc/write/free replacements; bytes {1,8,16}, align 8 native,
//! line-isolated pads/aligns to the detected line (fallback 64 + reason);
//! max(1, 4096/T) full-byte volatile sweeps per object per round; final byte
//! read back; workers signal readiness (setup incl. gift-free complete), then
//! ready → t1 → start → measured → end barriers bracket the timer. Seed never picks sizes.
//!
//! oracle mode adds (untimed): foreign-free counts taken AT the dealloc call
//! site by role-distinctness — NEVER `SeferAlloc::stats().
//! foreign_or_unroutable_frees` (a failed-route counter, src/lib.rs:42) — a
//! synchronized line census, a packed-line positive control (System storage,
//! allocator-independent) and a line-isolated negative control. In time mode
//! counting code is compiled out via `const ORACLE: bool`; counts come from
//! the validated fixed-work plan; storage is preallocated BEFORE the timer on
//! `System`.
//!
//! Identities: checksum folds values in LOGICAL-ID order (chk = chk*0x100000001b3
//! + (value^id), wrapping, decimal string); trace_hash = "fnv64:<16 hex>" of
//!   FNV-1a 64 over each payload's big-endian (u64 size, u64 value) in logical-ID
//!   order; RNG = per-actor xorshift64* seeded splitmix64((seed_index<<32)|actor),
//!   seed_index=(seed-1)/2 (§7.2); mixed sizes come from a splitmix stream keyed
//!   by logical ID (the schedule cannot change them). Output: ONE JSON line on
//!   stdout, schema `p321/1`; diagnostics on stderr; integers possibly > 2^53 as
//!   decimal strings; unavailable values are `null` with a reason, never zero.
#![allow(clippy::cast_possible_truncation, clippy::too_many_lines)]

use sefer_alloc::SeferAlloc;
use serde_json::{json, Value};
use std::alloc::{GlobalAlloc, Layout, System};
use std::collections::{HashMap, VecDeque};
use std::ptr::null_mut;
use std::sync::atomic::{AtomicPtr, AtomicU64, Ordering};
use std::sync::{Barrier, Condvar, Mutex};
use std::thread;
use std::time::Instant;
const BATCH: usize = 256;
const BATCHES: usize = 1024;
const PAYLOADS: usize = 262144;
const ROUNDS: u64 = 1024;
const LANE_CAP: usize = 8;
const ALIGN: usize = 8;
const FNV_OFFSET: u64 = 0xcbf2_9ce4_8422_2325;
const FNV_PRIME: u64 = 0x1000_0000_01b3;
const LINE_FALLBACK: usize = 64;
const CENSUS_ROUNDS: usize = 16;
const EMPTY: u64 = u64::MAX;
/// Exact mixed-shape size list (§6); the seed NEVER alters it.
const MIXED_SIZES: [usize; 17] = [
    8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 1536, 2048,
];
/// Plain production static (`SeferAlloc::new()`), per the #321 ordinary-recipe
/// contract (the special G1 pool config is NOT used here).
static SEFER: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
static MI: mimalloc::MiMalloc = mimalloc::MiMalloc;
#[derive(Clone, Copy, PartialEq, Eq)]
enum Arm {
    Sefer,
    Mi,
    Sys,
}
impl Arm {
    fn name(self) -> &'static str {
        match self {
            Arm::Sefer => "sefer",
            Arm::Mi => "mi",
            Arm::Sys => "sys",
        }
    }
}
#[inline(never)]
fn a_alloc(arm: Arm, size: usize, align: usize) -> *mut u8 {
    // SAFETY: `size` > 0; `align` is 8 or a detected power-of-two line size.
    let l = unsafe { Layout::from_size_align_unchecked(size, align) };
    // SAFETY: valid nonzero layout; every block is freed exactly once through
    // the same arm it came from (see ownership notes at the table stores).
    unsafe {
        match arm {
            Arm::Sefer => SEFER.alloc(l),
            Arm::Mi => MI.alloc(l),
            Arm::Sys => System.alloc(l),
        }
    }
}
#[inline(never)]
fn a_dealloc(arm: Arm, p: *mut u8, size: usize, align: usize) {
    // SAFETY: `p` is a live block allocated by this same arm with exactly this
    // size/align and is deallocated exactly once.
    unsafe {
        let l = Layout::from_size_align_unchecked(size, align);
        match arm {
            Arm::Sefer => SEFER.dealloc(p, l),
            Arm::Mi => MI.dealloc(p, l),
            Arm::Sys => System.dealloc(p, l),
        }
    }
}
fn splitmix64(x: &mut u64) -> u64 {
    *x = x.wrapping_add(0x9E37_79B9_7F4A_7C15);
    let mut z = *x;
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}
struct Rng(u64);

impl Rng {
    fn new(seed: u64, actor: u64) -> Self {
        Rng(splitmix64(&mut (((seed - 1) / 2) << 32 | actor)))
    }
    fn next(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.0 = x;
        x.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }
    fn below(&mut self, n: usize) -> usize {
        (((self.next() >> 32) * n as u64) >> 32) as usize
    }
}
fn permute(rng: &mut Rng, v: &mut [u32]) {
    for i in (1..v.len()).rev() {
        v.swap(i, rng.below(i + 1));
    }
}

/// Object size for a logical payload id (mixed shape); schedule- and
/// seed-independent (#321 §7.2: seed never affects object size).
fn size_of(id: usize) -> usize {
    let mut h = 0xA24B_A5D8_5D5C_1EED ^ ((id as u64) << 32);
    MIXED_SIZES[(splitmix64(&mut h) % 17) as usize]
}

#[inline]
fn pat_byte(seed: u64, id: usize, i: usize) -> u8 {
    (id as u8)
        .wrapping_add(i as u8)
        .wrapping_add(seed as u8)
        .wrapping_mul(0x9D)
}
fn fnv_word(h: u64, w: u64) -> u64 {
    let mut x = h;
    for b in w.to_be_bytes() {
        x = (x ^ u64::from(b)).wrapping_mul(FNV_PRIME);
    }
    x
}

/// xmalloc lifecycle value: head word FNV'd with the sentinel byte at
/// min(size,128)-1; also the queue variant's computed value.
fn fold_value(seed: u64, id: usize, size: usize) -> u64 {
    let n = size.min(128);
    let mut head = 0u64;
    for i in 0..8.min(n) {
        head |= u64::from(pat_byte(seed, id, i)) << (8 * i);
    }
    fnv_word(
        fnv_word(FNV_OFFSET, head),
        u64::from(pat_byte(seed, id, n - 1)),
    )
}

/// # SAFETY: `p` valid for writes of `min(size,128)` bytes.
unsafe fn write_payload(p: *mut u8, seed: u64, id: usize, size: usize) -> usize {
    let n = size.min(128);
    for i in 0..n {
        // SAFETY: byte `i` is inside the caller's `size`-byte block.
        unsafe { p.add(i).write_volatile(pat_byte(seed, id, i)) };
    }
    n
}

/// # SAFETY: `p` valid for reads of `min(size,128)` bytes written by
/// [`write_payload`] before the ID crossed the synchronizing queue.
unsafe fn read_payload(p: *mut u8, size: usize) -> u64 {
    let n = size.min(128);
    let mut head = 0u64;
    for i in 0..8.min(n) {
        // SAFETY: byte `i` is inside the caller's written block.
        head |= u64::from(unsafe { p.add(i).read_volatile() }) << (8 * i);
    }
    // SAFETY: sentinel byte, inside the written block.
    let sentinel = u64::from(unsafe { p.add(n - 1).read_volatile() });
    fnv_word(fnv_word(FNV_OFFSET, head), sentinel)
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Case {
    Xmalloc,
    CacheScratch,
    CacheThrash,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Variant {
    Remote,
    Local,
    Queue,
    NativeLayout,
    LineIsolated,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Shape {
    Fixed64,
    Mixed,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Mode {
    Time,
    Oracle,
}

struct Cli {
    case: Case,
    variant: Variant,
    shape: Option<Shape>,
    threads: usize,
    bytes: Option<usize>,
    arm: Arm,
    seed: u64,
    mode: Mode,
    cell_id: String,
}
fn die(msg: &str) -> ! {
    eprintln!("p321_mt_judge: error: {msg}");
    std::process::exit(2);
}
fn parse_cli() -> Cli {
    let mut args = std::env::args().skip(1);
    let mut seen: HashMap<&'static str, String> = HashMap::new();
    const SPEC: [&str; 9] = [
        "--case",
        "--variant",
        "--shape",
        "--threads",
        "--bytes",
        "--arm",
        "--seed",
        "--mode",
        "--cell-id",
    ];
    while let Some(a) = args.next() {
        let name = match SPEC.iter().find(|n| **n == a) {
            Some(n) => *n,
            None => die(&format!("unknown or malformed flag `{a}`")),
        };
        let value = args
            .next()
            .unwrap_or_else(|| die(&format!("flag `{name}` missing a value")));
        if seen.insert(name, value).is_some() {
            die(&format!("duplicate flag `{name}`"));
        }
    }
    let mut get = |n: &'static str| -> String {
        seen.remove(n)
            .unwrap_or_else(|| die(&format!("missing required flag `{n}`")))
    };
    let case = match get("--case").as_str() {
        "xmalloc" => Case::Xmalloc,
        "cache-scratch" => Case::CacheScratch,
        "cache-thrash" => Case::CacheThrash,
        v => die(&format!(
            "--case must be xmalloc|cache-scratch|cache-thrash, got `{v}`"
        )),
    };
    let threads: usize = get("--threads")
        .parse()
        .unwrap_or_else(|_| die("--threads must be 1|2|4|8|16"));
    // Task #671: 8 and 16 extend the exchange pair slot (p651
    // exchange_*_t8/t16); the producer/consumer split (T/2, T - T/2) and the
    // fixed-work xmalloc plan are thread-count general already.
    if !matches!(threads, 1 | 2 | 4 | 8 | 16) {
        die("--threads must be 1|2|4|8|16");
    }
    let arm = match get("--arm").as_str() {
        "sefer" => Arm::Sefer,
        "mi" => Arm::Mi,
        "sys" => Arm::Sys,
        v => die(&format!("--arm must be sefer|mi|sys, got `{v}`")),
    };
    let seed: u64 = get("--seed")
        .parse()
        .unwrap_or_else(|_| die("--seed must be an odd decimal in 1..=31"));
    if seed > 31 || seed.is_multiple_of(2) {
        die("--seed must be one of the odd seeds 1,3,...,31");
    }
    let mode = match get("--mode").as_str() {
        "time" => Mode::Time,
        "oracle" => Mode::Oracle,
        v => die(&format!("--mode must be time|oracle, got `{v}`")),
    };
    let cell_id = get("--cell-id");
    let hex_ok = cell_id.len() == 64
        && cell_id
            .bytes()
            .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase());
    if !hex_ok {
        die("--cell-id must be 64 lowercase hex digits");
    }
    let (variant, shape, bytes) = match case {
        Case::Xmalloc => {
            let v = match get("--variant").as_str() {
                "remote" => Variant::Remote,
                "local" => Variant::Local,
                "queue" => Variant::Queue,
                s => die(&format!(
                    "xmalloc --variant must be remote|local|queue, got `{s}`"
                )),
            };
            if threads == 1 && v == Variant::Remote {
                die("xmalloc --threads 1 has no remote cell (use local|queue)");
            }
            let s = match get("--shape").as_str() {
                "fixed64" => Shape::Fixed64,
                "mixed" => Shape::Mixed,
                s => die(&format!("xmalloc --shape must be fixed64|mixed, got `{s}`")),
            };
            (v, Some(s), None)
        }
        _ => {
            let v = match get("--variant").as_str() {
                "native-layout" => Variant::NativeLayout,
                "line-isolated" => Variant::LineIsolated,
                s => die(&format!(
                    "cache --variant must be native-layout|line-isolated, got `{s}`"
                )),
            };
            let b: usize = get("--bytes")
                .parse()
                .unwrap_or_else(|_| die("--bytes must be 1|8|16"));
            if !matches!(b, 1 | 8 | 16) {
                die("--bytes must be 1|8|16");
            }
            (v, None, Some(b))
        }
    };
    // Whatever remains was not consumed by this case: irrelevant flags.
    if !seen.is_empty() {
        let leftover: Vec<&str> = seen.keys().copied().collect();
        die(&format!(
            "flag(s) `{}` not applicable to this case",
            leftover.join(", ")
        ));
    }
    Cli {
        case,
        variant,
        shape,
        threads,
        bytes,
        arm,
        seed,
        mode,
        cell_id,
    }
}

/// One queued batch of payload IDs. `producer`/`ordinal` are explicit routing
/// metadata OUTSIDE the IDs: the consumer returns the batch to `ret[producer]`
/// (exact b % p_count), never inferring ownership from ID bits.
struct WorkBatch {
    ids: [u32; BATCH],
    producer: usize,
    ordinal: usize,
}

/// Single-producer single-consumer queue. Forward lanes are bounded (`LANE_CAP`); RETURN lanes are sized for the whole batch
/// population (`BATCHES`) so a consumer can never block on them: with both directions bounded, a producer blocked on a full
/// forward lane and a consumer blocked on a full return lane deadlock (found by the first CI run at T=4, `local`).
struct Lane {
    slots: Mutex<VecDeque<WorkBatch>>,
    ready: Condvar,
    cap: usize,
}

impl Lane {
    fn new(cap: usize) -> Lane {
        Lane {
            slots: Mutex::new(VecDeque::with_capacity(cap)),
            ready: Condvar::new(),
            cap,
        }
    }
    fn push(&self, b: WorkBatch) {
        let mut q = self.slots.lock().unwrap();
        while q.len() >= self.cap {
            q = self.ready.wait(q).unwrap();
        }
        q.push_back(b);
        self.ready.notify_one();
    }
    fn pop(&self) -> WorkBatch {
        let mut q = self.slots.lock().unwrap();
        while q.is_empty() {
            q = self.ready.wait(q).unwrap();
        }
        let b = q.pop_front().unwrap();
        self.ready.notify_one();
        b
    }
    /// Non-blocking drain so the bounded return lane cannot deadlock against
    /// the bounded forward lane (producers interleave with pushes).
    fn try_drain_into(&self, out: &mut Vec<WorkBatch>) {
        if let Ok(mut q) = self.slots.try_lock() {
            while let Some(b) = q.pop_front() {
                out.push(b);
            }
            self.ready.notify_one();
        }
    }
}

/// Preallocated System-backed tables. `ptr`/`gift` carry ownership of each
/// live payload/gift exactly once (producer → consumer over the lane's
/// mutex/condvar sync edge; `local` transfers back on the return lane);
/// `value` receives exactly one store per payload ID from the thread
/// completing its lifecycle. Raw pointers use `AtomicPtr<u8>` (sentinel
/// `null_mut`), never integers: provenance is preserved end to end.
struct Tables {
    ptr: Vec<AtomicPtr<u8>>,
    value: Vec<AtomicU64>,
    gift: Vec<AtomicPtr<u8>>,
    pin: Mutex<Vec<PinRec>>,
}

#[derive(Clone, Default)]
struct PinRec {
    requested: Option<usize>,
    readback: Option<Vec<usize>>,
    reason: Option<String>,
}

impl Tables {
    fn new(threads: usize) -> Tables {
        Tables {
            ptr: (0..PAYLOADS).map(|_| AtomicPtr::new(null_mut())).collect(),
            value: (0..PAYLOADS).map(|_| AtomicU64::new(EMPTY)).collect(),
            gift: (0..threads).map(|_| AtomicPtr::new(null_mut())).collect(),
            pin: Mutex::new((0..threads).map(|_| PinRec::default()).collect()),
        }
    }
}

#[inline]
fn layout_for(variant: Variant, bytes: usize, line: usize) -> (usize, usize) {
    if variant == Variant::LineIsolated {
        (bytes.div_ceil(line) * line, line)
    } else {
        (bytes, ALIGN)
    }
}

#[derive(Default)]
struct Counters {
    alloc: u64,
    free: u64,
    remote_free: u64,
    write_ops: u64,
    units: u64,
}

impl Counters {
    fn add(&mut self, o: &Counters) {
        self.alloc += o.alloc;
        self.free += o.free;
        self.remote_free += o.remote_free;
        self.write_ops += o.write_ops;
        self.units += o.units;
    }
}
fn detect_line_size() -> (Option<usize>, Option<String>) {
    #[cfg(target_os = "linux")]
    match std::fs::read_to_string("/sys/devices/system/cpu/cpu0/cache/index0/coherency_line_size") {
        Ok(t) => match t.trim().parse::<usize>() {
            Ok(v) if v.is_power_of_two() && v > 0 => (Some(v), None),
            Ok(v) => (
                None,
                Some(format!("sysfs line size {v} is not a power of two")),
            ),
            Err(e) => (None, Some(format!("sysfs parse failed: {e}"))),
        },
        Err(e) => (None, Some(format!("sysfs read failed: {e}"))),
    }
    #[cfg(not(target_os = "linux"))]
    (
        None,
        Some("coherency-line-size probe is Linux-only on this target".into()),
    )
}
fn thp_report() -> Value {
    #[cfg(target_os = "linux")]
    match std::fs::read_to_string("/sys/kernel/mm/transparent_hugepage/enabled") {
        Ok(raw) => {
            json!({ "raw_line": raw.trim(), "thp_mode": raw.split(['[', ']']).nth(1).map(str::to_owned), "unavailable_reason": null })
        }
        Err(e) => {
            json!({ "raw_line": null, "thp_mode": null, "unavailable_reason": format!("sysfs read failed: {e}") })
        }
    }
    #[cfg(not(target_os = "linux"))]
    json!({ "raw_line": null, "thp_mode": null,
            "unavailable_reason": "THP sysfs is Linux-only on this target" })
}

#[path = "affinity.rs"]
mod affinity;
#[path = "cache.rs"]
mod cache;
#[path = "xmalloc.rs"]
mod xmalloc;

fn x_size(cli: &Cli, id: usize) -> usize {
    match cli.shape {
        Some(Shape::Fixed64) | None => 64,
        Some(Shape::Mixed) => size_of(id),
    }
}

/// `t0` precedes coordinator lane/gift setup; workers signal ALL setup
/// (affinity, gift-free, scratch) on the `ready` barrier; `t1` is taken after
/// `ready`, before releasing `start`. Timed window = start → end barrier
/// (excludes spawn, setup, join/drain); `full_ns` ends after ALL worker joins.
fn run_cell(cli: &Cli, tables: &Tables, line: usize) -> (Counters, u64, u64) {
    let t0 = Instant::now();
    let is_x = cli.case == Case::Xmalloc;
    let producers = (cli.threads / 2).max(1);
    let consumers = if cli.threads == 1 {
        1
    } else {
        cli.threads - producers
    };
    let fwd: Vec<Lane> = if is_x {
        (0..consumers).map(|_| Lane::new(LANE_CAP)).collect()
    } else {
        Vec::new()
    };
    let ret: Vec<Lane> = if is_x {
        (0..producers).map(|_| Lane::new(BATCHES)).collect()
    } else {
        Vec::new()
    };
    let mut gift_allocs: u64 = 0;
    if cli.case == Case::CacheScratch {
        // Coordinator allocates one gift per worker (setup), hands ownership to
        // the named worker via the gift table (seed permutes assignment).
        let bytes = cli
            .bytes
            .unwrap_or_else(|| die("internal: missing --bytes"));
        let (size, align) = layout_for(cli.variant, bytes, line);
        let mut perm: Vec<u32> = (0..cli.threads as u32).collect();
        let mut rng = Rng::new(cli.seed, 0x2_0000);
        permute(&mut rng, &mut perm);
        for &w in &perm {
            let ptr = a_alloc(cli.arm, size, align);
            assert!(!ptr.is_null(), "gift alloc failed");
            tables.gift[w as usize].store(ptr, Ordering::Relaxed);
            gift_allocs += 1;
        }
    }
    let ready = Barrier::new(cli.threads + 1);
    let start = Barrier::new(cli.threads + 1);
    let end = Barrier::new(cli.threads + 1);
    thread::scope(|s| {
        // Share the lanes by reference so every spawned closure borrows them
        // (a `move` closure would otherwise move the Vec into the first spawn).
        let (tables, fwd, ret, ready, start, end) = (tables, &fwd, &ret, &ready, &start, &end);
        let mut handles = Vec::with_capacity(cli.threads);
        for w in 0..cli.threads {
            handles.push(s.spawn(move || {
                let mut c = Counters::default();
                match (cli.case, cli.mode) {
                    (Case::Xmalloc, Mode::Oracle) => xmalloc::xmalloc_worker::<true>(
                        cli, tables, fwd, ret, ready, start, end, &mut c, w,
                    ),
                    (Case::Xmalloc, Mode::Time) => xmalloc::xmalloc_worker::<false>(
                        cli, tables, fwd, ret, ready, start, end, &mut c, w,
                    ),
                    (_, Mode::Oracle) => {
                        cache::cache_worker::<true>(cli, tables, line, ready, start, end, &mut c, w)
                    }
                    (_, Mode::Time) => cache::cache_worker::<false>(
                        cli, tables, line, ready, start, end, &mut c, w,
                    ),
                }
                c
            }));
        }
        // Wait until every worker finished ALL setup (affinity, gift-free,
        // scratch), THEN take t1 and release the measured phase; this ready
        // signal is distinct from `start` so t1 excludes setup.
        ready.wait();
        let t1 = Instant::now();
        start.wait();
        end.wait();
        let t2 = Instant::now();
        let mut tot = Counters::default();
        for h in handles {
            tot.add(&h.join().unwrap());
        }
        let t3 = Instant::now();
        if cli.mode == Mode::Oracle {
            tot.alloc += gift_allocs;
        }
        (
            tot,
            t2.duration_since(t1).as_nanos() as u64,
            t3.duration_since(t0).as_nanos() as u64,
        )
    })
}
#[path = "census.rs"]
mod census;
#[path = "report.rs"]
mod report;
pub(crate) use report::run_main;
