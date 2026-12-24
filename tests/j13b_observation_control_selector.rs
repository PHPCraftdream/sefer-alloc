//! J13b: the control selector of the Large THP observation
//! (`LargeThpControlSelector::decision_at`, `bounded_mix`), compiled from the
//! source file.

#[allow(dead_code)]
#[path = "../crates/core/sefer-policy/src/policy/large_thp_observation/mod.rs"]
mod large_thp_observation;

use large_thp_observation::bounded_mix::bounded_mix;
use large_thp_observation::large_thp_control_selector::LargeThpControlSelector as Selector;

const COHORT: u64 = Selector::COHORT_LEN;

fn controls(seed: u64, ordinals: impl Iterator<Item = u64>) -> usize {
    ordinals
        .filter(|&ordinal| Selector::decision_at(seed, ordinal))
        .count()
}

/// Rejects: a cohort with no control or with two, for extreme seeds and in the
/// last cohort before the counter wraps too.
#[test]
fn every_aligned_cohort_has_one_control() {
    assert_eq!(COHORT, 8);
    let last = u64::MAX / COHORT;
    for seed in [0, 1, 0xABCD, u64::from(u32::MAX), u64::MAX] {
        for cohort in (0..512).chain(last - 3..=last) {
            let first = cohort * COHORT;
            assert_eq!(
                controls(seed, first..=first + (COHORT - 1)),
                1,
                "seed {seed}, cohort {cohort}"
            );
        }
    }
}

/// Rejects: a fixed position inside the cohort, and a seed that is ignored.
#[test]
fn the_position_depends_on_the_cohort_and_the_seed() {
    let positions = |seed| -> Vec<u64> {
        (0..512 * COHORT)
            .filter(|&ordinal| Selector::decision_at(seed, ordinal))
            .map(|ordinal| ordinal % COHORT)
            .collect()
    };
    let zero = positions(0);
    for position in 0..COHORT {
        assert!(zero.contains(&position), "position {position} never drawn");
    }
    assert_ne!(zero, positions(1));
}

/// The bound holds per aligned cohort only: a window across a boundary may hold
/// two controls.
#[test]
fn a_window_across_a_boundary_can_hold_two_controls() {
    assert!((0..4096 * COHORT).any(|first| controls(0, first..first + COHORT) == 2));
}

/// Rejects: a mix that maps two seeds, or two cohorts, to one value.
#[test]
fn the_mix_separates_seeds_and_streams() {
    assert_ne!(bounded_mix(0, 0), bounded_mix(1, 0));
    assert_ne!(bounded_mix(0, u64::MAX), bounded_mix(1, u64::MAX));
    for seed in [0, 1, u64::MAX] {
        assert_ne!(bounded_mix(seed, 0), bounded_mix(seed, 1));
        assert_ne!(bounded_mix(seed, u64::MAX - 1), bounded_mix(seed, u64::MAX));
    }
}
