#![cfg(feature = "carve-first")]
#![cfg(feature = "bench-internals")]
//! Task #388 / P419 §1 — free-before-bump order, OFF vs ON, as a real
//! address postcondition counterfactual.
//!
//! P419 §1: OFF preserves free-before-bump (free-list drain → discovery →
//! bump carve), so a freed block available to discovery is REUSED by the
//! next refill. ON (opted-in MAG refill) inverts the order: the bump carve
//! runs BEFORE any drain/discovery, so the same freed block is NOT consumed
//! and the refill serves bump-fresh blocks instead.
//!
//! `carve_first` is a process-level FIRST-CONFIG-WINS switch, so one mode
//! per process. This file runs BOTH modes as child processes re-exec'ing
//! this same test binary via `std::process::Command::current_exe()` with
//! `--exact <test> --nocapture` and a mode env var (the established
//! `tests/regression_freelist_next_validation.rs` / `r8_terminal_global.rs`
//! pattern). Each child starts with an empty fresh allocator, creates BOTH
//! a freed block available to discovery (cross-thread free → sidecar
//! ingress) AND uncarved bump room, performs MAG refills through the
//! production `GlobalAlloc` face, then asserts the ADDRESS postcondition:
//!
//! - OFF: the freed address is REUSED (appears among the wave's served
//!   addresses); readback settles `Some(false)`; the carve-first attempt
//!   diagnostic does NOT move (the flag was never consulted).
//! - ON: the freed address is NOT consumed (absent from the entire wave);
//!   the served blocks are bump-fresh (the wave's refill served
//!   `blocks_before_first_discovery > 0` — carved before any discovery);
//!   readback settles `Some(true)`; attempts/issues moved.
//!
//! The parent invokes both child modes and asserts exit success plus the
//! child's OK marker. A mutant that drains-before-carve in ON mode fails
//! the ON child (the freed address would be reused); a mutant that carves
//! before draining in OFF mode fails the OFF child.
//!
//! ONE `#[test]` per file: the counter diagnostics are cumulative
//! process-wide; each child is its own fresh process.

use std::alloc::{GlobalAlloc, Layout};
use std::process::Command;
use std::sync::{mpsc, Arc};

use sefer_alloc::{SeferAlloc, SeferConfig};

const TEST_NAME: &str = "p419_free_before_bump_counterfactual";
const MODE_ENV: &str = "P419_FBB_MODE";

/// One small class: 64 B blocks with 8 B alignment.
const CLASS_SIZE: usize = 64;
const CLASS_ALIGN: usize = 8;
/// Well under one segment's carve room for this class (fresh bump room is
/// guaranteed for the whole wave), but spanning several magazine refills.
const WAVE: usize = 2048;

/// Channel wrapper for the victim pointer handed to the remote-free thread.
/// `*mut u8` is not `Send`; the sender fully owns the block (allocated
/// through this same face, never aliased), the channel transfer is the
/// one-time ownership hand-off, and the receiver deallocates it exactly
/// once — no references or bytes cross the channel (same idiom as
/// `tests/batch_large_deferred_reclaim.rs` / `tests/race_norecycle.rs`).
struct SendPtr(*mut u8);
// SAFETY: one-time ownership transfer; only the receiver accesses/frees it.
unsafe impl Send for SendPtr {}

// `Arc<SeferAlloc>` crossing into the spawned thread is sound: `SeferAlloc`
// holds only plain config data (`LargeCacheConfig` + the `carve_first` bool),
// and `unsafe impl GlobalAlloc for SeferAlloc` (src/global/sefer_alloc/
// global_alloc.rs) requires `Send + Sync` of the type — the installed-static
// idiom in `tests/global_alloc_mt.rs` relies on the same bounds.

/// Child body for one mode. Runs in a fresh process with an empty fresh
/// allocator; returns only after all child-side assertions passed.
fn run_child(mode: &str) {
    let on = match mode {
        "off" => false,
        "on" => true,
        other => panic!("unknown child mode {other}"),
    };

    // Fresh allocator: settles the process flag for this child process
    // (first-config-wins; the child process has published nothing before).
    let alloc = if on {
        Arc::new(SeferAlloc::with_sefer_config(
            SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(true),
        ))
    } else {
        Arc::new(SeferAlloc::with_sefer_config(SeferConfig::new(
            sefer_alloc::CachedPayloadDecommit::Keep,
        )))
    };
    let (a0, i0, b0, _r0, _rb0, _c0) = SeferAlloc::dbg_carve_first_counters();

    let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();

    // 1. Allocate the victim block and dirty it.
    // SAFETY: sound `GlobalAlloc` face.
    let victim = unsafe { alloc.alloc(layout) };
    assert!(!victim.is_null());
    // SAFETY: in-bounds write to a live unique block.
    unsafe { victim.write(0x5Au8) };

    // 2. Free it from ANOTHER thread: a cross-thread (remote) free lands in
    //    the sidecar ingress, available to discovery but NOT in this
    //    thread's magazine/depot — the exact "free block available to
    //    discovery" state P419 §1 contrasts.
    let (tx, rx) = mpsc::channel::<SendPtr>();
    let (ack_tx, ack_rx) = mpsc::channel::<()>();
    let remote = Arc::clone(&alloc);
    let remote_layout = layout;
    std::thread::spawn(move || {
        let v = rx.recv().expect("victim pointer").0;
        // SAFETY: freeing the victim with exactly its layout through the
        // same face that allocated it; the remote thread's heap does not
        // own it, so this is a remote free (sidecar ingress).
        unsafe { remote.dealloc(v, remote_layout) };
        ack_tx.send(()).expect("ack");
    });
    tx.send(SendPtr(victim)).expect("send victim");
    ack_rx.recv().expect("free ack");
    drop(tx);

    // 3. Perform MAG refills through the production GlobalAlloc face: the
    //    magazine empties several times over the wave; each refill miss
    //    takes the refill path whose ORDER this test pins.
    let mut served = Vec::with_capacity(WAVE);
    let mut reused_victim = false;
    for i in 0..WAVE {
        // SAFETY: sound `GlobalAlloc` face.
        let p = unsafe { alloc.alloc(layout) };
        assert!(
            !p.is_null(),
            "{mode}: wave allocation {i} failed unexpectedly"
        );
        if p == victim {
            reused_victim = true;
        }
        for &q in &served {
            assert_ne!(p, q, "{mode}: duplicate served address");
        }
        served.push(p);
    }

    // 4. Mode-specific ADDRESS postconditions (the counterfactual proper).
    if on {
        assert_eq!(
            SeferAlloc::dbg_carve_first_readback(),
            Some(true),
            "on: first-config-wins readback must settle Some(true)"
        );
        assert!(
            !reused_victim,
            "on: carve-first must serve bump-fresh blocks BEFORE any drain/discovery — the freed address must remain unconsumed by the refill wave"
        );
        let (a1, i1, b1, _r1, _rb1, _c1) = SeferAlloc::dbg_carve_first_counters();
        assert!(a1 > a0, "on: refill misses must consult the settled flag");
        assert!(
            i1 > i0,
            "on: carve-first refills must serve short successes"
        );
        assert!(
            b1 > b0,
            "on: served prefix must be carved BEFORE any discovery (blocks_before_first_discovery > 0)"
        );
    } else {
        assert_eq!(
            SeferAlloc::dbg_carve_first_readback(),
            Some(false),
            "off: default-false config must settle Some(false)"
        );
        assert!(
            reused_victim,
            "off: free-before-bump must reuse the freed (discovery-available) address in the refill wave"
        );
        let (a1, _i1, _b1, _r1, _rb1, _c1) = SeferAlloc::dbg_carve_first_counters();
        assert_eq!(
            a1, a0,
            "off: the carve-first Stage-0 attempt must never run when the flag is false"
        );
    }

    // 5. Cleanup: hand every served block back (the victim is already free).
    // SAFETY: each pointer is a live block of exactly `layout`.
    for &p in &served {
        if p != victim {
            unsafe { alloc.dealloc(p, layout) };
        }
    }

    println!("P419_FBB_OK mode={mode}");
}

#[test]
fn p419_free_before_bump_counterfactual() {
    // Child dispatch: the re-exec'd binary runs only this test (--exact);
    // a mode env var selects the child body.
    if let Ok(mode) = std::env::var(MODE_ENV) {
        run_child(&mode);
        return;
    }

    // Parent: invoke BOTH child modes (each is a fresh process, so
    // first-config-wins gives each its own settled flag), assert exit
    // success and the child OK marker.
    for mode in ["off", "on"] {
        let output = Command::new(std::env::current_exe().unwrap())
            .args(["--exact", TEST_NAME, "--nocapture"])
            .env(MODE_ENV, mode)
            .output()
            .expect("spawn child test process");
        let stdout = String::from_utf8_lossy(&output.stdout);
        let stderr = String::from_utf8_lossy(&output.stderr);
        assert!(
            output.status.success(),
            "{mode} child failed (status {:?}):\nstdout:\n{stdout}\nstderr:\n{stderr}",
            output.status.code()
        );
        assert!(
            stdout.contains(&format!("P419_FBB_OK mode={mode}")),
            "{mode} child did not report OK:\nstdout:\n{stdout}\nstderr:\n{stderr}"
        );
    }
}
