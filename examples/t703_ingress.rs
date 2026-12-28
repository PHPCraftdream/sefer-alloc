//! T703 — first-owner-call ingress sweep harness (Small remote frees).
//!
//! Measures the owner's FIRST allocating call after a foreign free wave
//! (`AllocCore::process_ingress`) plus the following timed owner calls —
//! 4096 allocations total, the first being the sweep call — one cell per
//! process through `#[global_allocator]`. Arms:
//! `production`, `production-fast`, `bounded-clean`
//! (`production bounded-ingress-sweep`) and `production` + `--cfg
//! t703_mimalloc` (clean; observer fields BLANK);
//! `production{,-fast},internals, bench-internals, alloc-stats`
//! (oracle) and `production bounded-ingress-sweep internals
//! bench-internals alloc-stats` (bounded oracle).
//!
//! argv `SEGMENTS WAVE POSITION SIZE TOUCH`: SEGMENTS ∈ {4,16,64} freed
//! segments; WAVE dense (every block) / sparse (even stride,
//! `ceil(4096/SEGMENTS)` per segment); POSITION first/last/none = slot
//! order of the requested-class segment, established by FILL ORDER
//! (registration order — never by comparing virtual addresses); SIZE ∈
//! {64,1024}; TOUCH touched/untouched: the OWNER writes one byte into every
//! freshly allocated wave block at EACH `GLOBAL.alloc` in the fill (the FREER
//! never touches), or frees them never written. Decoys hold a different class
//! (256 B), so a drained decoy slot never matches.
//!
//! Threads: the owner (fill, validation, timed calls) on a fresh
//! `thread::scope` thread; `main` is the FREER. All channels are
//! `sync_channel(1)`, pre-created on `main`; `SystemArray` ownership
//! moves through them (no raw-pointer handoff, no barriers). Senders
//! drop on ALL owner exit paths (Ok / validation Err / panic), so
//! failures disconnect instead of hanging; the owner spins on try_recv
//! for the release (a parking receive could allocate in the owner).
//!
//! Grouping (sefer arms): per class, sync to a refill via
//! `AllocCore::segments_reserved_total()` — single allocations kept live
//! UNRECORDED until the counter increments (a refill just happened),
//! then `REFILL_N - 1` more drain that refill; membership starts only
//! afterwards, in COMPLETE `REFILL_N` batches recorded AS ISSUED (pops
//! ASCEND within each carve run — MAG `reverse_slots`, so no
//! reversing; a mixed batch may revisit the previous base, which the
//! per-base accumulator coalesces). The unrecorded sync prefix makes
//! each class's FIRST observed base partial — it is skipped per class.
//! Bases are grouped GLOBALLY in first-appearance order, addresses never
//! sorted; selection takes per-class quota (exactly 1 requested unless
//! `none`, exactly `decoy_groups` decoys) among FULL PURE bases;
//! `fill_class` stops after a whole batch once distinct bases reach
//! want+2 (first + wanted + overshoot). NO `absorb_refill_bin` — only
//! the ingress sweep can serve the timed call. FULL = contiguous
//! stride-`size` blocks from the first recorded offset with < `size`
//! bytes left in the segment (header geometry not hard-coded).
//!
//! Pre-timing validation (no allocator-under-test allocation): actual
//! wave-pointer membership; exact per-base dense/sparse occupancy
//! (injective stride); class disjointness; placement by fill order.
//! Violations fail BEFORE timing. TOUCHED = the OWNER writes one byte
//! into every freshly allocated fill block at EACH `GLOBAL.alloc` in
//! the fill (freed pages resident and dirty); UNTOUCHED = allocated
//! never written. Output: one headerless CSV line `segments,wave,
//! position,size,touched,longest_ns,p99_ns,p999_ns,cycle_ns,processed,
//! found,longest_index,longest_processed,longest_faults,total_empty_ns,
//! extra_reserved` — `longest_ns` INCLUDES the sweep call (sample 0);
//! `longest_index` is its ZERO-BASED index; `longest_processed` the
//! processed-counter delta of that call; `longest_faults` the
//! `t703_probe::page_faults` delta around it (Linux
//! `ru_minflt+ru_majflt`, Windows `PageFaultCount`; NOT RSS), read
//! OUTSIDE the timer around EVERY call; `total_empty_ns` sums call
//! durations until the cumulative `processed` reaches SEGMENTS (the
//! ACTUAL backlog exhaustion, measured not assumed; the loop extends
//! past 4096 up to a 4x cap, blank = not exhausted); `extra_reserved`
//! the `segments_reserved_total` delta from before the timed loop to
//! the EXHAUSTION point (not the end of the loop). The five
//! diagnostic fields print BLANK on non-oracle arms (never zero stubs).
//! The bounded oracle arm pins `processed` == 1 ALWAYS (exactly one
//! notified segment drained per allocation — asserted as
//! `p_delta <= 1` on EVERY timed call, tail calls included) and
//! `found` == 1 in the `first` position ONLY (`found` == 0 in `last`/`none`: the one
//! drained slot is a decoy there); the other oracle arms keep
//! `processed` == 1 first / SEGMENTS last+none, `found` == 1
//! first+last / 0 none. No `format!` or statistics in
//! timed regions. Measurement only.

use std::alloc::{GlobalAlloc, Layout, System};
use std::process::ExitCode;
use std::sync::mpsc::sync_channel;
use std::time::Instant;

// T704 per-call page-fault probe (OUTSIDE the timed window; see the
// module's own doc): Linux getrusage minor+major faults, Windows
// K32GetProcessMemoryInfo PageFaultCount; deltas around one call.
#[path = "t703_probe/mod.rs"]
mod t703_probe;

// T704 fill/grouping/selection helpers (see the file's own doc).
#[path = "t703_probe/sweep_fill.rs"]
mod sweep_fill;

// The two fill entry points `run` calls (each cfg-gated with its arm).
#[cfg(t703_mimalloc)]
use sweep_fill::fill_wave_mimalloc;
#[cfg(not(t703_mimalloc))]
use sweep_fill::sefer_fill_and_validate;

#[cfg(not(t703_mimalloc))]
#[global_allocator]
static GLOBAL: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
#[cfg(t703_mimalloc)]
#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

/// Segment base alignment (`segment_base_of_ptr`, sefer-platform).
const SEGMENT_BYTES: usize = 4 * 1024 * 1024;
/// Decoy class: a different small class than either requested size.
const DECOY_SIZE: usize = 256;
/// Timed owner allocations (sample 0 = the sweep call).
const TIMED_CALLS: usize = 4096;
/// Magazine refill depth of a class miss: `FREE_PARK_CAP[c] ==
/// clamp(REFILL_BYTE_BUDGET / block_size, 1, TCACHE_CAP)` (`state/
/// tcache.rs`): 16 in production, 64 in production-fast (`small-lane-
/// batch`: FREE_PARK_CAP 128/64 clamped by XFER_CAP = 64).
#[cfg(not(t703_mimalloc))]
#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
const REFILL_N: usize = 64;
#[cfg(not(t703_mimalloc))]
#[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
const REFILL_N: usize = 16;
/// Alignment of every workload layout.
const WORKLOAD_ALIGN: usize = 16;
/// Max sampled percentile (p99.9) in per-mille units (999 = 99.9%).
const P999_MILLI: u64 = 999;
/// P99 in per-mille units (990 = 99.0%).
const P99_MILLI: u64 = 990;
/// Task #704: whether THIS binary is the bounded-ingress-sweep arm
/// (`bounded-ingress-sweep` built in) — its first-call oracle pins
/// `processed` == 1 ALWAYS (the bounded sweep drains exactly one notified
/// segment per allocation whenever the cell is notified) and `found` == 1
/// in the `first` position ONLY (`found` == 0 in `last`/`none`: the one
/// drained slot is a decoy there); its backlog drains at most one notified
/// segment per timed call, asserted as `p_delta <= 1` on EVERY timed
/// call, tail calls included.
const BOUNDED: bool = cfg!(feature = "bounded-ingress-sweep");
/// Task #704: the timed loop extends past [`TIMED_CALLS`] up to this
/// cap until the notified backlog is ACTUALLY exhausted (cumulative
/// `processed` == SEGMENTS); the exhaustion cap is a hard stop, and a
/// backlog not exhausted by it reports `total_empty_ns` MISSING (blank).
const LOOP_CAP: usize = 4 * TIMED_CALLS;
/// Max distinct bases tracked globally (asserted, not grown).
#[cfg(not(t703_mimalloc))]
const MAX_BASES: usize = 128;
/// `sefer_oracle` arm ONLY; others print blank fields.
const ORACLE: bool = cfg!(all(
    not(t703_mimalloc),
    feature = "internals",
    feature = "bench-internals"
));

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

/// Fifth positional: the OWNER writes one byte into every wave block at each fill `GLOBAL.alloc`.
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

/// Fixed-capacity `usize` array backed by `std::alloc::System` (never
/// the allocator under test). `&mut`-only writes; NO `Sync`: the value
/// MOVES between threads — one owning thread at every instant, each
/// move the happens-before edge.
struct SystemArray {
    ptr: *mut usize,
    len: usize,
    filled: usize,
    layout: Layout,
}

// SAFETY: live System memory owned exclusively by this value until Drop;
// the value only MOVES between threads (channel send/recv, join return),
// never shared by reference across a boundary, so each move transfers
// exclusive ownership and provides the happens-before edge. No `Sync`.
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

    /// Append one slot (sequential-fill asserted; only store path).
    fn push(&mut self, value: usize) {
        assert!(self.filled < self.len, "SystemArray::push: over capacity");
        let index = self.filled;
        // SAFETY: index is bounds-checked above and the slot is inside the
        // live System allocation; ptr::write does not read the slot.
        unsafe { self.ptr.add(index).write(value) };
        self.filled = index + 1;
    }

    /// Read an initialized slot (only post-ownership-transfer).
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

/// Wave handoff owner → freer: SystemArray OWNERSHIP via `sync_channel(1)`.
struct WaveHandoff {
    req: SystemArray,
    decoy: SystemArray,
}

/// Owner/freer pipeline result: samples, cycle_ns, first-call observers
/// (processed, found), then task #704's longest-call tracking
/// (longest_index, longest_processed, longest_faults; the faults probe
/// is None on unsupported targets) and the two exhaustion fields
/// (total_empty_ns, extra_reserved; None = missing).
type RunOut = (
    SystemArray,
    u64,
    usize,
    bool,
    usize,
    u64,
    Option<u64>,
    Option<u64>,
    Option<u64>,
);

/// Observer snapshot; `None` without observers.
#[cfg(not(t703_mimalloc))]
fn sweep_counters() -> Option<(u64, u64)> {
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    {
        Some(GLOBAL.dbg_ingress_sweep_counters())
    }
    #[cfg(not(all(feature = "internals", feature = "bench-internals")))]
    {
        None
    }
}

#[cfg(t703_mimalloc)]
fn sweep_counters() -> Option<(u64, u64)> {
    None
}

/// Process-wide OS segment-reservation snapshot
/// (`AllocCore::segments_reserved_total`); `None` on the mimalloc arm.
#[cfg(not(t703_mimalloc))]
fn reserved_total() -> Option<u64> {
    Some(sefer_alloc_core::alloc_core::AllocCore::segments_reserved_total())
}

#[cfg(t703_mimalloc)]
fn reserved_total() -> Option<u64> {
    None
}

/// Wave pointer count bound for the freed groups.
fn wave_capacity(size: usize, groups: usize, sparse_per: usize, wave: Wave) -> usize {
    match wave {
        Wave::Dense => groups * (SEGMENT_BYTES / size + 2),
        Wave::Sparse => groups * sparse_per,
    }
}

/// Fill host capacity: `groups` full segments + first partial base +
/// overshoot/crossing bases + sync batch, in whole-batch units.
#[cfg(not(t703_mimalloc))]
fn fill_capacity(size: usize, groups: usize) -> usize {
    (groups + 3) * (SEGMENT_BYTES / size + 2) + 4 * REFILL_N
}

fn nearest_rank(sorted: &[usize], milli: u64) -> usize {
    let n = u64::try_from(sorted.len()).expect("sample count fits u64");
    let rank = n
        .checked_mul(milli)
        .expect("rank fits u64")
        .div_ceil(1000)
        .max(1);
    sorted[rank.min(n) as usize - 1]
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
    fn expected_processed(&self) -> usize {
        match self.position {
            Position::First => 1,
            Position::Last | Position::None => self.segments,
        }
    }

    fn expected_found(&self) -> bool {
        self.position != Position::None
    }
}

/// Fresh isolated owner: fill, validate, hand the wave to `main`, wait
/// for the release, time the calls. Senders drop on every exit path, so
/// `main`'s receives disconnect instead of hanging.
fn run(plan: &Plan) -> Result<RunOut, String> {
    let req_layout =
        Layout::from_size_align(plan.size, WORKLOAD_ALIGN).expect("run: invalid requested layout");
    let decoy_layout =
        Layout::from_size_align(DECOY_SIZE, WORKLOAD_ALIGN).expect("run: invalid decoy layout");
    let sparse_per = TIMED_CALLS.div_ceil(plan.segments);

    let (req_fill_groups, decoy_groups) = match plan.position {
        Position::None => (1usize, plan.segments),
        _ => (1usize, plan.segments - 1),
    };

    // Host buffers + channels created on `main` BEFORE the spawn.
    let req_wave =
        SystemArray::new(wave_capacity(plan.size, req_fill_groups, sparse_per, plan.wave).max(1));
    let decoy_wave =
        SystemArray::new(wave_capacity(DECOY_SIZE, decoy_groups, sparse_per, plan.wave).max(1));
    let samples = SystemArray::new(TIMED_CALLS);
    #[cfg(not(t703_mimalloc))]
    let req_records = SystemArray::new(fill_capacity(plan.size, req_fill_groups).max(2 * REFILL_N));
    #[cfg(not(t703_mimalloc))]
    let decoy_records = SystemArray::new(fill_capacity(DECOY_SIZE, decoy_groups).max(2 * REFILL_N));

    let (wave_tx, wave_rx) = sync_channel(1);
    let (release_tx, release_rx) = sync_channel(1);

    // SAFETY (free_wave): each block is a live owner allocation whose
    // ownership moved through the channel; freed exactly once. The
    // FREER never touches: TOUCHED writes happened at fill time, at
    // each `GLOBAL.alloc` in the owner (task #704).
    fn free_wave(wave: SystemArray, layout: Layout) {
        for i in 0..wave.filled {
            let p = wave.get(i) as *mut u8;
            // SAFETY: allocated with `layout`; ownership moved here via
            // the channel (happens-before edge).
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
            let (mut req_wave, mut decoy_wave, mut samples) = (req_wave, decoy_wave, samples);
            #[cfg(not(t703_mimalloc))]
            let (mut req_records, mut decoy_records) = (req_records, decoy_records);
            #[cfg(not(t703_mimalloc))]
            sefer_fill_and_validate(
                plan,
                sparse_per,
                &mut req_records,
                &mut decoy_records,
                &mut req_wave,
                &mut decoy_wave,
            )?;
            #[cfg(t703_mimalloc)]
            {
                // RP2 grouping fallback; no observers (fields print blank).
                if plan.position == Position::First {
                    fill_wave_mimalloc(
                        plan.size,
                        1,
                        1,
                        sparse_per,
                        plan.wave,
                        plan.touch,
                        &mut req_wave,
                    );
                }
                fill_wave_mimalloc(
                    DECOY_SIZE,
                    decoy_groups,
                    decoy_groups,
                    sparse_per,
                    plan.wave,
                    plan.touch,
                    &mut decoy_wave,
                );
                if plan.position != Position::First {
                    fill_wave_mimalloc(
                        plan.size,
                        1,
                        usize::from(plan.position != Position::None),
                        sparse_per,
                        plan.wave,
                        plan.touch,
                        &mut req_wave,
                    );
                }
            }
            assert!(req_wave.filled + decoy_wave.filled > 0, "run: empty wave");

            // Cycle starts before the handoff; the send does NOT block
            // (pre-created capacity-1 channel, freer already receiving).
            let cycle_start = Instant::now();
            // Wave ownership moves to `main` (SystemArray by value).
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

            let pre = sweep_counters();
            let reserved_before = if ORACLE { reserved_total() } else { None };
            let mut reserved_at_exhaustion: Option<u64> = None;
            let (mut violation, mut stored_processed, mut stored_found) = (None, 0usize, false);
            // Task #704: diagnostics counters and the page-fault probe
            // are read OUTSIDE the timed window around EVERY call. The
            // loop extends past TIMED_CALLS (up to LOOP_CAP) until the
            // notified backlog is actually exhausted (cumulative
            // processed == SEGMENTS); longest/p99 stay over the FIRST
            // TIMED_CALLS samples only.
            let (mut longest_ns, mut longest_index) = (0usize, 0usize);
            let mut longest_processed = 0u64;
            let mut longest_faults: Option<u64> = None;
            let mut cum_processed = 0u64;
            let mut total_empty_ns = 0u64;
            let mut exhausted = false;
            let mut last = pre;
            let mut call = 0usize;
            while call < LOOP_CAP {
                // Fault probe BEFORE the timer (see t703_probe's doc);
                // None on unsupported targets (longest_faults BLANK).
                let f0 = t703_probe::page_faults();
                let t0 = Instant::now();
                // SAFETY: nonzero layout; the block stays live for the
                // process lifetime (nothing is freed after the wave).
                let timed = unsafe { GLOBAL.alloc(req_layout) } as usize;
                let elapsed = usize::try_from(t0.elapsed().as_nanos()).expect("ns fits usize");
                // Fault probe AFTER the timer; the delta is per call.
                let f1 = t703_probe::page_faults();
                assert!(timed != 0, "run: timed allocation failed");
                // SAFETY: inside the live returned block.
                unsafe { (timed as *mut u8).write_volatile(1u8) };
                let cur = sweep_counters();
                let (p_delta, h_delta) = match (last, cur) {
                    (Some((pa, ph)), Some((pb, hh))) => {
                        (pb.saturating_sub(pa), hh.saturating_sub(ph))
                    }
                    _ => (0, 0),
                };
                last = cur;
                // Task #704: the bounded sweep drains at most ONE notified
                // segment per allocation. Asserted on EVERY call — tail
                // calls past TIMED_CALLS included: a larger delta means
                // the bounded sweep exceeded its per-call budget and the
                // arm's oracle is void.
                assert!(
                    !BOUNDED || !ORACLE || p_delta <= 1,
                    "bounded arm: processed delta {} > 1 on timed call {}",
                    p_delta,
                    call
                );
                if call < TIMED_CALLS {
                    samples.push(elapsed);
                    if elapsed > longest_ns {
                        longest_ns = elapsed;
                        longest_index = call;
                        longest_processed = p_delta;
                        longest_faults = match (f0, f1) {
                            (Some(a), Some(b)) => Some(b.saturating_sub(a)),
                            _ => None,
                        };
                    }
                }
                cum_processed += p_delta;
                if !exhausted {
                    total_empty_ns += elapsed as u64;
                    exhausted = cum_processed >= plan.segments as u64;
                    // Reservations are measured AT EXHAUSTION, not at the
                    // end of the loop: the delta covers exactly the calls
                    // that drained the notified backlog.
                    if exhausted {
                        reserved_at_exhaustion = reserved_total();
                    }
                }
                if call == 0 {
                    stored_processed = usize::try_from(p_delta).expect("delta fits usize");
                    stored_found = h_delta > 0;
                    if ORACLE {
                        let ok = if BOUNDED {
                            // First-only budget: exactly ONE notified slot
                            // is drained on the sweep call in every
                            // position; only `first` makes it a HIT.
                            stored_processed == 1
                                && stored_found == (plan.position == Position::First)
                        } else {
                            stored_processed == plan.expected_processed()
                                && stored_found == plan.expected_found()
                        };
                        if !ok {
                            violation = Some(format!(
                                "first timed call: sweep observers (processed={}, \
                                 found={}) do not match the scenario; the wave failed to \
                                 notify the owner, local capacity bypassed the sweep, or \
                                 the background maintenance worker consumed a publication \
                                 before the timed call",
                                stored_processed,
                                u8::from(stored_found)
                            ));
                        }
                    }
                }
                call += 1;
                if call >= TIMED_CALLS && (exhausted || !ORACLE) {
                    break;
                }
            }
            let extra_reserved = match (reserved_before, reserved_at_exhaustion) {
                (Some(b), Some(a)) => Some(a.saturating_sub(b)),
                _ => None,
            };
            let total_empty = if exhausted && ORACLE {
                Some(total_empty_ns)
            } else {
                None
            };
            let cycle_ns = u64::try_from(cycle_start.elapsed().as_nanos()).expect("cycle fits u64");
            #[cfg(not(t703_mimalloc))]
            drop((req_records, decoy_records));
            drop((wave_tx, release_rx));
            match violation {
                Some(msg) => Err(msg),
                None => Ok((
                    samples,
                    cycle_ns,
                    stored_processed,
                    stored_found,
                    longest_index,
                    longest_processed,
                    longest_faults,
                    total_empty,
                    extra_reserved,
                )),
            }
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

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let usage = "usage: t703_ingress <SEGMENTS 4|16|64> <WAVE dense|sparse> <POSITION first|last|none> <SIZE 64|1024> <TOUCH touched|untouched>";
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
        Ok(s) if matches!(s, 64 | 1024) => s,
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
        Ok((
            samples,
            cycle_ns,
            processed,
            found,
            longest_index,
            longest_processed,
            longest_faults,
            total_empty_ns,
            extra_reserved,
        )) => {
            report(
                &plan,
                samples,
                cycle_ns,
                processed,
                found,
                longest_index,
                longest_processed,
                longest_faults,
                total_empty_ns,
                extra_reserved,
            );
            ExitCode::SUCCESS
        }
        Err(msg) => {
            eprintln!("t703_ingress: {msg}");
            ExitCode::FAILURE
        }
    }
}

/// Emit the headerless CSV row (post-measurement only).
#[allow(clippy::too_many_arguments)]
fn report(
    plan: &Plan,
    samples: SystemArray,
    cycle_ns: u64,
    processed: usize,
    found: bool,
    longest_index: usize,
    longest_processed: u64,
    longest_faults: Option<u64>,
    total_empty_ns: Option<u64>,
    extra_reserved: Option<u64>,
) {
    let mut v: Vec<usize> = Vec::with_capacity(TIMED_CALLS);
    for i in 0..TIMED_CALLS {
        v.push(samples.get(i));
    }
    v.sort_unstable();
    let longest_ns = *v.last().expect("samples collected");
    let p99_ns = nearest_rank(&v, P99_MILLI);
    let p999_ns = nearest_rank(&v, P999_MILLI);
    // Diagnostic fields blank on non-oracle arms (never zero stubs);
    // longest_faults is probe-based and prints on EVERY arm (numeric on
    // Linux 64-bit / Windows, BLANK on unsupported targets).
    let longest_faults_field = longest_faults.map(|v| v.to_string()).unwrap_or_default();
    let blank = (
        String::new(),
        String::new(),
        String::new(),
        String::new(),
        String::new(),
    );
    let (processed_field, found_field, longest_processed_field, total_empty_field, extra_field) =
        if ORACLE {
            (
                processed.to_string(),
                u8::from(found).to_string(),
                longest_processed.to_string(),
                total_empty_ns.map(|v| v.to_string()).unwrap_or_default(),
                extra_reserved.map(|v| v.to_string()).unwrap_or_default(),
            )
        } else {
            blank
        };
    println!(
        "{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{}",
        plan.segments,
        plan.wave.name(),
        plan.position.name(),
        plan.size,
        plan.touch.name(),
        longest_ns,
        p99_ns,
        p999_ns,
        cycle_ns,
        processed_field,
        found_field,
        longest_index,
        longest_processed_field,
        longest_faults_field,
        total_empty_field,
        extra_field,
    );
}
