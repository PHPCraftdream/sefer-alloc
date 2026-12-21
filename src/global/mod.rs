//! Phase 12.3 -- the alloc face: [`SeferAlloc`] (`unsafe impl GlobalAlloc`),
//! routed through the global heap registry (Phase 12.2) via raw-pointer TLS
//! (Phase 12.3) with a never-null primordial fallback heap (§2.3).
//!
//! Re-exports only -- no logic lives here (per the one-export-per-file rule).
//! The confined-`unsafe` seams of this module are:
//! - [`tls_heap`] -- the raw-pointer TLS binding (`Cell<*mut HeapCore>` +
//!   `LeaseReleaseGuard`); the `unsafe` is the pointer handoff under the
//!   single-writer invariant; the guard's drop runs TORN -> `trim_for_recycle`
//!   -> `HeapLease::drop` (LIVE -> FREE Release CAS, whole-slot reuse).
//! - `fallback` -- the process-global always-live fallback heap; the
//!   `unsafe` is the `static mut MaybeUninit<HeapCore>` + atomic-init
//!   state-machine + spinlock-guarded `&mut` handout.
//! - `sefer_alloc` -- the `unsafe impl GlobalAlloc` trait obligation +
//!   pointer handoff to `HeapCore`.
//!
//! See each seam file for the M5 (reentrancy-freedom), no-panic, and never-
//! null (M10) proofs.
//!
//! [`tls_heap`]: self::tls_heap

mod alloc_stats;
#[cfg(feature = "exact-object-proto")]
#[doc(hidden)]
pub mod exact_object;
pub(crate) use sefer_registry::fallback;
mod maintenance_service;
mod maintenance_start_error;
mod process_exit;
pub(crate) use process_exit::process_exit_in_progress;
mod sefer_alloc;
// P461 flush-ablation diagnostic (task #410): the safe public `SeferAlloc`
// hook surface for the `bench-internals` per-thread flush-ablation window.
// A separate gated module (not `sefer_alloc/diag.rs`, which sits at the
// 1000-line source cap) so nothing prohibited is touched and the file cap
// holds. See `flush_ablate_diag.rs` for the full gate/comment block.
#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
#[path = "exact_object/flush_ablate_diag.rs"]
mod flush_ablate_diag;
// `pub` (not private) so the task #129 teardown-ordering test can reach the
// `#[doc(hidden)]` test hook `tls_heap::dbg_teardown_then_resolve_is_fallback`
// through `sefer_alloc::global::tls_heap` (this module itself is already
// `#[doc(hidden)] pub` in `lib.rs` — see the comment there).
pub mod tls_heap;

#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use sefer_platform::dbg_exit_lock_giveups::dbg_exit_lock_giveups;

pub use alloc_stats::AllocStats;
#[doc(hidden)]
pub use maintenance_service::MaintenanceService;
pub use maintenance_start_error::MaintenanceStartError;
#[cfg(feature = "carve-first")]
pub use sefer_alloc::CarveFirstMode;
pub use sefer_alloc::SeferAlloc;
#[cfg(feature = "carve-first")]
pub use sefer_alloc::SeferCarveConfig;
#[cfg(feature = "carve-first")]
pub use sefer_alloc::SeferConfig;
#[cfg(feature = "large-dense-levers")]
pub use sefer_alloc::SeferDenseConfig;

// `#[doc(hidden)]` test-only hook (task L4): lets the fallback panic-safety
// regression test (`tests/regression_fallback_panic_lock.rs`) reach the
// otherwise-private `fallback` spinlock behaviour. Same established pattern as
// `tls_heap::dbg_teardown_then_resolve_is_fallback` above; not stable API.
#[cfg(feature = "internals")]
#[doc(hidden)]
pub use fallback::dbg_panic_in_with_heap_releases_lock;
// `#[doc(hidden)]` test-only hook (R6-OPT-P0-1): lets
// `tests/dealloc_only_no_bind_torn.rs` observe whether a TORN thread's
// dealloc took the fallback spinlock — see `LOCK_ACQUISITIONS`'s doc comment
// in `fallback.rs`. Same established test-only-export pattern.
#[cfg(feature = "internals")]
#[doc(hidden)]
pub use fallback::dbg_fallback_lock_acquisitions;
// `#[doc(hidden)]` test-only hooks + the fallback bootstrap protocol state type
// (R34-17/task #536):
// let `tests/regression_fallback_init_unwind_guard.rs` exercise the F-8
// `InitStateGuard` panic-safety of the fallback init-state bootstrap.
// Same established test-only-export pattern; not stable API.
#[cfg(feature = "internals")]
#[doc(hidden)]
pub use fallback::{
    dbg_init_state, dbg_panic_in_fallback_init_rolls_back, dbg_set_inject_fallback_init_panic,
    FallbackInitState,
};

// `#[doc(hidden)]` test-only hooks (R12-04): prove the fallback-init loser loop
// yields to the scheduler (`tests/r12_04_fallback_init_losers_yield.rs`).
#[cfg(all(feature = "internals", feature = "bench-internals"))]
#[doc(hidden)]
pub use fallback::{dbg_fallback_init_wait_yields, dbg_set_hold_fallback_init};
