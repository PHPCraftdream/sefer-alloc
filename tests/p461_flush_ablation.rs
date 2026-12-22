//! P461 flush-ablation diagnostic (task #410): integration tests for the
//! `bench-internals` owner-magazine flush interception, its arm-time (heap,
//! caller-capacity) thread-local buffer + counters, replay-after-timing
//! semantics, and the safe public arming/readback surface.
//!
//! Oracles (all on a directly claimed `HeapLease` core, the same
//! owner-thread discipline the interception relies on):
//! 1. **OFF no diversion** — with no window armed, freeing through the same
//!    overflow/evict paths leaves the ablation counters untouched (zero
//!    diverted), and a disarm-without-window replay is an idempotent no-op.
//! 2. **ON diversion + replay exactly once, all blocks returned** — while
//!    armed, each R1-01 eviction flush is diverted (counter delta == freed
//!    count); the replay returns every diverted block to the substrate in
//!    the original call order exactly once, proven by an address-set
//!    equality oracle: after the replay + a magazine drain, re-allocating
//!    the same population yields EXACTLY the original addresses.
//! 3. **Repeated enable/use safety** — arming while a window is live is a
//!    no-op (no reset, no growth: buffered blocks survive and replay), and
//!    a second arm/replay cycle on the same thread stays consistent.
//! 4. **Fail-closed env parsing** — the pure `WJ_FLUSH_ABLATE` classifier
//!    maps absent/`0` → off, `1` → on, anything else → invalid (fail
//!    closed).
//!
//! These tests are NOT run as part of this chunk (verification is left to
//! the orchestrator); they are gated to the feature combination the
//! interception compiles under.
//!
//! Note on allocation: this test binary sets NO `#[global_allocator]` and
//! exercises the allocator through direct `HeapCore` calls (same as the
//! judge), so the standard `Vec` allocations performed here in preparation
//! (and the arm-time buffer allocation itself, strictly before any window)
//! never land inside a measured ablation window and are invisible to the
//! Sefer-state oracles below.

#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "fastbin",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals"
))]

use std::alloc::Layout;
use std::collections::HashSet;
use std::sync::atomic::{AtomicBool, Ordering};

use sefer_alloc::registry::{bootstrap, heap_core::HeapCore, HeapRegistry};

// Serialise all tests in this file: the registry is a process-global static
// (same discipline as `tests/regression_r1_01_magazine_free_budget.rs`).
static SERIAL: AtomicBool = AtomicBool::new(false);

struct SerialGuard;
impl SerialGuard {
    fn acquire() -> Self {
        while SERIAL
            .compare_exchange(false, true, Ordering::Acquire, Ordering::Relaxed)
            .is_err()
        {
            std::hint::spin_loop();
        }
        SerialGuard
    }
}
impl Drop for SerialGuard {
    fn drop(&mut self) {
        SERIAL.store(false, Ordering::Release);
    }
}

const TCACHE_CAP: usize = 16;
/// How many extra frees past the free-side byte budget drive the R1-01
/// eviction flush (one diverted entry per free while armed).
const EXTRA: usize = 4;

/// Probe downward for a small class whose D3 refill (== R1-01 free-side)
/// budget clamps below `TCACHE_CAP` — same search strategy as
/// `tests/regression_r1_01_magazine_free_budget.rs`, so every free past
/// `cap` deterministically takes the R1-01 eviction-flush arm (the depot
/// arm requires a full `TCACHE_CAP` magazine and is skipped).
fn find_clamped_class(heap: &mut HeapCore) -> Option<(usize, Layout, usize)> {
    for candidate in [
        260 * 1024,
        200 * 1024,
        128 * 1024,
        64 * 1024,
        32 * 1024,
        16 * 1024,
        8 * 1024,
    ] {
        let layout = Layout::from_size_align(candidate, 8).ok()?;
        let Some(class_idx) = heap.dbg_class_for(layout) else {
            continue; // Large/huge path — not a magazine class.
        };
        let cap = heap.dbg_refill_n_for_class(class_idx);
        if cap > 0 && cap < TCACHE_CAP {
            return Some((class_idx, layout, cap));
        }
    }
    None
}

/// Allocate `n` live blocks of `layout` on `heap`, as an address set.
fn alloc_set(heap: &mut HeapCore, layout: Layout, n: usize) -> Option<HashSet<usize>> {
    let mut set = HashSet::new();
    for _ in 0..n {
        let p = heap.alloc(layout);
        if p.is_null() {
            return None;
        }
        set.insert(p as usize);
    }
    Some(set)
}

/// Free a whole address set (unspecified order is fine here: every free
/// past `cap` diverts/flushes exactly one evicted block regardless).
fn free_set(heap: &mut HeapCore, set: &HashSet<usize>, layout: Layout) {
    for &p in set {
        // SAFETY: `p` is a live block `heap` allocated in `alloc_set`; this
        // is its single logical free.
        unsafe { heap.dealloc(p as *mut u8, layout) };
    }
}

#[test]
fn env_parse_is_fail_closed() {
    let _serial = SerialGuard::acquire();
    assert_eq!(
        sefer_alloc::SeferAlloc::dbg_flush_ablation_env_parse(None),
        0
    );
    assert_eq!(
        sefer_alloc::SeferAlloc::dbg_flush_ablation_env_parse(Some("0")),
        0
    );
    assert_eq!(
        sefer_alloc::SeferAlloc::dbg_flush_ablation_env_parse(Some("1")),
        1
    );
    // Invalid values fail closed (off), never arm.
    for bad in ["", "yes", "true", "2", "ON", "01"] {
        assert_eq!(
            sefer_alloc::SeferAlloc::dbg_flush_ablation_env_parse(Some(bad)),
            2,
            "value {bad:?} must classify invalid"
        );
    }
}

/// P428: regression for the RAW `OsStr` classifier
/// (`dbg_flush_ablation_env_parse_os`, the exact mapping the process-once
/// `var_os` resolution applies): absent/`0` → off, `1` → on, anything else —
/// INCLUDING non-Unicode raw bytes on Unix, which `std::env::var(...).ok()`
/// would have silently mapped to absent (OFF) — is INVALID (fail closed).
#[test]
fn env_parse_os_is_fail_closed_on_non_unicode() {
    use std::ffi::OsStr;
    let c = sefer_alloc::SeferAlloc::dbg_flush_ablation_env_parse_os;
    // Existing valid/invalid cases, through the pure classifier path.
    assert_eq!(c(None), 0, "absent WJ_FLUSH_ABLATE must classify off");
    assert_eq!(c(Some(OsStr::new("0"))), 0, "`0` must classify off");
    assert_eq!(c(Some(OsStr::new("1"))), 1, "`1` must classify on");
    for bad in ["", "yes", "true", "2", "ON", "01", " "] {
        assert_eq!(
            c(Some(OsStr::new(bad))),
            2,
            "value {bad:?} must classify invalid"
        );
    }
    // Non-Unicode raw bytes are INVALID too — the reason the resolution reads
    // `var_os` instead of `var(...).ok()`.
    #[cfg(unix)]
    {
        use std::os::unix::ffi::OsStrExt;
        let non_unicode = OsStr::from_bytes(&[0xFF]);
        assert_eq!(
            c(Some(non_unicode)),
            2,
            "non-Unicode WJ_FLUSH_ABLATE must classify invalid (fail closed)"
        );
    }
}

/// P428 (task #413): the judge-only `WJ_FREE_ORDER_FOLD` classifier (the
/// SAME source the judge's startup resolution `include!`s —
/// `examples/_shared/p428_fold_env.rs`) is fail-closed: absent/`1` → ON,
/// exactly `0` → OFF, everything else (including non-Unicode bytes on Unix)
/// → INVALID.
mod p428_fold_env {
    include!("../examples/_shared/p428_fold_env.rs");
}

#[test]
fn fold_env_parse_is_fail_closed() {
    use std::ffi::OsStr;
    let c = p428_fold_env::classify_free_order_fold_env;
    // ABSENT = ON (task #413: absent/1 fold on all arms).
    assert_eq!(c(None), 1, "absent WJ_FREE_ORDER_FOLD must default ON");
    assert_eq!(c(Some(OsStr::new("1"))), 1, "`1` must classify ON");
    assert_eq!(c(Some(OsStr::new("0"))), 0, "`0` must classify OFF");
    // Invalid values fail closed (exit 2 at the judge startup gate, before
    // any measurement).
    for bad in ["", "yes", "true", "2", "ON", "01", " "] {
        assert_eq!(
            c(Some(OsStr::new(bad))),
            2,
            "value {bad:?} must classify invalid"
        );
    }
    // Non-Unicode raw bytes are INVALID too — the classifier takes `&OsStr`
    // precisely so they cannot silently fall back to the absent (ON) case.
    #[cfg(unix)]
    {
        use std::os::unix::ffi::OsStrExt;
        let non_unicode = OsStr::from_bytes(&[0xFF]);
        assert_eq!(c(Some(non_unicode)), 2, "non-Unicode must classify invalid");
    }
}

/// P428 (task #413): the safe `buffer_bytes` getter tracks the arm-time
/// ablation buffer exactly — `None` before any arming, a positive byte size
/// right after arming, unchanged by a repeated arm (no reallocation), and
/// `None` again once the window ended and the buffer was released.
#[test]
fn buffer_bytes_tracks_arm_time_buffer() {
    let _serial = SerialGuard::acquire();
    let _ = bootstrap::ensure();
    let mut lease =
        HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep).expect("claim");
    let heap = lease.core();
    heap.dbg_flush_all();
    // No window armed on this fresh thread state: no arm-time buffer.
    assert_eq!(
        sefer_alloc::SeferAlloc::dbg_flush_ablation_buffer_bytes(),
        None,
        "no armed window: no arm-time buffer bytes"
    );
    // Arm with a caller capacity (the same route the judge uses via
    // `dbg_flush_ablation_arm`); the buffer is allocated + touched here,
    // strictly outside any measured window.
    assert!(sefer_alloc::SeferAlloc::dbg_flush_ablation_arm_for_test(
        1024
    ));
    let Some(bytes) = sefer_alloc::SeferAlloc::dbg_flush_ablation_buffer_bytes() else {
        panic!("armed window must report a positive arm-time buffer byte size");
    };
    assert!(bytes > 0, "buffer byte size must be positive, got {bytes}");
    // Repeated arming is a no-op: the same buffer survives, so the byte
    // size (capacity * entry size) is unchanged.
    assert!(sefer_alloc::SeferAlloc::dbg_flush_ablation_arm_for_test(
        4096
    ));
    assert_eq!(
        sefer_alloc::SeferAlloc::dbg_flush_ablation_buffer_bytes(),
        Some(bytes),
        "repeated arm must not reallocate or grow the arm-time buffer"
    );
    // Ending the window releases the arm-time buffer: the getter reports
    // None again (fail-safe, never a fabricated size).
    let state = heap.dbg_flush_ablation_end_and_replay();
    assert_eq!(
        sefer_alloc::SeferAlloc::dbg_flush_ablation_buffer_bytes(),
        None,
        "after the replay the arm-time buffer must be released"
    );
    // Nothing was diverted (no frees while armed), so the replay is an
    // exact no-op on the counters.
    assert_eq!(state[0], 0, "nothing diverted in this test");
}

#[test]
fn diag_window_counts_real_flushes_per_marker_window() {
    let _serial = SerialGuard::acquire();
    let _ = bootstrap::ensure();
    let mut lease =
        HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep).expect("claim");
    let heap = lease.core();
    heap.dbg_flush_all();
    let Some((_class_idx, layout, cap)) = find_clamped_class(heap) else {
        panic!("no clamped small class found (see find_clamped_class)");
    };
    // Open a marker-window diagnostic (the OFF route: real flushes counted).
    sefer_alloc::SeferAlloc::dbg_flush_ablation_diag_window_begin();
    let Some(live) = alloc_set(heap, layout, cap + EXTRA) else {
        eprintln!("OOM allocating the probed large-small-class layout — skip");
        return;
    };
    free_set(heap, &live, layout);
    let diag = sefer_alloc::SeferAlloc::dbg_flush_ablation_diag_window_state();
    // Real production flushes ran in the window; nothing was diverted (no
    // ablation window armed).
    assert!(
        diag.real_calls > 0 && diag.real_blocks >= diag.real_calls,
        "OFF window must count real flush calls/blocks, got {diag:?}"
    );
    assert_eq!(
        diag.diverted_calls, 0,
        "no ablation window: nothing diverted"
    );
    assert!(
        diag.events >= diag.real_calls,
        "every flush event is folded in"
    );
    assert!(
        diag.events > 0,
        "event fingerprint must see the window's flushes"
    );
    // Per-class aggregation: every real flush event is counted in exactly
    // one class bucket; the summed block lengths match the block total.
    let call_sum: u64 = diag.class_calls.iter().sum();
    let block_sum: u64 = diag.class_blocks.iter().sum();
    assert_eq!(call_sum, diag.real_calls + diag.diverted_calls);
    assert_eq!(block_sum, diag.real_blocks + diag.diverted_blocks);
    // Re-opening the window resets every counter: window-local, never
    // process lifetime.
    sefer_alloc::SeferAlloc::dbg_flush_ablation_diag_window_begin();
    let reset = sefer_alloc::SeferAlloc::dbg_flush_ablation_diag_window_state();
    assert_eq!(
        (
            reset.real_calls,
            reset.real_blocks,
            reset.events,
            reset.fingerprint
        ),
        (0, 0, 0, 0xcbf2_9ce4_8422_2325),
        "diag_window_begin must reset the window counters"
    );
}

#[test]
fn off_no_diversion_and_idle_replay_is_a_noop() {
    let _serial = SerialGuard::acquire();
    let _ = bootstrap::ensure();
    let mut lease =
        HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep).expect("claim");
    let heap = lease.core();
    heap.dbg_flush_all();
    let Some((_class_idx, layout, cap)) = find_clamped_class(heap) else {
        panic!("no clamped small class found (see find_clamped_class)");
    };

    let before = sefer_alloc::SeferAlloc::dbg_flush_ablation_take_state();

    let Some(live) = alloc_set(heap, layout, cap + EXTRA) else {
        eprintln!("OOM allocating the probed large-small-class layout — skip");
        return;
    };
    // No window armed (OFF): the eviction flushes really run.
    free_set(heap, &live, layout);

    let after = sefer_alloc::SeferAlloc::dbg_flush_ablation_take_state();
    assert_eq!(after[0], before[0], "OFF: nothing diverted");
    assert_eq!(after[2], before[2], "OFF: no overflow");
    assert_eq!(after[3], before[3], "OFF: no replay failure");
    // The flush-ablation replay route must be inert with no window: an
    // explicit replay on the owning core changes nothing buffered.
    let replayed = heap.dbg_flush_ablation_end_and_replay();
    assert_eq!(
        replayed, after,
        "OFF: disarm-without-window replay is a no-op"
    );

    // Sanity: the freed blocks are genuinely back in the substrate (the
    // same re-allocation population comes back), so the OFF run lost none.
    heap.dbg_flush_all();
    let Some(re_live) = alloc_set(heap, layout, cap + EXTRA) else {
        panic!("re-allocation after OFF frees must succeed");
    };
    assert_eq!(
        re_live, live,
        "OFF: every freed block must be reusable from the substrate freelist"
    );
    free_set(heap, &re_live, layout);
    let _ = cap;
}

#[test]
fn on_diversion_replays_every_block_exactly_once() {
    let _serial = SerialGuard::acquire();
    let _ = bootstrap::ensure();
    let mut lease =
        HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep).expect("claim");
    let heap = lease.core();
    heap.dbg_flush_all();
    let Some((class_idx, layout, cap)) = find_clamped_class(heap) else {
        panic!("no clamped small class found (see find_clamped_class)");
    };

    let before = sefer_alloc::SeferAlloc::dbg_flush_ablation_take_state();
    let Some(live) = alloc_set(heap, layout, cap + EXTRA) else {
        eprintln!("OOM allocating the probed large-small-class layout — skip");
        return;
    };
    // Fill the magazine to its free-side budget (real pushes, no flush).
    for &p in live.iter().take(cap) {
        // SAFETY: live allocation of `heap`, single free.
        unsafe { heap.dealloc(p as *mut u8, layout) };
    }
    // Arm AFTER the fill with capacity EXACTLY the number of blocks about
    // to be diverted: the next `EXTRA` frees each hit the R1-01 eviction arm
    // with a full-budget magazine and must be diverted (exactly-demand
    // capacity ⇒ zero overflow).
    assert!(sefer_alloc::SeferAlloc::dbg_flush_ablation_arm_for_test(
        EXTRA
    ));
    for &p in live.iter().skip(cap) {
        // SAFETY: live allocation of `heap`, single free.
        unsafe { heap.dealloc(p as *mut u8, layout) };
    }
    let diverted = sefer_alloc::SeferAlloc::dbg_flush_ablation_take_state();
    assert_eq!(
        diverted[0] - before[0],
        EXTRA as u64,
        "ON: every eviction flush while armed must be diverted"
    );
    assert_eq!(diverted[2], before[2], "ON: no overflow");
    assert_eq!(diverted[3], before[3], "ON: no replay failure");

    // Replay AFTER the "timing" (here: after the whole free loop): every
    // diverted block is returned to the substrate, in order, exactly once.
    let post = heap.dbg_flush_ablation_end_and_replay();
    assert_eq!(
        post[1] - before[1],
        EXTRA as u64,
        "replay must flush exactly the diverted count"
    );
    assert_eq!(post[3], before[3], "replay must not fail");

    // Equivalence oracle: drain the residual magazine, then re-allocate the
    // SAME population — the substrate freelist must hand back exactly the
    // original addresses (every diverted block genuinely returned once, and
    // nothing double-freed: a duplicate would shrink the re-allocated set).
    heap.dbg_flush_all();
    let Some(re_live) = alloc_set(heap, layout, cap + EXTRA) else {
        panic!("re-allocation after replay must succeed");
    };
    assert_eq!(
        re_live, live,
        "replay must return every diverted block to the substrate freelist"
    );
    free_set(heap, &re_live, layout);
    let _ = (class_idx, cap);
}

#[test]
fn repeated_arm_and_replay_cycles_are_safe() {
    let _serial = SerialGuard::acquire();
    let _ = bootstrap::ensure();
    let mut lease =
        HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep).expect("claim");
    let heap = lease.core();
    heap.dbg_flush_all();
    let Some((_class_idx, layout, cap)) = find_clamped_class(heap) else {
        panic!("no clamped small class found (see find_clamped_class)");
    };

    let before = sefer_alloc::SeferAlloc::dbg_flush_ablation_take_state();
    let Some(live) = alloc_set(heap, layout, cap + 2) else {
        eprintln!("OOM allocating the probed large-small-class layout — skip");
        return;
    };
    for &p in live.iter().take(cap) {
        // SAFETY: live allocation of `heap`, single free.
        unsafe { heap.dealloc(p as *mut u8, layout) };
    }
    // Arm, then arm AGAIN while the window is live with a SMALLER capacity:
    // the second call must be a no-op (no reset — the buffered block
    // survives; no reallocation or capacity shrink).
    assert!(sefer_alloc::SeferAlloc::dbg_flush_ablation_arm_for_test(
        EXTRA
    ));
    let mid = live.iter().nth(cap).copied().unwrap();
    // SAFETY: live allocation of `heap`, single free.
    unsafe { heap.dealloc(mid as *mut u8, layout) };
    assert!(sefer_alloc::SeferAlloc::dbg_flush_ablation_arm_for_test(1));
    let last = live.iter().nth(cap + 1).copied().unwrap();
    // SAFETY: live allocation of `heap`, single free.
    unsafe { heap.dealloc(last as *mut u8, layout) };

    let mid_state = sefer_alloc::SeferAlloc::dbg_flush_ablation_take_state();
    assert_eq!(
        mid_state[0] - before[0],
        2,
        "repeated arming must not reset or lose buffered blocks"
    );
    let post = heap.dbg_flush_ablation_end_and_replay();
    assert_eq!(post[1] - before[1], 2, "both diverted blocks replay once");
    assert_eq!(post[3], before[3], "no replay failure");

    // Drain the residual magazine, then re-fill the population so the next
    // free past the budget again takes the eviction arm.
    heap.dbg_flush_all();
    let Some(re_live) = alloc_set(heap, layout, cap + 1) else {
        panic!("re-allocation must succeed");
    };
    for &p in re_live.iter().take(cap) {
        // SAFETY: live allocation of `heap`, single free.
        unsafe { heap.dealloc(p as *mut u8, layout) };
    }
    let p2 = *re_live.iter().nth(cap).unwrap();
    // Arm for exactly the second-cycle demand: one block (the eviction free
    // below). Arming only now also keeps unrelated flushes during the drain
    // and re-allocation outside any live window.
    assert!(sefer_alloc::SeferAlloc::dbg_flush_ablation_arm_for_test(1));
    // SAFETY: live allocation of `heap`, single free.
    unsafe { heap.dealloc(p2 as *mut u8, layout) };
    let state = sefer_alloc::SeferAlloc::dbg_flush_ablation_take_state();
    assert_eq!(
        state[0] - post[0],
        1,
        "second cycle diverts exactly one more block"
    );
    let post2 = heap.dbg_flush_ablation_end_and_replay();
    assert_eq!(post2[1] - post[1], 1, "second cycle replays exactly once");
    assert_eq!(post2[3], post[3], "no replay failure in the second cycle");

    // Idempotence: finishing with no live window changes nothing.
    let idle = heap.dbg_flush_ablation_end_and_replay();
    assert_eq!(idle, post2, "replay without an armed window is a no-op");
}

/// Regression (P461 second pass): arm-time capacity EXACTLY the number of
/// really diverted blocks — every batch fits, no overflow, and the replay
/// still returns every diverted block exactly once.
#[test]
fn arm_capacity_exactly_equal_to_demand_diverts_without_overflow() {
    let _serial = SerialGuard::acquire();
    let _ = bootstrap::ensure();
    let mut lease =
        HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep).expect("claim");
    let heap = lease.core();
    heap.dbg_flush_all();
    let Some((_class_idx, layout, cap)) = find_clamped_class(heap) else {
        panic!("no clamped small class found (see find_clamped_class)");
    };

    let before = sefer_alloc::SeferAlloc::dbg_flush_ablation_take_state();
    let Some(live) = alloc_set(heap, layout, cap + EXTRA) else {
        eprintln!("OOM allocating the probed large-small-class layout — skip");
        return;
    };
    for &p in live.iter().take(cap) {
        // SAFETY: live allocation of `heap`, single free.
        unsafe { heap.dealloc(p as *mut u8, layout) };
    }
    // Capacity EXACTLY the demand: every eviction flush of the window
    // diverts one entry, so `EXTRA` fits with zero slack.
    assert!(sefer_alloc::SeferAlloc::dbg_flush_ablation_arm_for_test(
        EXTRA
    ));
    for &p in live.iter().skip(cap) {
        // SAFETY: live allocation of `heap`, single free.
        unsafe { heap.dealloc(p as *mut u8, layout) };
    }
    let diverted = sefer_alloc::SeferAlloc::dbg_flush_ablation_take_state();
    assert_eq!(
        diverted[0] - before[0],
        EXTRA as u64,
        "exact-demand capacity must divert every eviction flush"
    );
    assert_eq!(
        diverted[2], before[2],
        "exact-demand capacity must not overflow"
    );
    assert_eq!(diverted[3], before[3], "no replay failure");
    let post = heap.dbg_flush_ablation_end_and_replay();
    assert_eq!(post[1] - before[1], EXTRA as u64, "replayed exactly once");
    assert_eq!(post[3], before[3], "replay must not fail");
    heap.dbg_flush_all();
    let Some(re_live) = alloc_set(heap, layout, cap + EXTRA) else {
        panic!("re-allocation after replay must succeed");
    };
    assert_eq!(
        re_live, live,
        "every diverted block must be back in the substrate freelist"
    );
    free_set(heap, &re_live, layout);
}

/// Regression (P461 second pass): capacity BELOW the real demand — the
/// overflowing batches fail closed (really flushed in place, overflow
/// counted, diversion disabled for the rest of the window), no live block is
/// lost or double-freed, and after the replay the whole original population
/// is re-obtainable and usable again.
#[test]
fn arm_capacity_below_demand_overflows_fail_closed_without_loss() {
    let _serial = SerialGuard::acquire();
    let _ = bootstrap::ensure();
    let mut lease =
        HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep).expect("claim");
    let heap = lease.core();
    heap.dbg_flush_all();
    let Some((_class_idx, layout, cap)) = find_clamped_class(heap) else {
        panic!("no clamped small class found (see find_clamped_class)");
    };

    let before = sefer_alloc::SeferAlloc::dbg_flush_ablation_take_state();
    let Some(live) = alloc_set(heap, layout, cap + EXTRA) else {
        eprintln!("OOM allocating the probed large-small-class layout — skip");
        return;
    };
    for &p in live.iter().take(cap) {
        // SAFETY: live allocation of `heap`, single free.
        unsafe { heap.dealloc(p as *mut u8, layout) };
    }
    // Capacity one entry SHORT of the demand: exactly one batch diverts,
    // every later eviction flush overflows and really flushes in place.
    assert!(sefer_alloc::SeferAlloc::dbg_flush_ablation_arm_for_test(
        EXTRA - 1
    ));
    for &p in live.iter().skip(cap) {
        // SAFETY: live allocation of `heap`, single free.
        unsafe { heap.dealloc(p as *mut u8, layout) };
    }
    let diverted = sefer_alloc::SeferAlloc::dbg_flush_ablation_take_state();
    assert_eq!(
        diverted[0] - before[0],
        (EXTRA - 1) as u64,
        "only the batches fitting the capacity divert"
    );
    assert_eq!(
        diverted[2] - before[2],
        1,
        "the single overflowing batch is counted once"
    );
    let post = heap.dbg_flush_ablation_end_and_replay();
    assert_eq!(
        post[1] - before[1],
        (EXTRA - 1) as u64,
        "replay flushes exactly the diverted blocks"
    );
    assert_eq!(post[3], before[3], "replay must not fail");
    // Loss/double-free oracle: drain, then re-allocate the SAME population —
    // every block (diverted+replayed AND really flushed in place) must come
    // back exactly once (a duplicate would shrink the re-allocated set).
    heap.dbg_flush_all();
    let Some(re_live) = alloc_set(heap, layout, cap + EXTRA) else {
        panic!("re-allocation after overflow run must succeed");
    };
    assert_eq!(
        re_live, live,
        "no live block may be lost or double-freed by the overflow run"
    );
    free_set(heap, &re_live, layout);
}

/// Regression (P461 second pass): re-arming with a DIFFERENT (smaller)
/// capacity while a window is already active is a safe no-op — no reset, no
/// reallocation, no corruption of the already-buffered blocks; everything
/// buffered before AND after the re-arm replays exactly once.
#[test]
fn rearm_with_different_capacity_mid_window_is_a_noop() {
    let _serial = SerialGuard::acquire();
    let _ = bootstrap::ensure();
    let mut lease =
        HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep).expect("claim");
    let heap = lease.core();
    heap.dbg_flush_all();
    let Some((_class_idx, layout, cap)) = find_clamped_class(heap) else {
        panic!("no clamped small class found (see find_clamped_class)");
    };

    let before = sefer_alloc::SeferAlloc::dbg_flush_ablation_take_state();
    let Some(live) = alloc_set(heap, layout, cap + 2) else {
        eprintln!("OOM allocating the probed large-small-class layout — skip");
        return;
    };
    for &p in live.iter().take(cap) {
        // SAFETY: live allocation of `heap`, single free.
        unsafe { heap.dealloc(p as *mut u8, layout) };
    }
    assert!(sefer_alloc::SeferAlloc::dbg_flush_ablation_arm_for_test(
        EXTRA
    ));
    let a = live.iter().nth(cap).copied().unwrap();
    // SAFETY: live allocation of `heap`, single free.
    unsafe { heap.dealloc(a as *mut u8, layout) };
    // Re-arm mid-window with a SMALLER capacity: must not reset the buffer,
    // shrink it, or disturb its content.
    assert!(sefer_alloc::SeferAlloc::dbg_flush_ablation_arm_for_test(1));
    let b = live.iter().nth(cap + 1).copied().unwrap();
    // SAFETY: live allocation of `heap`, single free.
    unsafe { heap.dealloc(b as *mut u8, layout) };
    let mid = sefer_alloc::SeferAlloc::dbg_flush_ablation_take_state();
    assert_eq!(
        mid[0] - before[0],
        2,
        "re-arm with another capacity must not reset or lose buffered blocks"
    );
    assert_eq!(mid[2], before[2], "re-arm must not spuriously overflow");
    let post = heap.dbg_flush_ablation_end_and_replay();
    assert_eq!(post[1] - before[1], 2, "both diverted blocks replay once");
    assert_eq!(post[3], before[3], "no replay failure");
    heap.dbg_flush_all();
    let Some(re_live) = alloc_set(heap, layout, cap + 2) else {
        panic!("re-allocation after replay must succeed");
    };
    assert_eq!(
        re_live, live,
        "every diverted block must be back in the substrate freelist"
    );
    free_set(heap, &re_live, layout);
}
