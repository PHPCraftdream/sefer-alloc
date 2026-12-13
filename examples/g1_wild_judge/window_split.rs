//! P428 (tasks #413/#414) window split, replay timing and order-ID digest
//! state — moved VERBATIM out of `slow_path_diag.rs` (file-length limit);
//! identical cfg gates, TLS state, timing semantics and JSON shape. Every
//! helper is re-exported through `slow_path_diag`, so all existing
//! `slow_path_diag::` call sites are unchanged.
//!
//! The marker window is SPLIT into its existing body components, measured on
//! EVERY arm with the same chained boundary instants — growmix: FOUR (shuffle
//! start, shuffle stop / sample start, sample stop / free-loop start, free-loop
//! stop); grow64: THREE (no shuffle stage, so `shuffle_ns` stays null). The
//! sample stop instant is NOT reused for the free-loop start: the free-loop
//! start reads a FRESH clock immediately before the loop, so the
//! `free_all` prologue (`run.teardown`, `v.len()`) is hoisted
//! BEFORE the sample stage, the sample stop stays the sample-timing endpoint,
//! and the teardown-prof timer origin (one `Instant` construction at sample
//! completion) is charged to neither stage — `free_only_ns` covers EXACTLY the
//! free loop. `full_window_ns` is the EXISTING stored marker duration
//! (`WINDOW_NS`, identical to `free_window_ns`); it is derived, never
//! re-measured. The boundaries are: shuffle start, shuffle stop (reused as the
//! sample start), sample stop, free-loop start — each one `Instant::now()` (the
//! free stop reuses `elapsed()` on the free-loop start instant), so no stage adds more than one clock
//! read and the marker stays within the task's ≤4-added-calls budget. All state
//! is plain `Cell` TLS: nothing allocation-, format- or lock-shaped runs inside
//! the marker (the setters only move `u128`/`Instant` values). Recording is
//! active only while a targeted marker window is open (`window_split_begin` ..
//! `window_split_free_done`); every call is a compile-time no-op without
//! `bench-internals`.
//!
//! `replay_ns` times ONLY `SeferAlloc::dbg_flush_ablation_end_and_replay`
//! (strictly outside the full window, in `flush_ablation_json`); it is
//! published ONLY for an armed (Sefer ON) window — OFF, `mi`/`sys` and
//! non-target records report null.
//!
//! The task-#414 logical-order oracle digest (`order_id_digest`) is PRECOMPUTED
//! outside the window by the scenario code (`order_id_digest_of` over the
//! ordered `u32` IDs) and only carried here; nothing digest-shaped runs per
//! free. Primary F0 keeps the fold disabled via `WJ_FREE_ORDER_FOLD=0` (the
//! existing fast read-flag-and-return path); the F1 per-free size fold remains
//! the descriptive control — no digest arithmetic per free on any mode.

use core::cell::Cell;
use std::time::Instant;

thread_local! {
    /// `true` only while a targeted marker window is open; every setter
    /// is a no-op outside it (e.g. the non-marker `free_all` callers).
    pub static ACTIVE: Cell<bool> = const { Cell::new(false) };
    /// Chained boundary instant handed from the shuffle stop to the
    /// `sample_smaps` start (`None` when the previous stage did not run).
    pub static PENDING: Cell<Option<Instant>> = const { Cell::new(None) };
    pub static SHUFFLE_NS: Cell<Option<u128>> = const { Cell::new(None) };
    pub static SAMPLE_NS: Cell<Option<u128>> = const { Cell::new(None) };
    pub static FREE_ONLY_NS: Cell<Option<u128>> = const { Cell::new(None) };
    /// `dbg_flush_ablation_end_and_replay` duration (Sefer arms only).
    pub static REPLAY_NS: Cell<Option<u128>> = const { Cell::new(None) };
    /// Precomputed logical-order ID digest, stored by the scenario code
    /// strictly before arming/timer; `None` = non-target / not prepared.
    pub static ORDER_DIGEST: Cell<Option<u64>> = const { Cell::new(None) };
}

/// Marker-body entry (chained stage 0). Resets the per-window split
/// state; with `with_shuffle` (growmix) returns the shuffle start
/// instant, otherwise no clock read (grow64: `shuffle_ns` stays null).
#[inline]
pub(super) fn window_split_begin(with_shuffle: bool) -> Option<Instant> {
    ACTIVE.set(true);
    PENDING.set(None);
    SHUFFLE_NS.set(None);
    SAMPLE_NS.set(None);
    FREE_ONLY_NS.set(None);
    if with_shuffle {
        Some(Instant::now())
    } else {
        None
    }
}

/// Shuffle stop → `sample_smaps` start (chained: the stop instant IS the
/// pending start; no extra clock read here).
#[inline]
pub(super) fn window_split_shuffle_done(t0: Option<Instant>) {
    if let Some(t0) = t0 {
        let end = Instant::now();
        SHUFFLE_NS.set(Some(end.duration_since(t0).as_nanos()));
        PENDING.set(Some(end));
    }
}

/// `sample_smaps` start: pops the chained boundary from the previous
/// stage, or reads the clock when a stage boundary was skipped
/// (grow64). `None` (no-op) outside a targeted marker window.
#[inline]
pub(super) fn window_split_sample_begin() -> Option<Instant> {
    if !ACTIVE.get() {
        return None;
    }
    if let Some(t) = PENDING.take() {
        return Some(t);
    }
    Some(Instant::now())
}

/// `sample_smaps` stop: closes the sample stage at its endpoint instant
/// (also serving positionally as the boundary before the teardown-prof
/// timer construction; the free-loop start re-reads the clock).
#[inline]
pub(super) fn window_split_sample_done(t0: Option<Instant>) {
    if let Some(t0) = t0 {
        let end = Instant::now();
        SAMPLE_NS.set(Some(end.duration_since(t0).as_nanos()));
        PENDING.set(Some(end));
    }
}

/// Free-loop start: reads a FRESH `Instant::now()` immediately before the
/// free loop (not the chained sample-stop instant, which would charge the
/// profiler-timer construction between the boundaries to `free_only_ns`);
/// drops any pending sample-stop value. `None` (no-op) outside a targeted
/// marker window.
#[inline]
pub(super) fn window_split_free_begin() -> Option<Instant> {
    if !ACTIVE.get() {
        return None;
    }
    let _ = PENDING.take();
    Some(Instant::now())
}

/// Free-loop stop: closes the split; deactivates the recording flag.
#[inline]
pub(super) fn window_split_free_done(t0: Option<Instant>) {
    if let Some(t0) = t0 {
        FREE_ONLY_NS.set(Some(t0.elapsed().as_nanos()));
    }
    ACTIVE.set(false);
}

/// FNV-1a 64-bit digest of the ORDERED `u32` logical IDs: the ID stream is
/// encoded as the concatenation of each ID's 4-byte little-endian
/// representation, in free (digest) order, folded with the standard FNV-1a
/// offset basis `0xcbf29ce484222325` and prime `0x100000001b3`. Called
/// strictly OUTSIDE the timed marker window.
pub(super) fn order_id_digest_of(ids: &[u32]) -> u64 {
    let mut h: u64 = 0xcbf2_9ce4_8422_2325;
    for &id in ids {
        for b in id.to_le_bytes() {
            h ^= u64::from(b);
            h = h.wrapping_mul(0x1000_0000_01b3);
        }
    }
    h
}

/// Store the precomputed order-ID digest for the current targeted window.
pub(super) fn order_id_digest_set(digest: u64) {
    ORDER_DIGEST.set(Some(digest));
}
