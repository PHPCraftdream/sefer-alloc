//! The primordial fallback heap (Phase 12.3, §2.3 of
//! `ALLOC_PLAN_PHASE12-13.md`).
//!
//! A process-global, always-live [`HeapCore`] for the **pre-TLS** (very
//! early runtime init, before any thread's TLS is set up) and **post-TLS-
//! teardown** windows. The alloc face routes here when
//! `tls_heap::current_for_alloc` cannot serve a thread-local heap; the
//! fallback is therefore the
//! embodiment of **M10 — never-null when serviceable**: the alloc face
//! returns null only on true OOM, never because "no heap is bound right
//! now".
//!
//! ## Correctness, not speed
//!
//! These windows are rare (early runtime init before the first thread's TLS
//! is wired; the dying moments of thread teardown). A simple spinlock-guarded
//! heap is fine — contention is essentially impossible (the runtime is
//! single-threaded in the pre-TLS window, and a tearing-down thread is
//! exiting). We do NOT use `std::sync::Mutex` (it may allocate on some
//! platforms on contention); a hand-rolled `AtomicBool` spinlock is M5-clean
//! (no `std::alloc` reachable).
//!
//! ## Never dropped
//!
//! The fallback [`HeapCore`] lives in a `static MaybeUninit` and is NEVER
//! dropped. Its segments stay mapped for the process lifetime. This is
//! intentional and correct: the fallback serves allocations that may
//! outlive any single thread, and dropping it would unmap memory a late
//! `dealloc` may still target. The bounded leak (one heap's footprint) is
//! the price of the never-null guarantee.
//!
//! ## Blocks are normal segment blocks
//!
//! Fallback blocks use the same numeric route directory and terminal sidecars
//! as registry heaps. Foreign free tries this lock after numeric owner lookup;
//! a busy lock uses terminal publication, never a header read or wait.
//! Owner mutation is serialized by LOCK; maintenance uses only try_with_heap.
//!

// The crate is `#![deny(unsafe_code)]` with `alloc-global` on (see
// `src/lib.rs`); this is the documented fallback-heap seam (Phase 12.3).
// `allow` lifts the crate-level `deny` for this file only. The `unsafe`
// surface here is:
//   * the hand-rolled atomic-init state-machine over a `static mut
//     MaybeUninit<HeapCore>` (mirrors the registry's bootstrap discipline),
//     and
//   * the spinlock-guarded `&mut HeapCore` handout (sound under the
//     spinlock's mutual exclusion).
// Every `unsafe` block carries a `// SAFETY:` proof.
#![allow(unsafe_code)]

use core::mem::MaybeUninit;
use core::ptr::addr_of_mut;
// Sync primitives through `super` so the actual-source loom model binds loom ones.
use super::{spin_loop, yield_now, AtomicBool, AtomicU64, AtomicU8, Ordering};

use crate::registry::HeapCore;

fn fallback_hook_callback(f: &mut dyn FnMut(&mut HeapCore)) -> bool {
    try_with_heap(|heap| f(heap)).is_some()
}

/// The fallback bootstrap state machine, typed. `#[repr(u8)]`: the
/// discriminants ARE the values `INIT_STATE` has always carried (`pub` so
/// the F-8 counterfactual test, `tests/regression_fallback_init_unwind_guard.rs`,
/// can name them by intent rather than by raw `0`/`1`/`2` literals). One
/// canonical spelling per state; the former `STATE_INITIALIZING` constant
/// shared its name with the registry slot's initializing constant (same
/// name, DIFFERENT value) — that collision is gone because the two state
/// machines are now distinct types (`FallbackInitState` vs
/// `registry::heap_slot::SlotState`).
#[repr(u8)]
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum FallbackInitState {
    /// No heap constructed yet (or rolled back after a failed init).
    Uninit = 0,
    /// A winner is constructing the core; losers spin until it publishes.
    Initializing = 1,
    /// The process-lifetime fallback heap is live.
    Ready = 2,
}

impl TryFrom<u8> for FallbackInitState {
    type Error = u8;

    /// Exact inverse of the `as u8` cast: accepts exactly the discriminants
    /// above. The guards compare against the variants' own `as u8`, so
    /// renumbering a variant cannot silently desynchronise this impl.
    #[inline]
    fn try_from(value: u8) -> Result<Self, Self::Error> {
        match value {
            v if v == Self::Uninit as u8 => Ok(Self::Uninit),
            v if v == Self::Initializing as u8 => Ok(Self::Initializing),
            v if v == Self::Ready as u8 => Ok(Self::Ready),
            unknown => Err(unknown),
        }
    }
}

/// The fallback heap storage. `MaybeUninit` until `heap_ptr` runs; once
/// `READY`, holds a live `HeapCore` for the process lifetime (never
/// dropped).
///
/// `static mut` because we hand out `&mut` through it under the spinlock;
/// the aliasing is governed by `LOCK` (mutual exclusion) and the atomic
/// init state-machine. The `HeapCore` is `!Sync` (it owns `AllocCore` which
/// is single-threaded), so we cannot use a plain `static`; the
/// `static mut` and spinlock together are the M5-clean equivalent of
/// `Mutex<HeapCore>` without the `std::alloc` reach.
static mut FALLBACK: MaybeUninit<HeapCore> = MaybeUninit::uninit();

/// The bootstrap state-machine word: `UNINIT → INITIALIZING → READY`.
static INIT_STATE: AtomicU8 = AtomicU8::new(FallbackInitState::Uninit as u8);

#[cfg(feature = "alloc-decommit")]
static CONFIG_CONFLICTS: AtomicU64 = AtomicU64::new(0);

#[cfg(all(
    feature = "alloc-xthread",
    feature = "internals",
    feature = "bench-internals"
))]
static DBG_INJECT_FALLBACK_OOM: AtomicBool = AtomicBool::new(false);

/// R6-OPT-P0-1: process-wide count of successful `LOCK` acquisitions by
/// [`with_heap`] and [`try_with_heap`]. Diagnostic-only, `Relaxed` — mirrors
/// the crate's existing cold-path counter discipline (e.g. `CONFIG_CONFLICTS` in
/// `registry::heap_registry`): always compiled in (not gated behind
/// `alloc-stats`), since acquiring the fallback lock is definitionally a
/// cold/rare path already, not a hot-path tax this counter would visibly add
/// to.
///
/// Exists so a test can prove a negative — "the fallback spinlock was NOT
/// taken for this dealloc" — which is otherwise unobservable from outside
/// this module (`LOCK` itself is private). See
/// `dbg_fallback_lock_acquisitions` and
/// `tests/dealloc_only_no_bind_torn.rs`'s TORN-thread test, which snapshots
/// this counter immediately before and after a TORN-thread dealloc of a
/// registry-owned block and asserts it did not move. Fallback-owned blocks
/// now try the lock based on their segment stamp. `u64` (not `u8`/`u32`) so a
/// long-running process/test-binary that legitimately calls these routes
/// cannot wrap this counter around and produce a false "unchanged" reading.
static LOCK_ACQUISITIONS: AtomicU64 = AtomicU64::new(0);

#[doc(hidden)]
pub(crate) use crate::alloc_core::record_exit_lock_giveup;
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use sefer_platform::dbg_exit_lock_giveups::dbg_exit_lock_giveups;

/// The fallback-heap spinlock. Held while a thread is performing an
/// alloc/dealloc/realloc on the fallback; ensures mutual exclusion so the
/// `&mut HeapCore` handout is sound. `AtomicBool` (not `std::sync::Mutex`)
/// to keep the path `std::alloc`-free (M5).
static LOCK: AtomicBool = AtomicBool::new(false);

/// Ensure the fallback heap is initialised, then return a `*mut HeapCore`
/// into it. The first call constructs the `HeapCore` in place (OS aperture,
/// no `std::alloc`); concurrent/later calls observe `READY` and return
/// immediately.
///
/// Returns a non-null pointer unless the OS refuses the primordial
/// reservation (true OOM) — in which case the caller (the alloc face) is
/// genuinely out of memory and returns null. This is the ONLY path that can
/// yield null, and it is the correct M10 outcome (true OOM, not a missing
/// heap).
// R6-T16: production enters the fallback via `with_heap_config` /
// `try_with_heap`; the plain forms serve the `not(alloc-decommit)` arm and
// the internals probes.
#[cfg_attr(not(feature = "internals"), allow(dead_code))]
#[must_use]
#[cfg(feature = "alloc-decommit")]
pub(crate) fn heap_ptr() -> *mut HeapCore {
    heap_ptr_impl(FallbackInitContext {
        config: None,
        #[cfg(feature = "carve-first")]
        carve_candidate: None,
    })
}

#[must_use]
#[cfg(not(feature = "alloc-decommit"))]
pub(crate) fn heap_ptr() -> *mut HeapCore {
    heap_ptr_impl(FallbackInitContext::default())
}

/// Pre-#388 config-chain entry (VERBATIM), used only by the `not(carve-first)`
/// `with_heap_config` body so the default-linked `.text` is unchanged.
#[cfg(all(feature = "alloc-decommit", not(feature = "carve-first")))]
fn heap_ptr_with_config(config: crate::alloc_core::LargeCacheConfig) -> *mut HeapCore {
    heap_ptr_impl(FallbackInitContext {
        config: Some(config),
    })
}

/// Task #388 (P336): carve-first default-chain entry — identical to
/// [`heap_ptr_with_config`] plus the `carve_candidate: Some(false)` marker:
/// the winning cold materialisation settles the default FALSE (via the
/// if-unset helper, never counted) ONLY after the `HeapCore` succeeded.
#[cfg(all(feature = "alloc-decommit", feature = "carve-first"))]
fn heap_ptr_with_config_default(config: crate::alloc_core::LargeCacheConfig) -> *mut HeapCore {
    heap_ptr_impl(FallbackInitContext {
        config: Some(config),
        carve_candidate: Some(false),
    })
}

#[derive(Default)]
struct FallbackInitContext {
    #[cfg(feature = "alloc-decommit")]
    config: Option<crate::alloc_core::LargeCacheConfig>,
    /// Task #388 (P336): the config-chain's `carve_first` publication CANDIDATE
    /// (`Some(false)` for the default `new()`/`with_config()` chains,
    /// `Some(explicit)` for the `SeferConfig` chains, `None` for the
    /// config-less probes). The winning initializer publishes it ONLY after
    /// `HeapCore::new_with_config` SUCCEEDED and before READY — a failed or
    /// contending candidate publishes nothing, so the config whose heap
    /// materialization actually succeeds first settles the process-level
    /// first-config-wins cell. The already-READY fast path publishes through
    /// the caller (only after a non-null heap pointer).
    #[cfg(all(feature = "alloc-decommit", feature = "carve-first"))]
    carve_candidate: Option<bool>,
}

fn heap_ptr_impl(_context: FallbackInitContext) -> *mut HeapCore {
    // Register the safe router boundary before any path can publish READY.
    let _ = crate::registry::fallback_hook::FallbackHook::global().register(fallback_hook_callback);

    loop {
        // Fast path: already READY. Acquire to see the init thread's writes.
        if INIT_STATE.load(Ordering::Acquire) == FallbackInitState::Ready as u8 {
            // SAFETY: we observed READY under Acquire, which synchronises
            // with the initialising thread's Release store of READY.
            // `FALLBACK` is fully initialised and never dropped; the
            // pointer is valid for the process lifetime. We use
            // `addr_of_mut!` to obtain the pointer WITHOUT creating a
            // mutable reference to the `static mut` (which is UB under
            // Rust 2024's `static_mut_refs` rule).
            return addr_of_mut!(FALLBACK) as *mut HeapCore;
        }
        // Slow path: race to initialise.
        let won = INIT_STATE
            .compare_exchange(
                FallbackInitState::Uninit as u8,
                FallbackInitState::Initializing as u8,
                Ordering::Acquire,
                Ordering::Relaxed,
            )
            .is_ok();
        if won {
            // Ghost: exactly one initialiser wins per published heap.
            crate::ghost::ghost_event!("fallback/init-won", 0, 1);
            // F-8 (R34-17/task #536): arm the init-state rollback guard BEFORE
            // the fallible init. If anything between here and the READY publish
            // unwinds (`HeapCore::new`, the in-place `write`, the
            // process-static hit-counter binds,
            // or the test-injection panic below), the guard's `Drop` rolls
            // `INIT_STATE` back to `UNINIT` so loser threads stop spinning in
            // the loop below and re-race the CAS themselves. WITHOUT this guard
            // a single unwind leaves `INIT_STATE` stuck in the Initializing
            // state
            // forever — every other thread that reaches `heap_ptr` spins
            // unbounded in the `while ... == FallbackInitState::Initializing as u8` loop (process-
            // wide livelock), the exact failure mode `LockGuard` already
            // eliminated one function down (`with_heap`) for the spinlock. Same
            // RAII form, one level up.
            let mut init_guard = InitStateGuard::armed();
            // R34-17/task #536: test-only panic injection. When the flag is set,
            // panic BEFORE `HeapCore::new` — simulating an unwind out of the
            // guarded region so a test can prove the guard rolls `INIT_STATE`
            // back to `UNINIT`. A plain `AtomicBool` read: does NOT touch
            // allocator metadata through a raw pointer, so it is a safe
            // injection point (not an `unsafe fn`), `internals`-gated so it
            // does not widen the surface of a `production` build.
            #[cfg(feature = "internals")]
            if DBG_INJECT_FALLBACK_INIT_PANIC.load(Ordering::Relaxed) {
                panic!(
                    "deliberate panic during fallback init (F-8 test injection, R34-17/task #536)"
                );
            }
            // R12-04: test-only hold — keeps the winner inside INITIALIZING so
            // losers deterministically reach the wait loop below.
            #[cfg(all(feature = "internals", feature = "bench-internals"))]
            while DBG_HOLD_FALLBACK_INIT.load(Ordering::Acquire) {
                yield_now();
            }
            // We are the sole initialiser. Construct the HeapCore in place.
            // The fallback is NOT a registry slot, so it cannot carry a slot
            // index: it carries the dedicated `OWNER_ID_FALLBACK` sentinel —
            // round-trip-stable through `pack_owner`/`unpack_owner_id` and
            // out-of-range for every owner-id→slot resolution. `u32::MAX`
            // remains reserved for "not yet bound to a slot" on freshly-init'd
            // registry slots.
            let forced_oom = dbg_forced_oom();
            let new_heap = if forced_oom {
                None
            } else {
                #[cfg(feature = "alloc-decommit")]
                {
                    match _context.config {
                        Some(config) => HeapCore::new_with_config(
                            crate::alloc_core::segment_header::OWNER_ID_FALLBACK,
                            config,
                        ),
                        None => HeapCore::new(crate::alloc_core::segment_header::OWNER_ID_FALLBACK),
                    }
                }
                #[cfg(not(feature = "alloc-decommit"))]
                {
                    HeapCore::new(crate::alloc_core::segment_header::OWNER_ID_FALLBACK)
                }
            };
            // Task #388 (P336): the winning initializer settles the chain's
            // `carve_candidate` (Some(false) for the default
            // `new()`/`with_config()` chains, Some(explicit) for the
            // `SeferConfig` chains) ONLY after a SUCCESSFUL `HeapCore`
            // materialisation and BEFORE the READY publish — a failed (OOM)
            // or contending candidate publishes nothing, so the config whose
            // heap actually succeeds first settles the process-level
            // first-config-wins cell. If-unset helper: a racing loser (or
            // the caller's post-non-null publication of the same candidate)
            // never double-counts; the explicit candidate during initial
            // construction is published by THIS winner, so a default false
            // can never race ahead of it.
            #[cfg(all(feature = "alloc-decommit", feature = "carve-first"))]
            if let (true, Some(candidate)) = (new_heap.is_some(), _context.carve_candidate) {
                crate::registry::carve_first_flag::publish_carve_first_if_unset(candidate);
            }
            match new_heap {
                Some(hc) => {
                    // SAFETY: we won the init race (the Initializing state); no
                    // other thread can read `FALLBACK` until we publish
                    // READY. Writing a `HeapCore` into the `MaybeUninit`
                    // initialises it. `addr_of_mut!` gives us the
                    // `*mut MaybeUninit<HeapCore>` destination without
                    // creating a `&mut` to the `static mut` (Rust 2024
                    // `static_mut_refs`); we cast to `*mut HeapCore` for the
                    // `write`.
                    unsafe { (addr_of_mut!(FALLBACK) as *mut HeapCore).write(hc) };
                    // Bind real process-wide observer counters before READY.
                    #[cfg(any(feature = "fastbin", feature = "alloc-decommit"))]
                    {
                        // SAFETY: we won the init race (the Initializing state) and
                        // just `write`(hc) into `FALLBACK`; we are its sole
                        // writer and no other thread can reference it until we
                        // publish READY. This exclusive `&mut` lives only for
                        // process-static hit counters outside the &mut HeapCore range.
                        let heap_ref: &mut HeapCore =
                            unsafe { &mut *(addr_of_mut!(FALLBACK) as *mut HeapCore) };
                        // R1-10 (src review round 1): plant the fallback's own
                        // process-static magazine/large-cache hit counters —
                        // the fallback has no registry slot to host
                        // `HeapSlot::tcache_hits`/`large_cache_hits` (see
                        // `registry::heap_registry::FALLBACK_TCACHE_HITS`'s
                        // doc comment) — so a fallback-served hit is folded
                        // into `AllocStats`/`stats()`'s process-wide totals
                        // instead of being silently dropped.
                        #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
                        heap_ref.bind_tcache_hits(
                            &crate::registry::heap_registry::FALLBACK_TCACHE_HITS,
                        );
                        #[cfg(feature = "alloc-decommit")]
                        heap_ref.bind_large_cache_hits(
                            &crate::registry::heap_registry::FALLBACK_LARGE_CACHE_HITS,
                        );
                    }
                    INIT_STATE.store(FallbackInitState::Ready as u8, Ordering::Release);
                    // Happy path: READY just published — disarm the guard so
                    // its Drop does NOT clobber READY back to UNINIT.
                    init_guard.disarm();
                    // SAFETY: READY just published by us.
                    return addr_of_mut!(FALLBACK) as *mut HeapCore;
                }
                None => {
                    // Primordial OOM. Roll back to UNINIT so a later caller
                    // can retry (the OS may have freed memory by then).
                    // Return null — the alloc face will surface this as true
                    // OOM. Crucially, the rollback to UNINIT (rather than
                    // leaving the state stuck at INITIALIZING) is what lets
                    // any thread currently spinning in the loser branch
                    // below observe a state change and re-race the CAS
                    // itself, instead of spinning forever waiting for a
                    // READY that this failed winner will never publish.
                    INIT_STATE.store(FallbackInitState::Uninit as u8, Ordering::Release);
                    // OOM path: already rolled back ourselves — disarm the
                    // guard so its Drop does not store UNINIT a second time
                    // (harmless under the single-writer invariant, but
                    // needlessly redundant).
                    init_guard.disarm();
                    return core::ptr::null_mut();
                }
            }
        }
        // Lost the race: spin until the state leaves INITIALIZING. It may
        // land on READY (winner published successfully — loop will hit the
        // fast path) or UNINIT (winner hit primordial OOM and rolled back —
        // loop back to the top and re-race the CAS ourselves, rather than
        // spinning forever waiting for a READY that will never come).
        let mut spins: u32 = 0;
        while INIT_STATE.load(Ordering::Acquire) == FallbackInitState::Initializing as u8 {
            if lock_tight_spin(&mut spins) {
                spin_loop();
            } else {
                if super::process_exit_in_progress() {
                    record_exit_lock_giveup();
                    return core::ptr::null_mut();
                }
                {
                    #[cfg(all(feature = "internals", feature = "bench-internals"))]
                    DBG_FALLBACK_INIT_WAIT_YIELDS.fetch_add(1, Ordering::Relaxed);
                    yield_now();
                }
            }
        }
    }
}

/// Execute `f` with `&mut` access to the fallback heap, under the spinlock.
/// Used by the alloc face when it routes to the fallback (TLS unavailable,
/// registry exhausted). The spinlock makes the `&mut` handout sound — at
/// most one thread is inside `with_heap` at a time.
///
/// Returns `f`'s result, or `None` if the fallback heap could not be
/// initialised, or a contended wait was abandoned during process shutdown.
// R6-T16: production enters the fallback via `with_heap_config` /
// `try_with_heap`; the plain forms serve the `not(alloc-decommit)` arm and
// the internals probes.
#[cfg_attr(not(feature = "internals"), allow(dead_code))]
#[doc(hidden)]
pub fn with_heap<F, R>(f: F) -> Option<R>
where
    F: FnOnce(&mut HeapCore) -> R,
{
    let heap = heap_ptr();
    if heap.is_null() {
        return None; // True OOM (the OS refused the primordial reservation).
    }
    // task L4: acquire the spinlock through a RAII guard so a panic inside `f`
    // still releases `LOCK` (its `Drop` runs while unwinding). Without the
    // guard, a panic in `f` would leave `LOCK == true` forever, wedging every
    // subsequent pre-TLS / teardown allocation in `acquire_lock`'s spin
    // (deadlock instead of a clean abort). No-panic is a project invariant
    // (HeapCore never panics), but the guard makes `with_heap` panic-safe at
    // zero cost — it also removes the explicit `release_lock()` call.
    let _guard = LockGuard::acquire()?;
    // SAFETY: `heap` is non-null and points to the initialised `FALLBACK`
    // `HeapCore`. `LOCK` is held (the guard just acquired it), giving us
    // exclusive `&mut` access — no other thread can be inside `with_heap`. The
    // `HeapCore` is valid for the process lifetime (never dropped).
    Some(f(unsafe { &mut *heap }))
}

/// Initialise with the requesting allocator's policy. A later incompatible
/// request keeps the first policy and increments a diagnostic counter.
///
/// Pre-#388 body, VERBATIM, under `not(carve-first)` so the default-linked
/// `.text` is byte-identical (the carve-first feature has its own cfg-split
/// sibling below; NO shared/extracted body exists between the two).
#[cfg(all(feature = "alloc-decommit", not(feature = "carve-first")))]
#[doc(hidden)]
pub fn with_heap_config<F, R>(config: crate::alloc_core::LargeCacheConfig, f: F) -> Option<R>
where
    F: FnOnce(&mut HeapCore) -> R,
{
    let heap = heap_ptr_with_config(config);
    if heap.is_null() {
        return None;
    }
    let _guard = LockGuard::acquire()?;
    // SAFETY: READY published the process-lifetime heap and the fallback
    // lock grants exclusive access for both policy comparison and `f`.
    let heap = unsafe { &mut *heap };
    if !heap.live_config_matches(&config) {
        CONFIG_CONFLICTS.fetch_add(1, Ordering::Relaxed);
    }
    Some(f(heap))
}

/// Task #388 (P336): carve-first sibling of the body above — SAME body plus
/// the default `carve_candidate: Some(false)`, settled ONLY after a
/// successful fallback resolution: the winning cold initializer publishes it
/// (after `HeapCore` succeeded, before READY); on an ALREADY-READY fallback
/// this entry publishes it only after a non-null heap pointer
/// (`publish_carve_first_if_unset` — a no-op that never counts a conflict
/// after any settle). The alloc/magazine-hit fast path never touches the
/// flag.
#[cfg(all(feature = "alloc-decommit", feature = "carve-first"))]
#[doc(hidden)]
pub fn with_heap_config<F, R>(config: crate::alloc_core::LargeCacheConfig, f: F) -> Option<R>
where
    F: FnOnce(&mut HeapCore) -> R,
{
    let heap = heap_ptr_with_config_default(config);
    if heap.is_null() {
        return None;
    }
    // Successful fallback resolution (fresh materialisation was settled by
    // the winning initializer; this covers the ALREADY-READY fast path):
    // settle the default candidate now.
    crate::registry::carve_first_flag::publish_carve_first_if_unset(false);
    let _guard = LockGuard::acquire()?;
    // SAFETY: READY published the process-lifetime heap and the fallback
    // lock grants exclusive access for both policy comparison and `f`.
    let heap = unsafe { &mut *heap };
    if !heap.live_config_matches(&config) {
        CONFIG_CONFLICTS.fetch_add(1, Ordering::Relaxed);
    }
    Some(f(heap))
}

#[cfg(feature = "alloc-decommit")]
#[doc(hidden)]
pub fn config_conflicts_total() -> u64 {
    CONFIG_CONFLICTS.load(Ordering::Relaxed)
}

/// Try to execute `f` with exclusive access to an already-ready fallback
/// heap. Returns `None` without waiting if it is uninitialised or locked.
/// A pinned numeric fallback route proves READY is expected; the explicit
/// readiness check keeps this API nonblocking without user-header access.
#[doc(hidden)]
pub fn try_with_heap<F, R>(f: F) -> Option<R>
where
    F: FnOnce(&mut HeapCore) -> R,
{
    if INIT_STATE.load(Ordering::Acquire) != FallbackInitState::Ready as u8 {
        return None;
    }
    // SAFETY: READY is monotonic and Acquire observes the fully initialized
    // process-lifetime fallback heap, as in `heap_ptr`'s fast path.
    let heap = addr_of_mut!(FALLBACK) as *mut HeapCore;
    let _guard = LockGuard::try_acquire()?;
    // SAFETY: the guard owns LOCK, granting exclusive access; the heap lives
    // for the process lifetime.
    Some(f(unsafe { &mut *heap }))
}

#[cfg(all(
    feature = "alloc-xthread",
    feature = "internals",
    feature = "bench-internals"
))]
impl HeapCore {
    /// Test-only access through the production fallback lock. The closure
    /// cannot return a borrow of the heap beyond the lock's lifetime.
    #[cfg(feature = "bench-internals")]
    #[doc(hidden)]
    pub fn dbg_with_fallback_for_test<R>(f: impl for<'a> FnOnce(&'a mut Self) -> R) -> Option<R> {
        with_heap(f)
    }

    /// Test-only primordial-OOM injection, effective before `FallbackInitState::Ready`.
    #[cfg(feature = "bench-internals")]
    #[doc(hidden)]
    pub fn dbg_inject_fallback_oom_for_test(on: bool) {
        DBG_INJECT_FALLBACK_OOM.store(on, Ordering::Relaxed);
    }
}

/// RAII guard over the fallback `LOCK` spinlock (task L4). Acquiring it spins
/// `false → true`; dropping it stores `false`. The `Drop` guarantees the lock
/// is released even if the closure passed to [`with_heap`] panics — turning a
/// would-be permanent deadlock into a clean unwind (or process abort under
/// `panic = "abort"`), without which a single panic in the fallback would wedge
/// all later pre-TLS / teardown allocations forever.
struct LockGuard;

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
fn lock_tight_spin(spins: &mut u32) -> bool {
    if *spins < LOCK_TIGHT_SPINS {
        *spins += 1;
        true
    } else {
        false
    }
}

#[cfg(all(feature = "internals", feature = "bench-internals"))]
#[doc(hidden)]
#[must_use]
pub fn dbg_fallback_lock_spin_transition(mut spins: u32) -> (u32, bool) {
    let tight_spin = lock_tight_spin(&mut spins);
    (spins, tight_spin)
}

impl LockGuard {
    fn acquired() -> Self {
        // Ghost: one holder of LOCK at a time; every acquire is released once.
        crate::ghost::ghost_event!("fallback/held", 0, 1);
        LOCK_ACQUISITIONS.fetch_add(1, Ordering::Relaxed);
        LockGuard
    }

    /// Acquire without waiting; a busy lock may be held by this thread.
    fn try_acquire() -> Option<Self> {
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
    fn acquire() -> Option<Self> {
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
                        && super::process_exit_in_progress()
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
struct InitStateGuard {
    armed: bool,
}

impl InitStateGuard {
    /// Construct an armed guard. The caller MUST have just won the
    /// `UNINIT → INITIALIZING` CAS on `INIT_STATE`.
    fn armed() -> Self {
        InitStateGuard { armed: true }
    }

    /// Disarm the guard so its `Drop` does NOT roll `INIT_STATE` back. Called on
    /// BOTH normal exit paths after the winner has itself published the final
    /// state (READY on success, UNINIT on primordial OOM).
    fn disarm(&mut self) {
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

/// `#[doc(hidden)]` test hook (task L4) — not part of the public API. Exercises
/// the panic-safety of the fallback spinlock: it invokes `with_heap` with a
/// closure that PANICS (caught here via `catch_unwind`), then reports whether a
/// SUBSEQUENT `with_heap` can still acquire the lock. Before the RAII
/// `LockGuard`, the panicking closure left `LOCK == true` forever, so the second
/// `with_heap` would spin in `acquire_lock` indefinitely (deadlock); the test
/// verifies that instead it returns promptly (guard released the lock while
/// unwinding). Returns `true` iff the second `with_heap` completed — i.e. the
/// lock was NOT wedged.
///
/// The whole call runs on the current thread with no `sleep`/polling: if the
/// lock were wedged the second `with_heap` would hang here (the test wraps this
/// in its own bounded watchdog thread, so a regression surfaces as a timeout
/// rather than a literal forever-hang).
#[cfg(feature = "internals")]
#[doc(hidden)]
#[must_use]
pub fn dbg_panic_in_with_heap_releases_lock() -> bool {
    // First: a panicking closure. `catch_unwind` swallows the unwind so the
    // test process survives; the `LockGuard` inside `with_heap` must release
    // `LOCK` on the way out.
    let panicked = std::panic::catch_unwind(|| {
        let _ = with_heap(|_heap| {
            panic!("deliberate panic inside with_heap (task L4 test hook)");
        });
    })
    .is_err();
    if !panicked {
        // The closure was expected to panic; if it did not, the hook is broken.
        return false;
    }
    // Second: a NON-panicking closure. If the lock is still held (regression),
    // this spins forever; if the guard released it, this returns immediately.
    with_heap(|_heap| ()).is_some()
}

/// `#[doc(hidden)]` test hook (R6-OPT-P0-1) — not part of the public API.
/// Reads `LOCK_ACQUISITIONS`, the process-wide count of successful fallback
/// spinlock acquisitions since process start. A test proves "this dealloc did
/// NOT take the fallback lock" by snapshotting this value immediately before
/// and after the call under test and asserting it did not move.
#[cfg(feature = "internals")]
#[doc(hidden)]
#[must_use]
pub fn dbg_fallback_lock_acquisitions() -> u64 {
    LOCK_ACQUISITIONS.load(Ordering::Relaxed)
}

fn dbg_forced_oom() -> bool {
    #[cfg(all(
        feature = "alloc-xthread",
        feature = "internals",
        feature = "bench-internals"
    ))]
    {
        DBG_INJECT_FALLBACK_OOM.load(Ordering::Relaxed)
    }
    #[cfg(not(all(
        feature = "alloc-xthread",
        feature = "internals",
        feature = "bench-internals"
    )))]
    {
        false
    }
}

/// Process-internal read of `LOCK_ACQUISITIONS` for the maintenance
/// worker's fallback idle detection (R6-T27). Not a test hook and not
/// public API: LOCK_ACQUISITIONS is always compiled in, so this works in
/// production builds too.
#[doc(hidden)]
pub fn lock_acquisitions() -> u64 {
    LOCK_ACQUISITIONS.load(Ordering::Relaxed)
}

// ===========================================================================
// F-8 (R34-17/task #536) — test-only panic-injection + introspection for the
// fallback init-state unwind guard (`InitStateGuard` above). These let a test
// deterministically force an unwind out of the guarded region of `heap_ptr`
// (between the UNINIT→INITIALIZING CAS and the READY publish) and prove the
// guard rolls `INIT_STATE` back to `UNINIT`, so a subsequent `heap_ptr` re-races
// the CAS instead of livelocking forever on a stuck `INITIALIZING`. Gated on
// `internals` (the `AtomicBool`/`AtomicU8` reads here do NOT touch allocator
// metadata through a raw pointer, so they are safe injection points, not
// `unsafe fn` — same surface as R34-15's `DBG_INJECT_CHUNK_OOM`).
// ===========================================================================

/// R34-17/task #536: test-only panic injection for the fallback init path. When
/// set, `heap_ptr` panics immediately after winning the UNINIT→INITIALIZING CAS
/// and BEFORE `HeapCore::new` — simulating an unwind out of the guarded region
/// so a test can exercise the `InitStateGuard` rollback. Process-global; a test
/// that sets it MUST clear it before returning (use [`dbg_init_state`] to assert
/// the post-panic state, and a Drop guard to clear the flag).
#[cfg(feature = "internals")]
static DBG_INJECT_FALLBACK_INIT_PANIC: AtomicBool = AtomicBool::new(false);

/// `#[doc(hidden)]` test hook (R34-17/task #536) — not part of the public API.
/// Sets/clears the fallback-init panic-injection flag. When set, the next
/// `heap_ptr` call that wins the init CAS panics before constructing the
/// `HeapCore`. The flag is process-global; a test that sets it MUST clear it
/// before returning (use a Drop guard) so subsequent tests are unaffected.
#[cfg(feature = "internals")]
#[doc(hidden)]
pub fn dbg_set_inject_fallback_init_panic(on: bool) {
    DBG_INJECT_FALLBACK_INIT_PANIC.store(on, Ordering::SeqCst);
}

/// `#[doc(hidden)]` test hook (R34-17/task #536) — not part of the public API.
/// Reads the current `INIT_STATE` value (`FallbackInitState::Uninit` /
/// `FallbackInitState::Initializing` / `FallbackInitState::Ready`). Lets a test assert the precondition (UNINIT, before any
/// fallback init has run) and the post-panic/post-recovery state.
#[cfg(feature = "internals")]
#[doc(hidden)]
#[must_use]
pub fn dbg_init_state() -> u8 {
    INIT_STATE.load(Ordering::Acquire)
}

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

/// R12-04: test-only hold of the fallback-init winner inside `INITIALIZING`.
#[cfg(all(feature = "internals", feature = "bench-internals"))]
static DBG_HOLD_FALLBACK_INIT: AtomicBool = AtomicBool::new(false);

/// R12-04: `yield_now` calls made by losers waiting for the init winner.
#[cfg(all(feature = "internals", feature = "bench-internals"))]
static DBG_FALLBACK_INIT_WAIT_YIELDS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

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

/// Task #388 (P336): carve-first sibling of [`with_heap_config`] — carries
/// the EXPLICIT `carve_first` candidate (`carve_candidate: Some(explicit)`)
/// through the fallback chain: the winning cold initializer settles it after
/// a successful `HeapCore` materialization and before READY (so an explicit
/// candidate during initial construction is published by the winner itself,
/// and a default false can never race ahead of it), and on an ALREADY-READY
/// fallback this entry settles it here ONLY after a non-null heap pointer
/// (`publish_carve_first` — a conflicting settled value is absorbed and
/// counted, never reconfigured; the same value is an idempotent no-op). The
/// fallback materialisation itself, its policy comparison and its conflict
/// counter are untouched.
#[cfg(all(feature = "alloc-decommit", feature = "carve-first"))]
#[doc(hidden)]
pub fn with_heap_config_carve<F, R>(
    config: crate::alloc_core::LargeCacheConfig,
    carve_first: bool,
    f: F,
) -> Option<R>
where
    F: FnOnce(&mut HeapCore) -> R,
{
    let heap = heap_ptr_impl(FallbackInitContext {
        config: Some(config),
        carve_candidate: Some(carve_first),
    });
    if heap.is_null() {
        return None;
    }
    // Successful fallback resolution (fresh materialisation was settled by
    // the winning initializer; this covers the ALREADY-READY fast path).
    // Same-value republication is an idempotent no-op; a conflicting settled
    // value is absorbed and counted, never reconfigured.
    crate::registry::carve_first_flag::publish_carve_first(carve_first);
    let _guard = LockGuard::acquire()?;
    // SAFETY: READY published the process-lifetime heap and the fallback
    // lock grants exclusive access for both policy comparison and `f`.
    let heap = unsafe { &mut *heap };
    if !heap.live_config_matches(&config) {
        CONFIG_CONFLICTS.fetch_add(1, Ordering::Relaxed);
    }
    Some(f(heap))
}
