use std::alloc::{GlobalAlloc, Layout};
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
const DECOY_SIZE: usize = 16;
const CALLS: usize = 40_960;
const WARMUPS: usize = 7;
const REFILL_N: usize = 64;
const WORKLOAD_ALIGN: usize = 16;
const MAX_BASES: usize = 128;
const BOUNDED: bool = cfg!(feature = "bounded-ingress-sweep");

#[derive(Clone, Copy, PartialEq, Eq)]
#[allow(dead_code)] // Shared fill also handles sparse waves.
enum Wave {
    Dense,
    Sparse,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[allow(dead_code)]
enum Position {
    First,
    Last,
    None,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Touch {
    Touched,
    Untouched,
}
#[path = "../t706/system_array.rs"]
mod system_array;
use system_array::SystemArray;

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

use sefer_alloc_core::alloc_core::AllocCore;

#[derive(Default)]
struct Counters {
    sweep: (u64, u64),
    reclaimed: u64,
    copied: (usize, usize),
}

fn sample() -> Option<Counters> {
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-stats"
    ))]
    {
        Some(Counters {
            sweep: GLOBAL.dbg_ingress_sweep_counters(),
            reclaimed: AllocCore::dbg_ingress_records_reclaimed(),
            copied: sefer_segment::segment_route::SmallSidecar::dbg_leaf_copy_totals(),
        })
    }
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-stats"
    )))]
    {
        None
    }
}

#[derive(Default)]
struct Oracle {
    processed: u64,
    slices: u64,
    first_sweep: Option<usize>,
    exhaustion: Option<usize>,
    extra_reserved: u64,
    copy_segments: usize,
    copy_records: usize,
    copy_max: u128,
    ordinary_max: u128,
    nonsweep_max: u128,
    longest_kind: &'static str,
    copy_calls: usize,
}

#[derive(Default)]
struct Row {
    published: usize,
    longest: u128,
    index: usize,
    total: u128,
    oracle: Option<Oracle>,
}

fn drain(plan: Plan, published: usize, timed: bool, expect_copy: bool) -> Row {
    let layout = Layout::from_size_align(plan.size, WORKLOAD_ALIGN).unwrap();
    let mut previous = sample();
    let reserved = previous
        .as_ref()
        .map(|_| AllocCore::segments_reserved_total());
    let mut row = Row {
        published,
        ..Row::default()
    };
    let mut stats = Oracle::default();
    for i in 0..CALLS {
        let start = timed.then(Instant::now);
        // SAFETY: nonzero request, retained for the process lifetime.
        let ptr = unsafe { GLOBAL.alloc(layout) };
        let ns = start.map_or(0, |t| t.elapsed().as_nanos());
        assert!(!ptr.is_null());
        // SAFETY: first byte of this live allocation.
        unsafe { ptr.write_volatile(1) };
        row.total += ns;
        let winner = ns > row.longest;
        if winner {
            row.longest = ns;
            row.index = i;
        }

        if let Some(prev) = previous.as_mut() {
            let now = sample().unwrap();
            let slices = now.sweep.0.checked_sub(prev.sweep.0).unwrap();
            assert_eq!(now.sweep.1, prev.sweep.1, "unexpected request-class hit");
            let reclaimed = now.reclaimed.checked_sub(prev.reclaimed).unwrap();
            if BOUNDED {
                assert!(slices <= 1);
                assert!(reclaimed <= 512 * 64);
            }
            if slices > 0 {
                if !BOUNDED {
                    assert!(stats.first_sweep.is_none());
                    assert_eq!(slices, plan.segments as u64);
                    assert_eq!(reclaimed, published as u64);
                }
                stats.first_sweep.get_or_insert(i);
            } else {
                assert_eq!(reclaimed, 0);
                assert_eq!(now.copied, prev.copied);
            }
            stats.slices += slices;
            stats.processed += reclaimed;
            // Tiny warmups can exhaust their records before scanning the last slice.
            if stats.processed == published as u64 {
                stats.exhaustion.get_or_insert(i);
            }
            let segments = now.copied.0.checked_sub(prev.copied.0).unwrap();
            let records = now.copied.1.checked_sub(prev.copied.1).unwrap();
            assert_eq!(segments > 0, records > 0);
            let kind = if segments > 0 {
                assert!(expect_copy, "unexpected leaf copy");
                stats.copy_segments += segments;
                stats.copy_records += records;
                stats.copy_calls += 1;
                stats.copy_max = stats.copy_max.max(ns);
                "copy"
            } else if slices > 0 {
                stats.ordinary_max = stats.ordinary_max.max(ns);
                "ordinary"
            } else {
                stats.nonsweep_max = stats.nonsweep_max.max(ns);
                "nonsweep"
            };
            if winner {
                stats.longest_kind = kind;
            }
            *prev = now;
        }
    }
    if let Some(before) = reserved {
        stats.extra_reserved = AllocCore::segments_reserved_total() - before;
        assert_eq!(stats.processed, published as u64);
        assert!(stats.first_sweep.is_some() && stats.exhaustion.is_some());
        // A full segment has 4096 bitmap words, 512 per bounded slice.
        let per_segment = if BOUNDED { 8 } else { 1 };
        assert_eq!(stats.slices, plan.segments as u64 * per_segment);
        if expect_copy {
            assert_eq!(stats.copy_segments, plan.segments);
            assert!(stats.copy_records >= published);
            assert_eq!(stats.copy_calls, if BOUNDED { plan.segments } else { 1 });
        }
        row.oracle = Some(stats);
    }
    row
}

// The shared fill appends a full run per selected base. Keep its last
// block live and exclude the seven warmup slots even in single mode.
fn groups(wave: &SystemArray, segments: usize) -> [usize; MAX_BASES] {
    let mut ends = [0; MAX_BASES];
    let mut start = 0;
    let base = |i| wave.get(i) & !(SEGMENT_BYTES - 1);
    for group in 0..segments {
        let b = base(start);
        assert!((0..group).all(|j| base(ends[j] - 1) != b));
        let mut end = start + 1;
        while end < wave.filled && base(end) == b {
            end += 1;
        }
        assert!(end - start > WARMUPS + 1);
        ends[group] = end;
        start = end;
    }
    assert_eq!(start, wave.filled);
    ends
}

fn run(plan: Plan, copy: bool) -> Result<Row, String> {
    let mut req_records = SystemArray::new(fill_capacity(plan.size, 1));
    let mut decoy_records = SystemArray::new(fill_capacity(DECOY_SIZE, plan.segments));
    let mut req_wave = SystemArray::new(1);
    let mut decoy_wave = SystemArray::new(plan.segments * (SEGMENT_BYTES / DECOY_SIZE + 2));
    let (handoff, receive) = sync_channel(1);
    let (ready, proceed) = sync_channel(1);
    let (release, wait) = sync_channel(1);
    let first = if copy { 0 } else { WARMUPS };
    std::thread::scope(move |scope| {
        let owner = scope.spawn(move || {
            sefer_fill_and_validate(
                &plan,
                1,
                &mut req_records,
                &mut decoy_records,
                &mut req_wave,
                &mut decoy_wave,
            )?;
            assert_eq!(req_wave.filled, 0);
            assert_eq!(sample().map(|s| s.copied).unwrap_or_default(), (0, 0));
            handoff.send(decoy_wave).unwrap();
            for wave in first..=WARMUPS {
                ready.send(()).unwrap();
                // Parking the owner can allocate and consume a refill.
                let published = loop {
                    match wait.try_recv() {
                        Ok(count) => break count,
                        Err(std::sync::mpsc::TryRecvError::Empty) => std::hint::spin_loop(),
                        Err(_) => panic!("freer disconnected"),
                    }
                };
                let timed = wave == WARMUPS;
                let row = drain(plan, published, timed, timed && copy);
                if timed {
                    return Ok(row);
                }
            }
            unreachable!()
        });
        // Unmapping this list (2 MiB per segment) blocks the owner's page mapping
        // on Linux: keep it until the timed drain is over.
        let blocks = receive.recv().ok();
        if let Some(blocks) = &blocks {
            let ends = groups(blocks, plan.segments);
            let layout = Layout::from_size_align(DECOY_SIZE, WORKLOAD_ALIGN).unwrap();
            for wave in first..=WARMUPS {
                if proceed.recv().is_err() {
                    break;
                }
                let mut published = 0;
                let mut start = 0;
                for &end in &ends[..plan.segments] {
                    let range = if wave == WARMUPS {
                        start + WARMUPS..end - 1
                    } else {
                        start + wave..start + wave + 1
                    };
                    for i in range {
                        // SAFETY: disjoint slots, sole freer, original decoy layout.
                        unsafe { GLOBAL.dealloc(blocks.get(i) as *mut u8, layout) };
                        published += 1;
                    }
                    start = end;
                }
                release.send(published).unwrap();
            }
        }
        let row = owner.join().expect("owner failed");
        drop(blocks);
        row
    })
}

pub(super) fn main() -> ExitCode {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.len() != 3
        || !matches!(args[0].as_str(), "4" | "16" | "64")
        || !matches!(args[1].as_str(), "single" | "copy")
        || !matches!(args[2].as_str(), "touched" | "untouched")
    {
        eprintln!("usage: t715_ingress <4|16|64> <single|copy> <touched|untouched>");
        return ExitCode::from(2);
    }
    let touch = &args[2];
    let plan = Plan {
        segments: args[0].parse().unwrap(),
        size: 64,
        position: Position::None,
        wave: Wave::Dense,
        touch: if touch == "touched" {
            Touch::Touched
        } else {
            Touch::Untouched
        },
    };
    let regime = &args[1];
    let row = match run(plan, regime == "copy") {
        Ok(row) => row,
        Err(msg) => {
            eprintln!("t715_ingress: {msg}");
            return ExitCode::FAILURE;
        }
    };
    let build = match (BOUNDED, row.oracle.is_some()) {
        (false, false) => "production-fast",
        (true, false) => "bounded-clean",
        (false, true) => "diagnostic",
        (true, true) => "bounded",
    };
    let fields = match row.oracle {
        Some(s) => format!(
            "{},{},{},{},{},{},{},{},{},{},{},{}",
            s.processed,
            s.slices,
            s.first_sweep.unwrap(),
            s.exhaustion.unwrap(),
            s.extra_reserved,
            s.copy_segments,
            s.copy_records,
            s.copy_max,
            s.ordinary_max,
            s.nonsweep_max,
            s.copy_calls,
            s.longest_kind
        ),
        None => ",".repeat(11),
    };
    println!(
        "{},{regime},{touch},{CALLS},{},{},{},{},{fields},{build}",
        plan.segments, row.longest, row.index, row.total, row.published
    );
    ExitCode::SUCCESS
}
