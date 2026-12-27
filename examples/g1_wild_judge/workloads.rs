//! Scenario dispatch for the judge — the `match` on the scenario name that
//! drives the measured workload (moved verbatim out of `enabled.rs`,
//! structure-limit split); identical arm/scenario coverage, RNG order and
//! diagnostic hooks. Returns the idle dense-phase timer (`None` everywhere
//! except the idle rows), exactly as the inline block did.

use super::aligned_scenarios;
use super::arm_alloc::ArmAlloc;
use super::frag_mix;
use super::idle_diag;
use super::pre_timer::PreTimer;
use super::run::Run;
use super::scenarios::Rng;
use super::small_handoff;
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]
use super::SEFER;
use super::{
    arm::Arm, compact_prefix_diag, p428_targeted, p448_no_flush, phase_diag, scenarios, GIB,
};
use std::time::Instant;

#[allow(clippy::too_many_arguments)]
// `pre_timer` is consumed only by the cfg-gated P222 regrow block; the import
// above and this parameter go unused together under the other cfg combinations.
#[allow(unused_variables)]
pub(super) fn run_workload<A: ArmAlloc>(
    a: &[String],
    arm: Arm,
    p448_on: bool,
    scale: f64,
    mut r: Rng,
    run: &mut Run,
    pre_timer: &mut PreTimer,
    idle_pre: &super::idle_diag::IdlePre,
) -> Option<u128> {
    // P422: idle rows publish the dense-phase timer, not the protocol-spanning one (idle_diag.rs).
    let mut idle_wall_ns: Option<u128> = None;
    match a[1].as_str() {
        // Task #401: `grow64` routes through the free-window Callgrind marker
        // (targeted diagnostic builds only; `grow1k` below passes `false`).
        "grow64" => {
            if p448_on {
                p448_no_flush::run_scenario::<A>(run, &mut r, "grow64");
            } else {
                // P467 fix: ID vector created only under the targeted diag gate (see p428_targeted.rs).
                let mut p428_ids = p428_targeted::target_ids();
                scenarios::grow_fixed::<A>(run, 64, GIB * scale, true, p428_ids.as_mut());
            }
        }
        "grow1k" => {
            // Untargeted scenario: NO ID vector (never allocated, no pushes).
            scenarios::grow_fixed::<A>(run, 1024, GIB * scale, false, None);
        }
        "growmix" => {
            if p448_on {
                p448_no_flush::run_scenario::<A>(run, &mut r, "growmix");
            } else {
                // Task #401/P428: ID-vector collection plus targeted free-window marker (p428_targeted.rs).
                p428_targeted::growmix_marker::<A>(run, &mut r, arm, GIB * scale);
            }
        }
        "regrow" => {
            let half = GIB * scale / 2.0;
            let mut v = Vec::new();
            scenarios::grow_mix::<A>(run, &mut r, half, &mut v, &mut None);
            // P504: first-fill count; lifetime seg_reserved includes the second phase.
            compact_prefix_diag::record_fill_boundary();
            let mut keep = Vec::with_capacity(v.len());
            for (i, b) in v.into_iter().enumerate() {
                if i % 2 == 1 {
                    run.free::<A>(b.0, b.1);
                } else {
                    keep.push(b);
                }
            }
            // Task #389: partial-free boundary (a real regrow milestone:
            // even-index blocks freed, keepers retained); compile-time gated
            // by PHASE_DIAG (build-time `WJ_PHASE_DIAG`).
            if phase_diag::PHASE_DIAG {
                phase_diag::mark_partial_free();
            }
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit"
            ))]
            {
                pre_timer.p222.2 = proc_memstat::snapshot().rss / 1024;
                if matches!(arm, Arm::Sefer) {
                    pre_timer.p222.3 = SEFER.dbg_current_pooled_count();
                }
            }
            scenarios::grow_mix::<A>(run, &mut r, half, &mut keep, &mut None);
            scenarios::free_all::<A>(run, keep);
        }
        // The pre-existing `large` body moved to scenarios.rs (duplicated into
        // `large_dense` with page touches added); identical RNG order, alloc/
        // free/replacement counts, sampling points and output bytes.
        "large" => scenarios::large::<A>(run, &mut r, scale),
        "burst" => {
            for _ in 0..(6_000.0 * scale) as usize {
                scenarios::burst::<A>(run, &mut r);
            }
        }
        "wild" => scenarios::wild::<A>(run, &mut r, scale, false),
        "phase" => scenarios::wild::<A>(run, &mut r, scale, true),
        "large_dense" => scenarios::large_dense::<A>(run, &mut r, scale),
        // P422 idle protocol: the EXACT unchanged `large_dense` body, then
        // (checkpoint) pause / no-pause, ONE Large op, checkpoints, free.
        // The published wall_ns covers ONLY the dense phase; see idle_diag.rs.
        "large_dense_idle1" | "large_dense_idle1_nopause" => {
            let dense_t = Instant::now();
            scenarios::large_dense::<A>(run, &mut r, scale);
            let dense_ns = dense_t.elapsed().as_nanos();
            idle_wall_ns = Some(idle_diag::idle_tail::<A>(
                run, arm, &a[1], idle_pre, dense_ns,
            ));
        }
        "vecgrow" => scenarios::vecgrow::<A>(run, scale),
        // P673 (task #618) hand-off workload: the loop timer is returned as a
        // `Some` wall-ns override after the consumer join; this is NOT an
        // idle row (arm_entry::timed classifies the idle flag by scenario
        // name, not by the override's presence).
        "large_handoff" => {
            let loop_ns = scenarios::large_handoff::<A>(run, &mut r, scale);
            idle_wall_ns = Some(loop_ns);
        }
        // Task #366: P337 realloc-chain scenarios (warm-up chain already ran
        // before the timer, outside the counter/advice window).
        "realloc_x2_cold" | "realloc_x2_warm" => scenarios::realloc_chain_x2::<A>(run),
        "realloc_x1p25" => scenarios::realloc_chain_x1p25::<A>(run),
        // Task #671: opt-in aligned scenarios — an explicit identical
        // Layout through the arm's allocator static (see aligned_scenarios.rs).
        "aligned_128" => aligned_scenarios::aligned_128(run, &mut r, scale),
        "aligned_64k" => aligned_scenarios::aligned_64k(run, &mut r, scale),
        // Task #671: opt-in producer-consumer hand-off; the FULL window runs
        // through the remote frees and the consumer join inside the scenario
        // itself, so no timer override and no arm_entry change (see
        // small_handoff.rs).
        "small_handoff" => small_handoff::small_handoff::<A>(run, &mut r, scale),
        // Task #671: opt-in fragmentation load; the FULL window runs through
        // the mixed-lifetime churn and the final drain inside the scenario
        // itself, so no timer override and no arm_entry change (see
        // frag_mix.rs).
        "frag_mix" => frag_mix::frag_mix::<A>(run, &mut r, scale),
        x => panic!("unknown scenario {x}"),
    }
    idle_wall_ns
}
