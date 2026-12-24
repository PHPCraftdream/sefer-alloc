//! P669 (task #611): after a long pause one Large call gives back at most one
//! slice of the due decay, the following calls the rest.
#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals",
    not(feature = "large-cache-idle-release"),
    not(miri)
))]

use core::alloc::Layout;
use core::time::Duration;

use sefer_alloc::{AllocCore, CachedPayloadDecommit};

const MIB: usize = 1024 * 1024;
const SPAN: usize = 4 * MIB;
const SLICE: usize = 16 * MIB;
/// Fills the eight slots every feature set has.
const SPANS: usize = 8;

/// One 4 MiB span.
fn large() -> Layout {
    Layout::from_size_align(SPAN - aligned_vmem::page_size(), 16).unwrap()
}

/// A size the cache never holds: a miss that still ticks the decay.
fn other() -> Layout {
    Layout::from_size_align(64 * MIB, 16).unwrap()
}

/// A full cache over a target of 0, its timer primed.
fn core(rate_bp: u32) -> AllocCore {
    let mut core = AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial");
    #[cfg(feature = "large-cache-adaptive")]
    core.dbg_set_large_cache_adaptive(false);
    core.dbg_set_large_cache_budget(None);
    let blocks: Vec<_> = (0..SPANS).map(|_| core.alloc(large())).collect();
    for p in blocks {
        assert!(!p.is_null());
        // SAFETY: live block of this core, freed once.
        unsafe { core.dealloc(p, large()) };
    }
    assert_eq!(core.dbg_large_cache_used(), SPANS * SPAN);
    core.dbg_set_decay_config(rate_bp, 60_000, 0);
    let _ = miss(&mut core);
    assert_eq!(core.dbg_large_cache_used(), SPANS * SPAN, "primes only");
    core
}

/// One Large allocation that misses; returns what the cache lost.
fn miss(core: &mut AllocCore) -> usize {
    let before = core.dbg_large_cache_used();
    let p = core.alloc(other());
    assert!(!p.is_null());
    // Live until the core is dropped: a free would deposit it.
    before - core.dbg_large_cache_used()
}

/// Rejects: the whole due release in the first call, and a rest that is lost
/// or waits for the clock again.
#[test]
fn one_step_larger_than_a_slice_spans_calls() {
    let mut core = core(10_000);
    core.dbg_backdate_decay_timer(Duration::from_secs(60));
    assert_eq!(miss(&mut core), SLICE);
    assert_eq!(miss(&mut core), SPANS * SPAN - SLICE);
    assert_eq!(miss(&mut core), 0);
}

/// Eight due steps of one span each: the count of steps survives the slices.
#[test]
fn due_steps_continue_without_a_clock_read() {
    let mut core = core(1_000);
    core.dbg_backdate_decay_timer(Duration::from_secs(60 * 6));
    assert_eq!(miss(&mut core), SLICE);
    // Six steps were due, two are left.
    assert_eq!(miss(&mut core), 2 * SPAN);
    assert_eq!(miss(&mut core), 0, "no seventh step before its interval");
}

/// Rejects: debt of the old policy after a change of the policy.
#[test]
fn a_new_policy_drops_the_rest() {
    let mut core = core(10_000);
    core.dbg_backdate_decay_timer(Duration::from_secs(60));
    assert_eq!(miss(&mut core), SLICE);
    core.dbg_set_decay_config(10_000, 60_000, 0);
    assert_eq!(miss(&mut core), 0, "a new policy starts without debt");
}
