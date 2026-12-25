//! P461 flush-ablation diagnostic (task #410) — safe public route for the
//! judge and the integration tests to the `bench-internals` + `fastbin`
//! gated per-thread flush-ablation window
//! (`sefer_registry::registry::heap_core::flush_ablate`, re-exported hidden
//! at the registry facade). A separate module of the `sefer_alloc` facade so the
//! inherent `SeferAlloc` impl stays within the crate without touching
//! `sefer_alloc/mod.rs`; the root facade's `diag.rs` was already at the
//! 1000-line source cap (R1-11 tripwire), so these hooks live here.
//!
//! Arming reads the process-once `WJ_FLUSH_ABLATE` decision strictly
//! OUTSIDE any window; replay runs strictly AFTER the caller's timing
//! stopped and goes through `current_for_trim`'s same exclusive
//! current-thread owner contract as `diag.rs`'s
//! `dbg_background_maintenance_current_thread`.

#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
use crate::global::tls_heap::current_for_trim;

#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
use crate::global::sefer_alloc::SeferAlloc;

#[cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "bench-internals",
    feature = "internals"
))]
impl SeferAlloc {
    /// Process-once `WJ_FLUSH_ABLATE` decision readback: `0` = off (absent
    /// or `0`), `1` = on, `2` = invalid → fail closed. The first call
    /// settles the decision; the judge calls this at startup, never
    /// mid-window. `#[doc(hidden)]` — not public API (established test-only
    /// export pattern).
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_flush_ablation_env_decision() -> u8 {
        sefer_registry::registry::heap_core::flush_ablate::env_decision_readback()
    }

    /// Pure classifier of one raw `WJ_FLUSH_ABLATE` value (`None` =
    /// absent): the exact mapping the process-once resolution applies, so
    /// the fail-closed parsing oracle is testable without owning the
    /// process env (`0` off / `1` on / `2` invalid).
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_flush_ablation_env_parse(value: Option<&str>) -> u8 {
        sefer_registry::registry::heap_core::flush_ablate::classify_env(value)
    }

    /// P428: pure classifier of one RAW `WJ_FLUSH_ABLATE` value as an `OsStr`
    /// (`None` = absent) — the exact mapping the process-once resolution
    /// applies to `std::env::var_os` output, so a non-Unicode raw value
    /// classifies INVALID (`2`, fail closed) instead of silently falling back
    /// to absent (`0`). `#[doc(hidden)]` — not public API.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_flush_ablation_env_parse_os(value: Option<&std::ffi::OsStr>) -> u8 {
        sefer_registry::registry::heap_core::flush_ablate::classify_env_os(value)
    }

    /// P428: total byte size of the calling thread's arm-time flush-ablation
    /// buffer (`None` when none is allocated — never armed, or released
    /// after the replay). Safe read-only getter; the judge captures it
    /// right after arming, strictly outside every measured window, and
    /// reports it as `buffer_bytes` in the Sefer `flush_ablation` report.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_flush_ablation_buffer_bytes() -> Option<usize> {
        sefer_registry::registry::heap_core::flush_ablate::buffer_bytes()
    }

    /// Env-gated arming of the flush-ablation window on the calling thread.
    /// Arms only when the process-once decision is ON; allocates and page-
    /// touches the arm-time diagnostic buffer (heap `Vec`, capacity passed
    /// by the caller and derived from the marker's free population) BEFORE
    /// the window opens; repeated arming while a window is live is a safe
    /// no-op (existing buffer/capacity/content preserved). `false` = no
    /// window (off/invalid).
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_flush_ablation_arm(capacity: usize) -> bool {
        sefer_registry::registry::heap_core::flush_ablate::arm_window(capacity)
    }

    /// Env-independent arming route for the integration tests (which cannot
    /// control the judge process's env OnceLock): identical window, same
    /// caller-capacity allocation/touch and repeated-arm no-op semantics.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_flush_ablation_arm_for_test(capacity: usize) -> bool {
        sefer_registry::registry::heap_core::flush_ablate::arm_forced(capacity)
    }

    /// Open a marker-window flush diagnostic window on the calling thread
    /// (resets every window-LOCAL counter so the readback covers exactly one
    /// marker window). The judge calls this immediately BEFORE the timed
    /// marker, for BOTH env modes: OFF counts the real production flushes,
    /// ON counts the diverted ones. `#[doc(hidden)]` — not public API.
    #[doc(hidden)]
    pub fn dbg_flush_ablation_diag_window_begin() {
        sefer_registry::registry::heap_core::flush_ablate::diag_window_begin()
    }

    /// Read back and close the marker-window flush diagnostic (strictly
    /// post-timer, together with the replay): window-local diverted/real
    /// call+block totals, per-class call counts and summed block lengths,
    /// and the ordered (class, batch_len) event fingerprint.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_flush_ablation_diag_window_state(
    ) -> sefer_registry::registry::heap_core::flush_ablate::FlushWindowDiag {
        sefer_registry::registry::heap_core::flush_ablate::diag_window_state()
    }

    /// Close the marker-window flush diagnostic window (strictly post-timer,
    /// together with the readback and replay): clears the window-open TLS
    /// flag so later flushes are no longer counted. No-op when none is open.
    #[doc(hidden)]
    pub fn dbg_flush_ablation_diag_window_end() {
        sefer_registry::registry::heap_core::flush_ablate::diag_window_end()
    }

    /// Cumulative TLS snapshot `[diverted, replayed, overflow,
    /// replay_failed]` of this thread's ablation state.
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_flush_ablation_take_state() -> [u64; 4] {
        sefer_registry::registry::heap_core::flush_ablate::take_state()
    }

    /// Disarm the calling thread's window (if any) and replay its diverted
    /// owner-magazine flushes through the current thread's own live heap —
    /// in original call order, exactly once. Call AFTER timing stopped.
    /// With no live owner heap (`current_for_trim` → `None`) the still-
    /// buffered blocks are counted as `replay_failed` instead of being
    /// dropped: fail closed, never silent loss.
    #[doc(hidden)]
    pub fn dbg_flush_ablation_end_and_replay() -> [u64; 4] {
        if let Some(heap) = current_for_trim() {
            // SAFETY: `current_for_trim` returns only this thread's live
            // owned core; replay is the same exclusive owner mutation class
            // as alloc/dealloc (see `diag.rs`'s
            // `dbg_background_maintenance_current_thread`).
            #[allow(unsafe_code)]
            unsafe {
                (*heap).dbg_flush_ablation_end_and_replay()
            }
        } else {
            sefer_registry::registry::heap_core::flush_ablate::count_replay_failed_for_buffered();
            sefer_registry::registry::heap_core::flush_ablate::take_state()
        }
    }
}
