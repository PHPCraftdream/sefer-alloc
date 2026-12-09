//! Actual-source policy-gradient training semantics for the THP estimator.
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

use math::{LargeThpGradient, LargeThpShare};
use thp_learning_cell::ThpLearningCell;

#[test]
fn estimator_trains_with_runtime_gradient_not_first_config_gradient() {
    // Model the version-resolved runtime tuple: after publication the runtime
    // EAGER gradient takes precedence over the first-config CAUTIOUS gradient.
    let config_gradient = LargeThpGradient::CAUTIOUS;
    let runtime_gradient = LargeThpGradient::EAGER;
    let observation = LargeThpShare::from_raw(LargeThpShare::SCALE / 4);
    let trained = ThpLearningCell::new();
    let wrong_gradient_mutant = ThpLearningCell::new();

    for _ in 0..8 {
        assert!(trained
            .try_observe_with_prior(&runtime_gradient, observation)
            .is_some());
        assert!(wrong_gradient_mutant
            .try_observe_with_prior(&config_gradient, observation)
            .is_some());
    }

    assert_ne!(
        trained.snapshot(),
        wrong_gradient_mutant.snapshot(),
        "asymmetric fall rates must make wrong-gradient training observable"
    );
    assert!(trained.snapshot().e_raw() > wrong_gradient_mutant.snapshot().e_raw());
}
