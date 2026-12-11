//! The fallback heap's RAII guards, moved verbatim out of `fallback.rs`
//! (structure-limit split; P420 carve-first-flag cleanup). Contains the
//! spinlock guard (`LockGuard`, task L4) and the init-state unwind guard
//! (`InitStateGuard`, F-8/R34-17/task #536), plus the shared tight-spin
//! helper and its tuning constants. Identical cfg gates (none), visibility
//! (`pub(super)` where the parent consumes the item), docs, and behavior;
//! public paths unchanged — nothing here was public outside `fallback`.

// Child-module scope: the guards operate on the parent's private statics and
// reuse the parent's sync-primitive aliases. Parent-private items are visible
// to descendants, so these `use super::` imports are sound.
#[allow(unused_imports)] // doc-link scope for [`with_heap`] in the LockGuard doc only
use super::with_heap;
use super::{
    record_exit_lock_giveup, spin_loop, yield_now, FallbackInitState, Ordering, INIT_STATE, LOCK,
    LOCK_ACQUISITIONS,
};
// `process_exit_in_progress` lives in `fallback`'s parent (the registry
// module), one level above the parent of this child module.
use super::super::process_exit_in_progress;

/// The fallback-heap RAII guard over the fallback `LOCK` spinlock (task L4).
/// Acquiring it spins
/// `false → true`; dropping it stores `false`. The `Drop` guarantees the lock
/// is released even if the closure passed to [`with_heap`] panics — turning a
/// would-be permanent deadlock into a clean unwind (or process abort under
/// `panic = "abort"`), without which a single panic in the fallback would wedge
/// all later pre-TLS / teardown allocations forever.
pub(super) struct LockGuard;

/// R1-06 (src review round 1): number of tight `core::hint::spin_loop()`
/// iterations `LockGuard::acquire` spends before backing off to a real
/// scheduler yield. Contention on the fallback lock is still "essentially
/// impossible" per this module's doc comment — this budget exists purely so
/// a genuinely-contended waiter (however rare) does not spin CPU-only for the
/// whole wait; it is not calibrated against any measured workload. Kept
/// small and a plain constant (not configurable) — this lock is not a hot
/// path.
const LOCK_TIGHT_SPINS: u32 = 64;

/// The exit probe (`process_exit_in_progress`, an FFI call on Windows) runs
/// only once per `EXIT_PROBE_YIELD_ROUNDS` yield rounds, never on every wait
/// iteration; refusal is delayed by at most that many scheduler yields.
const EXIT_PROBE_YIELD_ROUNDS: u32 = 64;

#[inline(always)]
pub(super) fn lock_tight_spin(spins: &mut u32) -> bool {
    if *spins < LOCK_TIGHT_SPINS {
        *spins += 1;
        true
    } else {
        false
    }
}

impl LockGuard {
    fn acquired() -> Self {
        // Ghost: one holder of LOCK at a time; every acquire is released once.
        crate::ghost::ghost_event!("fallback/held", 0, 1);
        LOCK_ACQUISITIONS.fetch_add(1, Ordering::Relaxed);
        LockGuard
    }

    /// Acquire without waiting; a busy lock may be held by this thread.
    pub(super) fn try_acquire() -> Option<Self> {
        LOCK.compare_exchange(false, true, Ordering::Acquire, Ordering::Relaxed)
            .ok()?;
        Some(Self::acquired())
    }

    /// Acquire the fallback spinlock, returning the guard that will release it.
    ///
    /// R1-06: past `LOCK_TIGHT_SPINS` failed attempts, back off to
    /// `std::thread::yield_now()` (a real scheduler yield) instead of
    /// continuing to spin on `core::hint::spin_loop()` alone — that hint is a
    /// CPU-level pause (e.g. `PAUSE`), not an OS-level yield, so it never
    /// gives the scheduler a chance to run whichever thread currently holds
    /// the lock. TTAS + bounded
    /// exponential backoff keep failed attempts off the RMW line; the exit
    /// probe is thinned to once per `EXIT_PROBE_YIELD_ROUNDS` yields.
    pub(super) fn acquire() -> Option<Self> {
        let mut spins: u32 = 0;
        let mut yield_rounds: u32 = 0;
        let mut backoff: u32 = 0;
        loop {
            // Fast path and retry: a single CAS; no read precedes the first
            // attempt, so the uncontended path is unchanged.
            if LOCK
                .compare_exchange(false, true, Ordering::Acquire, Ordering::Relaxed)
                .is_ok()
            {
                return Some(Self::acquired());
            }
            // TTAS: read-only spin while the lock looks held — the cache line
            // stays shared instead of ping-ponging RMW between waiters.
            while LOCK.load(Ordering::Relaxed) {
                if lock_tight_spin(&mut spins) {
                    // Exponential pause, doubling to a small ceiling.
                    for _ in 0..(1u32 << backoff.min(6)) {
                        spin_loop();
                    }
                    backoff = backoff.saturating_add(1);
                } else {
                    yield_rounds = yield_rounds.wrapping_add(1);
                    if yield_rounds & (EXIT_PROBE_YIELD_ROUNDS - 1) == 0
                        && process_exit_in_progress()
                    {
                        record_exit_lock_giveup();
                        return None;
                    }
                    yield_now();
                }
            }
        }
    }
}

impl Drop for LockGuard {
    fn drop(&mut self) {
        crate::ghost::ghost_event!("fallback/held", 0, -1);
        LOCK.store(false, Ordering::Release);
    }
}

/// F-8 (R34-17/task #536) — RAII guard over the fallback `INIT_STATE` bootstrap
/// word. Arming it declares "I have won the UNINIT→INITIALIZING CAS and am about
/// to do fallible init"; its [`Drop`] rolls `INIT_STATE` back to `UNINIT` IF it
/// is still armed when the guard goes out of scope (the unwind path), so loser
/// threads observing `INITIALIZING` stop spinning and re-race the CAS themselves
/// instead of livelocking forever. On both normal exit paths (READY published, or
/// primordial-OOM rollback to UNINIT) the winner calls [`disarm`](Self::disarm)
/// so the guard's `Drop` is a no-op — it must NOT clobber a just-published READY.
///
/// Mirrors the panic-safety form of [`LockGuard`] (one function down, for the
/// spinlock): same shape, applied to the bootstrap state-machine one level
/// above where `LockGuard` already guards the spinlock. Before this guard, an
/// unwind out of `HeapCore::new` / the in-place `write` / the hit-counter binds
/// left `INIT_STATE` stuck at `INITIALIZING` permanently — every subsequent
/// `heap_ptr` loser spun unbounded in the `while ... == FallbackInitState::Initializing as u8`
/// loop (process-wide livelock). No-panic is a project invariant (`HeapCore`
/// never panics in production), but the guard's zero-cost happy path
/// (`disarm` is a plain bool store; the armed `Drop` runs only on unwind)
/// prevents that PERMANENT `INITIALIZING` deadlock on any unwind out of the
/// guarded region.
///
/// ## What this guard does NOT guarantee (Sol-F6, independent release review,
/// task #568)
///
/// The guard's `Drop` unconditionally rolls `INIT_STATE` back to `UNINIT` on
/// an armed unwind — it does not distinguish an unwind BEFORE the in-place
/// `write(hc)` (nothing to clean up) from one AFTER it (a live `HeapCore` is
/// already sitting in `FALLBACK`). In the latter case, rolling back to
/// `UNINIT` lets the next CAS winner `write` a fresh `HeapCore` on top of the
/// old one WITHOUT running the old value's `Drop`. The `impl Drop for AllocCore`
/// (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/lifecycle.rs:501`)
/// releases the heap's segment reservations. This guard therefore guarantees "no
/// permanent `INITIALIZING` livelock", NOT "`Drop` always runs for an
/// already-written `HeapCore`". As of this writing, the only unwind source in
/// the guarded region is
/// the `internals`-gated test-injection panic below, deliberately
/// placed BEFORE `HeapCore::new`; the post-write steps — the in-place
/// `write(hc)` and the plain reference-store hit-counter binds — cannot
/// panic, so the post-write window is not currently reachable by any
/// known panic source in the initialization path. It is, however, not
/// structurally closed: a future change that adds fallible code between
/// `write(hc)` and the `READY` store would silently reopen it. Closing it
/// structurally (making the guard aware of whether `HeapCore` was written, so
/// an armed unwind after that point drops the stale value or poisons the
/// slot instead of just rolling back) is tracked as a follow-up, not done
/// here — see `docs/CORRECTNESS_OPEN_ITEMS.md` item 23 (task #575/H5).
pub(super) struct InitStateGuard {
    armed: bool,
}

impl InitStateGuard {
    /// Construct an armed guard. The caller MUST have just won the
    /// `UNINIT → INITIALIZING` CAS on `INIT_STATE`.
    pub(super) fn armed() -> Self {
        InitStateGuard { armed: true }
    }

    /// Disarm the guard so its `Drop` does NOT roll `INIT_STATE` back. Called on
    /// BOTH normal exit paths after the winner has itself published the final
    /// state (READY on success, UNINIT on primordial OOM).
    pub(super) fn disarm(&mut self) {
        self.armed = false;
    }
}

impl Drop for InitStateGuard {
    fn drop(&mut self) {
        if self.armed {
            // Unwind path: we never published READY (nor rolled back to UNINIT
            // ourselves). Restore UNINIT so losers re-race the CAS instead of
            // spinning forever on a READY that will never come. We are the sole
            // INITIALIZING holder (single CAS winner), so this store cannot
            // race another writer. Release mirrors the explicit OOM-rollback
            // store's ordering.
            INIT_STATE.store(FallbackInitState::Uninit as u8, Ordering::Release);
        }
    }
}
