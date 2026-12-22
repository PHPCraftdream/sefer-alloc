//! Task #389 phase diagnostic for the g1_wild_judge measurement code
//! (judge-only; no allocator source, docs, CI, tests or Cargo changes).
//!
//! Activation: BUILD-TIME only, exactly like the `WJ_THP` idiom — the const
//! `PHASE_DIAG: bool = option_env!("WJ_PHASE_DIAG").is_some()`. When the
//! binary is built without `WJ_PHASE_DIAG`, every hook call site in
//! `enabled.rs` / `scenarios.rs` is compile-time eliminated: clean builds
//! contain NO per-hook STATE reads, no locks and no allocations inside the
//! timers. (A scenario must also be one of `grow64`, `growmix`, `regrow`,
//! `wild`, `phase` for the diagnostic to be active.) When inactive this
//! module is a strict no-op: no
//! state, no lock, no read, no JSON — every pre-existing RESULT JSON stays
//! byte-identical (empty appended string), exactly like the P404
//! `tail_diag` approach.
//!
//! When active, the diagnostic appends ONE key `,"phase_deltas":{...}` to
//! the RESULT JSON. It measures cumulative process counters with Linux
//! `getrusage(RUSAGE_SELF)` (raw `extern "C"` FFI declaration, no `libc`
//! crate and no bench-internals dependency) and reports per-phase
//! boundary→boundary deltas of `minflt`, `majflt`, `utime_us`, `stime_us`.
//! timeval fields are `tv_sec` (i64) + `tv_usec` (i64) on Linux; each is
//! converted to microseconds with checked arithmetic (a negative value or
//! an overflow FAILS CLOSED — exit 2 — never saturates). Cumulative
//! counters are monotonic by kernel contract; a decreasing counter is a
//! read/regression error and fails closed (checked_sub, no silent
//! saturation).
//!
//! COST: NO zero-cost claim is made. The `getrusage` read is a syscall
//! through FFI (no userspace buffer allocation by the reader itself — the
//! `RUsage` struct lives on the stack), but it is NOT free, and the
//! counters it returns include faults/CPU time of everything that ran in
//! the window, including the diagnostic's own state bookkeeping at the
//! boundary. Reads happen ONLY at phase boundaries (no per-op hooks): the
//! baseline is taken once in `begin` immediately before the timer, and one
//! read per boundary mark afterwards. A run of this diagnostic performs
//! `1 + <number of phase boundaries>` `getrusage` calls total.
//!
//! Phase boundaries (real ones only, no invented phases):
//! - `grow64` — the two REAL boundaries of [`super::scenarios::grow_fixed`]:
//!   `post_last_allocation` (immediately after the last allocation of the
//!   fill loop, before the WJ_ORDER oracle check) and `post_last_free`
//!   (immediately after the last free of the teardown loop), plus the
//!   opt-in-only terminal `window_end` read taken immediately after the
//!   timer stop in enabled.rs (never inside the measured window). Timeline:
//!   baseline→post_last_allocation→post_last_free→window_end. Window 1 spans
//!   baseline→post_last_allocation (the whole fill), window 2 spans
//!   post_last_allocation→post_last_free (the whole teardown). The smoke
//!   requirement (nonzero sefer grow64 deltas) is satisfied by construction:
//!   the fill window covers the actual allocations, so `utime_us`/`minflt`
//!   deltas are nonzero on any real run.
//! - `growmix` — `fill_complete` (inside [`super::scenarios::grow_mix`],
//!   immediately after the fill loop reaches its target) and `free_complete`
//!   (inside [`super::scenarios::free_all`], immediately after the last
//!   free). The existing `shuffle` and the `free_all`-internal P316 sampler
//!   run INSIDE these windows and their work is included in the deltas;
//!   this is declared, not hidden.
//! - `regrow` — four REAL boundaries: `initial_fill` (first `grow_mix`),
//!   `partial_free` (after the even-index partial-free loop, marked by the
//!   scenario dispatch), `second_fill` (second `grow_mix`), `final_free`
//!   (the final `free_all`). The `p222 post-shrink` bookkeeping between
//!   `partial_free` and `second_fill` (when compiled in) falls inside the
//!   `second_fill` window and is part of its deltas.
//! - `wild` / `phase` — MIXED operation streams (interleaved
//!   alloc/free/realloc/burst), NOT fill-then-release. The `fill` and
//!   `release` interval values are therefore JSON `null` with explicit
//!   `reason` strings rather than invented phases. The REAL boundaries ARE
//!   recorded, named as mixed-operation intervals (never `fill`/`release`):
//!   at every existing 100k-op cadence point (`i % 100_000 == 0`, the same
//!   call site as the P316 sampler — for `phase` the size distribution
//!   genuinely changes there via `phase_size`; for `wild` it is the
//!   existing sample cadence) the interval
//!   `mixed_ops_{from}_{to}` is closed (the mark is taken BEFORE the
//!   sampler call, so the sampler's own work falls into the following
//!   interval — declared, not hidden). The op-0 boundary is not marked (the
//!   baseline in `begin` already precedes the timer and coincides with the
//!   stream start). The final real boundary is `final_free_all` (the
//!   end-of-run bulk teardown [`super::scenarios::free_all`], an actual
//!   scenario milestone), closing the last mixed interval; the opt-in-only
//!   terminal `window_end` read (immediately after the timer stop) closes
//!   the final interval for every active scenario.
//!
//! Output schema is IDENTICAL for every record on every platform/active
//! scenario: `{"label":..,"start":{...}|null,"end":{...}|null,
//! "deltas":{...}|null,"reason":null|"..."}` where the snapshot object is
//! `{"minflt":N,"majflt":N,"utime_us":N,"stime_us":N}` and the deltas
//! object has the same four keys. Measured records carry a null `reason`;
//! absent phases carry null `start`/`end`/`deltas` and a non-null `reason`.
//! The wrapper is `{"scenario":"<name>","phases":[...]}`.
//!
//! Non-Linux: NO reader exists and NO read happens; when the diagnostic is
//! explicitly enabled the appended JSON is `,"phase_deltas":null` (with a
//! `null`-only shape, no fabricated values); when disabled nothing is
//! appended at all.
//!
//! `grow1k` (task #555, P622 D0 slot) is measured on the SAME grow_fixed
//! boundaries as `grow64` (`post_last_allocation`, `post_last_free` plus
//! the terminal `window_end`): expected boundary count 3, exactly like
//! `grow64`. It is enabled ONLY in builds with the build-time flag
//! `WJ_P622_D0_DIAG` (it is NOT part of [`SCENARIOS`]); other builds are
//! unchanged. At every active Linux boundary `mark` also invokes the task
//! #555 P622 D0 hook (`super::p622_d0_diag::on_boundary`) AFTER its own
//! boundary read, so the p622 capture work falls into the following
//! measured interval.
//!
//! Failure policy (fail closed, mirroring P404 `tail_diag`): while ACTIVE
//! on Linux, any `getrusage` failure, a negative counter, a microseconds
//! conversion overflow, or a decreasing counter prints a diagnostic and
//! exits with code 2 BEFORE any RESULT JSON is produced. Inactive runs can
//! never fail (no code runs).

#![allow(dead_code, unused_variables)]

use std::sync::Mutex;
use std::sync::OnceLock;

/// Scenarios the diagnostic can be enabled for.
const SCENARIOS: [&str; 5] = ["grow64", "growmix", "regrow", "wild", "phase"];

/// Build-time D0 flag (`WJ_P622_D0_DIAG`): the only gate that enables the
/// `grow1k` scenario (not part of [`SCENARIOS`]) so older builds stay
/// byte-identical.
const P622_D0_DIAG: bool = option_env!("WJ_P622_D0_DIAG").is_some();

/// One cumulative `getrusage` snapshot (all values monotonic, u64).
#[derive(Clone, Copy)]
struct Snap {
    minflt: u64,
    majflt: u64,
    utime_us: u64,
    stime_us: u64,
}

/// One measured phase window: boundary→boundary, `start` = the previous
/// boundary's (or baseline) snapshot, `end` = this boundary's snapshot.
struct Record {
    label: String,
    start: Snap,
    end: Snap,
}

struct State {
    /// The active scenario (already validated by `enabled`).
    scenario: &'static str,
    /// Number of `grow_mix` fills completed so far (labels the fill
    /// boundaries: 1 = initial_fill, 2 = second_fill).
    fills: usize,
    /// Cumulative snapshot of the most recent boundary (chain anchor).
    prev: Snap,
    records: Vec<Record>,
}

static STATE: OnceLock<Mutex<Option<State>>> = OnceLock::new();

/// True when the diagnostic is active for this run: BUILD-TIME gate
/// (`WJ_PHASE_DIAG` present at build, `WJ_THP` idiom) AND scenario in
/// [`SCENARIOS`]. No runtime env read anywhere.
pub(crate) const PHASE_DIAG: bool = option_env!("WJ_PHASE_DIAG").is_some();

/// Scenario gate (build-time [`PHASE_DIAG`] plus the scenario list).
fn enabled(scenario: &str) -> bool {
    PHASE_DIAG && (SCENARIOS.contains(&scenario) || (P622_D0_DIAG && scenario == "grow1k"))
}

fn die(msg: &str) -> ! {
    eprintln!("g1_wild_judge: phase_diag error: {msg}");
    std::process::exit(2);
}

// ── Linux reader (cfg(target_os = "linux") only) ───────────────────────────

#[cfg(target_os = "linux")]
#[repr(C)]
struct Timeval {
    tv_sec: i64,
    tv_usec: i64,
}

/// `struct rusage` layout on Linux (fields after `ru_stime`/`ru_minflt`/
/// `ru_majflt` are declared so the struct size/offsets match the kernel
/// ABI; only the first two timevals and the two fault counters are read).
#[cfg(target_os = "linux")]
#[repr(C)]
struct RUsage {
    ru_utime: Timeval,
    ru_stime: Timeval,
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

#[cfg(target_os = "linux")]
extern "C" {
    fn getrusage(who: i32, usage: *mut RUsage) -> i32;
}

/// `RUSAGE_SELF` (Linux `sys/resource.h`).
#[cfg(target_os = "linux")]
const RUSAGE_SELF: i32 = 0;

/// Convert one timeval to total microseconds, failing closed on a negative
/// component or an overflow (never saturating).
#[cfg(target_os = "linux")]
fn timeval_us(sec: i64, usec: i64, what: &str) -> u64 {
    if sec < 0 || usec < 0 {
        die(&format!("negative {what} timeval ({sec}s {usec}us)"));
    }
    let total = (sec as i128) * 1_000_000 + usec as i128;
    u64::try_from(total).unwrap_or_else(|_| die(&format!("{what} timeval overflow ({total}us)")))
}

/// One cumulative `getrusage(RUSAGE_SELF)` read through raw FFI. No
/// allocation by the reader (stack struct only), but NOT zero-cost: it is a
/// real syscall inside the measured process, and no such claim is made.
#[cfg(target_os = "linux")]
fn snap_now() -> Snap {
    let mut ru = RUsage {
        ru_utime: Timeval {
            tv_sec: 0,
            tv_usec: 0,
        },
        ru_stime: Timeval {
            tv_sec: 0,
            tv_usec: 0,
        },
        ru_maxrss: 0,
        ru_ixrss: 0,
        ru_idrss: 0,
        ru_isrss: 0,
        ru_minflt: 0,
        ru_majflt: 0,
        ru_nswap: 0,
        ru_inblock: 0,
        ru_oublock: 0,
        ru_msgsnd: 0,
        ru_msgrcv: 0,
        ru_nsignals: 0,
        ru_nvcsw: 0,
        ru_nivcsw: 0,
    };
    let ret = unsafe {
        // SAFETY: `RUSAGE_SELF` is a valid `who` selector and `&mut ru` is a
        // fully initialized, valid pointer to the `repr(C)` `RUsage` above,
        // whose layout matches the Linux `struct rusage`; the kernel writes
        // through the pointer only for the duration of the call and no
        // pointer is retained by either side.
        getrusage(RUSAGE_SELF, &mut ru)
    };
    if ret != 0 {
        die("getrusage(RUSAGE_SELF) failed");
    }
    if ru.ru_minflt < 0 || ru.ru_majflt < 0 {
        die("negative fault counter from getrusage");
    }
    Snap {
        minflt: ru.ru_minflt as u64,
        majflt: ru.ru_majflt as u64,
        utime_us: timeval_us(ru.ru_utime.tv_sec, ru.ru_utime.tv_usec, "utime"),
        stime_us: timeval_us(ru.ru_stime.tv_sec, ru.ru_stime.tv_usec, "stime"),
    }
}

// ── Run hooks ──────────────────────────────────────────────────────────────

/// Baseline: called once per run BEFORE the timer (same point as the P404
/// `tail_diag::begin` call). Returns FALSE when the diagnostic is inactive
/// (strict no-op — no state, no lock, no read, and the `OnceLock` is never
/// initialized); TRUE after successful active initialization. On Linux the
/// baseline `getrusage` read is mandatory and fails closed; on non-Linux no
/// read happens at all (the appended JSON becomes `null`).
pub(crate) fn begin(scenario: &str) -> bool {
    if !enabled(scenario) {
        return false;
    }
    let sc: &'static str = if scenario == "grow1k" {
        "grow1k"
    } else {
        SCENARIOS
            .iter()
            .find(|s| **s == scenario)
            .copied()
            .unwrap_or_else(|| die("phase_diag scenario resolution failed"))
    };
    let mut g = match STATE.get_or_init(|| Mutex::new(None)).lock() {
        Ok(g) => g,
        Err(_) => die("state mutex poisoned at begin"),
    };
    // Publish the state first; on Linux the baseline read is the LAST
    // operation of begin, immediately before the timer.
    #[cfg(target_os = "linux")]
    {
        *g = Some(State {
            scenario: sc,
            fills: 0,
            prev: snap_now(),
            // grow64: 3 (post_last_allocation, post_last_free, window_end);
            // growmix: 3; regrow: 5; wild/phase at scale<=2: 19 mixed marks
            // + final_free_all + window_end = 21. 24 never reallocates in
            // the timed window.
            records: Vec::with_capacity(24),
        });
        true
    }
    #[cfg(not(target_os = "linux"))]
    {
        // No reader on this platform: no snapshot, no records, no reads —
        // finish_json appends `null` for this explicitly-enabled run.
        *g = Some(State {
            scenario: sc,
            fills: 0,
            prev: Snap {
                minflt: 0,
                majflt: 0,
                utime_us: 0,
                stime_us: 0,
            },
            records: Vec::with_capacity(24),
        });
        true
    }
}

/// Record one phase boundary: read the cumulative counters (Linux, active
/// only) and close the window since the previous boundary. No-op — no
/// state, no lock, NO READ — when the diagnostic is off (the `OnceLock` is
/// never initialized). Boundary marks are placed ONLY at real phase
/// boundaries; there are no per-op hooks. STRICT NO-OP when off: the
/// owned `String` is built ONLY after the state check, so diagnostic-OFF
/// runs allocate nothing here.
fn mark(label: &str) {
    let Some(slot) = STATE.get() else { return };
    let mut g = match slot.lock() {
        Ok(g) => g,
        // State exists only after `begin` (active): fail closed, never drop
        // a boundary silently.
        Err(_) => die("state mutex poisoned at a boundary mark"),
    };
    let Some(st) = g.as_mut() else {
        die("phase_diag state missing at a boundary mark")
    };
    #[cfg(target_os = "linux")]
    {
        let end = snap_now();
        st.records.push(Record {
            label: label.to_string(),
            start: st.prev,
            end,
        });
        st.prev = end;
        // Task #555 (P622 D0): the p622 boundary snapshot runs AFTER the
        // P389 boundary read (boundary-read first, then the p622 capture),
        // so the p622 work falls into the FOLLOWING measured interval —
        // declared, not hidden. Strict no-op unless p622_d0 is ACTIVE.
        super::p622_d0_diag::on_boundary(label);
    }
}

/// `grow64` (grow_fixed): immediately after the LAST allocation of the fill
/// loop.
pub(crate) fn mark_post_last_allocation() {
    mark("post_last_allocation");
}

/// `grow64` (grow_fixed): immediately after the LAST free of the teardown
/// loop.
pub(crate) fn mark_post_last_free() {
    mark("post_last_free");
}

/// `growmix`/`regrow` (grow_mix): immediately after a fill loop reaches its
/// target. Labelled by scenario + fill history: growmix's single fill is
/// `fill_complete`; regrow's first is `initial_fill`, second `second_fill`.
pub(crate) fn mark_fill_complete() {
    let Some(slot) = STATE.get() else { return };
    let mut g = match slot.lock() {
        Ok(g) => g,
        Err(_) => die("state mutex poisoned at a fill mark"),
    };
    let Some(st) = g.as_mut() else {
        die("phase_diag state missing at a fill mark")
    };
    st.fills += 1;
    let label = match (st.scenario, st.fills) {
        ("growmix", 1) => "fill_complete",
        (_, 1) => "initial_fill",
        (_, 2) => "second_fill",
        (_, n) => die(&format!("unexpected fill count {n} for phase_diag")),
    };
    drop(g);
    mark(label);
}

/// `growmix`/`regrow`/`wild`/`phase` (free_all): immediately after the LAST
/// free of the teardown. Labelled by scenario: `free_complete` (growmix),
/// `final_free` (regrow), `final_free_all` (wild/phase mixed stream
/// teardown).
pub(crate) fn mark_free_complete() {
    let Some(slot) = STATE.get() else { return };
    let mut g = match slot.lock() {
        Ok(g) => g,
        Err(_) => die("state mutex poisoned at a teardown mark"),
    };
    let Some(st) = g.as_mut() else {
        die("phase_diag state missing at a teardown mark")
    };
    let label = match st.scenario {
        "growmix" => "free_complete",
        "regrow" => "final_free",
        _ => "final_free_all",
    };
    drop(g);
    mark(label);
}

/// `regrow` (scenario dispatch): immediately after the partial-free loop
/// (even-index blocks freed, keepers retained).
pub(crate) fn mark_partial_free() {
    mark("partial_free");
}

/// `wild`/`phase` (the existing every-100k-op sampler cadence): close the
/// mixed-operation interval `[from_ops, to_ops]`. These are REAL scenario
/// boundaries — for `phase` the size distribution (`phase_size`) changes at
/// each 100k-op boundary; for `wild` the 100k cadence is the existing
/// sample cadence — and they are labelled as MIXED-operation intervals,
/// never `fill`/`release` (allocations and frees stay interleaved inside
/// every one of them). The mark is placed at the exact 100k-op boundary,
/// BEFORE the existing P316 sampler call, so the sampler's own work falls
/// into the FOLLOWING interval (declared, not hidden).
pub(crate) fn mark_mixed_ops(from_ops: usize, to_ops: usize) {
    // Guard BEFORE the label `format!`: when the diagnostic is off the
    // `OnceLock` is uninitialized, so this is a strict no-op with ZERO
    // allocation (no String is ever built) on diagnostic-OFF runs.
    if STATE.get().is_none() {
        return;
    }
    mark(&format!("mixed_ops_{from_ops}_{to_ops}"));
}

/// Window-end boundary: called ONCE per active run, immediately after the
/// timer stop (`wall_ns`) in enabled.rs — opt-in mode only, so the read
/// never enters `ns_per_op`. Closes the final interval from the last
/// scenario boundary to the actual end of the measured window (labelled
/// `window_end` for every active scenario).
pub(crate) fn mark_window_end() {
    mark("window_end");
}

// ── JSON ───────────────────────────────────────────────────────────────────

/// JSON for one snapshot object (fixed key order).
#[cfg(target_os = "linux")]
fn snap_json(s: &Snap) -> String {
    format!(
        "{{\"minflt\":{},\"majflt\":{},\"utime_us\":{},\"stime_us\":{}}}",
        s.minflt, s.majflt, s.utime_us, s.stime_us
    )
}

/// JSON for one measured record. The per-field deltas are checked
/// differences of the cumulative counters between the two boundaries; a
/// decreasing counter fails closed BEFORE any JSON is produced.
#[cfg(target_os = "linux")]
fn record_json(rec: &Record) -> String {
    let d = |a: u64, b: u64, what: &str| {
        a.checked_sub(b).unwrap_or_else(|| {
            die(&format!(
                "counter {what} decreased across phase '{}' ({} < {})",
                rec.label, a, b
            ))
        })
    };
    format!(
        "{{\"label\":\"{}\",\"start\":{},\"end\":{},\"deltas\":{{\"minflt\":{},\"majflt\":{},\"utime_us\":{},\"stime_us\":{}}},\"reason\":null}}",
        rec.label,
        snap_json(&rec.start),
        snap_json(&rec.end),
        d(rec.end.minflt, rec.start.minflt, "minflt"),
        d(rec.end.majflt, rec.start.majflt, "majflt"),
        d(rec.end.utime_us, rec.start.utime_us, "utime_us"),
        d(rec.end.stime_us, rec.start.stime_us, "stime_us"),
    )
}

/// JSON for one ABSENT phase: null interval values plus an explicit,
/// scenario-specific reason (never an invented measurement).
#[cfg(target_os = "linux")]
fn absent_json(label: &str, reason: &str) -> String {
    format!(
        "{{\"label\":\"{label}\",\"start\":null,\"end\":null,\"deltas\":null,\"reason\":\"{reason}\"}}"
    )
}

/// End of run, before the RESULT JSON. Empty string when the diagnostic is
/// off — the `OnceLock` is not even initialized, so this is a true no-op
/// and the pre-existing JSON stays byte-identical.
pub(crate) fn finish_json(active: bool) -> String {
    if !active {
        return String::new();
    }
    let Some(slot) = STATE.get() else {
        // begin() returned true, so the state must exist; a missing state
        // would silently drop the mandatory field — fail closed.
        die("phase_diag state missing at finish")
    };
    let mut g = match slot.lock() {
        Ok(g) => g,
        Err(_) => die("state mutex poisoned at finish"),
    };
    let Some(st) = g.take() else {
        die("phase_diag state lost at finish")
    };
    #[cfg(not(target_os = "linux"))]
    {
        // No reader on this platform and NO reads ever ran; the
        // explicitly-enabled diagnostic reports null rather than fabricating
        // values.
        let _ = st;
        ",\"phase_deltas\":null".to_string()
    }
    #[cfg(target_os = "linux")]
    {
        let mut phases = String::from("[");
        let push = |phases: &mut String, first: &mut bool, item: String| {
            if !*first {
                phases.push(',');
            }
            *first = false;
            phases.push_str(&item);
        };
        let mut first = true;
        match st.scenario {
            // Mixed operation streams: fill/release intervals DO NOT exist
            // as contiguous phases — report them as null with explicit
            // reasons; the only measured boundary is the real end-of-run
            // teardown (final_free_all), whose window spans the whole mixed
            // stream from the baseline (the null intervals do not advance
            // the boundary chain).
            "wild" | "phase" => {
                push(
                    &mut phases,
                    &mut first,
                    absent_json(
                        "fill",
                        "mixed operation stream: allocations, frees, reallocs and bursts are \
                         interleaved; no contiguous fill phase exists to bound an interval",
                    ),
                );
                push(
                    &mut phases,
                    &mut first,
                    absent_json(
                        "release",
                        "mixed operation stream: frees are interleaved with allocations; no \
                         contiguous release phase exists to bound an interval",
                    ),
                );
            }
            _ => {}
        }
        // Labels are stamped at mark time; no renaming here.
        for rec in &st.records {
            push(&mut phases, &mut first, record_json(rec));
        }
        phases.push(']');
        // Completeness: every active scenario must have produced at least
        // one real boundary PLUS the terminal `window_end` record (grow64:
        // 3, growmix: 3, regrow: 5, wild/phase: teardown + window_end).
        // A truncated sequence fails closed.
        let expected = match st.scenario {
            "grow64" | "grow1k" => 3,
            "growmix" => 3,
            "regrow" => 5,
            _ => 2,
        };
        if st.records.len() < expected {
            die(&format!(
                "expected >= {expected} phase boundaries for {}, got {}",
                st.scenario,
                st.records.len()
            ));
        }
        format!(
            ",\"phase_deltas\":{{\"scenario\":\"{}\",\"phases\":{phases}}}",
            st.scenario
        )
    }
}
