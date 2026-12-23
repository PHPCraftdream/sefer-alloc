//! P496 (task #436) route-outcome diagnostic for the `g1_wild_judge` example.
//!
//! A SEPARATE, explicit diagnostic mode (never a change to the P428 hot
//! cycle). Build-time gate: `WJ_PHASE_DIAG` (the existing build-time
//! `phase_diag::PHASE_DIAG` idiom) AND `bench-internals` AND the own-free
//! lane's availability (`not(hardened)`, the same availability the observer
//! method itself carries). Runtime opt-in: `WJ_P496_ROUTE_DIAG` read ONCE at
//! judge startup; absent or `0` = OFF, `1` = ON, ANY other value (including a
//! non-Unicode one) fails closed BEFORE the workload. Only the `grow64` and
//! `growmix` scenarios are targeted; any other scenario with the mode ON
//! fails closed.
//!
//! Inside the targeted free window the Sefer arm calls the safe read-only
//! observer `SeferAlloc::dbg_p496_route_observe(addr)` immediately BEFORE
//! every `Run::free`. The judge's OWN counters (plain `Cell` state, no
//! atomics, entirely outside the allocator) classify each free: a memo hit,
//! or — only for a memo miss — exactly one of `own_only`, `bank_only`,
//! `both`, `neither`. `mi`/`sys` never call the observer and publish
//! `"p496_route":null` (not-applicable, never fabricated zeros).
//!
//! Oracle (fail closed, BEFORE the JSON line): `free_count > 0`;
//! `probes == free_count` (one observer call per real free under the
//! marker); `memo_hits + memo_misses == free_count`; the four memo-miss
//! outcomes sum to `memo_misses`; the observer never reported "no live own
//! heap". `grow64` additionally requires the memo misses to stay RARE — see
//! [`GROW64_MEMO_MISS_RATIO_DEN`].
//!
//! The P428 decisive fields (`free_interval_counters`, the flush-ablation /
//! `window_split` fragment) are SUPPRESSED while this mode is active
//! (`enabled.rs`), so no P428 decision can read a P496 run; ordinary P428
//! runs are byte-identical (the P496 branch is one `active()` read per
//! marker, before the timed region — never per free).

use std::cell::Cell;
use std::ffi::OsStr;

use super::arm::Arm;
use super::arm_alloc::ArmAlloc;
use super::scenarios::{self, Rng};
use super::{Blocks, Run};

/// `grow64` memo-miss contrast threshold: `memo_misses / free_count` must
/// stay at or below `1 / 1000` (0.1%). Anchor: the observed P494 lane-entry
/// population was 35 entries per 2_097_152 frees (~1 / 59_918), so this
/// threshold is deliberately ~60x looser than the observation — conservative
/// enough not to trip on ordinary lane behaviour, tight enough to catch a
/// memo-locality collapse.
const GROW64_MEMO_MISS_RATIO_NUM: u128 = 1;
const GROW64_MEMO_MISS_RATIO_DEN: u128 = 1000;

#[derive(Clone, Copy, Default)]
struct Counters {
    /// Real frees executed under the marker (set by `end_window`).
    free_count: u64,
    /// Observer calls (one per real free; must equal `free_count`).
    probes: u64,
    memo_hits: u64,
    memo_misses: u64,
    own_only: u64,
    bank_only: u64,
    both: u64,
    neither: u64,
    /// Observer returned `None` (no live own heap) — must stay 0.
    observer_none: u64,
    /// `probes != real frees` detected by `end_window`.
    window_mismatch: bool,
}

#[derive(Clone, Copy, Default)]
struct State {
    active: bool,
    /// `false` for `mi`/`sys` (observer not called; JSON null).
    applicable: bool,
    counters: Counters,
}

thread_local! {
    /// At most one P496 window per process (the judge runs one scenario per
    /// process); plain `Cell`, no atomics, outside the allocator.
    static STATE: Cell<State> = const { Cell::new(State {
        active: false,
        applicable: false,
        counters: Counters {
            free_count: 0,
            probes: 0,
            memo_hits: 0,
            memo_misses: 0,
            own_only: 0,
            bank_only: 0,
            both: 0,
            neither: 0,
            observer_none: 0,
            window_mismatch: false,
        },
    }) };
}

fn fail(msg: &str) -> ! {
    eprintln!("P496 route diag: {msg}");
    std::process::exit(2);
}

/// Build-time support: `WJ_PHASE_DIAG` AND `bench-internals`. `PHASE_DIAG`
/// false folds the whole mode out (no env read, no state, no call sites).
const fn build_supported() -> bool {
    super::phase_diag::PHASE_DIAG && cfg!(feature = "bench-internals")
}

/// Build-time availability of the observer method itself: `bench-internals`
/// plus the own-free lane (`fastbin`) and `not(hardened)` — the exact gate on
/// `SeferAlloc::dbg_p496_route_observe`.
const fn observer_available() -> bool {
    cfg!(all(
        feature = "bench-internals",
        feature = "fastbin",
        not(feature = "hardened")
    ))
}

/// Runtime classifier of one raw `WJ_P496_ROUTE_DIAG` value: absent or `0`
/// = OFF, `1` = ON, anything else (non-Unicode included) = invalid.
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

/// Startup hook: resolve the runtime opt-in ONCE, strictly BEFORE the first
/// workload allocation; invalid value / non-targeted scenario / unavailable
/// observer fail closed with exit 2 before any JSON.
pub(super) fn begin(scenario: &str, arm: Arm) {
    if !build_supported() {
        return;
    }
    let decision = classify_env(std::env::var_os("WJ_P496_ROUTE_DIAG").as_deref());
    if decision == 2 {
        fail("WJ_P496_ROUTE_DIAG is invalid (not absent/0/1) — fail closed");
    }
    if decision == 0 {
        return;
    }
    if cfg!(feature = "hardened") {
        fail("the P496 observer is not compiled in this build (hardened) — fail closed");
    }
    if !observer_available() {
        fail("the P496 observer needs bench-internals + fastbin (not hardened) — fail closed");
    }
    if !matches!(scenario, "grow64" | "growmix") {
        fail("the P496 diagnostic targets only grow64/growmix — fail closed");
    }
    STATE.with(|cell| {
        cell.set(State {
            active: true,
            applicable: !matches!(arm, Arm::Mi | Arm::Sys),
            counters: Counters::default(),
        });
    });
}

/// True when the runtime-opted diagnostic window is open. One TLS read; used
/// once per marker (never per free) and by `enabled.rs`'s output gate.
pub(super) fn active() -> bool {
    STATE.with(|cell| cell.get().active)
}

/// Compile-time-gated call into the safe public observer. The two `cfg`
/// arms keep the module compilable in every `bench-internals` row that lacks
/// the own-free lane (`fastbin`) or selects `hardened`.
fn observe_probe(addr: usize) -> Option<(bool, bool, bool)> {
    #[cfg(all(
        feature = "bench-internals",
        feature = "fastbin",
        not(feature = "hardened")
    ))]
    {
        sefer_alloc::SeferAlloc::dbg_p496_route_observe(addr)
    }
    #[cfg(not(all(
        feature = "bench-internals",
        feature = "fastbin",
        not(feature = "hardened")
    )))]
    {
        let _ = addr;
        None
    }
}

/// One observer step, immediately BEFORE the corresponding `Run::free`.
pub(super) fn observe(addr: usize) {
    if !active() {
        return;
    }
    STATE.with(|cell| {
        let mut state = cell.get();
        if !state.applicable {
            return;
        }
        state.counters.probes += 1;
        match observe_probe(addr) {
            Some((memo_hit, own_cache_hit, bank_hit)) => {
                if memo_hit {
                    state.counters.memo_hits += 1;
                } else {
                    state.counters.memo_misses += 1;
                    match (own_cache_hit, bank_hit) {
                        (true, true) => state.counters.both += 1,
                        (true, false) => state.counters.own_only += 1,
                        (false, true) => state.counters.bank_only += 1,
                        (false, false) => state.counters.neither += 1,
                    }
                }
            }
            None => state.counters.observer_none += 1,
        }
        cell.set(state);
    });
}

/// Close the window with the ACTUAL number of frees executed under the
/// marker (counted by the marker loop itself, independently of the
/// observer).
pub(super) fn end_window(real_frees: u64) {
    if !active() {
        return;
    }
    STATE.with(|cell| {
        let mut state = cell.get();
        state.counters.free_count = real_frees;
        state.counters.window_mismatch = state.counters.probes != real_frees;
        cell.set(state);
    });
}

/// `grow64` marker: the peak sample, then one observer call before every
/// free of the interval (a separate diagnostic-only marker; the P428 marker
/// is untouched and is not used while this mode is active).
#[inline(never)]
pub(super) fn grow64_window<A: ArmAlloc>(run: &mut Run, v: &[*mut u8], size: usize) {
    scenarios::sample_smaps(run);
    let mut real_frees = 0u64;
    for &p in v {
        real_frees += 1;
        observe(p as usize);
        run.free::<A>(p, size);
    }
    end_window(real_frees);
}

/// `growmix` marker: shuffle, peak sample, then one observer call before
/// every teardown free.
#[inline(never)]
pub(super) fn growmix_window<A: ArmAlloc>(run: &mut Run, r: &mut Rng, v: &mut Blocks) {
    let mut blocks = core::mem::take(v);
    scenarios::shuffle(r, &mut blocks);
    run.teardown = true;
    scenarios::sample_smaps(run);
    let mut real_frees = 0u64;
    for (p, s) in blocks {
        real_frees += 1;
        observe(p as usize);
        run.free::<A>(p, s);
    }
    run.teardown = false;
    end_window(real_frees);
}

/// Validate and append the root marker for every active record.
fn active_json_suffix(route: String) -> String {
    if !route.starts_with(",\"p496_route\":") {
        fail("active diagnostic JSON lacks the explicit p496_route key");
    }
    let suffix = format!("{route},\"p496_diagnostic_only\":true");
    if !suffix.ends_with(",\"p496_diagnostic_only\":true") {
        fail("active diagnostic JSON lacks the p496_diagnostic_only marker");
    }
    suffix
}

/// Post-timer output: `""` when the mode is off; active records append the
/// validated route field plus the root diagnostic-only marker. Every oracle
/// violation exits 2 BEFORE the JSON line is printed.
pub(super) fn json_suffix(scenario: &str) -> String {
    let state = STATE.with(|cell| cell.get());
    if !state.active {
        return String::new();
    }
    if !state.applicable {
        return active_json_suffix(",\"p496_route\":null".to_string());
    }
    let c = state.counters;
    if c.window_mismatch {
        fail("observer probes != real frees under the marker");
    }
    if c.free_count == 0 {
        fail("no frees under the marker");
    }
    if c.probes != c.free_count {
        fail("probe count != real free count under the marker");
    }
    if c.observer_none != 0 {
        fail("observer reported no live own heap during the free window");
    }
    if c.memo_hits.checked_add(c.memo_misses) != Some(c.free_count) {
        fail("memo_hits + memo_misses != free_count");
    }
    let outcomes = c
        .own_only
        .checked_add(c.bank_only)
        .and_then(|n| n.checked_add(c.both))
        .and_then(|n| n.checked_add(c.neither));
    if outcomes != Some(c.memo_misses) {
        fail("four memo-miss outcomes do not sum to memo_misses");
    }
    if scenario == "grow64"
        && u128::from(c.memo_misses) * GROW64_MEMO_MISS_RATIO_DEN
            > u128::from(c.free_count) * GROW64_MEMO_MISS_RATIO_NUM
    {
        fail("grow64 memo misses exceed the conservative rarity threshold");
    }
    let route = format!(
        ",\"p496_route\":{{\"applicable\":true,\"free_count\":{},\"probes\":{},\"memo_hits\":{},\"memo_misses\":{},\"own_only\":{},\"bank_only\":{},\"both\":{},\"neither\":{},\"observer_none\":{},\"scope\":\"own_heap_pure_readonly_before_every_free_in_targeted_free_window\"}}",
        c.free_count,
        c.probes,
        c.memo_hits,
        c.memo_misses,
        c.own_only,
        c.bank_only,
        c.both,
        c.neither,
        c.observer_none,
    );
    active_json_suffix(route)
}
