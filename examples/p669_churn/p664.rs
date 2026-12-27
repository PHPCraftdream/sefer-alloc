//! (prereg: docs/perf/p664_prereg.md). One fresh process per rep, launched
//! after building with `RUSTFLAGS='--cfg p664_measurement'` and
//! `--features 'production internals bench-internals'`: `p669_churn p664 1`
//! through `p669_churn p664 5`. P664 opts out of SeferAlloc as the process
//! global allocator for the ENTIRE dedicated process; explicit benchmark
//! `GLOBAL` calls remain direct. No mode-switch allocator ownership mismatch.
//! `seq` is stable and unique per case/arm in this producer. `hits` is branch
//! evidence from measurement-only probe counters, never timing; the sibling
//! `pools`/`exit` modules own the remaining prereg cases.
//!
//! `reuse_trim`: the enclosing `HeapRegistry::dbg_claim_lease_with_config`
//! call is the timed operation, `window_ns` the enclosing call window. The
//! FIRST claim of the fresh process materialises a slot (first-claim branch,
//! no trim → control); each later same-thread claim of the recycled slot runs
//! the re-claim `trim_for_recycle` (hit arm), observed by the exact full-drain
//! counter delta, claimed with the SAME shared `P664_CONFIG` (peak-retention
//! OFF) the GLOBAL singleton carries — a reused slot keeps the config planted
//! at first materialisation. `adaptive_scan` records the measured table loop
//! vs the early-return branch in ONE resettable free window; peak-retention
//! OFF makes the operative limit the bare base ceiling, so the first empty
//! edge loops and the later edges early-return.

use std::time::Instant;

/// The P664 probe observation tuple:
/// `(loop_entries, early_returns, max_loop_ns, max_early_ns)`.
fn scan_observations() -> (u64, u64, u64, u64) {
    sefer_alloc::alloc_core::dbg_p664_adaptive_scan_observations()
}

/// Emit one prereg-schema JSONL line (docs/perf/p664_prereg.md).
pub(super) fn emit(case: &str, rep: usize, seq: usize, hits: u64, ns: u128, window_ns: u128) {
    let os = if cfg!(windows) { "Windows" } else { "Linux" };
    assert!(ns <= window_ns, "single-call ns must sit inside its window");
    println!(
        "{{\"v\":1,\"os\":\"{os}\",\"case\":\"{case}\",\"rep\":{rep},\"seq\":{seq},\"hits\":{hits},\"ns\":{ns},\"window_ns\":{window_ns}}}"
    );
}

/// Run this module's two cases for one rep.
pub(super) fn run(rep: usize) {
    reuse_trim(rep);
    adaptive_scan(rep);
}

/// One claim wave: a fresh thread claims a lease, the claim call is timed
/// inside the thread, `hits` is the drain-pass delta across exactly the
/// claim. Returns `(claim_ns, hits, window_ns)`.
fn claim_wave() -> (u128, u64, u128) {
    let window = Instant::now();
    let before = super::GLOBAL.dbg_sidecar_ingress_stats().0;
    let start = Instant::now();
    // The same shared policy const as the GLOBAL singleton: a reused slot
    // already carries the config planted at its first materialisation, so the
    // re-claim must ask for the identical P664_CONFIG (peak-retention OFF) to
    // keep the slot's settings the measurement contract assumes.
    let lease =
        sefer_alloc::registry::HeapRegistry::dbg_claim_lease_with_config(super::P664_CONFIG);
    let ns = start.elapsed().as_nanos();
    let hits = super::GLOBAL.dbg_sidecar_ingress_stats().0 - before;
    assert!(lease.is_some(), "registry claim lease");
    drop(lease);
    (ns, hits, window.elapsed().as_nanos())
}

fn reuse_trim(rep: usize) {
    // Control: the FIRST claim of the fresh process materialises a slot —
    // the first-claim branch, no re-claim trim.
    let (ns, hits, window) = claim_wave();
    assert_eq!(hits, 0, "first claim of a fresh process must not re-claim");
    emit("reuse_trim", rep, 1, 0, ns, window);
    // Hit arm: each later claim of the recycled slot trims for recycle
    // (exactly one full drain pass per trim).
    for (seq, _) in (0..2).enumerate() {
        let (ns, hits, window) = claim_wave();
        assert!(hits >= 1, "re-claim must run trim_for_recycle once");
        emit("reuse_trim", rep, seq + 2, hits, ns, window);
    }
}

/// Blocks per 4 MiB `SEGMENT` unit at ~2 KiB per small block.
const BLOCKS_PER_SEGMENT: usize = 2048;

fn adaptive_scan(rep: usize) {
    // Bind this worker's heap first, then read the operative adaptive
    // ceiling through the existing direct benchmark API.
    let warm = super::take(super::size(0, 0));
    let ceiling = super::GLOBAL.dbg_current_adaptive_pool_ceiling();
    assert!(
        ceiling >= 1,
        "adaptive small pool disabled: nothing to scan"
    );
    // ONE free window, reset once, all four probe observations read from it.
    // P664_CONFIG turns peak-retention OFF, so `adaptive_pool_limit` is the
    // bare base ceiling and the peak-retention early guard is dead: the
    // FIRST empty edge below sees target < limit and runs the table loop
    // once (live_small >= limit saturates the target), and every later empty
    // edge early-returns through the base-ceiling branch — both arms come
    // from the same window. NOTE: coverage has NOT yet been verified by an
    // actual run.
    let blocks: Vec<_> = (0..(ceiling + 3) * BLOCKS_PER_SEGMENT)
        .map(|_| super::take(super::size(0, 1)))
        .collect();
    sefer_alloc::alloc_core::dbg_p664_adaptive_scan_reset();
    let start = Instant::now();
    for b in blocks {
        super::give(b);
    }
    let window = start.elapsed().as_nanos();
    let (loop_hits, early_hits, max_loop, max_early) = scan_observations();
    assert!(loop_hits > 0, "no adaptive table-loop entry observed");
    assert!(early_hits > 0, "no adaptive early-return observed");
    emit(
        "adaptive_scan",
        rep,
        1,
        loop_hits,
        u128::from(max_loop),
        window,
    );
    // The early-return control line: hits = 0, ns its own per-branch max.
    emit("adaptive_scan", rep, 2, 0, u128::from(max_early), window);
    super::give(warm);
}
