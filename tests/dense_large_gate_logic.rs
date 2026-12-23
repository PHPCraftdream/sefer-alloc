//! `dense-large-huge` (task #592): the gate's state machine, without any
//! system call, so it runs under miri too.
#![cfg(all(
    feature = "alloc-global",
    feature = "dense-large-huge",
    feature = "internals"
))]

use sefer_alloc::alloc_core::dense_large_gate::DenseLargeGate;

fn gate() -> DenseLargeGate {
    let mut g = DenseLargeGate::new();
    g.set_eligible(true);
    g
}

fn open() -> DenseLargeGate {
    let mut g = gate();
    g.sample(true);
    g.sample(true);
    g
}

/// Large allocations until the next fresh mapping is a check.
fn until_check(g: &mut DenseLargeGate) -> u32 {
    let checks = g.stats().checks;
    let mut n = 0;
    while g.stats().checks == checks {
        n += 1;
        g.note_large_alloc();
        g.fresh_mapping(true, true);
        assert!(n <= 5000, "no check");
    }
    n
}

/// Mutants: one dense block opens; three are needed.
#[test]
fn two_dense_blocks_open() {
    let mut g = gate();
    g.sample(true);
    assert!(!g.stats().open && !g.fresh_mapping(true, true));
    g.sample(true);
    assert!(g.stats().open && g.fresh_mapping(true, true));
    assert_eq!(g.stats().opened, 1);
}

/// Mutant: every sample counts as dense.
#[test]
fn sparse_blocks_never_open() {
    let mut g = gate();
    for _ in 0..1000 {
        g.note_large_alloc();
        g.sample(false);
        assert!(!g.fresh_mapping(true, true));
    }
    assert_eq!((g.stats().opened, g.stats().checks), (0, 0));
}

/// Mutants: a closed gate watches every block; the pause has no cap; a dense
/// block does not end it.
#[test]
fn a_closed_gate_watches_ever_fewer_sparse_blocks() {
    let mut g = gate();
    let mut watched = Vec::new();
    for i in 1..=100 {
        g.watch(i * 4096, 4096);
        if g.watching() {
            watched.push(i);
            g.forget();
            g.sample(false);
        }
    }
    assert_eq!(watched, [1, 3, 7, 15, 31, 63, 95]);
    g.sample(true);
    g.watch(4096, 4096);
    assert!(g.watching());
}

/// Mutants: no doubling; no cap; a due check is advised.
#[test]
fn checks_back_off_from_64_to_1024() {
    let mut g = open();
    for want in [64, 128, 256, 512, 1024, 1024] {
        assert_eq!(until_check(&mut g), want);
    }
    assert_eq!(g.stats().checks, 6);
}

/// Mutant: a due check is lost when the allocations were cache hits.
#[test]
fn a_due_check_waits_for_a_fresh_mapping() {
    let mut g = open();
    for _ in 0..500 {
        g.note_large_alloc();
    }
    assert_eq!(g.stats().checks, 0);
    // Mutant: a block that cannot be judged takes the check.
    assert!(g.fresh_mapping(true, false));
    assert!(!g.fresh_mapping(true, true));
    assert!(g.fresh_mapping(true, true));
    assert_eq!(g.stats().checks, 1);
}

/// Mutants: a sparse sample keeps the period; the gate closes at 4 of 8, or
/// only at 6 of 8, or never.
#[test]
fn sparse_checks_reset_the_period_and_close() {
    let mut g = open();
    until_check(&mut g);
    until_check(&mut g);
    assert_eq!(g.period(), 256);
    for _ in 0..4 {
        g.sample(false);
    }
    assert!(g.stats().open);
    assert_eq!(g.period(), 64);
    g.sample(false);
    assert!(!g.stats().open && !g.fresh_mapping(true, true));
    assert_eq!(g.stats().closed, 1);
    // Mutant: the earlier dense blocks still count.
    g.sample(true);
    assert!(!g.stats().open);
    g.sample(true);
    assert!(g.stats().open);
}

/// Mutant: the window never forgets.
#[test]
fn a_half_sparse_mix_stays_open() {
    let mut g = open();
    for i in 0..100 {
        g.sample(i % 2 == 0);
    }
    assert!(g.stats().open);
}

/// Mutants: eligibility or a non-default policy is ignored.
#[test]
fn switched_off_gate_neither_advises_nor_watches() {
    let mut g = open();
    assert!(!g.fresh_mapping(false, true), "a non-default policy wins");
    g.set_eligible(false);
    assert!(!g.fresh_mapping(true, true));
    g.watch(1 << 20, 4096);
    g.settle();
    assert_eq!(g.stats().samples, 2);
}

/// Mutant: the next thread inherits an open gate.
#[test]
fn reset_closes_and_keeps_counters() {
    let mut g = open();
    g.reset();
    assert!(!g.stats().open && g.stats().eligible);
    assert_eq!((g.stats().opened, g.stats().samples), (1, 2));
    g.sample(true);
    assert!(!g.stats().open);
}
