//! P448 (task #448) bounded no-flush small-free diagnostic for
//! `g1_wild_judge`.
//!
//! A SEPARATE runtime-opted mode (`WJ_P448_NO_FLUSH_DIAG`): absent or `0`
//! = OFF, `1` = ON, anything else (including non-Unicode) fails closed
//! before the workload. Only `grow64` and `growmix` are targeted and the
//! mode requires `scale == 1`. The build must carry the diagnostic gate
//! (`WJ_PHASE_DIAG=1` at build time) plus the documented slot feature set
//! `production,internals,bench-internals,alloc-decommit` (`production`
//! supplies `alloc-global` and `fastbin`); any other build with the env set
//! fails closed. The mode also requires `WJ_FLUSH_ABLATE` to resolve to OFF
//! (`0`/absent): it never arms the ablation window. `WJ_SPLIT` and
//! `WJ_SEGMODEL` must be ABSENT (any present value, including empty, fails
//! closed) because both would add their own timing/model work inside the
//! measured round.
//!
//! The workload is a bounded free-only window whose size classes are the
//! existing ones of the two scenarios:
//! - `grow64`: the existing 64 B class, `MAG_CAP = 16` blocks;
//! - `growmix`: the 26 existing `SIZE_CLASS_TABLE` classes with
//!   `block_size <= 4096` (the classes reachable by growmix's
//!   `log_size(16, 4096)`), `MAG_CAP = 16` blocks per class (416 total).
//!
//! Before the marker, the judge also confirms through existing read-only
//! `dbg` accessors that this thread's own Sefer heap reports an EMPTY
//! magazine for every targeted class (`HeapCore::dbg_class_for` +
//! `dbg_tcache_count`, resolved through `tls_heap::current_for_trim`); no
//! new observer, atomic or counter is added. For every targeted class
//! `block_size <= 4096`, source
//! `crates/core/sefer-registry/src/registry/heap_core/state/tcache.rs`
//! gives `FREE_PARK_CAP[c] == refill_n_for_class(block_size) == 16`
//! (`64 KiB / block_size >= 16`, clamped to `TCACHE_CAP = 16`). Allocating
//! exactly 16 blocks of a class in a fresh process pops the 16-slot refill
//! back to an empty magazine (`finish_magazine_refill` leaves `n - 1`, then
//! 15 pops reach 0). Freeing those 16 blocks therefore sees magazine counts
//! 0..15; the push condition `cnt < FREE_PARK_CAP[c]` is true on every free,
//! so `free_magazine_park` / `free_magazine_full` / `flush_class_internal`
//! are never entered. The magazine cannot overflow by construction. For
//! `growmix` the 416 blocks are shuffled before the timed window so the free
//! order is mixed; the shuffle is outside the free window.
//!
//! The free-window marker (`callgrind_free_<scenario>_interval`) wraps ONLY
//! the free loop, but the timed window is NOT the bare free calls alone.
//! Both scenarios use the same explicit boundary: `oracle_begin` runs
//! OUTSIDE the timer; then `t0 = Instant::now()`, then `ops_before = run.ops`,
//! then the marker free loop, then `ops_after = run.ops`, then the read-only
//! per-window flush/divert snapshot (`dbg_flush_ablation_diag_window_state`,
//! Sefer only, raw values, no validation yet), and
//! `free_window_ns = t0.elapsed().as_nanos()` is the LAST action in the timed
//! window; `dbg_flush_ablation_diag_window_end` and oracle validation happen
//! strictly after elapsed. The Sefer-only counter snapshot is diagnostic
//! work included in the Sefer `free_window_ns`; do not read it as a timer of
//! bare free calls only. No free operation occurs between the two `run.ops`
//! snapshots and their timer endpoints. The executed free count is the
//! independent `run.ops` delta across that marker (never the source vector
//! length), published explicitly as `ops_in_window` and also used as
//! `free_count`. The existing `flush_ablate` window diagnostics require, for
//! Sefer, `real_flush_calls == 0`, `real_flush_blocks == 0`,
//! `diverted_calls == 0`, `diverted_blocks == 0` and `flush_events == 0`,
//! plus `free_count == ops_in_window == expected_free_count`. `mi`/`sys`
//! publish `p448_oracle:null` and never read the Sefer counters. Every active
//! record carries the root marker `p448_diagnostic_only:true`; the ordinary
//! timing driver rejects it on presence. The record publishes the raw
//! same-run outer wall timer as `full_round_outer_ns`. For Sefer only,
//! `full_round_ns = full_round_outer_ns - oracle_overhead_subtracted_ns`,
//! where the subtracted overhead is the measured pre-marker empty-magazine
//! observer check plus pre/post window oracle bookkeeping (`oracle_begin`
//! before the timer and `oracle_end` close after elapsed); the per-window
//! counter snapshot inside the free-window interval is NOT subtracted (it is
//! additional Sefer-only diagnostic work inside `free_window_ns`). For
//! `mi`/`sys`, `oracle_overhead_subtracted_ns` is null and `full_round_ns`
//! equals `full_round_outer_ns`. No marker/free time or unrelated work is
//! subtracted; the record also carries `exact_object_proto:false` as the
//! route identity, and the build rejects `exact-object-proto` (which would
//! send the 16 B class through `System`).

use core::cell::Cell;
use std::ffi::OsStr;
use std::time::Instant;

use super::arm::Arm;
use super::arm_alloc::ArmAlloc;
use super::run::{Blocks, Run};
use super::scenarios;

const ENV_NAME: &str = "WJ_P448_NO_FLUSH_DIAG";
const MAG_CAP: usize = 16;
const GROW64_SIZE: usize = 64;
const GROW64_FREE_COUNT: usize = MAG_CAP;
const GROWMIX_SIZES: [usize; 26] = [
    16, 32, 48, 64, 80, 112, 144, 192, 240, 256, 304, 384, 480, 512, 608, 768, 960, 1024, 1200,
    1504, 1888, 2048, 2368, 2960, 3712, 4096,
];
const GROWMIX_FREE_COUNT: usize = GROWMIX_SIZES.len() * MAG_CAP;

#[derive(Clone, Copy, Default)]
struct Oracle {
    real_flush_calls: u64,
    real_flush_blocks: u64,
    diverted_calls: u64,
    diverted_blocks: u64,
    flush_events: u64,
}

#[derive(Clone, Copy, Default)]
struct State {
    active: bool,
    applicable: bool,
    scenario_kind: u8, // 1 = grow64, 2 = growmix
    free_window_ns: u64,
    oracle_overhead_ns: u64,
    ops_in_window: u64,
    free_count: u64,
    expected_free_count: u64,
    oracle: Oracle,
}

thread_local! {
    static STATE: Cell<State> = const { Cell::new(State {
        active: false,
        applicable: false,
        scenario_kind: 0,
        free_window_ns: 0,
        oracle_overhead_ns: 0,
        ops_in_window: 0,
        free_count: 0,
        expected_free_count: 0,
        oracle: Oracle {
            real_flush_calls: 0,
            real_flush_blocks: 0,
            diverted_calls: 0,
            diverted_blocks: 0,
            flush_events: 0,
        },
    }) };
}

fn fail(msg: &str) -> ! {
    eprintln!("P448 no-flush diag: {msg}");
    std::process::exit(2);
}

const EXACT_OBJECT_PROTO: bool = cfg!(feature = "exact-object-proto");

const fn build_supported() -> bool {
    super::phase_diag::PHASE_DIAG
        && cfg!(all(
            feature = "alloc-global",
            feature = "fastbin",
            feature = "bench-internals",
            feature = "internals",
            not(feature = "exact-object-proto")
        ))
}

fn classify_env(raw: Option<&OsStr>) -> u8 {
    match raw {
        None => 0,
        Some(value) => match value.to_str() {
            Some("0") => 0,
            Some("1") => 1,
            _ => 2,
        },
    }
}

fn expected_count(scenario: &str) -> Option<u64> {
    match scenario {
        "grow64" => Some(GROW64_FREE_COUNT as u64),
        "growmix" => Some(GROWMIX_FREE_COUNT as u64),
        _ => None,
    }
}

/// Startup hook: resolve the runtime opt-in ONCE, strictly BEFORE the first
/// workload allocation. Invalid env, non-targeted scenario, scale != 1, or
/// an unsupported build fails closed with exit 2 before any JSON.
pub(super) fn begin(scenario: &str, arm: Arm, scale: f64) {
    let decision = classify_env(std::env::var_os(ENV_NAME).as_deref());
    if decision == 2 {
        fail("WJ_P448_NO_FLUSH_DIAG is invalid (not absent/0/1) — fail closed");
    }
    if decision == 0 {
        return;
    }
    if std::env::var_os("WJ_SPLIT").is_some() {
        fail("WJ_SPLIT must be absent (any value biases the measured round) — fail closed");
    }
    if std::env::var_os("WJ_SEGMODEL").is_some() {
        fail("WJ_SEGMODEL must be absent (any value biases the measured round) — fail closed");
    }
    if !build_supported() {
        fail("requires build-time WJ_PHASE_DIAG + internals + bench-internals + alloc-global + fastbin and not exact-object-proto — fail closed");
    }
    if !matches!(scenario, "grow64" | "growmix") {
        fail("targets only grow64/growmix — fail closed");
    }
    if scale != 1.0 {
        fail("requires scale == 1 (bounded batch has a fixed free count) — fail closed");
    }
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        feature = "bench-internals",
        feature = "internals"
    ))]
    if sefer_alloc::SeferAlloc::dbg_flush_ablation_env_decision() != 0 {
        fail("requires WJ_FLUSH_ABLATE off/0/absent — fail closed");
    }
    let kind = if scenario == "grow64" { 1 } else { 2 };
    let expected = expected_count(scenario).unwrap_or_else(|| fail("scenario count missing"));
    STATE.with(|cell| {
        cell.set(State {
            active: true,
            applicable: !matches!(arm, Arm::Mi | Arm::Sys),
            scenario_kind: kind,
            free_window_ns: 0,
            oracle_overhead_ns: 0,
            ops_in_window: 0,
            free_count: 0,
            expected_free_count: expected,
            oracle: Oracle::default(),
        });
    });
}

/// True only while the runtime-opted P448 mode is active. Compiles to a
/// constant false when the build-time gate is absent.
pub(super) fn active() -> bool {
    if !build_supported() {
        return false;
    }
    STATE.with(|cell| cell.get().active)
}

#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
fn check_magazines_empty(arm: Arm, sizes: &[usize]) {
    if matches!(arm, Arm::Mi | Arm::Sys) {
        return;
    }
    let Some(heap) = sefer_alloc::global::tls_heap::current_for_trim() else {
        fail("Sefer heap is not bound before the marker — fail closed");
    };
    for &size in sizes {
        let layout = match std::alloc::Layout::from_size_align(size, super::ALIGN) {
            Ok(layout) => layout,
            Err(_) => fail("targeted P448 class has an invalid layout — fail closed"),
        };
        // SAFETY: `current_for_trim` returns only this thread's live owned
        // `HeapCore`; both accessors are read-only `&self` diagnostics.
        let (class_idx, count) = unsafe {
            match (*heap).dbg_class_for(layout) {
                Some(class_idx) => (class_idx, (*heap).dbg_tcache_count(class_idx)),
                None => fail("targeted P448 size has no Sefer size class — fail closed"),
            }
        };
        if count != 0 {
            fail(&format!(
                "Sefer magazine class {class_idx} (size {size}) count {count} != 0 before marker — fail closed"
            ));
        }
    }
}

#[cfg(not(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
)))]
fn check_magazines_empty(_arm: Arm, _sizes: &[usize]) {}

#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
fn oracle_begin(arm: Arm) -> bool {
    if matches!(arm, Arm::Mi | Arm::Sys) {
        return false;
    }
    sefer_alloc::SeferAlloc::dbg_flush_ablation_diag_window_begin();
    true
}

fn oracle_applicable(arm: Arm) -> bool {
    !matches!(arm, Arm::Mi | Arm::Sys)
}

#[cfg(not(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
)))]
fn oracle_begin(_arm: Arm) -> bool {
    false
}

#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
fn oracle_snapshot(arm: Arm, began: bool) -> Oracle {
    if matches!(arm, Arm::Mi | Arm::Sys) || !began {
        return Oracle::default();
    }
    let s = sefer_alloc::SeferAlloc::dbg_flush_ablation_diag_window_state();
    Oracle {
        real_flush_calls: s.real_calls,
        real_flush_blocks: s.real_blocks,
        diverted_calls: s.diverted_calls,
        diverted_blocks: s.diverted_blocks,
        flush_events: s.events,
    }
}

#[cfg(not(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
)))]
fn oracle_snapshot(_arm: Arm, _began: bool) -> Oracle {
    Oracle::default()
}

/// Close the window strictly after elapsed and pass through the raw counts
/// that were captured before elapsed. `mi`/`sys` never read Sefer counters.
#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
fn oracle_end(arm: Arm, began: bool, raw: Oracle) -> Oracle {
    if !matches!(arm, Arm::Mi | Arm::Sys) && began {
        sefer_alloc::SeferAlloc::dbg_flush_ablation_diag_window_end();
    }
    raw
}

#[cfg(not(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
)))]
fn oracle_end(_arm: Arm, _began: bool, raw: Oracle) -> Oracle {
    raw
}

fn record_window(
    free_window_ns: u128,
    ops_in_window: u64,
    oracle: Oracle,
    oracle_overhead_ns: u64,
) {
    let state = STATE.with(|cell| cell.get());
    if !state.active {
        fail("window ended while the mode is inactive — fail closed");
    }
    if ops_in_window != state.expected_free_count {
        fail(&format!(
            "executed run.ops delta (ops_in_window / free_count) {ops_in_window} != expected_free_count {} — shortened/overlong window",
            state.expected_free_count
        ));
    }
    let free_count = ops_in_window;
    let ns = match u64::try_from(free_window_ns) {
        Ok(v) if v > 0 => v,
        _ => fail("free-window duration is zero or overflows u64 — fail closed"),
    };
    if state.applicable
        && (oracle.real_flush_calls != 0
            || oracle.real_flush_blocks != 0
            || oracle.diverted_calls != 0
            || oracle.diverted_blocks != 0
            || oracle.flush_events != 0)
    {
        fail(&format!(
            "no-flush oracle failed: real_flush_calls={} real_flush_blocks={} diverted_calls={} diverted_blocks={} flush_events={} (all must be 0)",
            oracle.real_flush_calls,
            oracle.real_flush_blocks,
            oracle.diverted_calls,
            oracle.diverted_blocks,
            oracle.flush_events
        ));
    }
    STATE.with(|cell| {
        let mut s = cell.get();
        s.free_window_ns = ns;
        s.oracle_overhead_ns = oracle_overhead_ns;
        s.ops_in_window = ops_in_window;
        s.free_count = free_count;
        s.oracle = oracle;
        cell.set(s);
    });
}

/// Run the targeted P448 scenario (called only when [`active`] is true).
pub(super) fn run_scenario<A: ArmAlloc>(run: &mut Run, r: &mut scenarios::Rng, scenario: &str) {
    match scenario {
        "grow64" => run_grow64::<A>(run),
        "growmix" => run_growmix::<A>(run, r),
        _ => fail("scenario is not a P448 target — fail closed"),
    }
}

fn run_grow64<A: ArmAlloc>(run: &mut Run) {
    let mut v: Vec<*mut u8> = Vec::with_capacity(GROW64_FREE_COUNT);
    for _ in 0..GROW64_FREE_COUNT {
        v.push(run.alloc::<A>(GROW64_SIZE));
    }
    let magazines_t = Instant::now();
    check_magazines_empty(run.arm, &[GROW64_SIZE]);
    let magazines_ns = magazines_t.elapsed().as_nanos();
    let begin_t = Instant::now();
    let oracle_open = oracle_begin(run.arm);
    let oracle_begin_ns = begin_t.elapsed().as_nanos();
    let t0 = Instant::now();
    let ops_before = run.ops;
    callgrind_free_grow64_interval::<A>(run, &v, GROW64_SIZE);
    let ops_after = run.ops;
    let raw_oracle = oracle_snapshot(run.arm, oracle_open);
    let free_window_ns = t0.elapsed().as_nanos();
    let end_t = Instant::now();
    let oracle = oracle_end(run.arm, oracle_open, raw_oracle);
    let oracle_end_ns = end_t.elapsed().as_nanos();
    let ops_in_window = ops_after
        .checked_sub(ops_before)
        .unwrap_or_else(|| fail("run.ops underflow across the free marker — fail closed"));
    let oracle_overhead_ns = if oracle_applicable(run.arm) {
        sum_oracle_overhead_ns(magazines_ns, oracle_begin_ns, oracle_end_ns)
    } else {
        0
    };
    record_window(free_window_ns, ops_in_window, oracle, oracle_overhead_ns);
}

fn run_growmix<A: ArmAlloc>(run: &mut Run, r: &mut scenarios::Rng) {
    let mut v: Blocks = Vec::with_capacity(GROWMIX_FREE_COUNT);
    for _ in 0..MAG_CAP {
        for &size in &GROWMIX_SIZES {
            v.push((run.alloc::<A>(size), size));
        }
    }
    scenarios::shuffle(r, &mut v);
    let magazines_t = Instant::now();
    check_magazines_empty(run.arm, &GROWMIX_SIZES);
    let magazines_ns = magazines_t.elapsed().as_nanos();
    let begin_t = Instant::now();
    let oracle_open = oracle_begin(run.arm);
    let oracle_begin_ns = begin_t.elapsed().as_nanos();
    let t0 = Instant::now();
    let ops_before = run.ops;
    callgrind_free_growmix_interval::<A>(run, &v);
    let ops_after = run.ops;
    let raw_oracle = oracle_snapshot(run.arm, oracle_open);
    let free_window_ns = t0.elapsed().as_nanos();
    let end_t = Instant::now();
    let oracle = oracle_end(run.arm, oracle_open, raw_oracle);
    let oracle_end_ns = end_t.elapsed().as_nanos();
    let ops_in_window = ops_after
        .checked_sub(ops_before)
        .unwrap_or_else(|| fail("run.ops underflow across the free marker — fail closed"));
    let oracle_overhead_ns = if oracle_applicable(run.arm) {
        sum_oracle_overhead_ns(magazines_ns, oracle_begin_ns, oracle_end_ns)
    } else {
        0
    };
    record_window(free_window_ns, ops_in_window, oracle, oracle_overhead_ns);
}

fn sum_oracle_overhead_ns(magazines_ns: u128, begin_ns: u128, end_ns: u128) -> u64 {
    let total = magazines_ns
        .checked_add(begin_ns)
        .and_then(|v| v.checked_add(end_ns))
        .unwrap_or_else(|| fail("oracle overhead overflows u128 — fail closed"));
    match u64::try_from(total) {
        Ok(v) => v,
        Err(_) => fail("oracle overhead overflows u64 — fail closed"),
    }
}

/// Free-only marker for `grow64` (toggle-collect target; unique in a P448
/// profile because the ordinary P428 marker is never entered in this mode).
#[inline(never)]
pub(super) fn callgrind_free_grow64_interval<A: ArmAlloc>(
    run: &mut Run,
    v: &[*mut u8],
    size: usize,
) {
    for &p in v {
        run.free::<A>(p, size);
    }
}

/// Free-only marker for `growmix` (toggle-collect target). Borrows the
/// blocks so the backing Vec drops after the timer closes.
#[inline(never)]
pub(super) fn callgrind_free_growmix_interval<A: ArmAlloc>(run: &mut Run, v: &Blocks) {
    for &(p, s) in v {
        run.free::<A>(p, s);
    }
}

/// Post-timer JSON fragment: empty when inactive; otherwise the timing
/// object, the Sefer oracle object (or explicit null for mi/sys), and the
/// root diagnostic marker. Fails closed before any JSON on any violation.
pub(super) fn json_suffix(scenario: &str, wall_ns: u128) -> String {
    let s = STATE.with(|cell| cell.get());
    if !s.active {
        return String::new();
    }
    let want_kind = match scenario {
        "grow64" => 1,
        "growmix" => 2,
        _ => 0,
    };
    if want_kind == 0 || s.scenario_kind != want_kind {
        fail("scenario mismatch at JSON emission — fail closed");
    }
    if s.expected_free_count == 0
        || s.ops_in_window != s.expected_free_count
        || s.free_count != s.ops_in_window
        || s.free_count != s.expected_free_count
    {
        fail("ops_in_window/free_count != expected_free_count at JSON emission — fail closed");
    }
    if s.free_window_ns == 0 {
        fail("free_window_ns missing at JSON emission — fail closed");
    }
    if EXACT_OBJECT_PROTO {
        fail("exact-object-proto route identity is true at JSON emission — fail closed");
    }
    let outer_wall_ns = match u64::try_from(wall_ns) {
        Ok(v) if v > 0 => v,
        _ => fail("full_round_outer_ns is zero or overflows u64 — fail closed"),
    };
    let (full_round_ns, overhead_json) = if s.applicable {
        let overhead = s.oracle_overhead_ns;
        let full = match outer_wall_ns.checked_sub(overhead) {
            Some(v) if v > 0 => v,
            Some(_) => fail("adjusted full_round_ns is zero — fail closed"),
            None => fail(
                "oracle_overhead_subtracted_ns exceeds the same-run outer wall_ns — full-round underflow, fail closed",
            ),
        };
        if overhead >= full {
            fail(
                "oracle_overhead_subtracted_ns must be strictly less than adjusted full_round_ns — fail closed",
            );
        }
        (full, format!("{overhead}"))
    } else {
        (outer_wall_ns, "null".to_string())
    };
    if s.free_window_ns > full_round_ns {
        fail("free_window_ns exceeds the adjusted same-run full_round_ns — fail closed");
    }
    let timing = format!(
        "{{\"mode\":\"bounded_free_only_no_flush\",\"scenario\":\"{scenario}\",\"exact_object_proto\":false,\"free_window_ns\":{},\"full_round_outer_ns\":{outer_wall_ns},\"oracle_overhead_subtracted_ns\":{overhead_json},\"full_round_ns\":{full_round_ns},\"ops_in_window\":{},\"free_count\":{},\"expected_free_count\":{}}}",
        s.free_window_ns, s.ops_in_window, s.free_count, s.expected_free_count
    );
    let oracle = if s.applicable {
        let o = s.oracle;
        if o.real_flush_calls != 0
            || o.real_flush_blocks != 0
            || o.diverted_calls != 0
            || o.diverted_blocks != 0
            || o.flush_events != 0
        {
            fail("no-flush oracle nonzero at JSON emission — fail closed");
        }
        format!(
            "{{\"applicable\":true,\"counter_scope\":\"per_marker_window\",\"real_flush_calls\":{},\"real_flush_blocks\":{},\"diverted_calls\":{},\"diverted_blocks\":{},\"flush_events\":{},\"free_count\":{},\"expected_free_count\":{}}}",
            o.real_flush_calls,
            o.real_flush_blocks,
            o.diverted_calls,
            o.diverted_blocks,
            o.flush_events,
            s.free_count,
            s.expected_free_count
        )
    } else {
        "null".to_string()
    };
    format!(",\"p448_no_flush\":{timing},\"p448_oracle\":{oracle},\"p448_diagnostic_only\":true")
}
