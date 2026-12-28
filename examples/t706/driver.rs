use std::alloc::{GlobalAlloc, Layout, System};
use std::process::ExitCode;
use std::sync::mpsc::sync_channel;
use std::time::Instant;

#[path = "../t703_probe/sweep_fill.rs"]
mod sweep_fill;

use sweep_fill::sefer_fill_and_validate;

#[global_allocator]
static GLOBAL: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);

const SEGMENT_BYTES: usize = 4 * 1024 * 1024;
const DECOY_SIZE: usize = 256;
const BASE_CALLS: usize = 4096;
#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
const REFILL_N: usize = 64;
#[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
const REFILL_N: usize = 16;
const WORKLOAD_ALIGN: usize = 16;
const MAX_BASES: usize = 128;
const BOUNDED: bool = cfg!(feature = "bounded-ingress-sweep");

#[derive(Clone, Copy, PartialEq, Eq)]
enum Wave {
    Dense,
    Sparse,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Position {
    First,
    Last,
    None,
}

impl Wave {
    fn parse(s: &str) -> Option<Wave> {
        match s {
            "dense" => Some(Wave::Dense),
            "sparse" => Some(Wave::Sparse),
            _ => None,
        }
    }
    fn name(self) -> &'static str {
        match self {
            Wave::Dense => "dense",
            Wave::Sparse => "sparse",
        }
    }
}

impl Position {
    fn parse(s: &str) -> Option<Position> {
        match s {
            "first" => Some(Position::First),
            "last" => Some(Position::Last),
            "none" => Some(Position::None),
            _ => None,
        }
    }
    fn name(self) -> &'static str {
        match self {
            Position::First => "first",
            Position::Last => "last",
            Position::None => "none",
        }
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Touch {
    Touched,
    Untouched,
}
impl Touch {
    fn parse(s: &str) -> Option<Touch> {
        match s {
            "touched" => Some(Touch::Touched),
            "untouched" => Some(Touch::Untouched),
            _ => None,
        }
    }
    fn name(self) -> &'static str {
        match self {
            Touch::Touched => "touched",
            Touch::Untouched => "untouched",
        }
    }
}

// Fixed host storage outside the allocator under test.
struct SystemArray {
    ptr: *mut usize,
    len: usize,
    filled: usize,
    layout: Layout,
}

// SAFETY: moves transfer sole ownership of the System allocation.
unsafe impl Send for SystemArray {}

impl SystemArray {
    fn new(len: usize) -> SystemArray {
        assert!(len > 0, "SystemArray: zero-length storage");
        let byte_len = len
            .checked_mul(core::mem::size_of::<usize>())
            .expect("SystemArray: host byte length overflow");
        let layout = Layout::from_size_align(byte_len, core::mem::align_of::<usize>())
            .expect("SystemArray: invalid host layout");
        // SAFETY: valid nonzero layout; System returns null on failure.
        let raw = unsafe { System.alloc(layout) };
        assert!(!raw.is_null(), "SystemArray: allocation failed");
        SystemArray {
            ptr: raw.cast::<usize>(),
            len,
            filled: 0,
            layout,
        }
    }

    fn push(&mut self, value: usize) {
        assert!(self.filled < self.len, "SystemArray::push: over capacity");
        let index = self.filled;
        // SAFETY: the checked slot lies in the live allocation.
        unsafe { self.ptr.add(index).write(value) };
        self.filled = index + 1;
    }

    fn get(&self, index: usize) -> usize {
        assert!(
            index < self.filled,
            "SystemArray::get: slot not initialized"
        );
        // SAFETY: index < filled <= len, slot inside the live allocation.
        unsafe { self.ptr.add(index).read() }
    }
}

impl Drop for SystemArray {
    fn drop(&mut self) {
        // SAFETY: the pointer and exact layout stored at construction.
        unsafe { System.dealloc(self.ptr.cast(), self.layout) };
    }
}

struct WaveHandoff {
    req: SystemArray,
    decoy: SystemArray,
}

fn sweep_counters() -> Option<(u64, u64)> {
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        not(feature = "numa-aware")
    ))]
    {
        // Under the T706 slice design the first slot counter counts SLICES
        // executed (fresh takes and resumptions), the second the hits.
        Some(GLOBAL.dbg_ingress_sweep_counters())
    }
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        not(feature = "numa-aware")
    )))]
    {
        None
    }
}

fn reclaimed_records() -> Option<u64> {
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        not(feature = "numa-aware")
    ))]
    {
        Some(sefer_alloc_core::alloc_core::AllocCore::dbg_ingress_records_reclaimed())
    }
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        not(feature = "numa-aware")
    )))]
    {
        None
    }
}

fn wave_capacity(size: usize, groups: usize, sparse_per: usize, wave: Wave) -> usize {
    match wave {
        Wave::Dense => groups * (SEGMENT_BYTES / size + 2),
        Wave::Sparse => groups * sparse_per,
    }
}

fn fill_capacity(size: usize, groups: usize) -> usize {
    (groups + 3) * (SEGMENT_BYTES / size + 2) + 4 * REFILL_N
}

#[derive(Clone, Copy)]
struct Plan {
    segments: usize,
    wave: Wave,
    position: Position,
    size: usize,
    touch: Touch,
}

impl Plan {
    fn calls(&self) -> usize {
        let dense_endpoint = matches!(self.position, Position::First | Position::Last);
        BASE_CALLS
            // The same window at every segment count: 64 segments, 8 slices
            // each, one slice per 16-block refill.
            .checked_add(128 * 64)
            .and_then(|n| {
                n.checked_add(if self.wave == Wave::Dense && dense_endpoint {
                    SEGMENT_BYTES / self.size
                } else {
                    0
                })
            })
            .expect("Plan::calls: call count overflow")
    }

    fn expected_first(&self) -> (u64, u64) {
        match self.position {
            Position::First => (1, 1),
            Position::Last => (self.segments as u64, 1),
            Position::None => (self.segments as u64, 0),
        }
    }
}

struct RunOut {
    calls: usize,
    published: Option<usize>,
    longest_ns: u128,
    longest_index: usize,
    total_ns: u128,
    processed: Option<usize>,
    slices: Option<u64>,
    exhaustion: Option<usize>,
    extra_reserved: Option<u64>,
}

fn measure(plan: &Plan, req_layout: Layout, expected_published: usize) -> Result<RunOut, String> {
    use sefer_alloc_core::alloc_core::AllocCore;

    let calls = plan.calls();
    let (mut longest_ns, mut longest_index, mut total_ns) = (0, 0, 0);
    let mut slices: u64 = 0;
    let mut exhaustion = None;
    let mut previous = sweep_counters();
    let mut reclaimed_previous = reclaimed_records();
    let mut reclaimed_total = 0u64;
    let reserved_before = previous.map(|_| AllocCore::segments_reserved_total());
    for index in 0..calls {
        let start = Instant::now();
        // SAFETY: nonzero layout; timed blocks stay live.
        let ptr = unsafe { GLOBAL.alloc(req_layout) };
        let elapsed = start.elapsed().as_nanos();
        assert!(!ptr.is_null(), "timed allocation failed");
        // SAFETY: first byte of the live block.
        unsafe { ptr.write_volatile(1) };

        total_ns += elapsed;
        if elapsed > longest_ns {
            longest_ns = elapsed;
            longest_index = index;
        }
        if let (Some((p, h)), Some(current)) = (previous, sweep_counters()) {
            let slice_delta = current.0 - p;
            if BOUNDED && slice_delta > 1 {
                return Err(format!(
                    "call {index}: bounded sweep took {slice_delta} slices"
                ));
            }
            if index == 0 && BOUNDED {
                let observed = (slice_delta, current.1 - h);
                let expected_hits = u64::from(plan.position == Position::First);
                let expected = (1, expected_hits);
                if observed != expected {
                    return Err(format!(
                        "bounded first call (processed, found): {observed:?}, expected {expected:?}"
                    ));
                }
            }
            if !BOUNDED && index == 0 {
                let observed = (slice_delta, current.1 - h);
                let expected = plan.expected_first();
                if observed != expected {
                    return Err(format!(
                        "first call (processed, found): {observed:?}, expected {expected:?}"
                    ));
                }
            }
            if let Some(prev) = reclaimed_previous {
                if let Some(now) = reclaimed_records() {
                    reclaimed_total += now
                        .checked_sub(prev)
                        .ok_or_else(|| "reclaimed-record counter moved backwards".to_string())?;
                    reclaimed_previous = Some(now);
                    if exhaustion.is_none() && reclaimed_total >= expected_published as u64 {
                        exhaustion = Some(index + 1);
                    }
                }
            }
            slices += slice_delta;
            previous = Some(current);
        }
    }
    let extra_reserved =
        reserved_before.map(|before| AllocCore::segments_reserved_total() - before);
    if let (Some(p), Some(now)) = (reclaimed_previous, reclaimed_records()) {
        reclaimed_total += now
            .checked_sub(p)
            .ok_or_else(|| "reclaimed-record counter moved backwards".to_string())?;
    }
    let instrumented = reclaimed_records().is_some();
    if instrumented && reclaimed_total != expected_published as u64 {
        return Err(format!(
            "reclaimed {reclaimed_total} records, expected {expected_published}"
        ));
    }
    let (processed, total_slices) = if instrumented {
        (
            Some(reclaimed_total as usize),
            if BOUNDED { Some(slices) } else { None },
        )
    } else {
        (None, None)
    };
    Ok(RunOut {
        calls,
        published: reclaimed_records().map(|_| expected_published),
        longest_ns,
        longest_index,
        total_ns,
        processed,
        slices: total_slices,
        exhaustion,
        extra_reserved,
    })
}

fn run(plan: &Plan) -> Result<RunOut, String> {
    let req_layout =
        Layout::from_size_align(plan.size, WORKLOAD_ALIGN).expect("run: invalid requested layout");
    let decoy_layout =
        Layout::from_size_align(DECOY_SIZE, WORKLOAD_ALIGN).expect("run: invalid decoy layout");
    let sparse_per = BASE_CALLS.div_ceil(plan.segments);

    let (req_fill_groups, decoy_groups) = match plan.position {
        Position::None => (1usize, plan.segments),
        _ => (1usize, plan.segments - 1),
    };

    // Host buffers + channels created on `main` BEFORE the spawn.
    let req_wave_records = wave_capacity(plan.size, req_fill_groups, sparse_per, plan.wave);
    let decoy_wave_records = wave_capacity(DECOY_SIZE, decoy_groups, sparse_per, plan.wave);
    let req_wave = SystemArray::new(req_wave_records.max(1));
    let decoy_wave = SystemArray::new(decoy_wave_records.max(1));
    let req_records = SystemArray::new(fill_capacity(plan.size, req_fill_groups));
    let decoy_records = SystemArray::new(fill_capacity(DECOY_SIZE, decoy_groups));

    let (wave_tx, wave_rx) = sync_channel(1);
    let (release_tx, release_rx) = sync_channel(1);

    fn free_wave(wave: SystemArray, layout: Layout) {
        for i in 0..wave.filled {
            let p = wave.get(i) as *mut u8;
            // SAFETY: unique live block transferred with its original layout.
            unsafe { GLOBAL.dealloc(p, layout) };
        }
    }
    let freer = move || -> Result<(), String> {
        // main = freer: blocks until the owner hands off or disconnects.
        let hand: WaveHandoff = wave_rx
            .recv()
            .map_err(|_| "owner disconnected before wave handoff".to_string())?;
        free_wave(hand.req, req_layout);
        free_wave(hand.decoy, decoy_layout);
        let _ = release_tx.send(());
        Ok(())
    };

    std::thread::scope(|scope| -> Result<RunOut, String> {
        // Owner: fresh thread; first allocator traffic is the fill.
        let owner = move || -> Result<RunOut, String> {
            let (mut req_wave, mut decoy_wave) = (req_wave, decoy_wave);
            let (mut req_records, mut decoy_records) = (req_records, decoy_records);
            sefer_fill_and_validate(
                plan,
                sparse_per,
                &mut req_records,
                &mut decoy_records,
                &mut req_wave,
                &mut decoy_wave,
            )?;
            assert!(req_wave.filled + decoy_wave.filled > 0, "run: empty wave");

            let expected_published = req_wave.filled + decoy_wave.filled;
            wave_tx
                .send(WaveHandoff {
                    req: req_wave,
                    decoy: decoy_wave,
                })
                .map_err(|_| "freer disconnected before handoff".to_string())?;
            // Spin on try_recv (parking recv may allocate in owner).
            loop {
                match release_rx.try_recv() {
                    Ok(()) => break,
                    Err(std::sync::mpsc::TryRecvError::Empty) => std::hint::spin_loop(),
                    Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                        return Err("freer disconnected before release".to_string());
                    }
                }
            }

            let result = measure(plan, req_layout, expected_published);
            drop((req_records, decoy_records));
            drop((wave_tx, release_rx));
            result
        };
        let handle = scope.spawn(owner);
        // `main` (this thread) IS the freer while the owner runs.
        let freer_result = freer();
        match handle.join() {
            Err(_) => Err("owner thread panicked".to_string()),
            Ok(Err(msg)) => Err(msg),
            Ok(Ok(value)) => {
                freer_result?;
                Ok(value)
            }
        }
    })
}

pub(super) fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let usage = "usage: t706_ingress <SEGMENTS 4|16|64> <WAVE dense|sparse> <POSITION first|last|none> <SIZE 16|64|1024> <TOUCH touched|untouched>";
    let bad = |usage: &str| -> ExitCode {
        eprintln!("{usage}");
        ExitCode::from(2)
    };
    if args.len() != 5 {
        return bad(usage);
    }
    let segments = match args[0].parse::<usize>() {
        Ok(s) if matches!(s, 4 | 16 | 64) => s,
        _ => return bad(usage),
    };
    let Some(wave) = Wave::parse(&args[1]) else {
        return bad(usage);
    };
    let Some(position) = Position::parse(&args[2]) else {
        return bad(usage);
    };
    let size = match args[3].parse::<usize>() {
        Ok(s) if matches!(s, 16 | 64 | 1024) => s,
        _ => return bad(usage),
    };
    let Some(touch) = Touch::parse(&args[4]) else {
        return bad(usage);
    };
    let plan = Plan {
        segments,
        wave,
        position,
        size,
        touch,
    };
    match run(&plan) {
        Ok(result) => {
            report(&plan, result);
            ExitCode::SUCCESS
        }
        Err(msg) => {
            eprintln!("t706_ingress: {msg}");
            ExitCode::FAILURE
        }
    }
}

fn report(plan: &Plan, result: RunOut) {
    let build = match (BOUNDED, result.extra_reserved.is_some()) {
        (true, false) => "bounded-clean",
        (false, false) => "production",
        (true, true) => "bounded",
        (false, true) => "diagnostic",
    };
    println!(
        "{},{},{},{},{},{},{},{},{},{},{},{},{},{},{build}",
        plan.segments,
        plan.wave.name(),
        plan.position.name(),
        plan.size,
        plan.touch.name(),
        result.calls,
        result.longest_ns,
        result.longest_index,
        result.total_ns,
        result.published.map(|n| n.to_string()).unwrap_or_default(),
        result.processed.map(|n| n.to_string()).unwrap_or_default(),
        result.slices.map(|n| n.to_string()).unwrap_or_default(),
        if BOUNDED || result.extra_reserved.is_some() {
            result.exhaustion.map(|n| n.to_string()).unwrap_or_default()
        } else {
            String::new()
        },
        result
            .extra_reserved
            .map(|n| n.to_string())
            .unwrap_or_default(),
    );
}
