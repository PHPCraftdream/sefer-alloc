//! P669 sibling module (task #664): direct Linux slab-pool probes.
//!
//! Drives the two 2 MiB huge-page slab pools of `sefer-segment` DIRECTLY
//! through the Linux-only `bench-internals` + `internals`
//! `#[doc(hidden)]` safe hooks (`sefer_alloc::alloc_core::pool_hooks`).
//! Each take is timed individually; its own reserve-counter delta is
//! captured. Samples are collected without emitting inside the window;
//! after every guard is dropped, both arms emit all observations as
//! `<case>, <rep>, <seq>, <hits>, <ns>, <window_ns>` rows.
//!
//! ONLY the known cases `leaf_reserve` and `sidecar_reserve` are emitted.
//! `hits` is each take's counter delta (asserted 0 or 1); every take is
//! asserted successful and every elapsed `ns` is floored to 1. No raw
//! pointers escape the hooks. NOT wired into `p669_churn` by this change;
//! the owner coordinates the parent. Requires
//! `--features internals,bench-internals,alloc-global`.

use sefer_alloc::alloc_core::pool_hooks::{
    leaf_pool_counts, leaf_pool_take, sidecar_pool_reserve_counts, sidecar_pool_take,
};

/// Safety cap on takes while hunting a reserve activation.
const MAX_TAKES: usize = 1 << 16;
/// Zero-delta takes captured after the reserve activation in each same window.
const ZERO_SAMPLES_AFTER_HIT: usize = 4;

/// One window: take one opaque guard at a time, time only the take (not
/// vector growth), capture its counter delta, then drop all guards after
/// the sample loop. Emit each sample only after the window is closed.
fn probe<G>(counter: impl Fn() -> usize, take: impl Fn() -> G, case: &'static str, rep: usize) {
    let window_start = std::time::Instant::now();
    let mut before = counter();
    let mut guards: Vec<G> = Vec::new();
    let mut samples: Vec<(u128, u64)> = Vec::new();
    let mut reserve_seen = false;
    for _ in 0..MAX_TAKES {
        let take_start = std::time::Instant::now();
        let guard = take();
        let ns = take_start.elapsed().as_nanos().max(1);
        let after = counter();
        let hits = u64::try_from(after - before).expect("pool counter went backwards");
        before = after;
        assert!(hits <= 1, "{case}: take observed {hits} reserves");
        if hits == 1 {
            assert!(!reserve_seen, "{case}: multiple reserve observations");
            reserve_seen = true;
        }
        samples.push((ns, hits));
        guards.push(guard);
        if reserve_seen
            && samples.iter().filter(|(_, h)| *h == 0).count() >= ZERO_SAMPLES_AFTER_HIT
            && samples
                .iter()
                .rev()
                .take(ZERO_SAMPLES_AFTER_HIT)
                .all(|(_, h)| *h == 0)
        {
            break;
        }
    }
    assert!(reserve_seen, "{case}: no reserve activation observed");
    assert!(!samples.is_empty(), "{case}: no take observations");
    for (i, (ns, hits)) in samples.iter().enumerate() {
        assert!(*ns > 0, "{case}: take #{i} timed 0 ns");
        assert!(*hits <= 1, "{case}: take #{i} has invalid hits={hits}");
    }
    assert_eq!(
        samples.iter().filter(|(_, hits)| *hits == 1).count(),
        1,
        "{case}: expected one reserve observation"
    );
    assert!(
        samples.iter().filter(|(_, hits)| *hits == 0).count() >= ZERO_SAMPLES_AFTER_HIT,
        "{case}: missing the required zero-delta control observations"
    );
    assert_eq!(
        samples.iter().filter(|(_, hits)| *hits == 0).count(),
        samples.len() - 1,
        "{case}: expected zero observations for every other take"
    );
    drop(guards);
    let window_ns = window_start.elapsed().as_nanos().max(1);
    for (i, (ns, hits)) in samples.into_iter().enumerate() {
        super::p664::emit(case, rep, i + 1, hits, ns, window_ns);
    }
}

/// Run one leaf reserve-activation window and one sidecar reserve-activation
/// window. Each emits all its per-take observations only after guard drops.
pub(super) fn run(rep: usize) {
    probe(
        || leaf_pool_counts().0,
        || leaf_pool_take().expect("leaf slab pool take"),
        "leaf_reserve",
        rep,
    );
    probe(
        sidecar_pool_reserve_counts,
        || sidecar_pool_take().expect("sidecar slab pool take"),
        "sidecar_reserve",
        rep,
    );
}
