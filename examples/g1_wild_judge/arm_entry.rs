//! The one place where the arm is chosen: before the timer, once.

use std::time::Instant;

use super::arm::Arm;
use super::arm_alloc::ArmAlloc;
#[cfg(judge_extra_arms)]
use super::extra_arms::{Extra1Arm, Extra2Arm, Extra3Arm, Extra4Arm};
use super::idle_diag::IdlePre;
use super::per_arm::{
    MiArm, RegionR4mArm, RegionR64Arm, RegionR64gArm, SeferArm, SeferDefaultArm, SeferFastAdvArm,
    SeferPoolArm, SysArm,
};
use super::pre_timer::PreTimer;
use super::region_arm::Kind;
use super::run::Run;
use super::scenarios::{self, Rng};
use super::shared_arm::SharedArm;
use super::workloads;

/// The monomorphised code of one arm.
pub(super) struct Entry {
    pub(super) dispatch: &'static str,
    /// Untimed pre-timer preparation.
    pub(super) prepare: fn(&mut Run, &str),
    /// The timed window; returns `wall_ns` and whether it is an idle row.
    pub(super) timed: Timed,
}

type Timed = fn(&[String], Arm, bool, f64, Rng, &mut Run, &mut PreTimer, &IdlePre) -> (u128, bool);

pub(super) fn select(arm: Arm) -> Entry {
    match arm {
        Arm::Sefer => entry::<SeferArm>(),
        Arm::SeferDefault => entry::<SeferDefaultArm>(),
        Arm::SeferFastAdv => entry::<SeferFastAdvArm>(),
        #[cfg(feature = "large-region")]
        Arm::SeferRegionAlways => entry::<super::per_arm::SeferRegionAlwaysArm>(),
        Arm::Region(Kind::R64) => entry::<RegionR64Arm>(),
        Arm::Region(Kind::R64g) => entry::<RegionR64gArm>(),
        Arm::Region(Kind::R4m) => entry::<RegionR4mArm>(),
        Arm::SeferPool => entry::<SeferPoolArm>(),
        Arm::Mi => entry::<MiArm>(),
        Arm::Sys => entry::<SysArm>(),
        #[cfg(judge_extra_arms)]
        Arm::Extra1 => entry::<Extra1Arm>(),
        #[cfg(judge_extra_arms)]
        Arm::Extra2 => entry::<Extra2Arm>(),
        #[cfg(judge_extra_arms)]
        Arm::Extra3 => entry::<Extra3Arm>(),
        #[cfg(judge_extra_arms)]
        Arm::Extra4 => entry::<Extra4Arm>(),
        other => {
            SharedArm::set(other);
            entry::<SharedArm>()
        }
    }
}

fn entry<A: ArmAlloc>() -> Entry {
    Entry {
        dispatch: A::DISPATCH,
        prepare: scenarios::realloc_prepare::<A>,
        timed: timed::<A>,
    }
}

#[allow(clippy::too_many_arguments)]
fn timed<A: ArmAlloc>(
    a: &[String],
    arm: Arm,
    p448_on: bool,
    scale: f64,
    r: Rng,
    run: &mut Run,
    pre_timer: &mut PreTimer,
    idle_pre: &IdlePre,
) -> (u128, bool) {
    let t = Instant::now();
    let idle_wall_ns =
        workloads::run_workload::<A>(a, arm, p448_on, scale, r, run, pre_timer, idle_pre);
    // Stop the timer immediately after the scenario workload, before readback/diagnostics, so `wall_ns` measures only the measured region.
    // Idle rows substitute the dense-phase timer; the outer timer spans the pause and is deliberately discarded.
    // `large_handoff` returns an internal loop timer (P673 semantics) and is
    // NOT an idle row; every other `Some` override is an idle scenario.
    match idle_wall_ns {
        Some(ns) => (ns, a[1] != "large_handoff"),
        None => (t.elapsed().as_nanos(), false),
    }
}
