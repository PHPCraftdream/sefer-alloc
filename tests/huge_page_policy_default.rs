//! Isolated process-default getter behavior. This file is a separate
//! integration-test binary because the runtime policy is process-global and
//! cannot be reset after another test publishes it.

#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware")
))]

use sefer_alloc::{
    alloc_core::policy::large_thp_runtime::{ThpPolicyRuntime, ThpRuntime},
    HugePagePolicy, LargeThpGradient, LargeThpMode, SeferAlloc, ThpExtent, ThpOrigins,
};

#[path = "support/j13b_learning_math.rs"]
mod math;

#[allow(dead_code)]
mod policy {
    pub(crate) mod large_thp {
        pub(crate) use super::super::math::{LargeThpEstimator, LargeThpGradient, LargeThpShare};
    }
}

pub(crate) use core::sync::atomic::{AtomicU64, Ordering};

#[path = "../crates/core/sefer-policy/src/policy/large_thp_runtime/state/thp_learning_cell.rs"]
mod thp_learning_cell;

use math::{LargeThpGradient as TestGradient, LargeThpShare};
use thp_learning_cell::ThpLearningCell;

const MIB: usize = 1024 * 1024;

#[test]
fn getter_reports_effective_first_config_before_any_setter() {
    let config_tuple = {
        let mut thp = sefer_alloc::alloc_core::policy::large_thp_runtime::ThpTuple::DEFAULT;
        thp.mode = LargeThpMode::Always;
        thp.min_bytes = 4 * MIB;
        thp.budget_bytes = 2 * MIB;
        thp.gradient = LargeThpGradient::EAGER;
        thp.extent = ThpExtent::PayloadPrefix;
        thp.origins = ThpOrigins::Both;
        thp.huge_page_realloc_min_bytes = None;
        thp
    };

    assert!(ThpRuntime::publish(&config_tuple));

    let snapshot = SeferAlloc::huge_page_policy();
    assert_eq!(snapshot.version(), 0);
    assert_eq!(snapshot.policy(), HugePagePolicy::from_tuple(config_tuple));
    assert_eq!(snapshot.policy().gradient_value(), LargeThpGradient::EAGER);

    let token = ThpPolicyRuntime::encode_observation_token(1, 0);
    let (token_version, legacy_token) = ThpPolicyRuntime::decode_observation_token(token);
    assert_eq!((token_version, legacy_token), (0, 1));
    assert!(ThpPolicyRuntime::observation_is_current(token_version));
    assert_eq!(ThpRuntime::current().gradient, LargeThpGradient::EAGER);

    assert_eq!(
        ThpPolicyRuntime::observation_gradient(0),
        Some(LargeThpGradient::EAGER)
    );

    // Compare actual version-zero runtime learning against independent
    // actual-source cells fed the identical observations under each gradient.
    let eager = ThpLearningCell::new();
    let cautious = ThpLearningCell::new();
    let observations = [(1, 4), (3, 4), (1, 4), (2, 4), (3, 4), (1, 4)];
    for (resident, sampled) in observations {
        let share =
            LargeThpShare::from_raw((resident * LargeThpShare::SCALE as u64 / sampled) as u32);
        assert!(eager
            .try_observe_with_prior(&TestGradient::EAGER, share)
            .is_some());
        assert!(cautious
            .try_observe_with_prior(&TestGradient::CAUTIOUS, share)
            .is_some());
        ThpRuntime::note_valid_observation(8 * MIB, resident, sampled);
    }
    let telemetry = ThpRuntime::learning_telemetry();
    // 8 MiB belongs to request group 2 ([8, 32) MiB).
    assert_eq!(telemetry[2][0], u64::from(eager.snapshot().e_raw()));
    assert_eq!(telemetry[2][1], u64::from(eager.snapshot().m_raw()));
    assert_ne!(
        (telemetry[2][0], telemetry[2][1]),
        (
            u64::from(cautious.snapshot().e_raw()),
            u64::from(cautious.snapshot().m_raw())
        ),
        "default-CAUTIOUS mutant produces distinguishable runtime learning"
    );

    let v1 = ThpPolicyRuntime::set(&HugePagePolicy::new()).expect("setter publication");
    assert!(v1 > 0);
    assert_eq!(ThpPolicyRuntime::observation_gradient(0), None);
}
