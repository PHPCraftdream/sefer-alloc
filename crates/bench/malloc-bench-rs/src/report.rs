//! `report` — the end-to-end reporting axis for `malloc-bench-rs`.
//!
//! This module is additive: the crate's legacy API ([`super::run`],
//! [`super::run_with`], [`super::sweep`], [`super::sweep_with`]) keeps its
//! ORIGINAL code path byte-for-byte (same workers, same helpers, same
//! `ops` counter writes) and returns only the historical worker-window
//! throughput. Everything on this module's path — [`run_report`],
//! [`run_report_with`], [`RunReport`] — is a SEPARATE execution whose
//! workers additionally carry per-thread allocation/free/send/receive
//! counters, summed on the main thread after join. No stats branch or
//! counter write exists anywhere in the legacy worker code, and no shared
//! atomic touches any hot path on either axis (all counters are plain
//! thread-local `u64`s returned through each worker's `JoinHandle`, which
//! is a full happens-before edge).
//!
//! The two axes come from different executions by design: keeping the
//! legacy path untouched guarantees the historical numbers keep their
//! exact prior name and value, while the report path can count what the
//! legacy `ops` counter cannot express (completed alloc+free pairs once,
//! handoff conservation, post-join receipts).

use super::{
    alloc_shim, dealloc_shim, layout_for, pick_size, Block, Config, OnThreadStart, Workload,
    XorShift64,
};
use std::alloc::GlobalAlloc;
use std::hint::black_box;
use std::sync::mpsc::{channel, Receiver, Sender};
use std::sync::{Arc, Barrier};
use std::thread;
use std::time::Instant;

// ─── Instrumented helpers (report path ONLY) ─────────────────────────────────

/// Per-worker counters for the report path. Everything here is a plain
/// thread-local `u64` mutated only by its owning worker thread (or by the
/// main thread's post-join sweep for the `join_stats` instance) — no shared
/// atomic touches the hot path; values cross threads only via the
/// `JoinHandle` return, which is a full happens-before edge.
#[derive(Default)]
struct WorkerStats {
    /// Legacy `ops` counter for THIS report execution's worker window
    /// numerator: incremented per larson step / per mstress block freed or
    /// handed off (plus final local frees) and per mailbox receipt drained by
    /// the worker
    /// before its end stamp — the same definition and semantics the legacy
    /// path uses, so `worker_window_ops` counts the same events that
    /// [`super::run`]
    /// would count over the corresponding span. This is a claim about the
    /// COUNTER DEFINITION only: `run_report` is a separate, instrumented
    /// execution, and its extra per-thread counters and bookkeeping can
    /// perturb timing, so no equality of the measured throughput value with
    /// a legacy [`super::run`] execution is claimed or implied.
    ops: u64,
    /// Successful (non-null) allocations by this worker (prefill, per-step
    /// refills, mstress fill/refill). Each successful allocation is freed
    /// exactly once, so the process-wide sums satisfy `allocs == frees` and
    /// give the completed-pair count, each pair counted once.
    allocs: u64,
    /// Frees of non-null blocks by this worker (local frees, failed-send
    /// fallback, teardown, mailbox drains). Mirrors `allocs` one-for-one.
    frees: u64,
    /// Successful cross-thread sends issued by this worker (a failed `send`
    /// is a local free, not a handoff).
    sent: u64,
    /// Blocks received and freed via `drain_mailbox` by whoever ran it.
    recv: u64,
}

/// Allocate one block (report path): same shim boundary and size skew as the
/// legacy `alloc_block`, plus an `allocs` counter write.
///
/// # Safety
///
/// As [`super::alloc_shim`]-based allocation: `a` must be a valid
/// `GlobalAlloc`; the returned `Block` (if non-null) must be freed exactly
/// once via [`free_block_stats`] with the same allocator.
#[inline]
unsafe fn alloc_block_stats<A: GlobalAlloc>(
    a: &A,
    rng: &mut XorShift64,
    stats: &mut WorkerStats,
) -> Block {
    let layout = layout_for(pick_size(rng));
    // SAFETY: `a` is a valid GlobalAlloc and `layout` has non-zero size.
    let ptr = unsafe { alloc_shim(a, layout) };
    // A null return means the allocator refused the layout: no logical
    // allocation completed, so it is not counted (nor is its eventual free).
    if !ptr.is_null() {
        stats.allocs += 1;
        // Touch first byte to fault the page and defeat dead-store elimination.
        // SAFETY: ptr is valid for `layout.size() >= 1` bytes.
        unsafe { ptr.write(0xA5) };
    }
    Block { ptr, layout }
}

/// Free a block (report path): legacy `free_block` plus a `frees` counter
/// write.
///
/// # Safety
///
/// `block` must have been allocated by `a` and not yet freed.
#[inline]
unsafe fn free_block_stats<A: GlobalAlloc>(a: &A, block: Block, stats: &mut WorkerStats) {
    if !block.ptr.is_null() {
        // SAFETY: block.ptr came from `a.alloc(block.layout)` and is freed once.
        unsafe { dealloc_shim(a, block.ptr, block.layout) };
        // A null block is not a completed free (its alloc was not counted).
        stats.frees += 1;
    }
}

/// Drain any blocks waiting in this thread's cross-thread mailbox and free
/// them (report path).
///
/// Increments `stats.ops` (legacy receiver-side op), `stats.frees` and
/// `stats.recv`; whether the receipt is "in worker" or "after join" is
/// determined by WHICH `WorkerStats` instance the caller passes: a worker
/// passes its own stats (receipt inside the legacy window, before the
/// worker's end stamp); the post-join sweep passes a dedicated `join_stats`
/// whose `recv` is reported as `received_after_join` and whose `ops` is
/// NEVER summed into the legacy numerator.
///
/// # Safety
///
/// Every received block was allocated by `a` on some thread and ownership was
/// transferred here; we are its unique owner and free it once.
#[inline]
unsafe fn drain_mailbox_stats<A: GlobalAlloc>(
    a: &A,
    rx: &Receiver<Block>,
    stats: &mut WorkerStats,
) {
    while let Ok(block) = rx.try_recv() {
        // SAFETY: unique ownership, freed once (see fn docs).
        unsafe { free_block_stats(a, block, stats) };
        stats.ops += 1;
        stats.recv += 1;
    }
}

// ─── Instrumented workers (report path ONLY) ─────────────────────────────────

/// One larson worker carrying report counters. The workload body is the
/// same discipline as the legacy worker; the `ops` counter keeps its
/// historical definition (sender-side step + in-worker receiver drain).
///
/// # Safety
///
/// As the legacy `larson_worker`.
unsafe fn larson_worker_stats<A: GlobalAlloc>(
    a: &A,
    seed: u64,
    steps: usize,
    working_set: usize,
    senders: &[Sender<Block>],
    rx: &Receiver<Block>,
    self_idx: usize,
) -> WorkerStats {
    let mut rng = XorShift64::new(seed);
    let mut stats = WorkerStats::default();

    // Pre-fill the working set.
    let mut slots: Vec<Option<Block>> = Vec::with_capacity(working_set);
    for _ in 0..working_set {
        // SAFETY: valid allocator; block tracked in `slots`, freed once below.
        slots.push(Some(unsafe { alloc_block_stats(a, &mut rng, &mut stats) }));
    }

    // Every K steps, hand a block to another thread for cross-thread free.
    const HANDOFF_EVERY: usize = 16;
    let n_threads = senders.len();

    for step in 0..steps {
        // Service any inbound cross-thread frees first (keeps mailboxes drained).
        // SAFETY: received blocks are uniquely owned here.
        unsafe { drain_mailbox_stats(a, rx, &mut stats) };

        let idx = rng.below(working_set);

        if n_threads > 1 && step % HANDOFF_EVERY == 0 {
            // Hand this slot's block to another thread (move ownership out).
            if let Some(block) = slots[idx].take() {
                let mut target = rng.below(n_threads);
                if target == self_idx {
                    target = (target + 1) % n_threads;
                }
                // The producer no longer owns `block` after send; the slot is
                // now empty and will be refilled below.
                if let Err(e) = senders[target].send(block) {
                    // Receiver gone (reachable on thread-finish skew): free
                    // locally. A failed send is NOT a handoff: `sent` is not
                    // incremented.
                    // SAFETY: `e.0` is the same `Block` we just tried to send;
                    // it was never observed by another thread (the channel
                    // send failed), so we are still its unique owner.
                    unsafe { free_block_stats(a, e.0, &mut stats) };
                } else {
                    stats.sent += 1;
                }
            }
        } else if let Some(block) = slots[idx].take() {
            // Normal path: free the old block locally.
            // SAFETY: block was allocated by `a`, owned here, freed once.
            unsafe { free_block_stats(a, block, &mut stats) };
        }

        // Refill the slot with a fresh allocation.
        // SAFETY: valid allocator; tracked in `slots`.
        slots[idx] = Some(unsafe { alloc_block_stats(a, &mut rng, &mut stats) });
        stats.ops += 1;
    }

    // Teardown: free every block we still own locally.
    for block in slots.drain(..).flatten() {
        // SAFETY: owned here, freed once.
        unsafe { free_block_stats(a, block, &mut stats) };
    }
    black_box(&stats.ops);
    stats
}

/// One mstress worker carrying report counters.
///
/// # Safety
///
/// As `larson_worker_stats`.
unsafe fn mstress_worker_stats<A: GlobalAlloc>(
    a: &A,
    seed: u64,
    rounds: usize,
    block_count: usize,
    senders: &[Sender<Block>],
    rx: &Receiver<Block>,
    self_idx: usize,
) -> WorkerStats {
    let mut rng = XorShift64::new(seed);
    let mut stats = WorkerStats::default();
    let n_threads = senders.len();

    for _ in 0..rounds {
        // SAFETY: inbound blocks uniquely owned here.
        unsafe { drain_mailbox_stats(a, rx, &mut stats) };

        // Fill a vector with `block_count` mixed-size blocks.
        let mut blocks: Vec<Option<Block>> = Vec::with_capacity(block_count);
        for _ in 0..block_count {
            // SAFETY: valid allocator; tracked in `blocks`.
            blocks.push(Some(unsafe { alloc_block_stats(a, &mut rng, &mut stats) }));
        }

        // Free half in random order; ~1 in 8 of those go cross-thread.
        let half = block_count / 2;
        for _ in 0..half {
            let idx = rng.below(block_count);
            if let Some(block) = blocks[idx].take() {
                if n_threads > 1 && rng.below(8) == 0 {
                    let mut target = rng.below(n_threads);
                    if target == self_idx {
                        target = (target + 1) % n_threads;
                    }
                    if let Err(e) = senders[target].send(block) {
                        // Same reasoning as the larson handoff site: a failed
                        // send is NOT a handoff (`sent` not incremented).
                        // SAFETY: `e.0` is the same `Block` we just tried to
                        // send; we are still its unique owner.
                        unsafe { free_block_stats(a, e.0, &mut stats) };
                    } else {
                        stats.sent += 1;
                    }
                } else {
                    // SAFETY: owned here, freed once.
                    unsafe { free_block_stats(a, block, &mut stats) };
                }
                stats.ops += 1;
            }
        }

        // Refill the now-empty slots.
        for slot in blocks.iter_mut() {
            if slot.is_none() {
                // SAFETY: valid allocator; tracked in `blocks`.
                *slot = Some(unsafe { alloc_block_stats(a, &mut rng, &mut stats) });
            }
        }

        // Free everything remaining locally.
        for block in blocks.drain(..).flatten() {
            // SAFETY: owned here, freed once.
            unsafe { free_block_stats(a, block, &mut stats) };
            stats.ops += 1;
        }
    }

    black_box(&stats.ops);
    stats
}

// ─── Controlled late-handoff probe worker (test-only path) ──────────────────

/// Worker body for the `#[doc(hidden)]` late-handoff probe: zero steps,
/// prefill-only, with the handoff timing forced by the signal channel.
/// See `run_report_late_handoff_probe` for the scenario contract.
///
/// # Safety
///
/// As the regular workers: valid allocator, free-exactly-once discipline.
/// Per-worker context for the probe body, bundled to keep the argument
/// count of `late_probe_worker` sane.
struct ProbeCtx {
    t: usize,
    late_sender: usize,
    late_receiver: usize,
    seed: u64,
    working_set: usize,
    sig_tx: Option<Sender<()>>,
    sig_rx: Option<Receiver<()>>,
    started: Instant,
}

unsafe fn late_probe_worker<A: GlobalAlloc>(
    a: &A,
    senders: &[Sender<Block>],
    rx: Receiver<Block>,
    ctx: ProbeCtx,
) -> (WorkerStats, Receiver<Block>, Instant, Instant) {
    let ProbeCtx {
        t,
        late_sender,
        late_receiver,
        seed,
        working_set,
        sig_tx,
        sig_rx,
        started,
    } = ctx;
    let mut rng = XorShift64::new(seed);
    let mut stats = WorkerStats::default();
    let mut slots: Vec<Option<Block>> = Vec::with_capacity(working_set);
    for _ in 0..working_set {
        // SAFETY: valid allocator; tracked in `slots` (or `held`).
        slots.push(Some(unsafe { alloc_block_stats(a, &mut rng, &mut stats) }));
    }
    // The late sender keeps ONE block back from its teardown so it has
    // something to send after the receiver's final drain.
    let held: Option<Block> = if t == late_sender {
        slots.pop().flatten()
    } else {
        None
    };
    for block in slots.drain(..).flatten() {
        // SAFETY: owned here, freed once.
        unsafe { free_block_stats(a, block, &mut stats) };
    }
    // Final in-worker drain (inside the legacy window).
    // SAFETY: uniquely owned inbound blocks.
    unsafe { drain_mailbox_stats(a, &rx, &mut stats) };
    if t == late_sender {
        // Stamp the end FIRST (after our final drain, above), then wait for
        // the receiver's end stamp (its signal), and only THEN send the held
        // block. The send is therefore ordered after BOTH worker end stamps:
        // the receipt cannot be timed as in-window work by any worker, and
        // the post-join sweep is its only possible drain.
        let ended = Instant::now();
        let block = held.expect("late sender must hold one block");
        if let Some(rx_sig) = sig_rx {
            let _ = rx_sig.recv();
        }
        match senders[late_receiver].send(block) {
            Ok(()) => stats.sent += 1,
            Err(e) => {
                // Cannot happen here: the receiver has already stamped its
                // end and returned its `rx` before signalling us (the join
                // sweep keeps every `Receiver` alive), so the channel is
                // open. Free defensively anyway.
                // SAFETY: `e.0` was never observed by another thread; we are
                // its unique owner.
                unsafe { free_block_stats(a, e.0, &mut stats) };
            }
        }
        return (stats, rx, started, ended);
    }
    // Receiver side (only reachable by `late_receiver` in the 2-thread
    // probe): our final in-worker drain already ran above; stamp the end,
    // signal the sender that BOTH end stamps are now in place, and return
    // `rx` WITHOUT draining again — any block landing after this point is
    // provably post-window and must be received only by the join sweep.
    if t == late_receiver {
        let ended = Instant::now();
        if let Some(tx) = sig_tx {
            let _ = tx.send(());
        }
        return (stats, rx, started, ended);
    }
    (stats, rx, started, Instant::now())
}

// ─── Public report API ────────────────────────────────────────────────────────

/// Result of one report-path benchmark run, carrying BOTH timing axes.
///
/// Boundary semantics (exact):
///
/// - **`worker_window`** — from the earliest worker's own post-barrier start
///   stamp (taken before its first allocation) to the latest worker's end
///   stamp (taken after that worker's own final in-thread mailbox drain, just
///   before it hands `rx` back). It EXCLUDES thread spawn, the
///   `on_thread_start` hook, barrier alignment, and the post-join final
///   drain. `worker_window_ops_per_sec` is the legacy axis: summed legacy
///   `ops` ÷ `worker_window` (same legacy counter definition/semantics as
///   [`super::run`]; measured VALUE is not guaranteed equal — this is a
///   separate instrumented run whose timing may differ).
/// - **`setup_duration`** — from the instant the report path starts (taken
///   after `run_report_with` has built the hook's `Arc`, before channel
///   construction and any thread spawn) to the main thread's release from
///   the start barrier: it
///   therefore includes channel/hook setup, thread spawn, `on_thread_start`
///   hooks and barrier alignment — everything the legacy window deliberately
///   excludes.
/// - **`late_drain_ns`** — nanoseconds spent on the main thread's post-join
///   cleanup sweep: dropping the senders, constructing the final allocator
///   instance, and draining every leftover receiver once no sender can race.
///   This is cleanup, not steady-state work; it is inside `end_to_end` but
///   outside `worker_window`.
/// - **`end_to_end`** — from the same report-path start instant to
///   after the post-join cleanup sweep completes: entry → setup → steady
///   state → join → cleanup. NOTE: `setup_duration` and `worker_window` are
///   NOT guaranteed to partition `end_to_end` — a worker's own `Instant`
///   stamps live on a different thread, so the earliest post-barrier start
///   stamp can land BEFORE the main thread's barrier-return `setup_end`
///   stamp (and `setup_duration + worker_window` can exceed `end_to_end` by
///   that skew). Only `worker_window <= end_to_end` and `setup_duration <=
///   end_to_end` are guaranteed. The two axes deliberately measure different
///   spans of the SAME execution; their gap is itself a result.
#[derive(Clone, Debug)]
pub struct RunReport {
    /// Legacy axis: summed legacy `ops` ÷ `worker_window`. The `ops`
    /// numerator counts a successful cross-thread handoff at the sender and,
    /// only when the receiver drains it before its own end stamp, again at
    /// the receiver — historical definition, preserved verbatim. Same legacy
    /// counter definition and
    /// semantics as what [`super::run`] computes, but computed on this
    /// module's SEPARATE instrumented execution: the added per-thread
    /// counters can perturb scheduling and timing, so no equality of the
    /// measured rate with a legacy [`super::run`] run is claimed.
    pub worker_window_ops_per_sec: f64,
    /// Legacy numerator: the summed legacy `ops` over the worker window —
    /// sender-side step/free increments plus receipts drained by a worker
    /// BEFORE its end stamp. A receipt drained after join (a block that
    /// landed in a channel between a worker's final drain and its `rx` being
    /// handed back) contributes to NEITHER this numerator NOR
    /// `worker_window`; it is counted only in `received_after_join`.
    pub worker_window_ops: u64,
    /// Legacy worker-window span (see type docs for exact boundaries).
    pub worker_window: std::time::Duration,
    /// Setup span: report-path start instant (after the hook's `Arc` is
    /// built, before channel construction and any thread spawn) → main thread
    /// released from the start barrier (see type docs).
    pub setup_duration: std::time::Duration,
    /// Full span: report-path start instant → post-join cleanup sweep
    /// complete (see type docs). Guaranteed at least as large as
    /// `setup_duration` and `worker_window` individually, but NOT at least
    /// `setup_duration + worker_window`: worker-side stamps can overlap the
    /// main thread's barrier-return stamp (cross-thread clock skew).
    pub end_to_end: std::time::Duration,
    /// Completed logical alloc+free pairs over the full run, each counted
    /// ONCE (at its allocation): includes prefill and teardown allocations;
    /// failed (null) allocations are not counted. By the harness's
    /// free-exactly-once discipline this equals `frees`.
    ///
    /// NOTE: this is NOT the legacy `ops` numerator — the legacy counter is
    /// not an alloc+free-pair count (a successful handoff lands in it once at
    /// the sender and a second time only when received inside the window;
    /// prefill allocations do not land in it at all).
    pub completed_pairs: u64,
    /// End-to-end completed-pairs axis: `completed_pairs` ÷
    /// `end_to_end.as_secs_f64()` — completed logical pairs divided by the
    /// FULL execution span (harness entry → post-join cleanup complete),
    /// computed from the SAME execution as `end_to_end`/`completed_pairs`.
    /// Unlike the legacy `worker_window_ops_per_sec`, the numerator counts
    /// each pair once and the denominator includes setup and teardown.
    pub end_to_end_pairs_per_sec: f64,
    /// Successful (nonnull) allocations performed (== `completed_pairs`).
    pub allocations: u64,
    /// Frees of non-null blocks performed (== `allocations` when balanced; a
    /// mismatch is a harness bug, not an allocator result).
    pub frees: u64,
    /// Successful cross-thread handoffs (sends that reached a live receiver).
    /// For every successful handoff:
    /// `handoff_sent == received_in_worker + received_after_join`.
    pub handoff_sent: u64,
    /// Blocks received and freed by workers inside the legacy window,
    /// including a worker's own final pre-return drain.
    pub received_in_worker: u64,
    /// Blocks received and freed by the main thread's post-join sweep
    /// (arrived between a worker's final drain and its `rx` being handed
    /// back). Always counted outside `worker_window` AND outside the legacy
    /// `ops` numerator (`worker_window_ops`).
    pub received_after_join: u64,
    /// Duration of the post-join cleanup sweep, in nanoseconds (see type
    /// docs): sender drop + final allocator construction + receiver drains.
    pub late_drain_ns: u64,
}

/// Run one workload × allocator × thread-count and return the full
/// [`RunReport`] (both the legacy worker-window axis and the end-to-end
/// completed-pairs axis) from a single report-path execution.
///
/// Same contract, workloads and timing discipline as [`super::run`]; see its
/// docs. The legacy API is a DIFFERENT execution with the original un-
/// instrumented code path; this function is the additive report path. At
/// `threads == 1` no cross-thread handoff is ever issued
/// (`handoff_sent`/`received_*` are all zero) while `completed_pairs` still
/// counts the full alloc+free workload including prefill and teardown — the
/// T=1 run doubles as the handoff-axis negative control.
///
/// # Example
///
/// ```text
/// use malloc_bench_rs::{run_report, Config, Workload};
/// use std::alloc::System;
///
/// let cfg = Config { threads: 1, steps_per_thread: 1_000, working_set: 64, mstress_blocks: 32 };
/// let report = run_report(Workload::Larson, &cfg, || System);
/// assert_eq!(report.handoff_sent + report.received_in_worker + report.received_after_join, 0);
/// assert!(report.completed_pairs > 0);
/// ```
pub fn run_report<A>(workload: Workload, config: &Config, make_alloc: fn() -> A) -> RunReport
where
    A: GlobalAlloc + Send + 'static,
{
    run_report_with(workload, config, make_alloc, |_| {})
}

/// Like [`run_report`], but runs `on_thread_start(thread_index)` on each
/// worker thread before the start barrier and its first allocation.
///
/// The primary use is **core pinning**: pin worker *i* to core *i* so its
/// per-thread heap and segments stay resident on one core's cache. The hook
/// runs before the barrier, so all pinning is in place before the timed
/// steady-state region begins; its cost lands in `setup_duration`, never in
/// the legacy `worker_window`. Any per-thread setup (affinity, priority,
/// NUMA node selection, thread naming) is expressible here. Both timing
/// axes come from the same execution; thread creation is never moved inside
/// the steady-state window.
///
/// Everything else is identical to [`run_report`] (same workloads, same
/// free-exactly-once discipline, same barrier-aligned timing).
///
/// # Example
///
/// ```text
/// use malloc_bench_rs::{run_report_with, Config, Workload};
/// use std::alloc::System;
///
/// let cfg = Config { threads: 2, steps_per_thread: 1_000, working_set: 64, mstress_blocks: 32 };
/// // Pin worker `i` to core `i` here (best-effort).
/// let report = run_report_with(Workload::Larson, &cfg, || System, |thread_index| {
///     let _ = thread_index; // e.g. core_affinity::set_for_current(cores[thread_index]);
/// });
/// assert!(report.worker_window_ops_per_sec > 0.0);
/// ```
pub fn run_report_with<A, F>(
    workload: Workload,
    config: &Config,
    make_alloc: fn() -> A,
    on_thread_start: F,
) -> RunReport
where
    A: GlobalAlloc + Send + 'static,
    F: Fn(usize) + Send + Sync + 'static,
{
    run_report_impl(
        workload,
        config,
        make_alloc,
        Arc::new(on_thread_start),
        None,
    )
}

/// Internal shared core for every report-path execution (including the
/// doc-hidden late-handoff probe below). `late_handoff == Some((sender,
/// receiver))` replaces the two named workers' bodies with the deterministic
/// controlled-injection scenario; `None` is the plain production path.
fn run_report_impl<A>(
    workload: Workload,
    config: &Config,
    make_alloc: fn() -> A,
    on_thread_start: OnThreadStart,
    late_handoff: Option<(usize, usize)>,
) -> RunReport
where
    A: GlobalAlloc + Send + 'static,
{
    let started_at = Instant::now();
    let threads = config.threads.max(1);
    let steps = config.steps_per_thread;
    let working_set = config.working_set.max(1);
    let mstress_blocks = config.mstress_blocks.max(1);

    if let Some((s, r)) = late_handoff {
        assert!(
            workload == Workload::Larson,
            "late-handoff probe supports the larson workload only"
        );
        assert!(
            threads == 2,
            "late-handoff probe requires exactly 2 workers, got {threads}: \
             with 2 workers (sender + receiver), the receiver's end stamp is \
             the only other stamp and it precedes the late send by the \
             signal-channel synchronization order"
        );
        assert!(
            s < threads && r < threads && s != r,
            "probe worker indices invalid"
        );
    }

    // Per-thread cross-thread mailboxes.
    let mut senders: Vec<Sender<Block>> = Vec::with_capacity(threads);
    let mut receivers: Vec<Option<Receiver<Block>>> = Vec::with_capacity(threads);
    for _ in 0..threads {
        let (tx, rx) = channel::<Block>();
        senders.push(tx);
        receivers.push(Some(rx));
    }
    let senders = Arc::new(senders);

    // Signalling channel for the controlled late handoff: the RECEIVER-side
    // probe worker sends its half AFTER it has stamped its own end (and
    // returned-path-wise: after its final in-worker drain, immediately
    // before returning its `rx`). The sender-side worker waits on that
    // signal BEFORE sending its held block, so the send is ordered after
    // BOTH worker end stamps: the late receipt is outside `worker_window`
    // AND outside the legacy numerator. (`Receiver<()>` is not `Clone`, so
    // the receive half is handed to exactly the sender worker below.)
    let (sig_tx, mut sig_rx_cell) = if late_handoff.is_some() {
        let (tx, rx) = channel::<()>();
        (Some(tx), Some(rx))
    } else {
        (None, None)
    };

    // Barrier: align all workers so the timed region is the steady state, not
    // thread-spawn skew. +1 for the main thread that starts/stops the clock.
    let barrier = Arc::new(Barrier::new(threads + 1));

    let mut handles = Vec::with_capacity(threads);
    for (t, rx_slot) in receivers.iter_mut().enumerate() {
        let senders = Arc::clone(&senders);
        let barrier = Arc::clone(&barrier);
        let rx = rx_slot.take().unwrap();
        // Per-thread seed derived from the thread index — fixed, reproducible.
        let seed = 0x9E37_79B9_7F4A_7C15u64
            .wrapping_mul(t as u64 + 1)
            .wrapping_add(0xDEAD_BEEF);
        let alloc = make_alloc();
        let on_thread_start = Arc::clone(&on_thread_start);
        let sig_tx = sig_tx.clone();
        let sig_rx = if t == late_handoff.map_or(usize::MAX, |(s, _)| s) {
            sig_rx_cell.take()
        } else {
            None
        };

        let handle = thread::spawn(move || {
            // Per-thread start hook (e.g. pin this worker to a core) BEFORE the
            // barrier and before any allocation, so the setup is in place for
            // the whole timed steady-state region.
            on_thread_start(t);
            // Each worker waits at the barrier so all start together, then
            // stamps its own start: the main thread can be descheduled right
            // after the barrier, so a clock started there may miss most of
            // the work and report an impossible ops/s.
            barrier.wait();
            let started = Instant::now();

            // SAFETY: `alloc` is a valid GlobalAlloc; workers uphold the
            // free-exactly-once invariant (see crate module docs).
            let out = if let Some((s, r)) = late_handoff {
                // Controlled-injection probe body (test-only path;
                // zero steps, prefill-only). Same ownership discipline as
                // the real worker, with the handoff timing forced by the
                // signal channel. Returns the full tuple: the probe path
                // stamps its own ends and skips the tail drain below (its
                // final in-worker drain already ran inside the helper).
                unsafe {
                    late_probe_worker(
                        &alloc,
                        &senders,
                        rx,
                        ProbeCtx {
                            t,
                            late_sender: s,
                            late_receiver: r,
                            seed,
                            working_set,
                            sig_tx,
                            sig_rx,
                            started,
                        },
                    )
                }
            } else {
                let mut stats = unsafe {
                    match workload {
                        Workload::Larson => {
                            larson_worker_stats(&alloc, seed, steps, working_set, &senders, &rx, t)
                        }
                        Workload::Mstress => mstress_worker_stats(
                            &alloc,
                            seed,
                            steps / mstress_blocks.max(1) + 1,
                            mstress_blocks,
                            &senders,
                            &rx,
                            t,
                        ),
                    }
                };

                // Final drain: free any cross-thread blocks that arrived
                // after our loop ended so nothing is leaked. Counted as
                // in-worker (`received_in_worker`): it happens before this
                // thread returns.
                // SAFETY: uniquely owned inbound blocks.
                unsafe { drain_mailbox_stats(&alloc, &rx, &mut stats) };
                (stats, rx, started, Instant::now())
            };
            // Hand `rx` back to the caller instead of dropping it here: a
            // peer thread can still be mid-`send` to us after this drain
            // (thread-finish skew), and a block that lands in the channel
            // between this drain and `rx` being dropped would otherwise be
            // leaked. `run_with`/`run_report_with` (and thus `run`/`run_report`,
            // which forward to them) do one more drain per receiver after ALL
            // workers have joined (so no sender can still be sending), which
            // closes that window.
            out
        });
        handles.push(handle);
    }

    // Release the workers once every one is at the barrier (steady state).
    // The legacy timed span runs from the earliest worker start to the latest
    // worker end, both stamped by the workers themselves. The main thread's
    // release from this same barrier is the END of `setup_duration`.
    barrier.wait();
    let setup_end = Instant::now();

    let mut total_ops: u64 = 0;
    let mut total_allocs: u64 = 0;
    let mut total_frees: u64 = 0;
    let mut total_sent: u64 = 0;
    let mut received_in_worker: u64 = 0;
    let mut leftover_receivers = Vec::with_capacity(threads);
    let mut first_start: Option<Instant> = None;
    let mut last_end: Option<Instant> = None;
    for h in handles {
        let (stats, rx, started, ended) = h.join().expect("worker panicked");
        total_ops += stats.ops;
        total_allocs += stats.allocs;
        total_frees += stats.frees;
        total_sent += stats.sent;
        received_in_worker += stats.recv;
        leftover_receivers.push(rx);
        first_start = Some(first_start.map_or(started, |t| t.min(started)));
        last_end = Some(last_end.map_or(ended, |t| t.max(ended)));
    }
    let worker_window =
        last_end.expect("at least one worker") - first_start.expect("at least one worker");

    let late_drain_start = Instant::now();
    // Every worker has joined, so every `send` call that will ever happen has
    // already happened — no sender can race this final sweep. Drop the
    // `Sender`s first so each `Receiver` is exhausted after this drain
    // (`try_recv` won't spuriously report the channel as open), then do one
    // last drain per receiver to free any block that arrived after that
    // worker's own final drain but before it returned `rx`. This closes the
    // last leak window described above.
    drop(senders);
    let final_alloc = make_alloc();
    // A dedicated `WorkerStats` for the post-join sweep: its `recv` field IS
    // `received_after_join` (blocks that arrived after the owning worker's
    // final drain), disjoint from the workers' own receipts. Its `ops` field
    // is deliberately DISCARDED: a post-join receipt contributes to neither
    // the legacy numerator (`worker_window_ops`) nor `worker_window`.
    let mut join_stats = WorkerStats::default();
    for rx in &leftover_receivers {
        // SAFETY: all workers have joined and every sender is dropped, so
        // these are the last blocks left in the channels; each is uniquely
        // owned here. `final_alloc` is sound to free them with per the
        // stateless-facade contract documented in the crate root (all `A`
        // instances route to the same underlying allocator).
        unsafe { drain_mailbox_stats(&final_alloc, rx, &mut join_stats) };
    }
    let late_drain_ns = late_drain_start.elapsed().as_nanos() as u64;
    let end_to_end = started_at.elapsed();

    RunReport {
        worker_window_ops_per_sec: total_ops as f64 / worker_window.as_secs_f64(),
        worker_window_ops: total_ops,
        worker_window,
        setup_duration: setup_end - started_at,
        end_to_end,
        completed_pairs: total_allocs,
        end_to_end_pairs_per_sec: total_allocs as f64 / end_to_end.as_secs_f64(),
        allocations: total_allocs,
        frees: total_frees + join_stats.frees,
        handoff_sent: total_sent,
        received_in_worker,
        received_after_join: join_stats.recv,
        late_drain_ns,
    }
}

/// TEST-ONLY controlled late-handoff probe (`#[doc(hidden)]`; not stable
/// API, used exclusively by `tests/report.rs`).
///
/// Runs ONE larson report-path execution with `config.threads` workers at
/// ZERO steps (`config.steps_per_thread` is forced to 0 by the probe body —
/// only the per-worker prefill runs) in which the handoff timing is forced
/// deterministically instead of left to thread scheduling, with the probe
/// restricted to exactly TWO workers (`config.threads == 2`, asserted), so
/// the sender + receiver are the only workers and the signal channel totally
/// orders both worker end stamps against the late send:
///
/// 1. Worker `late_sender` completes its ENTIRE in-worker workload —
///    prefill, teardown of all blocks except one held back, and its final
///    in-worker mailbox drain — and stamps its end.
/// 2. Worker `late_receiver` completes its own final in-worker drain, stamps
///    its end, and ONLY THEN signals the sender and returns its `rx`.
/// 3. `late_sender` waits for that signal, THEN sends the held block to
///    `late_receiver` (a real, successful `Sender::send` counted in
///    `handoff_sent`) and returns.
///
/// Because every worker end stamp precedes the send (step 3 is ordered after
/// step 2's stamp), the block lands in the receiver's channel only after the
/// whole legacy worker window has closed; the post-join sweep is its only
/// possible drain: a guaranteed `received_after_join >= 1` with
/// `received_in_worker == 0` for this handoff, and the receipt is outside
/// `worker_window` itself, not merely outside the legacy numerator.
///
/// Requires `Workload::Larson`, `config.threads == 2`,
/// `late_sender != late_receiver` and `config.working_set >= 1` (asserted).
/// A nonzero `late_drain_ns` is NOT required to prove the post-join cleanup
/// ran: the `received_after_join` receipt itself is the proof (the block was
/// freed by the post-join sweep; `frees == allocations` still holds).
#[doc(hidden)]
pub fn run_report_late_handoff_probe<A>(
    config: &Config,
    make_alloc: fn() -> A,
    late_sender: usize,
    late_receiver: usize,
) -> RunReport
where
    A: GlobalAlloc + Send + 'static,
{
    run_report_impl(
        Workload::Larson,
        config,
        make_alloc,
        Arc::new(|_| {}),
        Some((late_sender, late_receiver)),
    )
}
