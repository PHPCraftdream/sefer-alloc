//! Task #555 (P622) D0 per-phase capture for the g1_wild_judge measurement
//! code (judge-only; no allocator source besides the one gated `dbg_*`
//! forwarder, no docs, CI, tests or Cargo changes).
//!
//! SCOPE: process-wide phase-boundary deltas and snapshots. Three source
//! families, each declared explicitly:
//! 1. carve-conditional diagnostics — the process-wide
//!    `SeferAlloc::dbg_carve_cond_counters()` six-tuple and the 3x66
//!    row-major streak histogram `dbg_carve_cond_hist_snapshot()` (rows:
//!    0 REUSE / 1 ALL-CARVE / 2 UNCLASSIFIED; columns = pre-refill streak
//!    capped at 65), available only under
//!    `carve-first` + `bench-internals` (`carve_cond_available`). Baseline
//!    values are ABSOLUTE; per-phase values are CHECKED deltas against the
//!    previous boundary snapshot.
//! 2. `/proc/self/smaps_rollup` — absolute `Rss` and `AnonHugePages`
//!    snapshots (bytes) at the baseline and at every boundary (Linux only;
//!    `std::fs`, no new dependency).
//! 3. segment census — `HeapCore::dbg_segment_state_reconciliation()`
//!    through `SeferAlloc::dbg_current_segment_state_reconciliation()` on
//!    the run's own arm allocator (feature-gated:
//!    `alloc-core` + `alloc-decommit` + `bench-internals` +
//!    `internals`). Absolute snapshots; `None` off a bound heap is normal
//!    only at the baseline (before the first allocation) and FAILS CLOSED
//!    at any boundary.
//!
//! Plus the R26-4 conflict counters: the registry
//! `sefer_alloc::registry::config_conflicts_total()` (gate
//! `internals` + `bench-internals` + `alloc-decommit`) and
//! `SeferAlloc::dbg_carve_first_counters().5` (gate `carve-first` +
//! `bench-internals`); pre snapshot in `begin`, post in `finish_json`,
//! checked delta, decrease dies.
//!
//! Activation: BUILD-TIME only. D0 capture requires the new build-time flag
//! `WJ_P622_D0_DIAG` AND `WJ_PHASE_DIAG` AND
//! `cfg!(all(feature="internals", feature="bench-internals"))`. Without
//! `WJ_P622_D0_DIAG` every hook is a strict no-op (empty JSON fragment, no
//! reads, no state) so builds made with `WJ_PHASE_DIAG` alone keep
//! byte-identical output. Under the flag, the arm must be one of the D0 arms
//! (`sefer`, `sefer_carve0`, `sefer_carve1`, `sefer_carve_cond`); anything
//! else fails closed in `begin`. If `WJ_P622_D0_DIAG` is set but the capture
//! is inactive (missing `WJ_PHASE_DIAG` or the feature gate), `begin` also
//! fails closed. `begin` additionally requires
//! `phase_diag::PHASE_DIAG`-style activity at the call site. When
//! `!ACTIVE` every hook is a strict no-op: no state, no lock, no read, no
//! JSON.
//!
//! FAIL-CLOSED POLICY (mirroring `phase_diag` / `tail_diag`): while active
//! on Linux, any Linux read/parse failure, a missing smaps field, a
//! missing or decreasing counter/histogram snapshot, a missing census at a
//! boundary, a usize→u64 conversion failure, a missing state at
//! `finish_json`, or a truncated phase list prints a diagnostic and exits
//! with code 2 BEFORE any JSON is produced. Nothing is ever fabricated:
//! unavailable sources are JSON `null` (with `*_available: false`), never
//! zeros. Non-Linux: no reader exists, no read ever runs, and
//! `finish_json` appends `,"p622_d0":null` (the `phase_diag` discipline).
//!
//! The judge key is `,"p622_d0":{...}` (leading comma), emitted by
//! `record_tail::print_record` immediately after `phase_deltas` — only
//! when `ACTIVE` and phase_diag is active for the scenario; the string is
//! empty otherwise and existing output stays byte-identical.

#![allow(dead_code, unused_variables)]

use super::arm::Arm;
use std::sync::{Mutex, OnceLock};

/// BUILD-TIME activation gate: the `WJ_PHASE_DIAG` idiom plus the
/// internals/bench-internals diagnostic feature set. When false every hook
/// compiles down to nothing.
pub(super) const ACTIVE: bool = option_env!("WJ_P622_D0_DIAG").is_some()
    && option_env!("WJ_PHASE_DIAG").is_some()
    && cfg!(all(feature = "internals", feature = "bench-internals"));

/// Build-time request flag alone (the D0 slot workflow sets it); used only
/// for the fail-closed diagnostics in `begin` when the full activation gate
/// is false.
pub(super) const D0_REQUESTED: bool = option_env!("WJ_P622_D0_DIAG").is_some();

/// True exactly for the D0-covered arms (`sefer`, `sefer_carve0`,
/// `sefer_carve1`, `sefer_carve_cond`). All four variants exist in every
/// build (no cfg-folding needed, matching the `Arm` enum definition).
fn is_d0_arm(arm: Arm) -> bool {
    matches!(
        arm,
        Arm::Sefer | Arm::SeferCarve0 | Arm::SeferCarve1 | Arm::SeferCarveCond
    )
}

/// Build-time availability of the carve-conditional counter/histogram APIs.
const CARVE_COND_AVAILABLE: bool = cfg!(all(feature = "carve-first", feature = "bench-internals"));

/// Build-time availability of the segment-census API.
const CENSUS_AVAILABLE: bool = cfg!(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "internals"
));

fn die(msg: &str) -> ! {
    eprintln!("g1_wild_judge: p622_d0 error: {msg}");
    std::process::exit(2);
}

// ── Snapshots ──────────────────────────────────────────────────────────────

/// One carve-conditional process-wide snapshot (six counters plus the full
/// 3x66 row-major histogram). Only ever POPULATED under
/// `carve-first` + `bench-internals` (the reader is cfg-gated); defined
/// unconditionally so the state shapes compile on every platform.
#[derive(Clone)]
struct CarveSnap {
    eligible_misses: u64,
    all_carve_refills: u64,
    reuse_refills: u64,
    streak_resets: u64,
    would_accept: u64,
    would_reject: u64,
    hist: [u64; 198],
}

/// One smaps_rollup snapshot (absolute bytes). Only ever POPULATED on
/// Linux (the rollup reader is cfg-gated); defined unconditionally so the
/// state shapes compile on every platform.
#[derive(Clone, Copy)]
struct SmapsSnap {
    rss_bytes: u64,
    anon_huge_bytes: u64,
}

/// Everything captured at one boundary. Every field is `None` exactly when
/// its source is unavailable in this build (`null` in the JSON — never a
/// fabricated zero).
#[derive(Clone)]
struct Snap {
    smaps: Option<SmapsSnap>,
    census: Option<String>,
    registry_conflicts: Option<u64>,
    carve_first_conflicts: Option<u64>,
    carve: Option<CarveSnap>,
}

impl Snap {
    fn empty() -> Self {
        Self {
            smaps: None,
            census: None,
            registry_conflicts: None,
            carve_first_conflicts: None,
            carve: None,
        }
    }
}

/// One measured phase record (label + boundary data; the carve deltas are
/// already computed and rendered at mark time so `finish_json` stays pure).
struct Phase {
    label: String,
    carve_delta_json: Option<String>,
    smaps: Option<SmapsSnap>,
    census: Option<String>,
}

struct State {
    scenario: &'static str,
    /// The run's arm (recorded at `begin`); the boundary and finish
    /// snapshots reuse it (the call sites carry no arm argument).
    arm: Arm,
    /// Rolling PREVIOUS-boundary snapshot (the delta chain anchor); updated
    /// at every phase boundary. NOT the baseline.
    prev: Snap,
    /// The BASELINE snapshot taken once in `begin` (never overwritten) —
    /// the source of `finish_json`'s `baseline` object.
    baseline: Snap,
    phases: Vec<Phase>,
    registry_conflicts_pre: Option<u64>,
    carve_first_conflicts_pre: Option<u64>,
}

static STATE: OnceLock<Mutex<Option<State>>> = OnceLock::new();

// ── Source readers ─────────────────────────────────────────────────────────

/// One carve-conditional snapshot (process-wide, Relaxed diagnostics).
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
fn carve_snap_now() -> CarveSnap {
    let (
        eligible_misses,
        all_carve_refills,
        reuse_refills,
        streak_resets,
        would_accept,
        would_reject,
    ) = sefer_alloc::SeferAlloc::dbg_carve_cond_counters();
    CarveSnap {
        eligible_misses,
        all_carve_refills,
        reuse_refills,
        streak_resets,
        would_accept,
        would_reject,
        hist: sefer_alloc::SeferAlloc::dbg_carve_cond_hist_snapshot(),
    }
}

/// Checked per-cell/counter deltas between two snapshots; ANY decrease (any
/// of the six counters or any of the 198 hist cells) fails closed BEFORE
/// any JSON is produced.
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
fn carve_delta(cur: &CarveSnap, prev: &CarveSnap, label: &str) -> String {
    let cell = |a: u64, b: u64, what: &str| {
        a.checked_sub(b).unwrap_or_else(|| {
            die(&format!(
                "carve_cond {what} decreased at boundary '{label}' ({a} < {b})"
            ))
        })
    };
    let mut hist = String::with_capacity(198 * 4);
    for (i, (a, b)) in cur.hist.iter().zip(prev.hist.iter()).enumerate() {
        if i > 0 {
            hist.push(',');
        }
        hist.push_str(&cell(*a, *b, &format!("hist[{i}]")).to_string());
    }
    if cur.hist.len() != prev.hist.len() {
        die("carve_cond hist row count changed");
    }
    format!(
        "{{\"eligible_misses\":{},\"all_carve_refills\":{},\"reuse_refills\":{},\
         \"streak_resets\":{},\"would_accept\":{},\"would_reject\":{},\
         \"hist_rows\":3,\"hist_cols\":66,\"hist\":[{hist}]}}",
        cell(cur.eligible_misses, prev.eligible_misses, "eligible_misses"),
        cell(
            cur.all_carve_refills,
            prev.all_carve_refills,
            "all_carve_refills"
        ),
        cell(cur.reuse_refills, prev.reuse_refills, "reuse_refills"),
        cell(cur.streak_resets, prev.streak_resets, "streak_resets"),
        cell(cur.would_accept, prev.would_accept, "would_accept"),
        cell(cur.would_reject, prev.would_reject, "would_reject"),
    )
}

/// Absolute carve-conditional snapshot rendered as the judge `<C>` shape
/// (baseline; no delta).
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
fn carve_abs_json(c: &CarveSnap) -> String {
    let cells = c
        .hist
        .iter()
        .map(u64::to_string)
        .collect::<Vec<_>>()
        .join(",");
    format!(
        "{{\"eligible_misses\":{},\"all_carve_refills\":{},\"reuse_refills\":{},\
         \"streak_resets\":{},\"would_accept\":{},\"would_reject\":{},\
         \"hist_rows\":3,\"hist_cols\":66,\"hist\":[{cells}]}}",
        c.eligible_misses,
        c.all_carve_refills,
        c.reuse_refills,
        c.streak_resets,
        c.would_accept,
        c.would_reject,
    )
}

/// One `/proc/self/smaps_rollup` read: absolute `Rss` and `AnonHugePages`
/// in bytes (kB fields * 1024, checked). A read failure, an unparseable
/// line or a missing field FAILS CLOSED (exit 2) — never a fabricated 0.
#[cfg(target_os = "linux")]
fn smaps_rollup_now() -> SmapsSnap {
    let text = std::fs::read_to_string("/proc/self/smaps_rollup")
        .unwrap_or_else(|e| die(&format!("smaps_rollup read failed: {e}")));
    let mut rss_kib: Option<u64> = None;
    let mut anon_huge_kib: Option<u64> = None;
    for line in text.lines() {
        // Only the aggregate field lines matter (`Rss:  ... kB`,
        // `AnonHugePages:  ... kB`); every other line — including the
        // leading VMA header (address range / perms / dev offsets) — is
        // ignored, exactly like the `metrics.rs` `starts_with` reader.
        if !line.starts_with("Rss:") && !line.starts_with("AnonHugePages:") {
            continue;
        }
        let Some((key, val)) = line.split_once(':') else {
            continue;
        };
        let Some(kib) = val
            .split_whitespace()
            .next()
            .and_then(|tok| tok.parse::<u64>().ok())
        else {
            die(&format!("smaps_rollup unparseable field '{key}'"));
        };
        if key == "Rss" {
            rss_kib = Some(kib);
        } else if key == "AnonHugePages" {
            anon_huge_kib = Some(kib);
        }
        if rss_kib.is_some() && anon_huge_kib.is_some() {
            break;
        }
    }
    let to_bytes = |kib: Option<u64>, what: &str| {
        kib.unwrap_or_else(|| die(&format!("smaps_rollup missing field '{what}'")))
            .checked_mul(1024)
            .unwrap_or_else(|| die(&format!("smaps_rollup {what} byte conversion overflow")))
    };
    SmapsSnap {
        rss_bytes: to_bytes(rss_kib, "Rss"),
        anon_huge_bytes: to_bytes(anon_huge_kib, "AnonHugePages"),
    }
}

/// The run's own arm allocator (`None` for arms with no D0-covered
/// allocator — their census is JSON `null`, never fabricated).
#[cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "internals"
))]
fn allocator_for_arm(arm: Arm) -> Option<&'static sefer_alloc::SeferAlloc> {
    match arm {
        Arm::Sefer => Some(&super::SEFER),
        #[cfg(feature = "carve-first")]
        Arm::SeferCarve0 => Some(&super::arm::SEFER_CARVE0),
        #[cfg(feature = "carve-first")]
        Arm::SeferCarve1 => Some(&super::arm::SEFER_CARVE1),
        #[cfg(feature = "carve-first")]
        Arm::SeferCarveCond => Some(&super::arm::SEFER_CARVE_COND),
        _ => None,
    }
}

/// One segment-census snapshot rendered as the judge `<CENSUS>` shape
/// (absolute). Every `usize` field converts with `u64::try_from` (fail
/// closed, no lossy `as`). `None` = no bound heap on this thread (normal
/// at the baseline before the first allocation; fail-closed at boundaries).
#[cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "internals"
))]
fn census_now(arm: Arm) -> Option<String> {
    let alloc = allocator_for_arm(arm)?;
    alloc
        .dbg_current_segment_state_reconciliation()
        .map(|rec| census_json(&rec))
}

/// Pure renderer for one census snapshot.
#[cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "bench-internals",
    feature = "internals"
))]
fn census_json(rec: &sefer_alloc::alloc_core::SegmentStateReconciliation) -> String {
    let acct = |name: &str, a: &sefer_alloc::alloc_core::SegmentStateAccount| {
        let count = u64::try_from(a.count)
            .unwrap_or_else(|_| die(&format!("census {name}.count usize overflow")));
        format!(
            "\"count\":{count},\"committed_bytes\":{},\"reserved_bytes\":{}",
            a.committed_bytes, a.reserved_bytes
        )
    };
    let a = |name: &str, a: &sefer_alloc::alloc_core::SegmentStateAccount| {
        format!("{{{}}}", acct(name, a))
    };
    let unknown_count = u64::try_from(rec.unknown_count)
        .unwrap_or_else(|_| die("census unknown_count usize overflow"));
    let table_high_water = u64::try_from(rec.table_high_water)
        .unwrap_or_else(|_| die("census table_high_water usize overflow"));
    let table_recycled_null_slots = u64::try_from(rec.table_recycled_null_slots)
        .unwrap_or_else(|_| die("census table_recycled_null_slots usize overflow"));
    format!(
        "{{\"primordial\":{},\"small_pooled\":{},\"small_active\":{},\
         \"small_empty_orphan\":{},\"small_decommitted_retained\":{},\
         \"large_active\":{},\"large_cached\":{},\"total\":{},\
         \"unknown_count\":{unknown_count},\"table_high_water\":{table_high_water},\
         \"table_recycled_null_slots\":{table_recycled_null_slots}}}",
        a("primordial", &rec.primordial),
        a("small_pooled", &rec.small_pooled),
        a("small_active", &rec.small_active),
        a("small_empty_orphan", &rec.small_empty_orphan),
        a(
            "small_decommitted_retained",
            &rec.small_decommitted_retained
        ),
        a("large_active", &rec.large_active),
        a("large_cached", &rec.large_cached),
        a("total", &rec.total),
    )
}

/// Registry conflict counter snapshot (R26-4).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]
fn registry_conflicts_now() -> u64 {
    sefer_alloc::registry::config_conflicts_total()
}

/// Carve-first config-conflict counter snapshot (index 5 of
/// `dbg_carve_first_counters`).
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
fn carve_first_conflicts_now() -> u64 {
    let (_, _, _, _, _, conflicts) = sefer_alloc::SeferAlloc::dbg_carve_first_counters();
    conflicts
}

/// The full boundary snapshot. Linux: with the smaps_rollup read;
/// non-Linux: no reader exists, `smaps` stays `None`. Each optional source
/// is present exactly when its build gate is (cfg-folded; never fabricated).
fn snapshot_now(arm: Arm) -> Snap {
    #[cfg(target_os = "linux")]
    let smaps = Some(smaps_rollup_now());
    #[cfg(not(target_os = "linux"))]
    let smaps = None;
    Snap {
        smaps,
        census: {
            #[cfg(all(
                feature = "alloc-core",
                feature = "alloc-decommit",
                feature = "bench-internals",
                feature = "internals"
            ))]
            {
                census_now(arm)
            }
            #[cfg(not(all(
                feature = "alloc-core",
                feature = "alloc-decommit",
                feature = "bench-internals",
                feature = "internals"
            )))]
            {
                let _ = arm;
                None
            }
        },
        registry_conflicts: {
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit"
            ))]
            {
                Some(registry_conflicts_now())
            }
            #[cfg(not(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit"
            )))]
            {
                None
            }
        },
        carve_first_conflicts: {
            #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
            {
                Some(carve_first_conflicts_now())
            }
            #[cfg(not(all(feature = "carve-first", feature = "bench-internals")))]
            {
                None
            }
        },
        carve: {
            #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
            {
                Some(carve_snap_now())
            }
            #[cfg(not(all(feature = "carve-first", feature = "bench-internals")))]
            {
                None
            }
        },
    }
}

// ── JSON helpers (pure) ────────────────────────────────────────────────────

#[cfg(target_os = "linux")]
fn smaps_json(s: &SmapsSnap) -> String {
    format!(
        "{{\"rss_bytes\":{},\"anon_huge_bytes\":{}}}",
        s.rss_bytes, s.anon_huge_bytes
    )
}

/// The `r26_4` object: pre/post/delta per conflict counter; every triple is
/// `null,null,null` when its source is unavailable in this build.
fn conflicts_json(name: &str, pre: &Option<u64>, post: &Option<u64>) -> String {
    match (pre, post) {
        (Some(p), Some(q)) => {
            let delta = q.checked_sub(*p).unwrap_or_else(|| {
                die(&format!(
                    "p622_d0 {name} counter decreased ({q} < {p}) at finish"
                ))
            });
            format!("\"{name}_pre\":{p},\"{name}_post\":{q},\"{name}_delta\":{delta}")
        }
        _ => format!("\"{name}_pre\":null,\"{name}_post\":null,\"{name}_delta\":null"),
    }
}

// ── Run hooks ──────────────────────────────────────────────────────────────

const SCENARIOS: [&str; 6] = ["grow64", "growmix", "regrow", "wild", "phase", "grow1k"];

/// Baseline: called by `pre_timer_diag::begin` immediately before the timer
/// (after `phase_diag::begin`, so the P389 boundary read precedes the P622
/// snapshot — the P622 work falls into the following measured interval).
/// Strict no-op when `!ACTIVE`. Validates the scenario (fail closed), takes
/// the Linux baseline snapshots and installs the state; on non-Linux
/// installs an empty state (`finish_json` then appends `null`).
pub(super) fn begin(scenario: &str, arm: Arm) {
    if !ACTIVE {
        if D0_REQUESTED {
            die("WJ_P622_D0_DIAG is set but the D0 capture is inactive: it also requires WJ_PHASE_DIAG at build time and the internals + bench-internals features");
        }
        return;
    }
    if !is_d0_arm(arm) {
        die(&format!(
            "p622_d0 capture (WJ_P622_D0_DIAG) is active but arm {arm:?} is outside the D0 arm list (sefer, sefer_carve0, sefer_carve1, sefer_carve_cond); rebuild without WJ_P622_D0_DIAG to run other arms"
        ));
    }
    if !SCENARIOS.contains(&scenario) {
        die(&format!("p622_d0 active for unknown scenario '{scenario}'"));
    }
    let sc: &'static str = SCENARIOS
        .iter()
        .find(|s| **s == scenario)
        .copied()
        .unwrap_or_else(|| die("p622_d0 scenario resolution failed"));
    let mut g = match STATE.get_or_init(|| Mutex::new(None)).lock() {
        Ok(g) => g,
        Err(_) => die("state mutex poisoned at begin"),
    };
    #[cfg(target_os = "linux")]
    {
        let base = snapshot_now(arm);
        *g = Some(State {
            scenario: sc,
            arm,
            registry_conflicts_pre: base.registry_conflicts,
            carve_first_conflicts_pre: base.carve_first_conflicts,
            prev: base.clone(),
            baseline: base,
            phases: Vec::with_capacity(24),
        });
    }
    #[cfg(not(target_os = "linux"))]
    {
        // No Linux reader exists: the state stays empty and finish_json
        // appends `,"p622_d0":null` (never a fabricated snapshot).
        *g = Some(State {
            scenario: sc,
            arm,
            registry_conflicts_pre: None,
            carve_first_conflicts_pre: None,
            prev: Snap::empty(),
            baseline: Snap::empty(),
            phases: Vec::with_capacity(24),
        });
    }
}

/// One phase boundary: compute the checked carve-conditional deltas against
/// the previous boundary snapshot and take the smaps/census/conflict
/// snapshots. Strict no-op when `!ACTIVE` or when no state was installed
/// (inactive runs allocate nothing). Called once per measured phase
/// boundary — AFTER the `phase_diag` boundary read, so the P622 work falls
/// into the following measured interval.
pub(super) fn on_boundary(label: &str) {
    if !ACTIVE {
        return;
    }
    let Some(slot) = STATE.get() else { return };
    let mut g = match slot.lock() {
        Ok(g) => g,
        Err(_) => die("state mutex poisoned at a boundary mark"),
    };
    let Some(st) = g.as_mut() else { return };
    #[cfg(target_os = "linux")]
    {
        let cur = snapshot_now(st.arm);
        let carve_delta_json = {
            #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
            {
                match (&cur.carve, &st.prev.carve) {
                    (Some(c), Some(p)) => Some(carve_delta(c, p, label)),
                    (Some(_), None) => die("carve_cond baseline snapshot missing at a boundary"),
                    _ => None,
                }
            }
            #[cfg(not(all(feature = "carve-first", feature = "bench-internals")))]
            {
                None
            }
        };
        // Boundary census is mandatory when the API is compiled: `None`
        // would silently drop a mandatory piece — fail closed.
        if CENSUS_AVAILABLE && cur.census.is_none() {
            die(&format!("census snapshot missing at boundary '{label}'"));
        }
        st.phases.push(Phase {
            label: label.to_string(),
            carve_delta_json,
            smaps: cur.smaps,
            census: cur.census.clone(),
        });
        st.prev = cur;
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = (st, label);
    }
}

// ── Finish ─────────────────────────────────────────────────────────────────

/// End of run, before the RESULT JSON. Empty string when `!ACTIVE` or when
/// the P389 phase diagnostic was not active for this run (empty appended
/// string — existing output stays byte-identical). On Linux requires the
/// state and at least one phase (fail closed); on non-Linux appends
/// `,"p622_d0":null`.
pub(super) fn finish_json(active: bool) -> String {
    if !ACTIVE || !active {
        return String::new();
    }
    let Some(slot) = STATE.get() else {
        die("p622_d0 state missing at finish (begin never ran)")
    };
    let mut g = match slot.lock() {
        Ok(g) => g,
        Err(_) => die("state mutex poisoned at finish"),
    };
    let Some(st) = g.take() else {
        die("p622_d0 state lost at finish")
    };
    #[cfg(not(target_os = "linux"))]
    {
        // No reader on this platform and NO reads ever ran; the
        // explicitly-enabled diagnostic reports null rather than fabricating
        // values.
        let _ = st;
        ",\"p622_d0\":null".to_string()
    }
    #[cfg(target_os = "linux")]
    {
        if st.phases.is_empty() {
            die("p622_d0 recorded no phase boundaries");
        }
        // Post conflict snapshots (checked deltas against the pre values in
        // the state; a decrease dies inside conflicts_json).
        let post = snapshot_now(st.arm);
        let registry = conflicts_json(
            "config_conflicts_total",
            &st.registry_conflicts_pre,
            &post.registry_conflicts,
        );
        let carve = conflicts_json(
            "carve_first_config_conflicts",
            &st.carve_first_conflicts_pre,
            &post.carve_first_conflicts,
        );
        let mut phases = String::from("[");
        let mut first = true;
        for ph in &st.phases {
            if !first {
                phases.push(',');
            }
            first = false;
            let smaps = ph
                .smaps
                .as_ref()
                .map(smaps_json)
                .unwrap_or_else(|| "null".to_string());
            let carve_cond = ph
                .carve_delta_json
                .clone()
                .unwrap_or_else(|| "null".to_string());
            let census = ph.census.clone().unwrap_or_else(|| "null".to_string());
            phases.push_str(&format!(
                "{{\"label\":\"{}\",\"carve_cond\":{carve_cond},\"smaps\":{smaps},\"census\":{census}}}",
                ph.label
            ));
        }
        phases.push(']');
        // The BASELINE object is the begin-time snapshot (never overwritten
        // at any boundary): absolute counters + full histogram, absolute
        // smaps bytes, and the begin census (null when no heap was bound
        // yet — normal before the first allocation).
        let baseline_carve = {
            #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
            {
                match &st.baseline.carve {
                    Some(c) => carve_abs_json(c),
                    None => "null".to_string(),
                }
            }
            #[cfg(not(all(feature = "carve-first", feature = "bench-internals")))]
            {
                "null".to_string()
            }
        };
        let baseline_census = st
            .baseline
            .census
            .clone()
            .unwrap_or_else(|| "null".to_string());
        let baseline_smaps = st
            .baseline
            .smaps
            .as_ref()
            .map(smaps_json)
            .unwrap_or_else(|| "null".to_string());
        format!(
            ",\"p622_d0\":{{\"scenario\":\"{}\",\
             \"scope\":\"process_wide_phase_boundary_deltas_and_snapshots\",\
             \"baseline\":{{\"carve_cond\":{baseline_carve},\"smaps\":{baseline_smaps},\
             \"census\":{baseline_census}}},\"phases\":{phases},\
             \"r26_4\":{{{registry},{carve}}},\
             \"carve_cond_available\":{CARVE_COND_AVAILABLE},\
             \"census_available\":{CENSUS_AVAILABLE}}}",
            st.scenario
        )
    }
}
