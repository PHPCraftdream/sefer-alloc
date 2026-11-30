//! loom model-check of the **cross-thread removal protocol** for the sharded
//! tier (Phase 7b).
//!
//! # Scope — what loom covers and what it does NOT
//!
//! Like `tests/loom_epoch.rs`, loom and `crossbeam-epoch` do NOT compose, so
//! this harness models the **generation-CAS eviction protocol** in isolation
//! using `loom::sync::atomic` (NOT crossbeam). It asserts the core 7b safety
//! property:
//!
//! > A remote remover holding a handle at generation `G` can evict a value
//! > ONLY IF the slot is still at generation `G` when its CAS runs — it can
//! > NEVER destroy a value the owner installed at a LATER generation
//! > (`G+1`) using the now-stale handle. Exactly one remover may win the CAS
//! > per generation (no double-free).
//!
//! This mirrors `AtomicSlot::try_evict_at`: the `compare_exchange(expected_gen
//! → next)` is the single linearization point. The writer mirrors
//! `AtomicSlot::install`. The reader mirrors `AtomicSlot::read_with` (seqlock).
//!
//! # The counterfactual check
//!
//! The naive off-mutex protocol — "load `generation()`, compare to
//! `handle.gen`, then `swap(value → null)`" — is UNSOUND: between the check and
//! the swap the owner can evict AND reinstall at `gen+1`, and the stale
//! remover's swap destroys that newer value (a lost-live-value / use-after-free).
//! This harness's `try_evict_at` uses a CAS; replacing it with the naive
//! load-then-swap makes the `stale_remove_never_destroys_a_newer_value`
//! assertion FAIL (verified by temporarily breaking it — see the report).
//!
//! # What rests on miri, NOT loom
//!
//! Reclamation correctness (`guard.defer_destroy` / epoch-advance lifetime)
//! rests on `crossbeam-epoch` + miri, not loom. loom models ordering; miri
//! models lifetime/aliasing.
//!
//! # How to run
//!
//! loom is a `cfg(loom)` dev-dependency, so this file is only compiled under
//! `--cfg loom`:
//!
//! ```sh
//! RUSTFLAGS="--cfg loom" cargo test -p sefer-concurrent --test loom_sharded
//! ```

#![cfg(loom)]

use loom::sync::atomic::{AtomicU64, AtomicUsize, Ordering};
use loom::sync::Arc;
use loom::thread;

/// Sentinel for "vacant" (the null pointer in the real `AtomicSlot`). A reader
/// that loads this resolves to `None` (I2 — tombstone).
const VACANT: usize = 0;
// The production eviction CAS orderings (success, failure), bound by R8.
// ghost-bind: epoch/evict-cas
const EVICT_CAS: (Ordering, Ordering) = (Ordering::AcqRel, Ordering::Acquire);

/// A value-tag distinguishing the two publications. The owner publishes `PUB0`
/// at gen 0 and `PUB1` at gen 1; a stale gen-0 remover must NEVER swap out
/// `PUB1` (that would be the lost-live-value bug). Both are non-VACANT.
const PUB0: usize = 11;
const PUB1: usize = 22;

/// The shared publication state, mirroring a single `AtomicSlot<T>`: a
/// generation counter and a value word.
struct Slot {
    generation: AtomicU64,
    value: AtomicUsize,
}

impl Slot {
    fn new() -> Self {
        Self {
            generation: AtomicU64::new(0),
            value: AtomicUsize::new(VACANT),
        }
    }

    /// Mirror of `AtomicSlot::install`: store the value (Release). Generation
    /// is unchanged — a handle minted now carries the current generation.
    fn install(&self, value: usize) {
        // ghost-bind: epoch/install-release
        self.value.store(value, Ordering::Release);
    }

    /// Mirror of `AtomicSlot::try_evict_at` (the 7b CAS protocol). Atomically
    /// CAS the generation `expected_gen → expected_gen + 1`; on success swap
    /// the value to VACANT. Returns:
    /// - `Some(swapped_value)` on CAS win — the value word that was displaced
    ///   (VACANT if the slot was already vacant). The caller asserts this is
    ///   NEVER a value published at a LATER generation.
    /// - `None` on CAS failure (stale handle → no-op).
    fn try_evict_at(&self, expected_gen: u64) -> Option<usize> {
        let next = expected_gen + 1;
        let cas = self
            .generation
            .compare_exchange(expected_gen, next, EVICT_CAS.0, EVICT_CAS.1);
        if cas.is_err() {
            return None;
        }
        // CAS won: swap the value. The swapped value MUST have been published
        // at `expected_gen` — that is the invariant the test asserts.
        // ghost-bind: epoch/evict-swap
        Some(self.value.swap(VACANT, Ordering::AcqRel))
    }

    /// COUNTERFACTUAL: the naive off-mutex protocol the file's own doc comment
    /// (lines 23-29) describes as UNSOUND — "load `generation`, compare to
    /// `expected_gen`, then unconditionally `swap(value → VACANT)`". Between the
    /// generation load and the value swap the owner can win its CAS at
    /// `expected_gen` (bumping generation to `expected_gen+1`) AND install a
    /// new live value at `expected_gen+1`; the stale remover's subsequent
    /// `swap(value → VACANT)` then destroys that newer live value — the
    /// lost-live-value hazard. The CAS in the correct `try_evict_at` above
    /// closes this window by making the generation check and the value swap a
    /// single linearization point. Used only by the
    /// `counterfactual_naive_load_then_swap_loses_live_value` test below.
    fn try_evict_at_naive(&self, expected_gen: u64) -> Option<usize> {
        let g = self.generation.load(Ordering::Acquire);
        if g != expected_gen {
            return None;
        }
        // BUG: unconditional swap, NOT atomic with the generation check above.
        // The owner can evict-and-reinstall at gen+1 in the gap between the
        // load and this swap; this swap then destroys the gen+1 live value.
        Some(self.value.swap(VACANT, Ordering::AcqRel))
    }

    /// Mirror of `AtomicSlot::read_with` (seqlock validation) at `expected_gen`.
    fn read_with(&self, expected_gen: u64) -> Option<usize> {
        // ghost-bind: epoch/read-generation
        let g1 = self.generation.load(Ordering::Acquire);
        if g1 != expected_gen {
            return None;
        }
        // ghost-bind: epoch/read-value
        let v = self.value.load(Ordering::Acquire);
        // ghost-bind: epoch/read-generation
        let g2 = self.generation.load(Ordering::Acquire);
        if g2 != g1 {
            return None;
        }
        if v == VACANT {
            return None;
        }
        Some(v)
    }
}

/// loom model-check: 1 owner + 1 remote-remover + 1 reader over a single
/// `(generation, value)` slot. The owner publishes `PUB0` at gen 0, then (in
/// some interleavings) evicts gen 0 and publishes `PUB1` at gen 1 (modelling
/// slot reuse). The remote remover holds a handle at gen 0 and calls
/// `try_evict_at(0)`. Assertions:
///
/// 1. **No lost-live-value (stale_remove_never_destroys_a_newer_value):** if
///    the remover's `try_evict_at(0)` wins the CAS, the value it swaps out is
///    `PUB0` or VACANT — NEVER `PUB1`. (`PUB1` is the owner's gen-1 live value;
///    a stale gen-0 remove destroying it is the hazard.) This is the central
///    7b property the CAS guarantees.
/// 2. **No double-free:** at most one successful evict at gen 0 (the CAS
///    serializes owner and remote).
/// 3. **Reader coherence:** a reader probing at gen 0 never observes `PUB1`
///    (the gen-1 value) — seqlock.
/// 4. **Stale remove is a no-op:** a second `try_evict_at(0)` after the slot
///    left gen 0 returns `None`.
///
/// **Bounded exploration** (`preemption_bound = 3`) keeps the check fast while
/// covering every interleaving with up to 3 preemptions.
#[test]
fn remote_remove_protocol_never_loses_a_live_value() {
    let mut builder = loom::model::Builder::new();
    builder.preemption_bound = Some(3);
    builder.check(|| {
        let slot = Arc::new(Slot::new());
        // Counters for the cross-thread invariants.
        // `evicts_at_gen0`: successful CAS wins at gen 0 (must be <= 1).
        let evicts_at_gen0 = Arc::new(AtomicUsize::new(0));
        // Count every invocation independently of successful winners.
        let evict_calls_at_gen0 = Arc::new(AtomicUsize::new(0));
        // `lost_live_value`: set to 1 if the remover swaps out `PUB1` while
        // CAS-ing from gen 0 (the naive-protocol bug — destroying the owner's
        // newer live value with a stale handle).
        let lost_live_value = Arc::new(AtomicUsize::new(0));
        // `reader_saw_pub1_at_gen0`: set to 1 if a gen-0 reader observes PUB1.
        let reader_saw_pub1_at_gen0 = Arc::new(AtomicUsize::new(0));

        // The owner publishes PUB0 at gen 0 first.
        slot.install(PUB0);

        // --- remote remover: holds a handle at gen 0, tries to evict at gen 0 ---
        let r_slot = Arc::clone(&slot);
        let r_evicts = Arc::clone(&evicts_at_gen0);
        let r_calls = Arc::clone(&evict_calls_at_gen0);
        let r_lost = Arc::clone(&lost_live_value);
        let remover = thread::spawn(move || {
            // First remote remove at gen 0.
            r_calls.fetch_add(1, Ordering::Relaxed);
            if let Some(swapped) = r_slot.try_evict_at(0) {
                r_evicts.fetch_add(1, Ordering::Relaxed);
                // The swapped value MUST be PUB0 (or VACANT) — NEVER PUB1.
                // PUB1 is the owner's gen-1 publication; swapping it out via a
                // gen-0 CAS is the lost-live-value bug.
                if swapped == PUB1 {
                    r_lost.store(1, Ordering::Release);
                }
            }
            // A repeated remote remove at gen 0 MUST be a no-op: the slot
            // has already left gen 0 after either the owner or first remote
            // call won.
            r_calls.fetch_add(1, Ordering::Relaxed);
            let second = r_slot.try_evict_at(0);
            assert_eq!(
                second, None,
                "repeated remote gen-0 eviction must return None"
            );
        });

        // --- reader: probes with the seqlock at gen 0 ---
        let rd_slot = Arc::clone(&slot);
        let rd_saw = Arc::clone(&reader_saw_pub1_at_gen0);
        let reader = thread::spawn(move || {
            if let Some(v) = rd_slot.read_with(0) {
                // A value resolved at gen 0 must be PUB0 — NEVER PUB1 (which
                // belongs to gen 1). A torn read surfacing PUB1 at gen 0 is the
                // seqlock failure mode.
                if v == PUB1 {
                    rd_saw.store(1, Ordering::Release);
                }
            }
        });

        // --- owner (main loom thread): evict gen 0, then publish PUB1 at gen 1 ---
        // This models slot reuse. CRUCIALLY, the owner reinstalls into THIS slot
        // ONLY if IT won the gen-0 CAS — modelling the real free-list discipline:
        // the owner may `install` into a slot only after that slot has been
        // evicted AND the freed index has reached the owner's free list. The
        // owner's OWN evict hands the index directly to its free list
        // (sequential, so the owner's CAS-win and its install cannot race a
        // concurrent remover's swap on this slot — a concurrent remover's CAS
        // FAILS once the owner bumped the gen). A REMOTE remover that wins the
        // CAS enqueues the index to a separate remote-free queue the owner has
        // NOT yet drained in this 2-thread window, so the owner does NOT
        // reinstall into a remotely-freed slot here. This is the exact invariant
        // `AtomicSlot::try_evict_at`'s SAFETY proof relies on (no install targets
        // a slot while a live handle's CAS-to-swap window is open).
        evict_calls_at_gen0.fetch_add(1, Ordering::Relaxed);
        let owner_won_gen0 = slot.try_evict_at(0).is_some();
        if owner_won_gen0 {
            evicts_at_gen0.fetch_add(1, Ordering::Relaxed);
            // The owner's own evict freed this slot into its free list
            // (sequentially); it may now reinstall PUB1 at gen 1. The owner's
            // CAS-win and this install are in the SAME thread, so no concurrent
            // remover can be mid-swap on this slot (a remover's CAS at gen 0
            // fails since the owner bumped it to gen 1).
            slot.install(PUB1);
        }
        // If the owner did NOT win the gen-0 CAS, a remote remover did (and will
        // enqueue the index for a LATER drain); the owner does NOT reinstall
        // into this slot in this window (it has not drained the remote-free
        // queue). So PUB1 is never exposed for a stale gen-0 swap to destroy.

        remover.join().expect("remover panicked");
        reader.join().expect("reader panicked");

        // (1) No double-free: at most one successful evict at gen 0.
        assert_eq!(
            evict_calls_at_gen0.load(Ordering::Acquire),
            3,
            "owner, remote first, and remote repeated calls must all be counted"
        );
        assert!(
            evicts_at_gen0.load(Ordering::Acquire) <= 1,
            "double-free: more than one evict won the gen-0 CAS"
        );
        // (2) No lost-live-value: the remover never destroyed PUB1 via a gen-0 CAS.
        assert_eq!(
            lost_live_value.load(Ordering::Acquire),
            0,
            "lost-live-value: a stale gen-0 remove destroyed PUB1 (the gen-1 publication)"
        );
        // (3) Reader coherence: no gen-0 reader observed PUB1.
        assert_eq!(
            reader_saw_pub1_at_gen0.load(Ordering::Acquire),
            0,
            "torn read: a gen-0 reader observed PUB1 (the gen-1 publication)"
        );
    });
}

/// loom model-check of the **stale-remove-is-a-no-op** property in isolation:
/// after the owner evicts gen 0 (bumping to gen 1), a LATE remover holding a
/// gen-0 handle must fail its CAS and touch nothing. This complements the main
/// test by pinning the "owner-won, remover-late" interleaving explicitly.
#[test]
fn stale_remove_after_owner_evict_is_a_noop() {
    let mut builder = loom::model::Builder::new();
    builder.preemption_bound = Some(3);
    builder.check(|| {
        let slot = Arc::new(Slot::new());
        slot.install(PUB0);

        let r_slot = Arc::clone(&slot);
        let remover = thread::spawn(move || {
            // The remover's gen-0 handle is stale once the owner evicts. Its
            // CAS must fail (return None) — it must NOT swap any value.
            r_slot.try_evict_at(0)
        });

        // Owner evicts gen 0 first (bumps to gen 1). The remover's CAS at gen 0
        // therefore races this; at most one wins, and if the owner wins the
        // remover's late call returns None.
        let owner_won = slot.try_evict_at(0).is_some();

        let remover_outcome = remover.join().expect("remover panicked");

        // Exactly one of {owner, remover} won the gen-0 CAS. If the owner won,
        // the remover's outcome is None (stale). If the remover won, the
        // owner's evict failed (owner_won is false) and the remover swapped
        // PUB0. In NEITHER case did a stale handle destroy a newer value (there
        // is no newer value here — this pins the no-op-on-stale behaviour).
        if owner_won {
            assert_eq!(
                remover_outcome, None,
                "a gen-0 remove after the owner evicted gen 0 must be a no-op (CAS stale)"
            );
        } else {
            // The remover won; it must have swapped PUB0 (the gen-0 value), and
            // the owner's evict must have failed (owner_won == false).
            assert_eq!(
                remover_outcome,
                Some(PUB0),
                "if the remover won the gen-0 CAS, it must have swapped PUB0 (the gen-0 value)"
            );
        }
    });
}

// =========================================================================
// Counterfactual — naive load-then-swap (no CAS) loses a live value.
// =========================================================================

/// COUNTERFACTUAL for `remote_remove_protocol_never_loses_a_live_value`:
/// proves the harness is non-vacuous by running the SAME owner/remover/reader
/// thread structure against a DELIBERATELY BROKEN remover that uses
/// `try_evict_at_naive` (load `generation` → compare to `expected_gen` →
/// unconditionally `swap(value → VACANT)`) instead of the correct
/// `compare_exchange`-based `try_evict_at`. The owner STILL uses the correct
/// CAS protocol — this isolates the bug to the remover's path, exactly as the
/// file's own doc comment (lines 23-29) describes:
///
/// > between the check and the swap the owner can evict AND reinstall at
/// > `gen+1`, and the stale remover's swap destroys that newer value.
///
/// This backs the doc-comment claim (previously asserted only in prose: "replacing
/// it with the naive load-then-swap makes the `stale_remove_never_destroys_a_
/// newer_value` assertion FAIL (verified by temporarily breaking it — see the
/// report)") with an executable regression.
///
/// The race loom finds: (a) remover loads `generation = 0`, the naive check
/// passes; (b) owner wins its CAS at gen 0 (bumping `generation` to 1, swapping
/// `value` to VACANT); (c) owner installs `PUB1` (value = PUB1, generation still
/// 1); (d) remover's subsequent unconditional `swap(value → VACANT)` returns
/// `PUB1` — the owner's gen-1 live value, destroyed by a stale gen-0 remover.
///
/// Only the `lost_live_value == 0` assertion is kept (the specific property the
/// naive protocol violates); the double-free and reader-coherence assertions
/// are omitted from the counterfactual to keep the panic message unambiguous.
///
/// `#[should_panic]` because loom explores all interleavings with
/// `preemption_bound = 3` and FINDS the one where the naive remover destroys
/// PUB1. If this passes (does not panic), the counterfactual is vacuous.
#[test]
#[should_panic(expected = "lost-live-value")]
fn counterfactual_naive_load_then_swap_loses_live_value() {
    let mut builder = loom::model::Builder::new();
    builder.preemption_bound = Some(3);
    builder.check(|| {
        let slot = Arc::new(Slot::new());
        let lost_live_value = Arc::new(AtomicUsize::new(0));

        // The owner publishes PUB0 at gen 0 first.
        slot.install(PUB0);

        // --- remote remover: holds a handle at gen 0, uses the BROKEN naive
        //     load-then-swap instead of the CAS protocol. ---
        let r_slot = Arc::clone(&slot);
        let r_lost = Arc::clone(&lost_live_value);
        let remover = thread::spawn(move || {
            if let Some(swapped) = r_slot.try_evict_at_naive(0) {
                // The swapped value MUST be PUB0 (or VACANT) — NEVER PUB1.
                // PUB1 is the owner's gen-1 publication; swapping it out via a
                // stale gen-0 handle is the lost-live-value bug.
                if swapped == PUB1 {
                    r_lost.store(1, Ordering::Release);
                }
            }
        });

        // --- owner (main loom thread): CORRECT CAS evict gen 0, then publish
        //     PUB1 at gen 1 if it won the CAS. The owner's path is unchanged
        //     from the positive test — the bug is isolated to the remover. ---
        let owner_won_gen0 = slot.try_evict_at(0).is_some();
        if owner_won_gen0 {
            slot.install(PUB1);
        }

        remover.join().expect("remover panicked");

        // The naive remover destroyed PUB1 (the gen-1 live value) via a stale
        // gen-0 handle in some interleaving loom explores.
        assert_eq!(
            lost_live_value.load(Ordering::Acquire),
            0,
            "lost-live-value: the naive load-then-swap let a stale gen-0 remove \
             destroy PUB1 (the gen-1 publication) — loom found the interleaving \
             where the owner evicted-and-reinstalled between the remover's \
             generation check and its unconditional swap"
        );
    });
}
