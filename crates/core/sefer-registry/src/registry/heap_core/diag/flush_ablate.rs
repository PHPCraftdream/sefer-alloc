//! P461 flush-ablation diagnostic (task #410 code chunk, `bench-internals`-
//! gated, `alloc-global` + `fastbin`-gated): a heap buffer allocated only at
//! arm time (a small handle in thread-local storage) that intercepts ONLY the owner-magazine flushes of
//! `free/dealloc_own_base.rs` (the R1-01 swap-top eviction flush and the
//! overflow half-flush) while an ablation window is armed, so a Callgrind
//! free-window profile can measure the magazine-free interval with the
//! substrate flush cost removed. The intercepted batches are REPLAYED in
//! their original call order, exactly once, through the SAME
//! `AllocCore::flush_class_internal` the production flush would have used —
//! after the caller's timing has stopped (the judge replays post-timer).
//!
//! Safety/scope contract (all enforced by construction here):
//! - The buffer is a `Vec<AblateEntry>` ALLOCATED ONLY AT ARM TIME with a
//!   CALLER-PASSED capacity (the judge derives it from the marker's free
//!   population), page-TOUCHED at arm time (`with_capacity` + `resize` +
//!   `clear`, before the window opens), and stored in the TLS state as a
//!   small handle — the TLS never holds a static entry array. Nothing
//!   allocates or grows inside the window (only non-growing `push`/
//!   `extend` into already-reserved capacity).
//! - Overflow is fail-closed: when the buffer is full the CURRENT batch is
//!   NOT diverted — the caller performs the real production flush at its
//!   original position, the overflow is counted in `overflow`, and diversion
//!   stays disabled for the rest of the window. No block is ever dropped or
//!   double-flushed; the judge oracle treats `overflow > 0` as a failed run.
//! - Replay preserves the original flush-call order and batch boundaries
//!   exactly once (each buffered entry carries a batch-boundary bit) and
//!   never touches the block currently being freed (interception only ever
//!   buffers blocks that were ALREADY resident in the magazine — the evicted
//!   top block and the flushed half — never the just-freed `block` that the
//!   production path parks or re-pushes).
//! - The window state is per-thread `Cell`s (no atomics, no `HeapCore`
//!   fields, no locks); with `bench-internals` absent this whole module and
//!   its two interception call sites compile out, keeping every production
//!   path byte-identical.
//! - `WJ_FLUSH_ABLATE` is read ONCE per process (a `OnceLock` settled by the
//!   judge at STARTUP, before the first workload allocation, via
//!   `env_decision_readback`; the judge's startup call is `bench-internals`-
//!   gated, and the lazy `OnceLock` init below is only a fallback for the
//!   tests). Absent → off, `0` → off, `1` → on, anything else (or a broken
//!   `std::env`) → INVALID, which fails closed: [`arm_window`] (the env-
//!   gated arming route) refuses to arm, i.e. INVALID behaves exactly like
//!   OFF for the window (real production flush route) and is labelled
//!   `"invalid"` in the judge JSON.
//!
//! ARM SEMANTICS (user task #410 follow-up): there is NO third env/control
//! mode. The env decides the mode for the WHOLE process:
//! - OFF (`WJ_FLUSH_ABLATE` absent or `0`): the production flush route runs;
//!   per-window validation requires `real_flush_calls > 0` and
//!   `diverted_calls == 0`.
//! - ON (`WJ_FLUSH_ABLATE=1`): owner-magazine flushes are diverted (a true
//!   flush is absent from the window); validation requires `diverted_calls
//!   > 0`, `real_flush_calls == 0` and zero `flush_lookup` canonical calls
//!   in the window.
//! The judge's arm rows `sefer_off`, `sefer_off_control` and `sefer_on` all
//! run the SAME base `sefer` arm: `sefer_off_control` is a SECOND OFF
//! repetition (a noise/control replicate of the OFF mode, not a different
//! control variable), `sefer_on` is the same `sefer` arm with the env set
//! to `1`. The record labels are attached by the perf slot, not by arm
//! names here — this module only implements the env mode.

use core::cell::{Cell, RefCell};
use core::mem::ManuallyDrop;
use std::sync::OnceLock;

use crate::alloc_core::size_classes::SMALL_CLASS_COUNT;
use crate::registry::heap_core::state::tcache::TCACHE_CAP;
use crate::registry::heap_core::HeapCore;

/// One intercepted entry: the size class and the block pointer, exactly as
/// the production `flush_class_internal(class, blocks)` call would have
/// received them. `batch_end` marks the LAST entry of one intercepted
/// production call so replay reproduces the original call boundaries (order
/// and once-ness) exactly. Plain `Copy` data — the entries live in the
/// arm-time `Vec` owned by this thread's window state, so no `Cell` fields
/// are needed (single-thread exclusive access by construction).
#[derive(Clone, Copy)]
struct AblateEntry {
    class: u16,
    batch_end: bool,
    ptr: *mut u8,
}

impl AblateEntry {
    /// Fill value for the arm-time touch (`resize`): never read as live data
    /// (`buf[0..len]` only ever holds diverted live blocks).
    const TOUCH: Self = Self {
        class: 0,
        batch_end: false,
        ptr: core::ptr::null_mut(),
    };
}

/// Readback of one marker-window flush diagnostic (`diag_window_begin` →
/// marker → `diag_window_state`): all counters are WINDOW-LOCAL (reset at
/// begin), never process-lifetime. Per-class arrays are indexed by size
/// class (`0..SMALL_CLASS_COUNT`); every flush event of the window — real
/// (OFF route) or diverted (ON route) — is counted once in BOTH the call
/// count and the summed block length for its class, so a reducer can
/// compare OFF vs ON by class directly. `fingerprint` is a deterministic
/// FNV-1a over the ordered (class, batch_len) event sequence of the window
/// (per-event order fingerprint, no pointers); `events` is the number of
/// flush calls folded into it.
#[derive(Clone, Copy, Debug)]
pub struct FlushWindowDiag {
    /// Diverted flush CALLS this window (ON route).
    pub diverted_calls: u64,
    /// Diverted BLOCKS this window (sum of batch lengths, ON route).
    pub diverted_blocks: u64,
    /// Real production flush CALLS this window (OFF route).
    pub real_calls: u64,
    /// Real production flush BLOCKS this window (OFF route).
    pub real_blocks: u64,
    /// Per-class flush CALL counts (real + diverted, per window).
    pub class_calls: [u64; SMALL_CLASS_COUNT],
    /// Per-class summed BLOCK lengths (real + diverted, per window).
    pub class_blocks: [u64; SMALL_CLASS_COUNT],
    /// FNV-1a fingerprint of the ordered (class, batch_len) event sequence.
    pub fingerprint: u64,
    /// Number of flush events folded into [`Self::fingerprint`].
    pub events: u64,
}

/// The whole per-thread ablation state: window flag, four monotonic
/// diagnostic counters, and the arm-time heap buffer. The window flag and
/// the counters are plain `Cell`s; the buffer is a `Vec` whose backing
/// allocation is created ONLY by [`arm_forced`] (with the caller-passed
/// capacity) — the TLS holds just the small handle, never a static entry
/// array. This state is only ever touched by the thread that owns it (the
/// intercepted flush runs on the freeing thread; replay runs on the same
/// thread), so there is no cross-thread publication and no atomics anywhere.
struct AblateState {
    active: Cell<bool>,
    /// Blocks diverted into `buf` since process start (cumulative).
    diverted: Cell<u64>,
    /// Blocks flushed by replay since process start (cumulative).
    replayed: Cell<u64>,
    /// Blocks that overflowed the buffer and were really flushed in place.
    overflow: Cell<u64>,
    /// Blocks whose replay could not run (no replayable window / heap
    /// gone): reported and fail-closed by the judge oracle.
    replay_failed: Cell<u64>,
    /// Set once `overflow` becomes nonzero in the current window; keeps
    /// diversion off for the rest of the window (fail-closed).
    failed: Cell<bool>,
    /// The owning `HeapCore` of the buffered blocks — recorded from the
    /// FIRST divert of the window and verified on every later divert and on
    /// replay. A mismatch (two heaps' flushes interleaved in one window) is
    /// a fail-closed conflict: diversion stops, and replay refuses to flush
    /// and counts the buffered blocks as `replay_failed` instead.
    owner: Cell<*mut HeapCore>,
    /// Set when an owner mismatch was detected mid-window.
    owner_conflict: Cell<bool>,
    // ── P461 marker-window diagnostics (all reset by [`diag_window_begin`],
    // all `Cell`s — no atomics, no `HeapCore` fields). `diag_active` is
    // opened by the judge around the marker for BOTH ablation modes (OFF
    // counts the real flushes, ON counts the diverted ones).
    diag_active: Cell<bool>,
    w_diverted_calls: Cell<u64>,
    w_diverted_blocks: Cell<u64>,
    w_real_calls: Cell<u64>,
    w_real_blocks: Cell<u64>,
    w_class_calls: [Cell<u64>; SMALL_CLASS_COUNT],
    w_class_blocks: [Cell<u64>; SMALL_CLASS_COUNT],
    w_fingerprint: Cell<u64>,
    w_events: Cell<u64>,
    /// Diverted batches, in original call order. Empty until an arm call
    /// allocates it with the caller-passed capacity (pre-sized + touched +
    /// cleared BEFORE the window opens); `len` is the buffered entry count
    /// and `capacity` is the arm-time ceiling — diversion never grows it.
    /// `RefCell` because the TLS state is only ever lent as `&T`; every
    /// access is single-thread by construction (no atomics needed).
    /// `ManuallyDrop` keeps this whole TLS state destructor-free: its first
    /// access on a thread happens inside the allocator's own free path
    /// (`ablate_active`), where registering a TLS destructor (which may
    /// allocate) could re-enter the allocator under test. The buffer is
    /// released explicitly when the window ends (`release_buf`).
    buf: ManuallyDrop<RefCell<Vec<AblateEntry>>>,
}

impl AblateState {
    const fn new() -> Self {
        Self {
            active: Cell::new(false),
            diverted: Cell::new(0),
            replayed: Cell::new(0),
            overflow: Cell::new(0),
            replay_failed: Cell::new(0),
            failed: Cell::new(false),
            owner: Cell::new(core::ptr::null_mut()),
            owner_conflict: Cell::new(false),
            diag_active: Cell::new(false),
            w_diverted_calls: Cell::new(0),
            w_diverted_blocks: Cell::new(0),
            w_real_calls: Cell::new(0),
            w_real_blocks: Cell::new(0),
            w_class_calls: const { [const { Cell::new(0u64) }; SMALL_CLASS_COUNT] },
            w_class_blocks: const { [const { Cell::new(0u64) }; SMALL_CLASS_COUNT] },
            w_fingerprint: Cell::new(0),
            w_events: Cell::new(0),
            // No allocation at TLS-init time: the buffer is created only by
            // the arming call, strictly outside every measured window.
            buf: ManuallyDrop::new(RefCell::new(Vec::new())),
        }
    }
}

thread_local! {
    static ABLATE: AblateState = const { AblateState::new() };
}

/// The process-once `WJ_FLUSH_ABLATE` decision: `0` = off (absent or `0`),
/// `1` = on (`1`), `2` = invalid → fail closed.
static ENV_DECISION: OnceLock<u8> = OnceLock::new();

/// Pure classifier for one raw `WJ_FLUSH_ABLATE` value (`None` = absent),
/// Unicode-`str` convenience form delegating to [`classify_env_os`]. Kept as
/// the existing facade surface (`dbg_flush_ablation_env_parse`); the
/// process-once resolution below uses the raw [`classify_env_os`] form so a
/// non-Unicode environment value can never silently round-trip to absent.
pub fn classify_env(value: Option<&str>) -> u8 {
    classify_env_os(value.map(std::ffi::OsStr::new))
}

/// Pure classifier of one RAW `WJ_FLUSH_ABLATE` value as an `OsStr` (`None` =
/// absent): absent or exactly `0` → `0` (off), exactly `1` → `1` (on),
/// anything else → `2` (INVALID → fail closed). This is the classifier the
/// process-once resolution applies to `std::env::var_os` output, so a
/// non-Unicode raw value (which `std::env::var` would silently drop to
/// `Err`/absent on the `.ok()` path) classifies INVALID instead — fail-closed,
/// never silently OFF-via-absent.
pub fn classify_env_os(value: Option<&std::ffi::OsStr>) -> u8 {
    match value {
        None => 0,
        Some(v) if v == std::ffi::OsStr::new("0") => 0,
        Some(v) if v == std::ffi::OsStr::new("1") => 1,
        Some(_) => 2,
    }
}

fn env_decision() -> u8 {
    *ENV_DECISION.get_or_init(|| {
        // `var_os` — NOT `var(...).ok()`: a non-Unicode value (or broken
        // environ) must classify INVALID → fail closed, never silently map to
        // the absent (OFF) case.
        classify_env_os(std::env::var_os("WJ_FLUSH_ABLATE").as_deref())
    })
}

/// Process-once env decision readback (`0` off / `1` on / `2` invalid),
/// for the judge's activation oracle. Never mutates anything.
pub fn env_decision_readback() -> u8 {
    env_decision()
}

/// P428 (task #413): total byte size of the arm-time ablation buffer
/// currently held by this thread's window state
/// (`capacity * size_of::<AblateEntry>()`), `None` when no arm-time buffer
/// is allocated (never armed, or released after the replay). Safe read-only
/// getter: a `RefCell` borrow of this thread's own state, no allocation, no
/// lock, no raw pointer. The judge reads it right AFTER arming (while the
/// buffer is certainly allocated) and reports the captured value in the
/// Sefer `flush_ablation` report.
#[must_use]
pub fn buffer_bytes() -> Option<usize> {
    ABLATE.with(|s| {
        let buf = s.buf.borrow();
        if buf.capacity() == 0 {
            None
        } else {
            Some(buf.capacity() * core::mem::size_of::<AblateEntry>())
        }
    })
}

/// Cumulative TLS counter snapshot `[diverted, replayed, overflow,
/// replay_failed]`, for the activation/equivalence oracles.
pub fn take_state() -> [u64; 4] {
    ABLATE.with(|s| {
        [
            s.diverted.get(),
            s.replayed.get(),
            s.overflow.get(),
            s.replay_failed.get(),
        ]
    })
}

/// `true` while an ablation window is armed on this thread. Read on every
/// intercepted owner-magazine flush (a TLS `Cell` load — no allocation, no
/// growth, no atomics inside the measured window).
pub(crate) fn ablate_active() -> bool {
    ABLATE.with(|s| s.active.get())
}

/// Allocate and PAGE-TOUCH the arm-time buffer with the caller-passed
/// capacity, immediately before the window opens, so the judge's free-window
/// interval contains no allocation and no first-touch page faults for the
/// buffer. `with_capacity` + `resize` (touching every entry, hence every
/// page) + `clear` leaves a `len == 0`, `capacity == capacity` `Vec`: every
/// in-window write below is a non-growing `push`/`extend` into reserved
/// capacity. SAFE: the touch writes go through the plain `Copy` entries of
/// the owned `Vec`, never through raw pointers. MUST be called from inside
/// the single `ABLATE.with` of [`arm_forced`] (nested `with` on the same
/// key would panic).
/// Free the arm-time buffer (replaces the handle with an empty `Vec`);
/// called only after the window ended, outside every measured interval.
fn release_buf(s: &AblateState) {
    *s.buf.borrow_mut() = Vec::new();
}

fn alloc_and_touch(s: &AblateState, capacity: usize) {
    let mut buf = Vec::with_capacity(capacity);
    buf.resize(capacity, AblateEntry::TOUCH);
    buf.clear();
    *s.buf.borrow_mut() = buf;
}

/// Env-gated arming: arms a window on this thread ONLY when the process-once
/// `WJ_FLUSH_ABLATE` decision is ON (`1`). Absent/`0`/INVALID all leave the
/// window off (INVALID fails closed). Returns whether a window is armed
/// after the call. `capacity` is the caller-derived upper bound on the
/// window's diverted entry demand (judge: `v.len()` + a small fixed slack,
/// documented in `examples/g1_wild_judge/slow_path_diag.rs`); the buffer is
/// allocated and touched from it BEFORE the window opens, so the armed
/// window itself contains no allocation, growth or fault-in.
///
/// Repeated arming while a window is already active is a safe no-op (the
/// existing buffer, its capacity and its buffered content are preserved;
/// the passed capacity is ignored; nothing is cleared).
pub fn arm_window(capacity: usize) -> bool {
    if env_decision() != 1 {
        return false;
    }
    arm_forced(capacity)
}

/// Env-independent arming — identical to [`arm_window`] when the env said
/// ON — for the integration tests (which cannot control the judge
/// process's env OnceLock) and for the forced diagnostic route.
pub fn arm_forced(capacity: usize) -> bool {
    ABLATE.with(|s| {
        if s.active.get() {
            // Repeated enable: no reset, no reallocation, no capacity or
            // content change — the current window and its buffered blocks
            // stay intact (the passed capacity is ignored).
            return true;
        }
        // The buffer is allocated (heap, one block) and touched here, BEFORE
        // the window opens (module contract: nothing in-window).
        alloc_and_touch(s, capacity);
        s.failed.set(false);
        s.owner.set(core::ptr::null_mut());
        s.owner_conflict.set(false);
        s.active.set(true);
        true
    })
}

/// FNV-1a 64-bit fold of one ordered flush event (class, batch length).
/// Deterministic and pointer-free, so OFF and ON windows are comparable.
fn fold_event(fp: u64, class: usize, len: usize) -> u64 {
    let mut h = fp;
    for b in (class as u64).to_le_bytes() {
        h ^= b as u64;
        h = h.wrapping_mul(0x1000_0000_01b3);
    }
    for b in (len as u64).to_le_bytes() {
        h ^= b as u64;
        h = h.wrapping_mul(0x1000_0000_01b3);
    }
    h
}

/// Intercept ONE owner-magazine flush: append the batch's blocks (with the
/// production call's class and a batch-boundary marker on the last entry)
/// to the fixed buffer. Returns `true` when the batch was diverted (the
/// caller SKIPS the real flush), `false` when it must run the real flush —
/// which happens when no window is armed (never called then — the caller is
/// `cfg`-gated and checks [`ablate_active`] first), or when the buffer is
/// full / the window already failed: in that case the batch is REALLY
/// flushed at its original position and the overflow is counted (fail
/// closed; nothing is lost or double-flushed).
pub(crate) fn divert(class: usize, blocks: &[*mut u8], heap: &HeapCore) -> bool {
    debug_assert!(class <= u16::MAX as usize, "class fits the entry encoding");
    ABLATE.with(|s| {
        if !s.active.get() || s.failed.get() || s.owner_conflict.get() {
            return false;
        }
        // Owner pinning: every block in one window must belong to the SAME
        // heap — replay flushes through exactly one core. First divert pins
        // the owner; any later mismatch refuses the batch (the caller really
        // flushes it) and marks the window conflicted, so replay will NOT
        // flush the earlier blocks through the wrong core — it counts them
        // `replay_failed` instead (fail closed, no cross-core flush, no
        // silent loss).
        if s.buf.borrow().is_empty() {
            s.owner.set(heap as *const HeapCore as *mut HeapCore);
        } else if !core::ptr::eq(s.owner.get(), heap) {
            s.owner_conflict.set(true);
            return false;
        }
        let need = blocks.len();
        if need == 0 {
            // Defensive: an empty batch "diverts" trivially (the caller's
            // real flush of an empty batch is a no-op anyway).
            return true;
        }
        let mut buf = s.buf.borrow_mut();
        if buf.len() + need > buf.capacity() {
            // Overflow against the arm-time capacity: fail closed for the
            // rest of the window. THIS batch is not diverted — the caller
            // performs the real production flush at its original position;
            // earlier diverted blocks stay buffered for replay in order.
            s.failed.set(true);
            s.overflow.set(s.overflow.get() + need as u64);
            return false;
        }
        // Non-growing append: the capacity check above guarantees the
        // reserved arm-time allocation covers the batch — no allocation,
        // no reallocation inside the window.
        buf.extend(blocks.iter().map(|&ptr| AblateEntry {
            class: class as u16,
            batch_end: false,
            ptr,
        }));
        buf.last_mut().unwrap().batch_end = true;
        drop(buf);
        s.diverted.set(s.diverted.get() + need as u64);
        // Window diagnostics: one diverted flush event (class, len).
        if s.diag_active.get() {
            s.w_diverted_calls.set(s.w_diverted_calls.get() + 1);
            s.w_diverted_blocks
                .set(s.w_diverted_blocks.get() + need as u64);
            let c = class.min(SMALL_CLASS_COUNT - 1);
            s.w_class_calls[c].set(s.w_class_calls[c].get() + 1);
            s.w_class_blocks[c].set(s.w_class_blocks[c].get() + need as u64);
            s.w_events.set(s.w_events.get() + 1);
            s.w_fingerprint
                .set(fold_event(s.w_fingerprint.get(), class, need));
        }
        true
    })
}

/// Record ONE REAL production flush call (class, batch length) that ran in
/// place (the ablation window was off, refused the batch, or the whole
/// ablation mode is OFF). Called by the two owner-magazine flush sites in
/// `dealloc_own_base.rs`, `bench-internals`-gated; a no-op unless a marker
/// diagnostic window is open ([`diag_window_begin`]). No allocation, no
/// atomics — one `diag_active` bool check when no window is open.
pub(crate) fn record_real_flush(class: usize, len: usize) {
    ABLATE.with(|s| {
        if !s.diag_active.get() {
            return;
        }
        s.w_real_calls.set(s.w_real_calls.get() + 1);
        s.w_real_blocks.set(s.w_real_blocks.get() + len as u64);
        let c = class.min(SMALL_CLASS_COUNT - 1);
        s.w_class_calls[c].set(s.w_class_calls[c].get() + 1);
        s.w_class_blocks[c].set(s.w_class_blocks[c].get() + len as u64);
        s.w_events.set(s.w_events.get() + 1);
        s.w_fingerprint
            .set(fold_event(s.w_fingerprint.get(), class, len));
    });
}

/// Open (or re-open) a marker-window diagnostic window on this thread:
/// resets every window-LOCAL counter (diverted/real call+block totals,
/// per-class counts, event fingerprint) so the next readback covers exactly
/// one marker window. Does NOT touch the ablation arming state — the judge
/// opens this window for BOTH modes (OFF counts the real flushes, ON counts
/// the diverted ones). Plain `Cell` writes; no allocation.
pub fn diag_window_begin() {
    ABLATE.with(|s| {
        s.diag_active.set(true);
        s.w_diverted_calls.set(0);
        s.w_diverted_blocks.set(0);
        s.w_real_calls.set(0);
        s.w_real_blocks.set(0);
        for c in s.w_class_calls.iter() {
            c.set(0);
        }
        for c in s.w_class_blocks.iter() {
            c.set(0);
        }
        s.w_fingerprint.set(0xcbf2_9ce4_8422_2325);
        s.w_events.set(0);
    });
}

/// Read back and CLOSE the marker-window diagnostic window (the judge calls
/// this strictly post-timer, together with the replay). Window counters are
/// NOT reset here — the readback is the authoritative one-shot copy.
pub fn diag_window_state() -> FlushWindowDiag {
    ABLATE.with(|s| FlushWindowDiag {
        diverted_calls: s.w_diverted_calls.get(),
        diverted_blocks: s.w_diverted_blocks.get(),
        real_calls: s.w_real_calls.get(),
        real_blocks: s.w_real_blocks.get(),
        class_calls: s.w_class_calls.each_ref().map(|c| c.get()),
        class_blocks: s.w_class_blocks.each_ref().map(|c| c.get()),
        fingerprint: s.w_fingerprint.get(),
        events: s.w_events.get(),
    })
}

/// Close the marker-window diagnostic window (`diag_active = false`): plain
/// `Cell` write, no allocation, no atomics; a no-op when no window is open.
pub fn diag_window_end() {
    ABLATE.with(|s| s.diag_active.set(false));
}

/// Disarm the window (if one is armed) and REPLAY every diverted batch in
/// the original call order, exactly once, through
/// `AllocCore::flush_class_internal` — the SAME substrate flush the
/// production path would have executed. Called strictly AFTER the caller's
/// timing stopped (the judge calls it post-timer).
///
/// Concurrency/safety envelope: the buffer only ever holds blocks that were
/// magazine-resident on THIS thread's own heap when their production flush
/// was diverted (their state bytes stayed MAG, their segments stayed LIVE —
/// the diverted blocks still count live, so no segment could be recycled
/// under them); replay runs on the same thread with interception already
/// OFF, so no re-entry into [`divert`] can reorder or re-buffer anything;
/// the current freed block was never diverted (only already-resident blocks
/// are), so replay cannot touch a block whose dealloc frame is still live.
pub(crate) fn end_window_and_replay(heap: &mut HeapCore) -> [u64; 4] {
    ABLATE.with(|s| {
        if !s.active.get() {
            // Disarm-without-window / repeated finish: nothing buffered,
            // nothing to replay — idempotent no-op.
            return take_state_vals(s);
        }
        s.active.set(false);
        // Replay walks the buffered entries in place; the arm-time buffer is
        // released only after every entry is flushed exactly once.
        let n = s.buf.borrow().len();
        // Owner verification: replay may only run on the window's pinned
        // owner core. A mismatch (or a mid-window owner conflict) is fail
        // closed: the buffered blocks are counted `replay_failed` and the
        // buffer is cleared WITHOUT any flush — never flushed through a
        // core that does not own them, never silently dropped.
        let owner_ok =
            !s.owner_conflict.get() && core::ptr::eq(s.owner.get(), heap as *mut HeapCore);
        if !owner_ok {
            s.replay_failed.set(s.replay_failed.get() + n as u64);
            release_buf(s);
            return take_state_vals(s);
        }
        let mut replayed: u64 = 0;
        // One production batch is at most `TCACHE_CAP` blocks (a magazine
        // half-flush is `FLUSH_N`, the R1-01 eviction flush is 1), so a
        // fixed stack run buffer of `TCACHE_CAP` slots replays any batch.
        let mut run: [*mut u8; TCACHE_CAP] = [core::ptr::null_mut(); TCACHE_CAP];
        let buf = s.buf.borrow();
        let mut i = 0;
        while i < n {
            let class = buf[i].class as usize;
            let mut len = 0usize;
            loop {
                run[len] = buf[i].ptr;
                len += 1;
                let end = buf[i].batch_end;
                i += 1;
                if end {
                    break;
                }
            }
            // SAFETY: every entry of `run[0..len]` is a live small-class-`c`
            // allocation start owned by this thread's own heap (`heap`),
            // magazine-resident (state MAG) when its production flush was
            // diverted and untouched since; the batch was diverted from the
            // production path's own `flush_class_internal` call, so the
            // caller contract (live start, exact class, owned by this core,
            // freed exactly once — replay is the single free) is upheld
            // verbatim (`AllocCore::flush_class_internal` # Safety).
            #[allow(unsafe_code)] // P461: replay of diverted production flushes.
            unsafe {
                heap.core.flush_class_internal(class, &run[..len])
            };
            replayed += len as u64;
        }
        drop(buf);
        s.replayed.set(s.replayed.get() + replayed);
        release_buf(s);
        take_state_vals(s)
    })
}

fn take_state_vals(s: &AblateState) -> [u64; 4] {
    [
        s.diverted.get(),
        s.replayed.get(),
        s.overflow.get(),
        s.replay_failed.get(),
    ]
}

impl HeapCore {
    /// P461: disarm the flush-ablation window on the calling thread and
    /// replay its diverted owner-magazine flushes through this heap.
    /// `heap.core` is the caller's exclusively-owned live core (the same
    /// owner-only-access contract every free path already relies on).
    #[doc(hidden)]
    pub fn dbg_flush_ablation_end_and_replay(&mut self) -> [u64; 4] {
        end_window_and_replay(self)
    }
}

/// Fallback path for the impossible "window armed, replay requested, but the
/// owning heap is gone" case (the facade's `current_for_trim` returned
/// `None`): counts every still-buffered block as replay-failed instead of
/// silently dropping them. Fail closed, per the module contract.
pub fn count_replay_failed_for_buffered() {
    ABLATE.with(|s| {
        let n = s.buf.borrow().len();
        s.replay_failed.set(s.replay_failed.get() + n as u64);
        release_buf(s);
        s.active.set(false);
        s.owner.set(core::ptr::null_mut());
        s.owner_conflict.set(false);
    });
}
