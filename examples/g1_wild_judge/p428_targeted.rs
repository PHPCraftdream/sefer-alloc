//! P428/task-#414 targeted free-window marker setup for the `grow64` /
//! `growmix` judge scenarios — moved VERBATIM out of `enabled.rs`
//! (file-length limit): the gated logical-ID vector creation and the whole
//! `growmix` targeted-marker arm body. Identical cfg gates, call order,
//! RNG behavior, JSON shape and timing semantics — no measurement rule is
//! touched; see the comments at the former call sites in `enabled.rs`.

use super::arm::Arm;
use super::arm_alloc::ArmAlloc;
use super::phase_diag;
use super::run::Run;
use super::scenarios;
use super::slow_path_diag;

/// P467 fix: the ID vector is created ONLY under the targeted
/// diag runtime gate (`slow_path_diag::callgrind_free_gate()`);
/// every other `bench-internals` build (gate false) passes `None`
/// and never allocates the ID array. The `bench-internals`
/// cfg keeps clean builds free of the Vec entirely; the runtime
/// `Option` is reborrowed via `as_mut`/`as_deref_mut`, never moved.
pub(super) fn target_ids() -> Option<Vec<u32>> {
    #[cfg(feature = "bench-internals")]
    let ids: Option<Vec<u32>> = if slow_path_diag::callgrind_free_gate() {
        Some(Vec::new())
    } else {
        None
    };
    #[cfg(not(feature = "bench-internals"))]
    let ids: Option<Vec<u32>> = None;
    ids
}

/// The `growmix` targeted marker arm body (verbatim from `enabled.rs`):
/// fills `v` (collecting the parallel logical-ID vector via
/// `p428_ids.as_deref_mut()`), then — under the diagnostic gate — arms the
/// P461 flush-ablation window, times ONLY the marker interval and closes
/// the post-marker counter window; off-gate builds keep the exact original
/// direct shuffle + `free_all` calls.
pub(super) fn growmix_marker<A: ArmAlloc>(
    run: &mut Run,
    r: &mut scenarios::Rng,
    arm: Arm,
    size: f64,
) {
    let mut v = Vec::new();
    let mut ids = target_ids();
    // `grow_mix` takes `&mut Option<&mut Vec<u32>>` so it reborrows the
    // binding instead of moving it (no `needless_option_as_deref`); the
    // binding stays available for the `bench-internals` digest re-merge
    // below, hence `mut` in every cfg.
    let mut p428_ids = ids.as_mut();
    scenarios::grow_mix::<A>(run, r, size, &mut v, &mut p428_ids);
    // Task #401: targeted free-window Callgrind diagnostic — the
    // marker wraps EXACTLY the interval just after `fill_complete`
    // (marked inside `grow_mix` above) up to (excluding) the P421
    // end hook `free_complete`, which runs as the FIRST action after
    // the marker returns, outside collection and BEFORE the
    // post-marker counter snapshot: shuffle, then the `free_all`
    // workload teardown. Counter snapshots sit strictly OUTSIDE the
    // marker call. Untargeted builds (gate
    // false) keep the exact original direct calls below.
    if slow_path_diag::callgrind_free_gate() {
        // P496/task #436: a separate diagnostic-only marker; while it is
        // active the P428 path below is not entered, so the P428 decisive
        // metrics never read a P496 run. One `active()` read per marker.
        if super::p496_route_diag::active() {
            super::p496_route_diag::growmix_window::<A>(run, r, &mut v);
            if phase_diag::PHASE_DIAG {
                phase_diag::mark_free_complete();
            }
            return;
        }
        let pre = slow_path_diag::free_interval_begin(arm);
        // P428 (task #414): prepare the ID permutation STRICTLY
        // BEFORE the ablation arming and the timed marker: copy the
        // real RNG's current state (`Rng(r.0)` — the state is
        // untouched), shuffle the ID copy with the existing `shuffle`
        // routine, and digest the ordered IDs (4-byte LE FNV-1a)
        // outside the window. The later timed shuffle of the blocks
        // uses the real RNG from the same state, hence makes the
        // identical Fisher-Yates choices, so the digest is exactly
        // the logical free order of the IDs. No digest arithmetic
        // happens per free inside the marker.
        #[cfg(feature = "bench-internals")]
        if let Some(ids) = ids.as_mut() {
            let mut rc = scenarios::Rng(r.0);
            scenarios::shuffle(&mut rc, ids);
            slow_path_diag::order_id_digest_set(slow_path_diag::order_id_digest_of(ids));
        }
        // P461 (task #410): arm the flush-ablation window BEFORE the marker; capacity = `v.len()` + fixed slack (`slow_path_diag`).
        #[cfg(feature = "bench-internals")]
        let _ = slow_path_diag::flush_ablate_begin(
            arm,
            v.len() + slow_path_diag::FLUSH_ABLATE_CAP_SLACK,
        );
        // P467: fold decision read ONCE, OUTSIDE the marker and
        // BEFORE the `flush_ablate_time_start` timer, so the
        // process-once env read never lands in
        // `free_window_ns`/`full_window_ns` or the marker's outer
        // boundaries.
        #[cfg(feature = "bench-internals")]
        let p467_fold_on = slow_path_diag::free_order_fold_enabled();
        #[cfg(not(feature = "bench-internals"))]
        let p467_fold_on = false;
        // P461: `free_window_ns` times ONLY the marker body — the
        // P421 hook and the counter snapshots below stay OUTSIDE.
        #[cfg(feature = "bench-internals")]
        let p461_t0 = slow_path_diag::flush_ablate_time_start();
        scenarios::callgrind_free_growmix_interval::<A>(run, r, &mut v, p467_fold_on);
        #[cfg(feature = "bench-internals")]
        slow_path_diag::flush_ablate_time_stop(p461_t0);
        // P421 END boundary hook runs as the FIRST action after the
        // marker returns (outside Callgrind collection), BEFORE the
        // post-marker counter snapshot below; label unchanged.
        if phase_diag::PHASE_DIAG {
            phase_diag::mark_free_complete();
        }
        // Post-marker counter snapshot (outside the marker; after the
        // P421 END mark, which performs no allocator activity for the
        // counters).
        slow_path_diag::free_interval_end(arm, &pre);
        // P461: `free_window_ns` was closed immediately after the
        // marker above; the diverted-flush replay runs strictly
        // post-timer in `flush_ablation_json`.
    } else {
        scenarios::shuffle(r, &mut v);
        scenarios::free_all::<A>(run, v);
    }
}
