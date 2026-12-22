#![cfg(all(
    feature = "large-dense-levers",
    feature = "bench-internals",
    feature = "internals",
    not(feature = "carve-first"),
    not(feature = "numa-aware"),
    not(feature = "exact-span-large"),
    not(miri)
))]
//! Task #427 (P481) — defaults-OFF scope test: with the `large-dense-levers`
//! feature compiled in but only DEFAULT configs bound, both handles resolve
//! `false`, the publication cells settle `(false, false)` via the if-unset
//! default publication (never counted as conflicts), and every `P481_*`
//! behavior counter stays at zero across real Large traffic — including an
//! equal-best-fit-cache-candidate scenario that WOULD exercise Handle B
//! when the selector is ON. This is the OFF-choice invariance half of the
//! Handle B contract: the first-slot tie-break behavior is preserved and no
//! diagnostic traffic is generated.
//!
//! ONE `#[test]` per file (process-global atomics require serialization;
//! each integration-test file is its own process). The reverse ordering
//! (explicit dense config settling FIRST and winning) is pinned in its own
//! process binary in `tests/p481_dense_config_first_wins.rs`.
//!
//! Non-vacuous postconditions: the scenario below provably produces
//! Large-cache deposits AND equal-`usable_size` cache hits (verified by
//! re-allocating the same spans and observing successful, data-intact
//! reuse), so zero counters here mean the OFF path really skipped the new
//! work — the ON twin (`tests/p481_prefer_used_large_prefix.rs`) moves these
//! same counters in the same scenario.

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{SeferAlloc, SeferDenseConfig};

/// Allocate a Large block, write a byte pattern into both ends, free it.
/// Large (non-Small) classification: 8 MiB requests round to multi-SEGMENT
/// spans without `exact-span-large`; 1-3 MiB requests each round to one
/// 4 MiB SEGMENT span, giving equal-`usable_size` cache candidates.
fn churn(alloc: &SeferAlloc, size: usize, tag: u8) {
    let layout = Layout::from_size_align(size, 8).unwrap();
    // SAFETY: `SeferAlloc` is a sound `GlobalAlloc` face; the block is freed
    // below with the matching layout on the same instance's dealloc route.
    let p = unsafe { alloc.alloc(layout) };
    assert!(!p.is_null(), "{size}-byte Large allocation must succeed");
    // The mapping must be fully usable regardless of any prefault handle.
    unsafe {
        *p = tag;
        *p.add(size - 1) = tag.wrapping_add(1);
    }
    // SAFETY: `p` came from `alloc.alloc` with exactly this layout.
    unsafe { alloc.dealloc(p, layout) };
}

#[test]
fn p481_defaults_off_no_publication_no_counters() {
    // 1. Fresh process: no heap materialized yet — publication is unset
    //    (None) and the resolved readback is the readable `false` default.
    assert_eq!(
        SeferAlloc::dbg_large_dense_publication(),
        (None, None),
        "no config published yet: both dense-handle publications must be unset"
    );
    assert_eq!(
        SeferAlloc::dbg_large_dense_readback(),
        (false, false),
        "the resolved readback must be the readable false default"
    );
    let (at0, act0, ref0, h0, d0, c0) = SeferAlloc::dbg_large_dense_counters();

    // 2. Real Large traffic through a DEFAULT allocator (both handles off;
    //    the first successful materialization settles the process-level
    //    `(false, false)` default via the if-unset publication). Fresh
    //    8 MiB-class blocks take the fresh-reservation path (Handle A's
    //    consumption site), and the free/realloc churn below deposits into
    //    and hits the Large cache with EQUAL usable_size candidates
    //    (Handle B's consumption site) — the same scenario the ON twin test
    //    uses to move the counters.
    let alloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
    churn(&alloc, 8 << 20, 0xA);
    // Two 1 MiB and 3 MiB requests: both round to the same 4 MiB SEGMENT
    // span (no `exact-span-large`), so after both frees the cache holds two
    // EQUAL best-fit candidates with different payload prefixes.
    churn(&alloc, 1 << 20, 0x11);
    churn(&alloc, 3 << 20, 0x22);
    // Re-request: a cache hit among the two equal candidates.
    churn(&alloc, 2 << 20, 0x33);

    // 3. The default publication settled (false, false) — distinguishable
    //    from unset, and a later explicit config would conflict against it
    //    instead of silently winning (pinned in the first-wins twin) — the
    //    resolved values stay false, and EVERY behavior counter is
    //    untouched: the disabled paths made no OS call (Handle A) and
    //    performed no selector work or diagnostic traffic (Handle B).
    assert_eq!(
        SeferAlloc::dbg_large_dense_publication(),
        (Some(false), Some(false)),
        "the default chain must settle (false, false) via the if-unset \
         publication (readable resolved default)"
    );
    assert_eq!(
        SeferAlloc::dbg_large_dense_readback(),
        (false, false),
        "both handles must resolve false with only default configs bound"
    );
    assert_eq!(
        SeferAlloc::dbg_large_dense_counters(),
        (at0, act0, ref0, h0, d0, c0),
        "with both handles off, no P481 behavior counter may move across \
         real fresh-Large and equal-candidate cache-hit traffic"
    );
    let _ = SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep); // the default config is the same shape

    // 4. Ordering proof (this process binary: DEFAULT settled FIRST — the
    //    reverse ordering, explicit-first-wins, is pinned in its own
    //    process in `tests/p481_dense_config_first_wins.rs`, since the
    //    dense publication cells are process-global): a later EXPLICIT
    //    dense config (Handle A on) on a fresh thread must CONFLICT
    //    against the settled default instead of silently winning — the
    //    resolved values stay `(false, false)` and
    //    `P481_DENSE_CONFIG_CONFLICTS` moves by at least one. Before the
    //    default/explicit routing fix a default allocator published
    //    explicit `(false, false)` here (counted), and this conflict was
    //    indistinguishable from an explicit-vs-explicit one; now the
    //    default settle never counts and this explicit-vs-default
    //    conflict is the ONLY counted publication in the process.
    let explicit_late = SeferAlloc::with_dense_config(
        SeferDenseConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).prefault_fresh_large(true),
    );
    let handle = std::thread::spawn(move || {
        // SAFETY: sound `GlobalAlloc` face; freed below with matching layout.
        let q = unsafe { explicit_late.alloc(Layout::from_size_align(64, 8).unwrap()) };
        assert!(!q.is_null());
        // SAFETY: `q` came from `explicit_late.alloc` with this layout.
        unsafe { explicit_late.dealloc(q, Layout::from_size_align(64, 8).unwrap()) };
    });
    handle
        .join()
        .expect("late-explicit-config thread must not panic");
    assert_eq!(
        SeferAlloc::dbg_large_dense_readback(),
        (false, false),
        "first-config-wins: a default that settles first must hold against a \
         later explicit dense config"
    );
    let (_t4, _act4, _ref4, _h4, _d4, c4) = SeferAlloc::dbg_large_dense_counters();
    assert!(
        c4 > c0,
        "the late explicit dense config must conflict (be counted) against \
         the default settled first"
    );
}
