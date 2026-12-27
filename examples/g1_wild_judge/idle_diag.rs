//! P422/task #391 — G1 wild judge IDLE measurement protocol (P416 §8):
//! scenario arms `large_dense_idle1` (fixed pause) and
//! `large_dense_idle1_nopause` (no-pause control C), on the arms `sefer`
//! (control A, Lazy), the P381-profile Lazy controls `sefer_cache1g` /
//! `sefer_cache2g` (same cache profile as the paired treatments, Lazy mode —
//! paired profile controls, fail-closed zero-idle) and `sefer_idle1` /
//! `sefer_cache1g_idle1` / `sefer_cache2g_idle1` (treatment B, IdleRelease).
//!
//! Protocol (P416 §8, per run = one fresh process per record; the driver
//! starts every record in a new process from its slot):
//! 1. the EXACT unchanged `large_dense` scenario body, unchanged (ends in
//!    its `free_all` teardown; every freed Large span is deposited into the
//!    cache, so the cache holds ~1 GiB of cached spans after this phase);
//! 2. a fixed predeclared quiet pause of [`PAUSE_MS`] = 1500 ms
//!    (decay_interval default 1000 ms x 1.5; fixed, never swept). The pause
//!    is timed and reported as its OWN step (`pause_actual_ns`) and is NEVER
//!    included in any operation timing; the control C run performs NO wait;
//! 3. EXACTLY ONE post-pause Large operation (fixed [`POST_PAUSE_BYTES`] =
//!    8 MiB, inside the `large_dense` 64 KiB..32 MiB regime) — deliberately
//!    NOT an alloc/free pair, because each call runs one lazy-decay tick
//!    (P416 §8). The timed slice is [`super::Run::alloc`] followed by the
//!    dense phase's own deterministic page-touch helper
//!    ([`super::scenarios::touch_pages`]) over the whole 8 MiB payload, so
//!    the op timer covers the operation-level payload touches and their page
//!    faults; exactly ONE allocator allocation happens in the timed slice and
//!    the single free happens only after the third checkpoint (outside every
//!    timer). This single owner event is the qualifying event that may
//!    perform exactly one idle-policy release (elapsed >= interval) before
//!    serving the allocation.
//!
//! Checkpoints (three, per P416 §8): BEFORE the pause, AFTER the pause /
//! before the op, AFTER the op / before the free. Each checkpoint records
//!  - the allocator's own cache gauge (`cached_used` bytes + slot counts)
//!    read PASSIVELY via `dbg_current_large_cache_runtime_config` (never
//!    binds), null/zero where the arm has no sefer heap (`mi` context arm),
//!  - a fail-closed `AdviceCapture::boundary()` mark taken at that instant
//!    (boundary 1 / 2 / 3 — see the oracle below), and
//!  - process RSS read fresh at that instant via
//!    `proc_memstat::try_snapshot` (Linux: fail-closed on read error). The
//!    smaps BEST-snapshot mechanism (`smaps.rs`) is deliberately NOT used
//!    for the checkpoints — no single best capture, and no sampler call
//!    sites are added, so the existing sampled-peak/sampler bookkeeping
//!    (`SAMPLING_NS`, `smaps_errors`) is untouched.
//!
//! Fail-closed oracle (bench-internals + Linux native, exit 2 BEFORE any
//! JSON output): `AdviceCapture::begin_native` must succeed before the
//! scenario; the snapshot's `encoding_version` must be the tagged version 2;
//! the boundary marks (b1 after checkpoint 1, b2 after checkpoint 2, b3
//! after checkpoint 3) must all be captured successfully and the final
//! snapshot's boundary must be >= b3. The snapshot's records are indexed by
//! their event position, so IDLE-caused RELEASED events are classified in
//! three DISJOINT windows: the dense phase `[0, b2)` (dense + pause window),
//! the single post-pause op window `[b2, b3)`, and everything at/after the
//! third checkpoint `[b3, snap.boundary)` (the protocol's own free + tail).
//! Isolation rules:
//!  - no-pause control C: ZERO idle-caused events in the single-op window
//!    `[b2, b3)`; dense-phase idle events are reported separately (they are
//!    pre-existing dense-phase traffic, not attributable to the pause/op),
//!  - `mi` context arm (no sefer heap): zero idle-caused events (whole run),
//!  - every Lazy control (`sefer`, `sefer_cache1g`, `sefer_cache2g`): zero
//!    IDLE-caused events (WHOLE RUN — no idle policy exists in Lazy mode),
//!  - no-pause control C: zero idle-caused events over the WHOLE control run
//!    (whole-run tagged count, not only the single-op window),
//!  - treatment B (`sefer_idle1` / `sefer_cache1g_idle1` /
//!    `sefer_cache2g_idle1` + pause): >= 1 IDLE-caused RELEASED event in the
//!    post-pause op window AND >= 1 confirmed native release among THOSE
//!    window events (the release must be attributable to that one op);
//! the whole-run attempted-release counter delta must equal the WHOLE-RUN
//! tagged IDLE event count (reconciliation is whole-run, classification is
//! windowed), and the idle x interval-zero conflict counter must stay zero.
//!
//! Population distinction (kept explicit in the JSON): the WHOLE-RUN
//! attempted-tagged idle events (`idle_tagged_events`) and their usable bytes
//! (`idle_release_usable` array + `idle_release_usable_whole_run_total`) are
//! a DIFFERENT population from the single-op-window events
//! (`idle_events_single_op_window` attempted / `idle_confirmed_single_op_window`
//! native-confirmed) and their usable bytes
//! (`idle_release_usable_single_op_window` array +
//! `idle_release_usable_single_op_window_total`, filtered to capture indices
//! in `[b2, b3)`). The window usable-bytes arrays are ATTEMPTED-tagged: they
//! sum usable bytes over ALL idle-cause events in the window, including
//! unconfirmed/failed ones; only the confirmed COUNT is confirmation-filtered. The two totals are emitted separately and are NEVER the
//! same population; reducers must not sum them beside each other. Attempted
//! (counter), confirmed (capture `confirmed` flag) and failed/unknown
//! (difference) releases are kept DISTINCT; captured mapping length
//! (`words[2]`), owner-reported `usable_size` and cache-gauge bytes are
//! three separate quantities, and RSS deltas are reported as observation
//! only.
//!
//! Timing honesty: the whole protocol's timings are INSTRUMENTED wall clocks
//! (`"timing_kind":"instrumented_wall_ns"`). The reported `wall_ns` /
//! `ns_per_op` of an idle row cover ONLY the `large_dense` phase (timer
//! stopped immediately after it, sampler bookkeeping subtracted exactly as
//! in a plain `large_dense` run); the pause and the post-pause op have their
//! own fields. The legacy post-run window diagnostics (realloc/slow-path/
//! lookup counters) still span the WHOLE protocol window in idle rows
//! because their baselines predate the split timer — they are deltas and
//! are not charged to any op time here. No existing scenario, arm or JSON
//! field changes: idle rows only APPEND keys.
//!
//! Known contract limitation (recorded, not hidden): `AllocCore` has the
//! `dbg_large_cache_mode` test seam but `SeferAlloc` exposes no passive mode
//! observer of the CURRENT thread's heap. P422 adds one —
//! `SeferAlloc::dbg_current_large_cache_mode` (narrowly gated `alloc-decommit`
//! + `internals` + `bench-internals` + `large-cache-idle-release` + not
//! adaptive + not numa-aware; resolves via `current_for_trim`, never binds,
//! no `HeapCore` layout change) — so the resolved mode IS read back here as a
//! JSON string (`"Lazy"` / `"IdleRelease"`, `null` for the `mi` arm) and
//! checked against the arm's requested config together with
//! budget/headroom/interval/rate/reuse (fail-closed, before any JSON).
//!
//! Rows without the full availability conjunction
//! (`internals` + `bench-internals` + `alloc-decommit` +
//! `large-cache-idle-release`, NOT `large-cache-adaptive`, NOT
//! `numa-aware`) reject the arm (in `arm.rs`) and both scenarios (in
//! [`begin`]) with exit code 2 BEFORE the workload — the default build
//! fails closed.

/// Timed helpers exist only under the gate-on rows (pause clock, op clock).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
use std::time::{Duration, Instant};

use super::arm::Arm;
use super::arm_alloc::ArmAlloc;

/// Fixed predeclared quiet pause: default decay interval (1000 ms) x 1.5.
/// Fixed by protocol; never swept in one process (P416 §8: fresh subprocess
/// per value — a sweep is driver work outside this scenario).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
const PAUSE_MS: u64 = 1500;
/// The post-pause op is EXACTLY ONE Large allocation of this fixed size
/// (inside the `large_dense` log-uniform 64 KiB..32 MiB regime); the timed
/// slice also touches the whole payload once (see module docs).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
const POST_PAUSE_BYTES: usize = 8 << 20;
/// Scenario names.
pub(super) const IDLE_SCENARIOS: [&str; 2] = ["large_dense_idle1", "large_dense_idle1_nopause"];

pub(super) fn is_idle_scenario(name: &str) -> bool {
    IDLE_SCENARIOS.contains(&name)
}

pub(super) fn die(msg: &str) -> ! {
    super::thp_die(&format!("idle protocol: {msg}"))
}

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
use super::idle_config::{expected_request_config, mode_str, verify_config_readback};

fn arms_available() -> bool {
    super::IDLE_ARMS_AVAILABLE
}

/// True for `sefer` (control A / Lazy), the P381-profile Lazy paired controls
/// `sefer_cache1g` / `sefer_cache2g`, the P381-profile idle treatments
/// `sefer_cache1g_idle1` / `sefer_cache2g_idle1` (treatment B variants),
/// `sefer_idle1` (treatment B), and the `mi` context arm (no sefer heap; its
/// cache/config readback fields are null/zero and it must produce zero
/// idle-cause releases).
fn protocol_arm(arm: Arm) -> bool {
    matches!(
        arm,
        Arm::Sefer
            | Arm::SeferCache1g
            | Arm::SeferCache2g
            | Arm::SeferIdle1
            | Arm::SeferCache1gIdle1
            | Arm::SeferCache2gIdle1
            | Arm::Mi
    )
}

/// True for the treatment-B arms (idle mode enabled, pause scenario).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
fn treatment_arm(arm: Arm) -> bool {
    matches!(
        arm,
        Arm::SeferIdle1 | Arm::SeferCache1gIdle1 | Arm::SeferCache2gIdle1
    )
}

/// Passive allocator map for the two protocol arms (gauge read-back only;
/// never binds a heap).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
fn allocator(arm: Arm) -> Option<&'static sefer_alloc::SeferAlloc> {
    match arm {
        Arm::Sefer => Some(&super::SEFER),
        Arm::SeferCache1g => Some(&super::arm::SEFER_CACHE1G),
        Arm::SeferCache2g => Some(&super::arm::SEFER_CACHE2G),
        Arm::SeferIdle1 => Some(&super::arm::SEFER_IDLE1),
        Arm::SeferCache1gIdle1 => Some(&super::arm::SEFER_CACHE1G_IDLE1),
        Arm::SeferCache2gIdle1 => Some(&super::arm::SEFER_CACHE2G_IDLE1),
        // No sefer heap: gauge/readback fields are null or zero.
        _ => None,
    }
}

/// Baselines taken BEFORE the scenario (unit struct in unavailable rows and
/// for non-idle scenarios; real baselines only under the full conjunction).
pub(super) struct IdlePre {
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "large-cache-idle-release",
        not(feature = "large-cache-adaptive"),
        not(feature = "numa-aware")
    ))]
    idle_releases_before: u64,
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "large-cache-idle-release",
        not(feature = "large-cache-adaptive"),
        not(feature = "numa-aware")
    ))]
    idle_conflicts_before: u64,
}

impl IdlePre {
    /// Inert baselines for every non-idle scenario (all build rows call
    /// this; idle scenarios never reach it — they arm or die in `begin`).
    fn off() -> Self {
        Self {
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                feature = "large-cache-idle-release",
                not(feature = "large-cache-adaptive"),
                not(feature = "numa-aware")
            ))]
            idle_releases_before: 0,
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                feature = "large-cache-idle-release",
                not(feature = "large-cache-adaptive"),
                not(feature = "numa-aware")
            ))]
            idle_conflicts_before: 0,
        }
    }
}

/// Pre-scenario gate + oracle arming. Called for EVERY run (before the
/// workload): idle scenarios fail closed (exit 2, BEFORE the workload and
/// JSON) when the arm/scenario availability conjunction does not hold or the
/// native capture cannot start; every other row returns the inert [`IdlePre`].
pub(super) fn begin(scenario: &str, arm: Arm) -> IdlePre {
    if !is_idle_scenario(scenario) {
        return IdlePre::off();
    }
    // Fail closed BEFORE the workload in every row that cannot run the
    // protocol (including the default build without the idle feature).
    if !arms_available() {
        die(&format!(
            "scenario {scenario} requires internals + bench-internals + alloc-decommit + large-cache-idle-release and not large-cache-adaptive and not numa-aware"
        ));
    }
    if !protocol_arm(arm) {
        die(&format!(
            "scenario {scenario} runs only on arms sefer (control A), sefer_cache1g / sefer_cache2g (Lazy profile controls), sefer_idle1 / sefer_cache1g_idle1 / sefer_cache2g_idle1 (treatment B) and mi (context)"
        ));
    }
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "large-cache-idle-release",
        not(feature = "large-cache-adaptive"),
        not(feature = "numa-aware")
    ))]
    {
        // Native capture BEFORE the scenario (P422 §4): absence/error is
        // fatal, before any JSON.
        if let Err(e) = aligned_vmem::AdviceCapture::begin_native() {
            die(&format!("AdviceCapture::begin_native failed: {e}"));
        }
        IdlePre {
            idle_releases_before:
                sefer_alloc::alloc_core::AllocCore::dbg_large_cache_idle_release_count(),
            idle_conflicts_before:
                sefer_alloc::alloc_core::AllocCore::dbg_large_cache_idle_interval_zero_conflicts(),
        }
    }
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "large-cache-idle-release",
        not(feature = "large-cache-adaptive"),
        not(feature = "numa-aware")
    )))]
    {
        let _ = arm;
        IdlePre::off() // unreachable: arms_available() already died
    }
}

/// One checkpoint: passive cache gauge + fresh RSS reading (fail-closed).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub(super) struct Ckpt {
    /// RAW requested knobs read from the arm's REQUEST config (the exact
    /// const config the arm's static passes to `SeferAlloc::with_config`);
    /// `None` (null) for the `mi` context arm (no sefer heap).
    pub(super) raw_requested_budget: Option<usize>,
    pub(super) raw_requested_headroom: Option<usize>,
    /// Requested RESOLVED mode (`resolved_mode` of the request config),
    /// null for `mi`.
    pub(super) requested_mode: Option<&'static str>,
    cached_used: Option<usize>,
    total_slots: usize,
    pub(super) saved_budget: Option<usize>,
    pub(super) effective_budget: Option<usize>,
    pub(super) headroom_bytes: usize,
    pub(super) decay_interval_ms: u64,
    pub(super) decay_rate_bp: u32,
    pub(super) reuse_factor: usize,
    pub(super) mode_readback: Option<&'static str>,
    rss_bytes: u64,
    peak_rss_bytes: Option<u64>,
}

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
fn checkpoint(arm: Arm) -> Ckpt {
    let gauge = allocator(arm).and_then(|a| a.dbg_current_large_cache_runtime_config());
    let mode = allocator(arm).and_then(|a| a.dbg_current_large_cache_mode());
    // Fresh RSS at this instant (proc-memstat; NOT the smaps best-snapshot
    // mechanism). Linux read errors are fatal, fail-closed.
    let m = proc_memstat::try_snapshot()
        .unwrap_or_else(|e| die(&format!("RSS checkpoint read failed: {e}")));
    // REQUEST config: the exact const config the arm's static passes to
    // `SeferAlloc::with_config` (`None` = the `mi` arm has no sefer heap).
    let req = expected_request_config(arm);
    Ckpt {
        raw_requested_budget: req.as_ref().and_then(|c| c.budget_bytes),
        raw_requested_headroom: req.as_ref().and_then(|c| c.headroom_bytes),
        requested_mode: req.as_ref().map(|c| mode_str(c.resolved_mode())),
        cached_used: gauge.as_ref().map(|g| g.cached_used),
        total_slots: gauge.as_ref().map_or(0, |g| g.total_slots),
        saved_budget: gauge.as_ref().and_then(|g| g.saved_budget),
        effective_budget: gauge.as_ref().and_then(|g| g.effective_budget),
        headroom_bytes: gauge.as_ref().map_or(0, |g| g.headroom_bytes),
        decay_interval_ms: gauge.as_ref().map_or(0, |g| g.decay_interval_ms),
        decay_rate_bp: gauge.as_ref().map_or(0, |g| g.decay_rate_bp),
        reuse_factor: gauge.as_ref().map_or(0, |g| g.reuse_factor),
        mode_readback: mode.as_ref().map(|m| mode_str(*m)),
        rss_bytes: m.rss,
        peak_rss_bytes: m.peak_rss,
    }
}

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
fn opt_json<T: std::fmt::Display>(v: Option<T>) -> String {
    v.map_or_else(|| "null".to_owned(), |n| n.to_string())
}

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
fn opt_str_json(v: Option<&str>) -> String {
    v.map_or_else(|| "null".to_owned(), |s| format!("\"{s}\""))
}

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
fn uarr_json(v: &[u64]) -> String {
    v.iter()
        .map(|n| n.to_string())
        .collect::<Vec<_>>()
        .join(",")
}

/// The idle protocol tail, run INSIDE the scenario match right after the
/// unchanged `large_dense` phase: checkpoint 1, the pause (unless
/// `nopause`), checkpoint 2, EXACTLY ONE Large alloc, checkpoint 3, the
/// release-oracle snapshot/verification, and the post-checkpoint free.
/// Returns the dense-phase wall ns to publish as the row's `wall_ns`.
pub(super) fn idle_tail<A: ArmAlloc>(
    run: &mut super::Run,
    arm: Arm,
    scenario: &str,
    pre: &IdlePre,
    dense_ns: u128,
) -> u128 {
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "large-cache-idle-release",
        not(feature = "large-cache-adaptive"),
        not(feature = "numa-aware")
    )))]
    let _ = (run, arm, scenario, pre, dense_ns);
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "large-cache-idle-release",
        not(feature = "large-cache-adaptive"),
        not(feature = "numa-aware")
    ))]
    {
        idle_tail_impl::<A>(run, arm, scenario, pre, dense_ns)
    }
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "large-cache-idle-release",
        not(feature = "large-cache-adaptive"),
        not(feature = "numa-aware")
    )))]
    {
        unreachable!("idle scenario rejected before workload")
    }
}

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
fn idle_tail_impl<A: ArmAlloc>(
    run: &mut super::Run,
    arm: Arm,
    scenario: &str,
    pre: &IdlePre,
    dense_ns: u128,
) -> u128 {
    let nopause = scenario == "large_dense_idle1_nopause";
    // P422 requirement 2: the ROOT `ops`/`checksum`/`ns_per_op` fields of an
    // idle row must describe ONLY the large_dense phase. The dense-phase
    // counters are snapshotted here and RESTORED after the protocol tail (the
    // post-pause op and its free must not shift the published denominators),
    // so `enabled.rs` needs no per-field overrides: `run.ops`, `run.sum` and
    // the `smaps::per_op` denominator stay dense-only.
    let dense_ops = run.ops;
    let dense_checksum = run.sum;
    let dense_live = run.live;
    // Checkpoint 1: BEFORE the pause. Capture boundary mark 1 immediately
    // after it (fail-closed: a boundary error exits 2 BEFORE any JSON).
    let ck1 = checkpoint(arm);
    // Fail-closed requested-vs-resolved read-back (budget/headroom/interval/
    // rate/reuse + resolved mode) BEFORE the pause and before any JSON.
    verify_config_readback(arm, &ck1);
    let boundary1 = match aligned_vmem::AdviceCapture::boundary() {
        Ok(b) => b,
        Err(e) => die(&format!(
            "AdviceCapture::boundary (checkpoint 1) failed: {e}"
        )),
    };
    // Step 2: the fixed quiet pause, its own separately-timed row; control C
    // performs NO wait.
    let pause_ns = if nopause {
        0u128
    } else {
        let t = Instant::now();
        std::thread::sleep(Duration::from_millis(PAUSE_MS));
        t.elapsed().as_nanos()
    };
    // Checkpoint 2: AFTER the pause / BEFORE the op, then boundary mark 2:
    // the start of the single post-pause op window.
    let ck2 = checkpoint(arm);
    verify_config_readback(arm, &ck2);
    let boundary2 = match aligned_vmem::AdviceCapture::boundary() {
        Ok(b) => b,
        Err(e) => die(&format!(
            "AdviceCapture::boundary (checkpoint 2) failed: {e}"
        )),
    };
    // Step 3: EXACTLY ONE post-pause Large operation (never an alloc/free
    // pair: one owner event = one decay tick, P416 §8). The timed slice is
    // the allocation PLUS the operation-level payload touches (the dense
    // phase's own deterministic page-touch helper), so the op timer covers
    // the resulting page faults. Exactly one allocator allocation happens
    // inside the timer; the free runs only after checkpoint 3.
    let t = Instant::now();
    let p = run.alloc::<A>(POST_PAUSE_BYTES);
    super::scenarios::touch_pages(&mut *run, p, 0, POST_PAUSE_BYTES);
    let op_ns = t.elapsed().as_nanos();
    // Checkpoint 3: AFTER the op / BEFORE the free (P416 §8), then boundary
    // mark 3: the end of the single post-pause op window.
    let ck3 = checkpoint(arm);
    verify_config_readback(arm, &ck3);
    let boundary3 = match aligned_vmem::AdviceCapture::boundary() {
        Ok(b) => b,
        Err(e) => die(&format!(
            "AdviceCapture::boundary (checkpoint 3) failed: {e}"
        )),
    };
    // Free the object AFTER the third snapshot (part of the protocol tail,
    // outside every timer above).
    run.free::<A>(p, POST_PAUSE_BYTES);
    // Release oracle: snapshot the capture and classify RELEASED events by
    // their cause tag AND their event position against the boundary marks
    // (this thread quiescent; single-threaded judge).
    let snap = match aligned_vmem::AdviceCapture::snapshot() {
        Ok(s) => s,
        Err(e) => die(&format!("AdviceCapture::snapshot failed: {e}")),
    };
    if snap.encoding_version != 2 {
        die(&format!(
            "AdviceCapture encoding version {} != tagged version 2",
            snap.encoding_version
        ));
    }
    if snap.boundary < boundary3 {
        die(&format!(
            "AdviceCapture boundary shrank: snapshot boundary {} < checkpoint-3 boundary {boundary3}",
            snap.boundary
        ));
    }
    const CAUSE_IDLE: u8 = sefer_alloc_core::AdviceReleaseCause::IDLE_RELEASE;
    const CAUSE_FIFO: u8 = sefer_alloc_core::AdviceReleaseCause::FIFO_ADMISSION;
    const CAUSE_LAZY: u8 = sefer_alloc_core::AdviceReleaseCause::LAZY_DECAY;
    const CAUSE_TRIM: u8 = sefer_alloc_core::AdviceReleaseCause::TRIM;
    // Whole-run counters (reconciliation scope) ...
    let mut idle_events = 0u64;
    let mut idle_confirmed = 0u64;
    let mut idle_large = 0u64;
    let mut idle_lengths: Vec<u64> = Vec::new();
    let mut idle_usables: Vec<u64> = Vec::new();
    let (mut fifo_events, mut lazy_events, mut trim_events, mut unspecified_events) =
        (0u64, 0u64, 0u64, 0u64);
    // ... and the DISJOINT window classifiers (attribution scope), split at
    // the checkpoint boundaries: dense phase `[0, boundary1)`, the pause /
    // checkpoint-2 window `[boundary1, boundary2)`, single post-pause op
    // `[boundary2, boundary3)`, everything at/after checkpoint 3
    // `[boundary3, end)`.
    let (mut idle_events_dense, mut idle_confirmed_dense) = (0u64, 0u64);
    let (mut _idle_events_pause, mut _idle_confirmed_pause) = (0u64, 0u64);
    let (mut idle_events_window, mut idle_confirmed_window) = (0u64, 0u64);
    let (mut idle_events_post_ckpt3, mut idle_confirmed_post_ckpt3) = (0u64, 0u64);
    // Population-split usable-byte totals: the whole-run total sums over ALL
    // attempted-tagged idle events; the op-window list/total only over events
    // with capture index in [boundary2, boundary3). DISTINCT populations.
    let mut idle_usable_whole_run_total = 0u64;
    let mut idle_usables_window: Vec<u64> = Vec::new();
    let mut idle_usable_window_total = 0u64;
    for (index, rec) in snap.records.iter().enumerate() {
        let index = index as u64;
        if rec.kind() != aligned_vmem::AdviceEvent::RELEASED {
            continue;
        }
        match rec.release_cause() {
            CAUSE_IDLE => {
                idle_events += 1;
                idle_large += u64::from(rec.large_release());
                let confirmed = rec.confirmed_release();
                if confirmed {
                    idle_confirmed += 1;
                }
                idle_lengths.push(rec.words()[2]);
                let usable = rec.release_usable();
                idle_usables.push(usable);
                idle_usable_whole_run_total = idle_usable_whole_run_total.saturating_add(usable);
                if index >= boundary2 && index < boundary3 {
                    idle_usables_window.push(usable);
                    idle_usable_window_total = idle_usable_window_total.saturating_add(usable);
                }
                match () {
                    _ if index < boundary1 => {
                        idle_events_dense += 1;
                        if confirmed {
                            idle_confirmed_dense += 1;
                        }
                    }
                    _ if index < boundary2 => {
                        _idle_events_pause += 1;
                        if confirmed {
                            _idle_confirmed_pause += 1;
                        }
                    }
                    _ if index < boundary3 => {
                        idle_events_window += 1;
                        if confirmed {
                            idle_confirmed_window += 1;
                        }
                    }
                    _ => {
                        idle_events_post_ckpt3 += 1;
                        if confirmed {
                            idle_confirmed_post_ckpt3 += 1;
                        }
                    }
                }
            }
            CAUSE_FIFO => fifo_events += 1,
            CAUSE_LAZY => lazy_events += 1,
            CAUSE_TRIM => trim_events += 1,
            _ => unspecified_events += 1,
        }
    }
    let idle_releases_after =
        sefer_alloc::alloc_core::AllocCore::dbg_large_cache_idle_release_count();
    let attempted_delta = idle_releases_after.saturating_sub(pre.idle_releases_before);
    let conflicts_delta =
        sefer_alloc::alloc_core::AllocCore::dbg_large_cache_idle_interval_zero_conflicts()
            .saturating_sub(pre.idle_conflicts_before);
    let idle_failed_unknown = attempted_delta.saturating_sub(idle_confirmed);
    // Fail-closed verification (BEFORE any JSON output). Reconciliation is
    // WHOLE-RUN (counter delta vs all tagged events); attribution is
    // windowed (see module docs).
    if conflicts_delta != 0 {
        die(&format!(
            "idle x decay_interval==0 conflict events observed: {conflicts_delta}"
        ));
    }
    if attempted_delta != idle_events {
        die(&format!(
            "cause mismatch: attempted-counter delta {attempted_delta} != tagged IDLE_RELEASE events {idle_events}"
        ));
    }
    if nopause {
        // No-pause control C: ZERO releases attributable to the idle policy
        // over the WHOLE control run (whole-run tagged count, not only the
        // single-op window) — no wait means no decay interval can elapse.
        if idle_events != 0 {
            die(&format!(
                "no-pause control produced {idle_events} idle-cause releases over the WHOLE run (must be 0; single-op-window subset: {idle_events_window}, dense-phase: {idle_events_dense}, post-checkpoint-3: {idle_events_post_ckpt3})"
            ));
        }
    } else if matches!(arm, Arm::Mi) {
        // Context arm without a sefer heap: no idle policy can exist.
        if idle_events != 0 {
            die(&format!(
                "mi context arm produced {idle_events} idle-cause releases (must be 0; no sefer heap)"
            ));
        }
    } else if matches!(arm, Arm::Sefer | Arm::SeferCache1g | Arm::SeferCache2g) {
        // Lazy controls (control A and the paired P381-profile Lazy controls):
        // no idle policy exists in Lazy mode — zero over the whole run.
        if idle_events != 0 {
            die(&format!(
                "Lazy control produced {idle_events} idle-cause releases (must be 0)"
            ));
        }
    } else if treatment_arm(arm) {
        // Treatment B: >= 1 confirmed native release in the SINGLE post-pause
        // op window, attributable to that one operation.
        if idle_events_window == 0 {
            die(&format!(
                "treatment produced no idle-caused release event in the single post-pause op window (whole-run tagged events: {idle_events}, dense-phase: {idle_events_dense}, post-checkpoint-3: {idle_events_post_ckpt3})"
            ));
        }
        if idle_confirmed_window == 0 {
            die("treatment single-op window had no confirmed native release");
        }
    } else {
        unreachable!("protocol_arm admits only the arms handled above");
    }
    // Restore the dense-phase counters: the root `ops` / `checksum` /
    // `ns_per_op` (and the `smaps::per_op` denominator) of an idle row
    // describe ONLY the large_dense phase; the post-pause op and its free
    // must not shift them (P422 requirement 2).
    run.ops = dense_ops;
    run.sum = dense_checksum;
    run.live = dense_live;
    // Publish: appended `"idle_protocol"` object only. `json` is stored for
    // the end-of-run suffix.
    let arm_kind = if matches!(arm, Arm::Sefer) {
        "lazy_control"
    } else if matches!(arm, Arm::SeferCache1g) {
        "lazy_control_cache1g"
    } else if matches!(arm, Arm::SeferCache2g) {
        "lazy_control_cache2g"
    } else if matches!(arm, Arm::Mi) {
        "mi_context_no_sefer_heap"
    } else {
        "idle_treatment"
    };
    let cache_profile = match arm {
        Arm::SeferIdle1 => "default_budget",
        Arm::SeferCache1g | Arm::SeferCache1gIdle1 => "cache1g",
        Arm::SeferCache2g | Arm::SeferCache2gIdle1 => "cache2g",
        _ => "none",
    };
    let json = format!(
        concat!(
            r#","idle_protocol":{{"scenario_kind":"{}","arm_kind":"{}","cache_profile":"{}","#,
            r#""timing_kind":"instrumented_wall_ns","pause_in_op_timing":false,"#,
            r#""dense_phase_ns":{},"dense_ops":{},"dense_checksum":{},"#,
            r#""pause_requested_ms":{},"pause_actual_ns":{},"#,
            r#""post_pause_op_bytes":{},"post_pause_op_ns":{},"post_pause_op_touches_payload":true,"#,
            r#""raw_requested_budget_bytes":{},"raw_requested_headroom_bytes":{},"requested_mode":{},"resolved_mode_readback":{},"saved_budget_bytes":{},"effective_budget_bytes":{},"#,
            r#""headroom_bytes":{},"decay_interval_ms":{},"decay_rate_bp":{},"reuse_factor":{},"#,
            r#""cache_usable_bytes":[{}, {}, {}],"total_slots":[{}, {}, {}],"#,
            r#""rss_bytes":[{}, {}, {}],"peak_rss_bytes":[{}, {}, {}],"#,
            r#""rss_delta_after_pause_bytes":{},"rss_delta_after_op_bytes":{},"#,
            r#""release_oracle":{{"encoding_version":{},"capture_boundary":{},"#,
            r#""checkpoint_boundaries":[{}, {}, {}],"#,
            r#""idle_attempted_counter_delta":{},"idle_tagged_events":{},"idle_confirmed":{},"idle_failed_unknown":{},"#,
            r#""idle_events_dense_phase":{},"idle_confirmed_dense_phase":{},"#,
            r#""idle_events_single_op_window":{},"idle_confirmed_single_op_window":{},"#,
            r#""idle_events_after_checkpoint3":{},"idle_confirmed_after_checkpoint3":{},"#,
            r#""idle_large_events":{},"idle_mapping_lengths":[{}],"#,
            r#""idle_release_usable":[{}],"idle_release_usable_whole_run_total":{},"#,
            r#""idle_release_usable_single_op_window":[{}],"idle_release_usable_single_op_window_total":{},"#,
            r#""fifo_admission_events":{},"lazy_decay_events":{},"trim_events":{},"unspecified_events":{},"#,
            r#""adaptive_slot_caveat":"idle build excludes large-cache-adaptive: 8 base slots plus up to 32 large-cache-extended sidecar slots (40 total when materialized), versus the adaptive 8+248=256 learned-activation layout — not an exact P381 adaptive slot-count reproduction","#,
            r#""interval_zero_conflicts_delta":{}}}}}"#
        ),
        scenario,
        arm_kind,
        cache_profile,
        dense_ns,
        dense_ops,
        dense_checksum,
        if nopause { 0 } else { PAUSE_MS },
        pause_ns,
        POST_PAUSE_BYTES,
        op_ns,
        opt_json(ck1.raw_requested_budget),
        opt_json(ck1.raw_requested_headroom),
        opt_str_json(ck1.requested_mode),
        opt_str_json(ck1.mode_readback),
        opt_json(ck1.saved_budget),
        opt_json(ck1.effective_budget),
        ck1.headroom_bytes,
        ck1.decay_interval_ms,
        ck1.decay_rate_bp,
        ck1.reuse_factor,
        opt_json(ck1.cached_used),
        opt_json(ck2.cached_used),
        opt_json(ck3.cached_used),
        ck1.total_slots,
        ck2.total_slots,
        ck3.total_slots,
        ck1.rss_bytes,
        ck2.rss_bytes,
        ck3.rss_bytes,
        opt_json(ck1.peak_rss_bytes),
        opt_json(ck2.peak_rss_bytes),
        opt_json(ck3.peak_rss_bytes),
        ck2.rss_bytes.wrapping_sub(ck1.rss_bytes) as i64,
        ck3.rss_bytes.wrapping_sub(ck2.rss_bytes) as i64,
        snap.encoding_version,
        snap.boundary,
        boundary1,
        boundary2,
        boundary3,
        attempted_delta,
        idle_events,
        idle_confirmed,
        idle_failed_unknown,
        idle_events_dense,
        idle_confirmed_dense,
        idle_events_window,
        idle_confirmed_window,
        idle_events_post_ckpt3,
        idle_confirmed_post_ckpt3,
        idle_large,
        uarr_json(&idle_lengths),
        uarr_json(&idle_usables),
        idle_usable_whole_run_total,
        uarr_json(&idle_usables_window),
        idle_usable_window_total,
        fifo_events,
        lazy_events,
        trim_events,
        unspecified_events,
        conflicts_delta,
    );
    store_json(&json);
    // The row's wall_ns / ns_per_op cover ONLY the dense phase (see module
    // docs); the pause and the op are separate rows/steps. `run.ops` /
    // `run.sum` / `run.live` were restored to the dense-phase snapshot above,
    // so the root JSON fields and the `smaps::per_op` denominator are
    // dense-only without further overrides.
    dense_ns
}

static IDLE_JSON: std::sync::OnceLock<std::sync::Mutex<Option<String>>> =
    std::sync::OnceLock::new();

/// Stores the finished `idle_protocol` object for the end-of-run suffix.
/// Only the gate-on rows ever call it (the gate-off rows die in `begin`).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
fn store_json(json: &str) {
    let cell = IDLE_JSON.get_or_init(|| std::sync::Mutex::new(None));
    if let Ok(mut slot) = cell.lock() {
        *slot = Some(json.to_owned());
    }
}

/// End-of-run JSON suffix: the stored `idle_protocol` object. Fail-closed:
/// an idle row (`idle_row`, true iff the scenario matched an idle protocol
/// row) with NO stored record dies with exit code 2 BEFORE the run prints
/// its JSON — a missing suffix can never silently pass as a control row.
/// Empty suffix for every non-idle row (existing rows keep byte-identical
/// JSON).
pub(super) fn json_suffix(os: String, idle_row: bool) -> String {
    match IDLE_JSON
        .get()
        .and_then(|c| c.lock().ok())
        .and_then(|s| s.clone())
    {
        Some(j) => format!("{os}{j}"),
        None => {
            if idle_row {
                die("idle row reached the JSON suffix with no stored idle_protocol record");
            }
            os
        }
    }
}
