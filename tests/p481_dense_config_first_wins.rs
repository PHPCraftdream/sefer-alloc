#![cfg(all(
    feature = "large-dense-levers",
    feature = "bench-internals",
    feature = "internals",
    not(feature = "carve-first"),
    not(feature = "numa-aware"),
    not(feature = "exact-span-large"),
    not(miri)
))]
//! Task #427 (P481) — first-config-wins / conflict / diagnostics readback
//! scope test (the `SeferDenseConfig` twin of
//! `tests/p388_carve_first_flag.rs`): the first successfully materialized
//! heap settles BOTH handle switches process-wide (the explicit config in
//! this process is the first materialization); a later CONFLICTING
//! successful bind (fresh thread) is absorbed — the settled values stay —
//! and counted in `P481_DENSE_CONFIG_CONFLICTS`; a later DEFAULT-chain bind
//! (`SeferAlloc::new`) settles nothing and counts nothing (the if-unset
//! default publication is a no-op after any settle); the passive
//! `dbg_large_dense_publication` / resolved `dbg_large_dense_readback` /
//! `dbg_large_dense_counters` diagnostics report publication state and
//! resolved values.
//!
//! ONE `#[test]` per file (process-global atomics require serialization).

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{SeferAlloc, SeferDenseConfig};

#[test]
fn p481_first_config_wins_readback_conflicts_and_diagnostics() {
    // 1. Fresh process: nothing materialized yet.
    let (_t0, _act0, _ref0, _h0, _d0, c0) = SeferAlloc::dbg_large_dense_counters();

    // 2. First config: Handle A on, Handle B off — settled by one cold bind
    //    (the harness itself runs on `System`, so this is the only
    //    allocator traffic so far in this process).
    let first = SeferAlloc::with_dense_config(
        SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).prefault_fresh_large(true),
    );
    // SAFETY: sound `GlobalAlloc` face; freed below with matching layout.
    let p = unsafe { first.alloc(Layout::from_size_align(64, 8).unwrap()) };
    assert!(!p.is_null());
    // SAFETY: `p` came from `first.alloc` with exactly this layout.
    unsafe { first.dealloc(p, Layout::from_size_align(64, 8).unwrap()) };
    assert_eq!(
        SeferAlloc::dbg_large_dense_readback(),
        (true, false),
        "the first config must settle BOTH handles process-wide (B explicitly \
         false, distinguishable from unset)"
    );
    assert_eq!(
        SeferAlloc::dbg_large_dense_publication(),
        (Some(true), Some(false)),
        "the publication readback must distinguish the explicit settle from unset"
    );

    // 3. A later CONFLICTING config (Handle A off, Handle B on) is
    //    absorbed: the settled values stay and the conflicting publication
    //    is counted. Publication happens only after a successful
    //    materialization/bind, so the conflicting config runs on a FRESH
    //    thread whose first allocation actually binds a registry slot.
    let conflicting = SeferAlloc::with_dense_config(
        SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .prefer_used_large_prefix(true),
    );
    let handle = std::thread::spawn(move || {
        // SAFETY: sound `GlobalAlloc` face; freed below with matching layout.
        let q = unsafe { conflicting.alloc(Layout::from_size_align(64, 8).unwrap()) };
        assert!(!q.is_null());
        // SAFETY: `q` came from `conflicting.alloc` with exactly this layout.
        unsafe { conflicting.dealloc(q, Layout::from_size_align(64, 8).unwrap()) };
    });
    handle
        .join()
        .expect("conflicting-config thread must not panic");

    assert_eq!(
        SeferAlloc::dbg_large_dense_readback(),
        (true, false),
        "first-config-wins: a later conflicting publication must NOT reconfigure \
         either handle"
    );
    let (_t1, _act1, _ref1, _h1, _d1, c1) = SeferAlloc::dbg_large_dense_counters();
    assert!(
        c1 > c0,
        "the conflicting successful bind must count at least one absorbed conflict"
    );

    // 4. Same-value republication is an idempotent no-op (no new conflict).
    let same = SeferAlloc::with_dense_config(
        SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).prefault_fresh_large(true),
    );
    let handle = std::thread::spawn(move || {
        // SAFETY: sound `GlobalAlloc` face; freed below with matching layout.
        let q = unsafe { same.alloc(Layout::from_size_align(64, 8).unwrap()) };
        assert!(!q.is_null());
        // SAFETY: `q` came from `same.alloc` with exactly this layout.
        unsafe { same.dealloc(q, Layout::from_size_align(64, 8).unwrap()) };
    });
    handle.join().expect("same-value thread must not panic");
    let (_t2, _act2, _ref2, _h2, _d2, c2) = SeferAlloc::dbg_large_dense_counters();
    assert_eq!(
        c2, c1,
        "a same-value republication must be an idempotent no-op, not a conflict"
    );

    // 5. A later DEFAULT-chain bind (`SeferAlloc::new`) publishes via the
    //    if-unset helper: after any settle it is a no-op that counts
    //    nothing and reconfigures nothing.
    let default = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
    let handle = std::thread::spawn(move || {
        // SAFETY: sound `GlobalAlloc` face; freed below with matching layout.
        let q = unsafe { default.alloc(Layout::from_size_align(64, 8).unwrap()) };
        assert!(!q.is_null());
        // SAFETY: `q` came from `default.alloc` with exactly this layout.
        unsafe { default.dealloc(q, Layout::from_size_align(64, 8).unwrap()) };
    });
    handle.join().expect("default-chain thread must not panic");
    assert_eq!(
        SeferAlloc::dbg_large_dense_readback(),
        (true, false),
        "a default-chain bind after a settle must not reconfigure the handles"
    );
    let (_t3, _act3, _ref3, _h3, _d3, c3) = SeferAlloc::dbg_large_dense_counters();
    assert_eq!(
        c3, c2,
        "the if-unset default publication must never count a conflict"
    );
}
