//! Task #671: `frag_mix` — narrow opt-in fragmentation scenario for the G1
//! wild judge (audited arms only): the resident memory a mixed-lifetime,
//! mixed-size load KEEPS. A bounded slot set is filled with a fixed 16-entry
//! size list spanning 16 B..64 KiB (the seed permutes the assignment, never
//! the list, so every arm draws the same sizes from the same `Rng(seed | 1)`
//! stream), then churn rounds free and refill a seeded half of the
//! short-lived slots in place while every `LONG_EVERY`-th slot stays live for
//! the whole load (geometric mixed lifetimes; freed and kept blocks
//! interleave), and a final drain frees everything. `peak_rss` is the kernel
//! high-water mark of the load; `end_rss` is read after the drain, so the
//! pair measures what the allocator retained. Both fields are part of the
//! judge record of EVERY arm (record_tail.rs), and each P651 arm runs its own
//! process, so the report carries end and peak resident memory for both
//! allocators.
//!
//! Every block is touched one byte per 4 KiB page through the existing
//! `touch_pages` helper (the `large_dense` idiom: written constants folded
//! into `run.sum`, never read-back memory, no addresses in any fold), so the
//! resident set is page-populated on every arm. The full window runs inside
//! the judge's timed region — no scenario-own clock, no timing exception, no
//! sampling inside this module (the `small_handoff` precedent; the judge's
//! generic post-timer sample still runs). Oracles are address- and
//! timing-independent: the drain leaves zero live bytes, `Run` counts one op
//! per alloc and per free, and `run.sum` folds sizes and written constants
//! only.

use super::arm::Arm;
use super::arm_alloc::ArmAlloc;
use super::run::Run;
use super::scenarios::{touch_pages, Rng};

/// Fixed mixed-size list; the seed NEVER alters it (the p321 `MIXED_SIZES`
/// convention). The 16 entries span the small classes up past the Large
/// boundary so the interleaved churn fragments several class tiers at once.
const SIZES: [usize; 16] = [
    16, 24, 32, 48, 64, 96, 128, 192, 256, 512, 1024, 2048, 4096, 8192, 16384, 65536,
];

/// Live slots (peak live blocks; the drain returns the set to empty).
const SLOTS: usize = 4096;

/// Every `LONG_EVERY`-th slot skips every churn round: a quarter of the set
/// stays live for the whole load, so churn frees always happen with kept
/// blocks interleaved (the fragmentation driver). Short-circuit order makes
/// the coin draw arm-independent: a long slot consumes no draw.
const LONG_EVERY: usize = 4;

/// Churn rounds at scale 1 (`scale` in (0, 2] is the judge's shared-machine
/// bound; any positive scale below one round's worth floors to one round).
const CHURN_ROUNDS: f64 = 8.0;

/// Task #671: mixed-lifetime, mixed-size fragmentation load; `run.ops` counts
/// one per alloc and one per free exactly like [`Run::alloc`]/[`Run::free`],
/// and `run.live` must be back to zero after the drain.
pub(super) fn frag_mix<A: ArmAlloc>(run: &mut Run, r: &mut Rng, scale: f64) {
    assert!(
        matches!(run.arm, Arm::SeferDefault | Arm::Mi),
        "frag_mix: arm not audited for the fragmentation workload"
    );
    let rounds = ((CHURN_ROUNDS * scale) as usize).max(1);
    let mut v: Vec<(*mut u8, usize)> = Vec::with_capacity(SLOTS);
    // Fill: one seeded size per slot, page-touched like `large_dense`.
    for _ in 0..SLOTS {
        let size = SIZES[r.below(SIZES.len())];
        let p = run.alloc::<A>(size);
        touch_pages(run, p, 0, size);
        v.push((p, size));
    }
    // Mixed-lifetime churn: a short slot is freed and refilled with a fresh
    // seeded size when the seeded coin says so; a long slot (`k %
    // LONG_EVERY == 0`) is never touched until the drain. Coin and refill
    // draws come from the same arm-independent stream, so the free/refill
    // order and every size are identical on every arm.
    for _ in 0..rounds {
        for (k, slot) in v.iter_mut().enumerate() {
            if k % LONG_EVERY != 0 && r.below(2) != 0 {
                // SAFETY: `slot.0` is a live block of `slot.1` bytes written
                // by `Run::alloc` (and `touch_pages`), freed exactly once.
                run.free::<A>(slot.0, slot.1);
                let size = SIZES[r.below(SIZES.len())];
                let p = run.alloc::<A>(size);
                touch_pages(run, p, 0, size);
                *slot = (p, size);
            }
        }
    }
    // Final drain: nothing live afterwards, so `end_rss` is the allocator's
    // retention, not the load's working set.
    for (p, size) in v {
        // SAFETY: `p` is a live block of `size` bytes from the fill or the
        // last refill of its slot, freed exactly once here.
        run.free::<A>(p, size);
    }
    assert_eq!(run.live, 0, "frag_mix: live bytes left after the drain");
}
