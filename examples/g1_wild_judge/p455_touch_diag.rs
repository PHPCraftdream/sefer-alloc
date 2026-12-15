//! P455 experiment 2: opt-in boundary-only process accounting.
//!
//! G1_TOUCH_DIAG=1 activates Linux getrusage snapshots for large_dense only.
//! No per-operation hooks or external tools are launched by the judge.

#[cfg(not(target_os = "linux"))]
use std::cell::Cell;
#[cfg(target_os = "linux")]
use std::cell::RefCell;

#[cfg(target_os = "linux")]
#[derive(Clone, Copy)]
struct Snapshot {
    minflt: u64,
    majflt: u64,
    utime_us: u64,
    stime_us: u64,
}

pub(crate) const COMPILED_IN: bool = option_env!("G1_TOUCH_DIAG").is_some();

#[cfg(target_os = "linux")]
const MAX_POINTS: usize = 14;
#[cfg(target_os = "linux")]
enum State {
    Dormant,
    RuntimeOff,
    Active {
        points: Vec<(&'static str, Snapshot)>,
        max_replacement: u32,
    },
    Finished,
}
#[cfg(target_os = "linux")]
thread_local! { static PHASES: RefCell<State> = const { RefCell::new(State::Dormant) }; }

#[cfg(not(target_os = "linux"))]
#[derive(Clone, Copy)]
enum State {
    Dormant,
    RuntimeOff,
    Finished,
}
#[cfg(not(target_os = "linux"))]
thread_local! { static PHASES: Cell<State> = const { Cell::new(State::Dormant) }; }

#[cfg(target_os = "linux")]
fn mark_runtime_off() {
    PHASES.with(|p| {
        let mut state = p.borrow_mut();
        if !matches!(&*state, State::Dormant) {
            fail("P455 diagnostic already active or already finished");
        }
        *state = State::RuntimeOff;
    });
}

#[cfg(not(target_os = "linux"))]
fn mark_runtime_off() {
    PHASES.with(|state| {
        if !matches!(state.get(), State::Dormant) {
            fail("P455 diagnostic already active or already finished");
        }
        state.set(State::RuntimeOff);
    });
}

pub(crate) fn is_active() -> bool {
    if !COMPILED_IN {
        return false;
    }
    #[cfg(target_os = "linux")]
    {
        PHASES.with(|p| matches!(&*p.borrow(), State::Active { .. }))
    }
    #[cfg(not(target_os = "linux"))]
    false
}

pub(crate) fn begin(scenario: &str, scale_arg: Option<&str>, scale: f64, p429_active: bool) {
    // A non-diagnostic build must not inspect the runtime environment or
    // initialize any per-thread diagnostic state.
    if !COMPILED_IN {
        return;
    }
    // Ordinary runs (runtime env absent) mark the state slot RuntimeOff
    // exactly once: no snapshot, no Vec allocation, no counter read.
    let Some(value) = std::env::var_os("G1_TOUCH_DIAG") else {
        mark_runtime_off();
        return;
    };
    if value.to_str() != Some("1") {
        fail("G1_TOUCH_DIAG must be exactly 1 when compiled in");
    }
    if scenario != "large_dense" {
        fail("G1_TOUCH_DIAG=1 is supported only for large_dense");
    }
    if scale_arg.is_some_and(|s| s != "1" && s != "2") || (scale != 1.0 && scale != 2.0) {
        fail("G1_TOUCH_DIAG supports only exact scales 1 and 2");
    }
    if p429_active {
        fail("P455 touch diagnostic conflicts with active P429 diagnostic");
    }
    if scenario == "large_dense"
        && (std::env::var_os("WJ_SPLIT").is_some() || std::env::var_os("WJ_PROF").is_some())
    {
        fail("G1_TOUCH_DIAG conflicts with WJ_SPLIT/WJ_PROF per-operation instrumentation");
    }
    // Read the P448 runtime variable raw (without calling P448 begin/active):
    // exact "1" is an active conflict, malformed present values fail closed
    // here just as P448's own begin would, absent/"0" are inert. This read
    // happens only when runtime G1_TOUCH_DIAG is exactly "1".
    match std::env::var_os("WJ_P448_NO_FLUSH_DIAG") {
        None => {}
        Some(raw) => match raw.to_str() {
            Some("0") => {}
            Some("1") => fail(
                "G1_TOUCH_DIAG conflicts with active P448 diagnostic (WJ_P448_NO_FLUSH_DIAG=1)",
            ),
            _ => fail(
                "WJ_P448_NO_FLUSH_DIAG is invalid (not absent/0/1) while G1_TOUCH_DIAG=1 — fail closed",
            ),
        },
    }
    #[cfg(target_os = "linux")]
    {
        PHASES.with(|p| {
            let mut state = p.borrow_mut();
            if !matches!(&*state, State::Dormant) {
                fail("P455 diagnostic already active or already finished");
            }
            *state = State::Active {
                points: Vec::with_capacity(MAX_POINTS),
                max_replacement: if scale == 1.0 { 5_000 } else { 10_000 },
            };
        });
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = (scenario, scale, scale_arg, p429_active);
        fail("enabled mode requires Linux");
    }
}

/// Capture a real large_dense phase boundary. The named boundary itself belongs
/// to the interval ending there; the sampler called after it belongs to the next.
pub(crate) fn boundary(name: &'static str) {
    if !is_active() {
        return;
    }
    #[cfg(target_os = "linux")]
    record(name);
    #[cfg(not(target_os = "linux"))]
    {
        let _ = name;
    }
}

#[cfg(target_os = "linux")]
fn record(name: &'static str) {
    PHASES.with(|p| {
        let mut state = p.borrow_mut();
        let State::Active {
            points,
            max_replacement,
        } = &mut *state
        else {
            fail("boundary without active P455 timer");
        };
        if points.len() >= MAX_POINTS {
            fail("P455 boundary capacity exhausted");
        }
        let valid = match points.last().map(|(last, _)| *last) {
            None => name == "timer_start",
            Some("timer_start") => name == "initial_wave_end",
            Some("initial_wave_end") => name == "replacement_1000_end",
            Some(last) if last.starts_with("replacement_") => {
                let n = last
                    .strip_prefix("replacement_")
                    .and_then(|s| s.strip_suffix("_end"))
                    .and_then(|s| s.parse::<u32>().ok())
                    .unwrap_or_else(|| fail("invalid P455 replacement boundary state"));
                let next = if n < *max_replacement {
                    match n + 1_000 {
                        1_000 => "replacement_1000_end",
                        2_000 => "replacement_2000_end",
                        3_000 => "replacement_3000_end",
                        4_000 => "replacement_4000_end",
                        5_000 => "replacement_5000_end",
                        6_000 => "replacement_6000_end",
                        7_000 => "replacement_7000_end",
                        8_000 => "replacement_8000_end",
                        9_000 => "replacement_9000_end",
                        10_000 => "replacement_10000_end",
                        _ => fail("invalid P455 replacement boundary sequence"),
                    }
                } else {
                    ""
                };
                name == next || (n == *max_replacement && name == "final_free_end")
            }
            Some("final_free_end") => false,
            _ => false,
        };
        if !valid {
            fail("missing, repeated, out-of-order, or unexpected P455 boundary");
        }
        points.push((name, read()));
    });
}

pub(crate) fn finish() -> String {
    if !COMPILED_IN {
        return String::new();
    }
    #[cfg(target_os = "linux")]
    {
        let points = PHASES.with(|p| {
            let mut state = p.borrow_mut();
            match core::mem::replace(&mut *state, State::Finished) {
                State::Active {
                    points,
                    max_replacement,
                } => {
                    // Points recorded before timer_end: timer_start,
                    // initial_wave_end, 5/10 replacement endpoints and
                    // final_free_end = 8/13; adding timer_end yields 8/13 intervals.
                    let expected = if max_replacement == 5_000 { 8 } else { 13 };
                    if points.len() != expected {
                        fail("P455 phase point count mismatch");
                    }
                    if points.last().map(|(name, _)| *name) != Some("final_free_end") {
                        fail("P455 phase boundary sequence incomplete");
                    }
                    Some(points)
                }
                State::RuntimeOff => return None,
                State::Dormant => fail("P455 finish called without begin"),
                State::Finished => fail("P455 finish called more than once"),
            }
        });
        let Some(mut points) = points else {
            return String::new();
        };
        points.push(("timer_end", read()));

        let delta = |a: u64, b: u64| {
            b.checked_sub(a)
                .unwrap_or_else(|| fail("counter regressed"))
        };
        let mut intervals = Vec::with_capacity(points.len().saturating_sub(1));
        for pair in points.windows(2) {
            let (start_name, a) = &pair[0];
            let (end_name, b) = &pair[1];
            intervals.push(format!("{{\"start_boundary\":\"{}\",\"end_boundary\":\"{}\",\"delta\":{{\"minflt\":{},\"majflt\":{},\"utime_us\":{},\"stime_us\":{}}}}}", start_name,end_name,delta(a.minflt,b.minflt),delta(a.majflt,b.majflt),delta(a.utime_us,b.utime_us),delta(a.stime_us,b.stime_us)));
        }
        format!(
            ",\"p455_phase_accounting\":{{\"scope\":\"whole_process_timer_window\",\"intervals\":[{}],\"sampler_rule\":\"boundary snapshot precedes sampler: sampler work belongs to the following interval; initial-wave sampler follows initial_wave_end; final readout is after timer_end and outside every phase\",\"range_attribution\":\"not_collected\"}}",
            intervals.join(",")
        )
    }
    #[cfg(not(target_os = "linux"))]
    {
        PHASES.with(|state| {
            let previous = state.replace(State::Finished);
            match previous {
                State::RuntimeOff => {}
                State::Dormant => fail("P455 finish called without begin"),
                State::Finished => fail("P455 finish called more than once"),
            }
        });
        String::new()
    }
}

#[cfg(target_os = "linux")]
#[repr(C)]
struct Timeval {
    sec: i64,
    usec: i64,
}
#[cfg(target_os = "linux")]
#[repr(C)]
struct RUsage {
    utime: Timeval,
    stime: Timeval,
    maxrss: i64,
    ixrss: i64,
    idrss: i64,
    isrss: i64,
    minflt: i64,
    majflt: i64,
    nswap: i64,
    inblock: i64,
    oublock: i64,
    msgsnd: i64,
    msgrcv: i64,
    nsignals: i64,
    nvcsw: i64,
    nivcsw: i64,
}
#[cfg(target_os = "linux")]
#[link(name = "c")]
unsafe extern "C" {
    fn getrusage(who: i32, usage: *mut RUsage) -> i32;
}
#[cfg(target_os = "linux")]
fn read() -> Snapshot {
    let mut raw = std::mem::MaybeUninit::<RUsage>::uninit();
    // SAFETY: successful Linux getrusage(RUSAGE_SELF) initializes the full struct.
    if unsafe { getrusage(0, raw.as_mut_ptr()) } != 0 {
        fail("getrusage(RUSAGE_SELF) failed");
    }
    // SAFETY: successful getrusage initialized the complete value.
    let r = unsafe { raw.assume_init() };
    fn n(x: i64) -> u64 {
        u64::try_from(x).unwrap_or_else(|_| fail("negative getrusage field"))
    }
    fn us(t: &Timeval) -> u64 {
        n(t.sec)
            .checked_mul(1_000_000)
            .and_then(|x| x.checked_add(n(t.usec)))
            .unwrap_or_else(|| fail("getrusage timeval overflow"))
    }
    Snapshot {
        minflt: n(r.minflt),
        majflt: n(r.majflt),
        utime_us: us(&r.utime),
        stime_us: us(&r.stime),
    }
}
fn fail(message: &str) -> ! {
    eprintln!("g1_wild_judge: P455 touch diagnostic: {message}");
    std::process::exit(2)
}
