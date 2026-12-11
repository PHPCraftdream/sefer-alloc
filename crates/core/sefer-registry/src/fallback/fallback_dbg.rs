//! R34-17/task #536 + R12-04 `#[doc(hidden)]` fallback-init dbg hooks, moved
//! verbatim out of `fallback.rs` (structure-limit split; post-#420 cleanup).
//! Identical cfg gates, visibility, docs, and public paths via the `pub use`
//! re-exports in `fallback.rs`. The corresponding test-only statics
//! (`DBG_INJECT_FALLBACK_INIT_PANIC`, `DBG_HOLD_FALLBACK_INIT`,
//! `DBG_FALLBACK_INIT_WAIT_YIELDS`) stay in the parent — `heap_ptr_impl`
//! reads them on the hot path.

#[cfg(feature = "internals")]
#[allow(unused_imports)] // doc-link scope for [`dbg_init_state`] /
// [`dbg_panic_in_with_heap_releases_lock`] only
use super::{dbg_init_state, dbg_panic_in_with_heap_releases_lock};
#[cfg(feature = "internals")]
use super::{heap_ptr, FallbackInitState, Ordering, DBG_INJECT_FALLBACK_INIT_PANIC, INIT_STATE};
#[cfg(all(feature = "internals", feature = "bench-internals"))]
use super::{DBG_FALLBACK_INIT_WAIT_YIELDS, DBG_HOLD_FALLBACK_INIT};

/// `#[doc(hidden)]` test hook (R34-17/task #536) — not part of the public API.
/// Exercises the panic-safety of the fallback init-state guard: it arms the
/// injection flag, invokes `heap_ptr` (which panics inside the guarded
/// region, caught here via `catch_unwind`), then — with the flag CLEARED —
/// invokes `heap_ptr` a SECOND time and reports whether that second call
/// completed. Before the `InitStateGuard`, the panicking first call left
/// `INIT_STATE` stuck at `INITIALIZING` forever, so the second `heap_ptr` would
/// spin in the loser loop indefinitely (process-wide livelock); the test
/// verifies that instead it returns promptly (guard rolled the state back to
/// `UNINIT` while unwinding). Returns `true` iff the second `heap_ptr` returned
/// a non-null pointer — i.e. the init state was NOT wedged and re-init succeeded.
///
/// ## Precondition
///
/// The hook REQUIRES `INIT_STATE` to be `UNINIT` on entry (the fallback must
/// not already be initialised — otherwise `heap_ptr`'s fast path returns before
/// the guarded region and the injection is never reached, making the test
/// vacuous). In a dedicated test binary that does NOT install `SeferAlloc` as
/// the global allocator, the fallback is never hit by the harness, so this holds
/// trivially. If it does not hold, the hook returns `true` vacuously (the test
/// should additionally assert the precondition via [`dbg_init_state`] to catch a
/// vacuous run).
///
/// The whole call runs on the current thread with no `sleep`/polling: if the
/// state were wedged the second `heap_ptr` would hang here (the test wraps this
/// in its own bounded watchdog thread, so a regression surfaces as a timeout
/// rather than a literal forever-hang) — exactly mirroring
/// [`dbg_panic_in_with_heap_releases_lock`]'s structure one function above.
#[cfg(feature = "internals")]
#[doc(hidden)]
#[must_use]
pub fn dbg_panic_in_fallback_init_rolls_back() -> bool {
    // Precondition: the fallback must not already be initialised, or the
    // injection is unreachable (the fast path returns before the CAS).
    if INIT_STATE.load(Ordering::Acquire) != FallbackInitState::Uninit as u8 {
        // Vacuously "ok" — the test should independently assert the
        // precondition via `dbg_init_state()` so a vacuous run is caught.
        return true;
    }
    // Arm the injection: the next `heap_ptr` winner panics inside the guard.
    DBG_INJECT_FALLBACK_INIT_PANIC.store(true, Ordering::SeqCst);
    let panicked = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        // Discard the pointer — we only care that the call panics (and that the
        // guard rolls the state back). The pointer is never dereferenced.
        let _ = heap_ptr();
    }))
    .is_err();
    // Clear the injection BEFORE the second call so the re-init can succeed.
    DBG_INJECT_FALLBACK_INIT_PANIC.store(false, Ordering::SeqCst);
    if !panicked {
        // The init was expected to panic; if it did not, the hook is broken.
        return false;
    }
    // Second call: if the guard rolled `INIT_STATE` back to `UNINIT` (the fix),
    // this re-races the CAS and completes (non-null). If the state is wedged at
    // `INITIALIZING` (regression), this spins forever — the test's watchdog
    // aborts the process after a timeout.
    !heap_ptr().is_null()
}

/// `#[doc(hidden)]` test hook (R12-04) — not part of the public API. While set,
/// the fallback-init winner stays inside `INITIALIZING` (after the CAS, before
/// `HeapCore::new`). Process-global; the setter MUST clear it before returning.
#[cfg(all(feature = "internals", feature = "bench-internals"))]
#[doc(hidden)]
pub fn dbg_set_hold_fallback_init(on: bool) {
    DBG_HOLD_FALLBACK_INIT.store(on, Ordering::SeqCst);
}

/// `#[doc(hidden)]` test hook (R12-04) — not part of the public API. Number of
/// `yield_now` calls losers made while waiting for the init winner: non-zero
/// proves the wait loop yields to the scheduler past its tight-spin budget.
#[cfg(all(feature = "internals", feature = "bench-internals"))]
#[doc(hidden)]
#[must_use]
pub fn dbg_fallback_init_wait_yields() -> u64 {
    DBG_FALLBACK_INIT_WAIT_YIELDS.load(Ordering::Relaxed)
}
