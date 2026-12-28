#![cfg(all(
    target_os = "linux",
    not(miri),
    feature = "production",
    feature = "large-realloc-growth-room",
    feature = "internals",
    // #701: growth room is compiled out (and its assertions invalid) under
    // the eager-reservation regimes — `numa-aware` reserves
    // `reserved_capacity == span_usable` with NO headroom and
    // `large-reserved-capacity` replaces the growth-room arm entirely — so
    // the test is gated OUT of their CI union. `exact-span-large` MAY be
    // enabled independently: no ordinary-span literal appears below —
    // geometry is runtime-measured (`ordinary_geometry`, or
    // `segment_frontier_span` for chains through a grow-arm leg);
    // growth-room capacities stay SEGMENT-rounded in BOTH regimes.
    not(feature = "numa-aware"),
    not(feature = "large-reserved-capacity"),
    // The destinations here are Large; `medium-classes` makes 1 MiB Small.
    not(feature = "medium-classes")
))]

use sefer_alloc::AllocCore;

// Shared process-wide-state helpers (serial mutex, refusal/OOM drop guards,
// marker + doubling-chain helpers). See `tests/support/t701_cache.rs`.
#[path = "support/t701_cache.rs"]
mod t701_cache;
use t701_cache::{
    check_marker, growth_room_capacity, large_realloc_chain, layout_of, ordinary_geometry,
    segment_frontier_span, serial, NoLargeOom, NoRefusals,
};

const START: usize = t701_cache::START;
const MIB: usize = t701_cache::MIB;
const PROBED: usize = t701_cache::PROBED;
const TOP: usize = t701_cache::TOP;

/// Every `dbg_*` counter here (`dbg_segments_reserved_total`,
/// `dbg_segments_released_total`) and the refusal-injection counter behind
/// `dbg_refuse_next_reserves` are PROCESS-WIDE, while cargo runs this file's
/// `#[test]`s in parallel threads of one process. Every test in this file
/// therefore takes this mutex for its WHOLE body, so its counter deltas and
/// injections can never race another test's allocations.
const _: () = (); // (helper docs live in `support/t701_cache.rs`)

use t701_cache::{write_marker, ALIGN};

/// #701 (prereg `realloc_x2_warm` mechanics): a REAL warm chain — 64 B
/// doubled to 1 MiB — is freed, then a fresh 64 B chain is grown to 4 MiB.
/// The freed warm span parks in the ordinary Large cache (nothing is
/// released), the second chain gets that span BACK through the cache (at
/// least one leg returns the warm chain's LAST pointer), and the
/// reserve/release totals account every step.
#[test]
fn warm_chain_freed_then_four_mib_chain_reuses_cached_last_pointer() {
    let _serial = serial();
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    // Pin a 4 MiB cache budget so the freed warm span (regime-dependent:
    // SEGMENT-rounded 4 MiB, or PAGE-exact ~1 MiB under `exact-span-large`)
    // is guaranteed admission to the cache.
    ac.dbg_set_large_cache_budget(Some(4 * MIB));

    let first = ac.alloc(layout_of(START));
    assert!(!first.is_null(), "initial allocation must succeed");
    write_marker(first);

    // Warm chain: 64 B -> 1 MiB. Its last destination is a fresh Large
    // mapping with growth room; record its LAST pointer.
    let warm_last = large_realloc_chain(&mut ac, first, START, MIB);

    // Free the warm chain's single live block: with `Keep` the span goes to
    // the Large cache — the #701 cache fix stores the span's ORIGINAL
    // `span_usable` alongside its `reserved_capacity`, so the cached
    // accounting must show exactly that span used (regime-dependent —
    // PAGE-exact under `exact-span-large`, SEGMENT-rounded 4 MiB otherwise
    // — so capture it instead of hardcoding).
    let warm_span = ac.dbg_span_usable_of(warm_last); // SAFETY: the live end of the warm chain, allocated above, freed once.
    unsafe { ac.dealloc(warm_last, layout_of(MIB)) };
    assert_eq!(
        ac.dbg_large_cache_used(),
        warm_span,
        "the cached warm span must be accounted at its original span_usable"
    );

    // Second chain: from a fresh 64 B block to 2 MiB, ending ON the freed
    // warm chain's LAST pointer. WITHOUT `exact-span-large` the doubling
    // chain fits the warm slot (SEGMENT-rounded 4 MiB usable) at its first
    // Large request, so the slot comes back early and later legs grow IN
    // PLACE; WITH it, a doubling chain takes its own fresh growth-room
    // destination whose 8 MiB capacity serves the rest WITHOUT consulting
    // the warm slot — a single DIRECT 64 B -> 2 MiB move instead routes
    // through the Large cache in one leg (the 2 MiB usable span fits the
    // 4 MiB warm slot within the size-factor bound).
    let second = ac.alloc(layout_of(START));
    assert!(!second.is_null(), "second initial allocation must succeed");
    write_marker(second);

    #[cfg(not(feature = "exact-span-large"))]
    let (mut current, current_size) = {
        let mut current = second;
        let mut current_size = START;
        while current_size < PROBED {
            let next_size = current_size * 2;
            let old_layout = layout_of(current_size);
            // SAFETY: `current` is a live allocation made with `old_layout`
            // in this test and is consumed by the non-null realloc return.
            let grown = unsafe { ac.realloc(current, old_layout, next_size) };
            assert!(
                !grown.is_null(),
                "realloc {current_size}->{next_size} must not OOM"
            );
            check_marker(grown, "second chain");
            current = grown;
            current_size = next_size;
        }
        (current, current_size)
    };
    #[cfg(feature = "exact-span-large")]
    let (mut current, current_size) = {
        // SAFETY: `second` is a live 64 B allocation made above with this
        // exact layout and is consumed by the non-null realloc return.
        let grown = unsafe { ac.realloc(second, layout_of(START), PROBED) };
        assert!(
            !grown.is_null(),
            "the direct 64 B -> {PROBED} move must not OOM"
        );
        check_marker(grown, "second chain (direct leg)");
        assert!(
            grown == warm_last,
            "the direct 64 B -> {PROBED} move must return the warm chain's \
             LAST pointer through the Large cache"
        );
        (grown, PROBED)
    };
    assert_eq!(current_size, PROBED, "the second chain must reach 2 MiB");
    assert_eq!(
        current, warm_last,
        "the freed warm chain's LAST pointer must come back through the Large cache"
    );

    // The FINAL growth-room leg: 2 MiB -> 4 MiB keeps the pointer AND
    // freezes both counters — it commits into the already-reserved room
    // (no new reservation, nothing released). Reset the cache budget first
    // so the final leg runs under the default regime.
    ac.dbg_set_large_cache_budget(None);
    let reserved_before_final = AllocCore::dbg_segments_reserved_total();
    let released_before_final = AllocCore::dbg_segments_released_total();
    let old_layout = layout_of(PROBED);
    // SAFETY: `current` is a live allocation made with `old_layout` in this
    // test and is consumed by the non-null realloc return.
    let grown = unsafe { ac.realloc(current, old_layout, TOP) };
    AllocCore::dbg_refuse_next_reserves(0);
    assert!(!grown.is_null(), "realloc {PROBED}->{TOP} must not OOM");
    assert_eq!(
        grown, current,
        "the final 2 MiB -> 4 MiB leg must keep the pointer"
    );
    check_marker(grown, "final growth-room leg");
    assert_eq!(
        AllocCore::dbg_segments_reserved_total(),
        reserved_before_final,
        "the final leg must not add a reservation"
    );
    assert_eq!(
        AllocCore::dbg_segments_released_total(),
        released_before_final,
        "the final leg must not release anything"
    );
    // #701 cache fix: the cached span was stored with its ORIGINAL
    // `span_usable` and SEGMENT-rounded `reserved_capacity`; the growth
    // advances the frontier to `align_up(header + TOP, SEGMENT)` — exactly
    // the room in EVERY regime.
    assert_eq!(
        ac.dbg_span_usable_of(grown),
        growth_room_capacity(PROBED),
        "the final growth must extend the cached span into the SEGMENT-rounded room"
    );
    assert_eq!(
        ac.dbg_reserved_capacity_of(grown),
        growth_room_capacity(PROBED),
        "the reserved capacity must stay the SEGMENT-rounded room across the growth"
    );
    current = grown;

    // Final free parks the 4 MiB span in the cache too; the drop releases it
    // at teardown.
    // SAFETY: the live end of the second chain, allocated above, freed once.
    unsafe { ac.dealloc(current, layout_of(TOP)) };
    drop(ac);
}

/// #701 refusal fallback (prereg: "a refusal cannot fail the realloc"): an
/// injected OS refusal of the doubled growth-room reservation at a fresh
/// destination must fall back to the ordinary `usable` reservation and
/// still return a correct, live, marker-preserving block (SERIAL +
/// `NoRefusals`: the injected counter is process-wide).
#[test]
fn growth_room_reservation_refusal_falls_back_to_ordinary_span() {
    let _serial = serial();
    let _reset = NoRefusals;
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");

    // Start directly at the probe size: this fresh Large mapping reserves
    // the doubled growth room — exactly the destination we refuse.
    let at_probe = ac.alloc(layout_of(PROBED));
    assert!(
        !at_probe.is_null(),
        "allocation at the probe size must succeed"
    );
    write_marker(at_probe);

    let reserved_before = AllocCore::dbg_segments_reserved_total();
    AllocCore::dbg_refuse_next_reserves(1);
    let old_layout = layout_of(PROBED);
    // SAFETY: `at_probe` is a live allocation made with `old_layout` in this
    // test and is consumed by the non-null realloc return.
    let grown = unsafe { ac.realloc(at_probe, old_layout, TOP) };
    AllocCore::dbg_refuse_next_reserves(0);
    assert!(
        !grown.is_null(),
        "a refused growth-room reservation must not fail the realloc"
    );
    check_marker(grown, "refusal fallback");
    // The fallback is the ordinary move path: a fresh mapping at `usable`
    // size — reservation total moves, pointer differs, geometry is the
    // ORDINARY control geometry (runtime-measured, never the doubled room).
    // The reserve-counter window closes HERE: `ordinary_geometry` runs its
    // own fresh-core reservations AFTER the counter assertion.
    assert!(
        AllocCore::dbg_segments_reserved_total() > reserved_before,
        "the fallback must land on a fresh ordinary mapping"
    );
    assert_ne!(
        grown, at_probe,
        "the refused growth-room destination must not be reused"
    );
    let fallback = ordinary_geometry(TOP);
    assert_eq!(
        ac.dbg_span_usable_of(grown),
        fallback.0,
        "the fallback ordinary mapping must carry the ordinary span_usable"
    );
    assert_eq!(
        ac.dbg_reserved_capacity_of(grown),
        fallback.1,
        "the fallback ordinary mapping must reserve the ordinary (non-growth-room) capacity"
    );

    // SAFETY: the live end of the chain, allocated above, freed once.
    unsafe { ac.dealloc(grown, layout_of(TOP)) };
    drop(ac);

    // Two-failure discrimination (narrowed #701): the refusal is consumed
    // per RESERVE ATTEMPT. A no-reclaimable FRESH core gets TWO failures:
    // the first nullifies the growth-room reservation (falls back to the
    // ordinary `usable` span), the second nullifies THAT reserve. With no
    // reclaimable retention the pool-retry arm cannot run and the move must
    // FAIL (null) — the block stays live with its marker intact.
    let mut fresh = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    // Deterministic zero retention: drain whatever the primordial setup
    // pooled or cached so `has_reclaimable_retention()` is false.
    fresh.release_retention_after_drain();
    assert_eq!(fresh.dbg_large_cache_used(), 0, "the cache starts empty");
    let at_probe_a = fresh.alloc(layout_of(PROBED));
    assert!(
        !at_probe_a.is_null(),
        "phase-A probe allocation must succeed"
    );
    write_marker(at_probe_a);
    AllocCore::dbg_refuse_next_reserves(2);
    // SAFETY: `at_probe_a` is a live allocation made with `old_layout` above;
    // a null return leaves it live and unconsumed.
    let failed = unsafe { fresh.realloc(at_probe_a, layout_of(PROBED), TOP) };
    AllocCore::dbg_refuse_next_reserves(0);
    assert!(
        failed.is_null(),
        "two refusals with NO reclaimable retention must fail the growing move"
    );
    check_marker(at_probe_a, "two-refusal failure keeps the old block live");
    // SAFETY: the phase-A probe is still live at the probe layout.
    unsafe { fresh.dealloc(at_probe_a, layout_of(PROBED)) };
    drop(fresh);
}

/// #701 cross-thread free: a Large block allocated on an OWNER REGISTRY
/// heap is freed from ANOTHER thread (routed by address through the global
/// directory), and the owner's next same-size allocation must reuse the
/// freed span through the ordinary cache. Verification follows the
/// established `HeapRegistry` lease + `RouteDirectory` incarnation
/// pattern; no assumption about reservation totals around thread spawn.
#[test]
fn large_block_remote_free_from_another_thread_is_accounted() {
    use std::alloc::GlobalAlloc;

    use sefer_alloc::registry::segment_route::RouteDirectory;
    use sefer_alloc::registry::HeapRegistry;

    let _serial = serial();

    let mut lease =
        HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep).expect("claim");
    let heap = lease.core();
    let layout = layout_of(MIB);
    // Seed with a 64 B block, then grow ONCE to 1 MiB so the freed block is
    // an ENLARGED Large mapping (a #701 growth-room reservation), like a
    // grown chain end. `HeapCore` exposes no per-segment geometry probes,
    // so the shape is exercised indirectly: the same-size re-allocation
    // below can only come back through the ordinary cache if the span was
    // really enlarged.
    // SAFETY: nonzero layout; consumed by the realloc below.
    let seed = heap.alloc(layout_of(START));
    assert!(!seed.is_null(), "owner-thread seed allocation must succeed");
    // SAFETY: `seed` is a live allocation made with `layout_of(START)` above
    // and is consumed by the non-null realloc return.
    let first = unsafe { heap.realloc(seed, layout_of(START), MIB) };
    assert!(!first.is_null(), "the 64 B -> 1 MiB grow must not OOM");
    write_marker(first);
    let pin = RouteDirectory::global().lookup(first).unwrap();
    let incarnation = pin.incarnation();
    let address = first.expose_provenance();
    let freer = std::thread::spawn(move || {
        // SAFETY: ownership of the live block was moved to this thread; it is
        // freed exactly once here, routed by address through the global
        // directory to the owner's registry heap.
        unsafe {
            sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep)
                .dealloc(std::ptr::with_exposed_provenance_mut(address), layout);
        }
    });
    freer.join().expect("the freeing thread must not panic");

    // SAFETY: nonzero layout; freed exactly once below.
    let second = heap.alloc(layout);
    assert!(
        !second.is_null(),
        "re-allocation after a remote free must succeed"
    );
    assert_eq!(
        second, first,
        "the remotely freed span must come back through the ordinary cache"
    );
    let next = RouteDirectory::global().lookup(second).unwrap();
    assert_ne!(
        next.incarnation(),
        incarnation,
        "the remote free's descriptor obligation must be consumed"
    );
    assert_eq!(
        heap.dbg_drain_sidecar_ingress(),
        0,
        "no remote-free ingress backlog may remain"
    );
    drop(pin);
    drop(next);
    // SAFETY: second is a new current allocation instance, freed exactly once.
    unsafe { heap.dealloc(second, layout) };
    // Drop of the lease recycles the slot (LIVE -> FREE, Release).
    drop(lease);
}

/// Task #701: under `large-realloc-growth-room` the FIRST leg past the
/// probe size (2 MiB -> 4 MiB) is the guaranteed in-place growth: pointer
/// unchanged, no new mapping reserved, and the #701 fix extends the
/// physical `span_usable` from 4 MiB into the 8 MiB reserved capacity.
/// Lower doubling legs only need to be correct; a move is allowed — the
/// room is not reserved yet.
#[test]
fn large_realloc_first_growth_room_leg_stays_in_place() {
    // The dbg_* counters used below are process-wide; serialize against the
    // sibling tests in this file.
    let _serial = serial();
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");

    let first_layout = layout_of(START);
    let first = ac.alloc(first_layout);
    assert!(!first.is_null(), "initial 64B allocation must succeed");
    assert_eq!(
        first as usize % ALIGN,
        0,
        "initial allocation must be 16-aligned"
    );
    write_marker(first);

    // Growth chain 64 B -> 2 MiB. Each leg may move; only correctness is
    // required here.
    let mut current = first;
    let mut current_size = START;
    while current_size < PROBED {
        let next_size = current_size * 2;
        let old_layout = layout_of(current_size);
        // SAFETY: `current` is a live allocation made with `old_layout` in this
        // test and is consumed by the non-null realloc return.
        let grown = unsafe { ac.realloc(current, old_layout, next_size) };
        assert!(
            !grown.is_null(),
            "realloc {current_size}->{next_size} must not OOM"
        );
        check_marker(grown, "growth");
        current = grown;
        current_size = next_size;
    }
    assert_eq!(current_size, PROBED, "the probe chain must end at 2 MiB");

    // Baseline for the growth-room leg: reservation total and the physical
    // committed span. The chain passed a grow-arm leg (512 KiB -> 1 MiB),
    // so its span is the SEGMENT-ROUNDED growth frontier in BOTH regimes
    // and the capacity is the SEGMENT-rounded room — closed-form helpers,
    // never fixed literals.
    let reserved_before = AllocCore::dbg_segments_reserved_total();
    let span_before = ac.dbg_span_usable_of(current);
    assert_eq!(
        span_before,
        segment_frontier_span(PROBED),
        "the chain end must carry the SEGMENT-rounded growth frontier span"
    );
    assert_eq!(
        ac.dbg_reserved_capacity_of(current),
        growth_room_capacity(PROBED),
        "the enlarged chain destination must reserve SEGMENT-rounded growth room"
    );

    // The ONLY in-place leg: 2 MiB -> 4 MiB keeps the pointer, leaves the
    // reservation total untouched, and extends the physical span into the
    // already-reserved capacity (no new mapping).
    let final_size = TOP;
    let old_layout = layout_of(current_size);
    // SAFETY: `current` is a live allocation made with `old_layout` in this
    // test and is consumed by the non-null realloc return.
    let grown = unsafe { ac.realloc(current, old_layout, final_size) };
    assert!(
        !grown.is_null(),
        "realloc {current_size}->{final_size} must not OOM"
    );
    assert_eq!(
        grown, current,
        "realloc {current_size}->{final_size} must keep the pointer (growth room)"
    );
    check_marker(grown, "growth-room leg");
    assert_eq!(
        AllocCore::dbg_segments_reserved_total(),
        reserved_before,
        "realloc {current_size}->{final_size} must not add a mapping"
    );
    assert_eq!(
        ac.dbg_span_usable_of(grown),
        growth_room_capacity(PROBED),
        "the growth-room leg must extend the physical span into the reserved room"
    );
    assert_eq!(
        ac.dbg_reserved_capacity_of(grown),
        growth_room_capacity(PROBED),
        "the reserved capacity must stay the SEGMENT-rounded room across the growth-room leg"
    );

    // Shrink straight back to the start size: it reuses the enlarged
    // span's slot only after a free, so here it must MOVE off it.
    let shrink_layout = layout_of(final_size);
    // SAFETY: `grown` is a live allocation made with `shrink_layout` in this
    // test and is consumed by the non-null realloc return.
    let shrunk = unsafe { ac.realloc(grown, shrink_layout, START) };
    assert!(
        !shrunk.is_null(),
        "shrink realloc {final_size}->{START} must not OOM"
    );
    check_marker(shrunk, "shrink");
    assert_ne!(
        shrunk, grown,
        "the shrink must move off the enlarged 8 MiB span"
    );

    let start_layout = layout_of(START);
    // SAFETY: the pointer is live with the matching start layout and freed exactly once.
    unsafe { ac.dealloc(shrunk, start_layout) };
}

/// The test program re-invoked as a child process for each policy scenario
/// (top-level so the `#[path]` resolves against `tests/`, like
/// `advice_capture_native.rs`).
#[path = "support/child_process.rs"]
#[allow(dead_code)] // unused when the cfg'd THP module below is compiled out
mod child_process;

/// Task #701 (narrowed THP policy regressions): one `#[test]` drives every
/// case, each in an ISOLATED CHILD process: a `ThpTuple` publication is
/// process-wide and WRITE-ONCE, and even a setter publication permanently
/// closes the #701 growth-room widening gate, so no case shares a process
/// with the growth-room tests above or a sibling. VMA pins come from
/// `/proc/self/smaps` `VmFlags` by NUMERIC ADDRESS (no OOB pointer math);
/// geometry is runtime-measured, exact-span-independent.
#[cfg(all(
    target_os = "linux",
    not(miri),
    feature = "alloc-decommit",
    feature = "alloc-global",
    not(feature = "numa-aware")
))]
mod t701_thp_policy {

    use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpRuntime;
    use sefer_alloc::{AllocCore, HugePagePolicy, LargeThpMode, SeferAlloc, ThpTuple};

    use super::{layout_of, write_marker, MIB, PROBED, START, TOP};
    use crate::t701_cache::{growth_room_capacity, ordinary_geometry};

    const NAME: &str = "t701_thp_policy::narrowed_policy_regressions";
    const ENV: &str = "T701_THP_CASE";
    /// All six isolated-child cases, run in order by the parent body.
    const CASES: [&str; 6] = [
        "off",
        "auto-min0",
        "min4",
        "setter",
        "off-always",
        "default-positive",
    ];

    /// `VmFlags` of the VMA containing the NUMERIC address `addr`.
    fn smaps_flags(addr: usize) -> String {
        let text = std::fs::read_to_string("/proc/self/smaps").expect("smaps must be readable");
        let mut current = None;
        let mut found = None;
        for line in text.lines() {
            if let Some((lo, hi)) = line
                .split_whitespace()
                .next()
                .unwrap_or("")
                .split_once('-')
                .and_then(|(lo, hi)| {
                    Some((
                        usize::from_str_radix(lo, 16).ok()?,
                        usize::from_str_radix(hi, 16).ok()?,
                    ))
                })
            {
                current = Some((lo, hi));
            } else if let Some((lo, hi)) = current {
                if let Some(flags) = line.strip_prefix("VmFlags:") {
                    if lo <= addr && addr < hi {
                        found = Some(flags.to_owned());
                    }
                }
            }
        }
        found.unwrap_or_else(|| panic!("no VMA contains address {addr:#x}"))
    }

    fn has_flag(flags: &str, flag: &str) -> bool {
        flags.split_whitespace().any(|f| f == flag)
    }

    /// The no-THP prefix pin: `nh` set, `hg` absent.
    fn assert_nh_no_hg(addr: usize, step: &str) {
        let flags = smaps_flags(addr);
        assert!(
            has_flag(&flags, "nh"),
            "{step} must pin `nh`, got VmFlags: {flags}"
        );
        assert!(
            !has_flag(&flags, "hg"),
            "{step} must not carry `hg`, got VmFlags: {flags}"
        );
    }

    /// A `DEFAULT` tuple with one knob changed: still nondefault, so the
    /// growth-room widening gate is closed for the whole child.
    fn tuple_with(mutate: impl FnOnce(&mut ThpTuple)) -> ThpTuple {
        let mut tuple = ThpTuple::DEFAULT;
        mutate(&mut tuple);
        tuple
    }

    fn fresh_core() -> AllocCore {
        AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial")
    }

    /// Direct growing move: one `ReallocMove` leg `from_size -> to_size`.
    ///
    /// SAFETY: `ptr` must be a live allocation of `layout_of(from_size)`,
    /// consumed by the non-null return.
    unsafe fn move_leg(
        ac: &mut AllocCore,
        ptr: *mut u8,
        from_size: usize,
        to_size: usize,
        step: &str,
    ) -> *mut u8 {
        // SAFETY: caller contract above.
        let grown = unsafe { ac.realloc(ptr, layout_of(from_size), to_size) };
        assert!(!grown.is_null(), "{step} must not OOM");
        write_marker(grown);
        grown
    }

    /// A fresh core plus a markered `START` seed.
    fn seeded(ac: &mut AllocCore, step: &str) -> *mut u8 {
        let seed = ac.alloc(layout_of(START));
        assert!(!seed.is_null(), "{step} seed must succeed");
        write_marker(seed);
        seed
    }

    /// Assert the destination is an ORDINARY mapping: usable span and
    /// reserved capacity both equal the runtime-measured ordinary control
    /// geometry for `size` — identical in every regime, never growth room.
    fn assert_ordinary(ac: &AllocCore, ptr: *mut u8, size: usize, step: &str) {
        let (span, capacity) = ordinary_geometry(size);
        assert_eq!(
            (ac.dbg_span_usable_of(ptr), ac.dbg_reserved_capacity_of(ptr)),
            (span, capacity),
            "{step} must be an ordinary (non-growth-room) mapping"
        );
    }

    /// One isolated-child contract case. The parent runs the binary per case
    /// so the write-once tuple publication, the runtime-setter version
    /// stream, and the growth-room gate are pristine.
    #[test]
    fn narrowed_policy_regressions() {
        let case = match std::env::var(ENV) {
            Ok(case) => case,
            Err(std::env::VarError::NotPresent) => {
                for case in CASES {
                    let status = super::child_process::child_process()
                        .args(["--exact", NAME, "--nocapture"])
                        .env(ENV, case)
                        .status()
                        .expect("isolated policy child");
                    assert!(status.success(), "narrowed policy child failed: {case}");
                }
                return;
            }
            Err(std::env::VarError::NotUnicode(_)) => {
                panic!("narrowed policy fixture case is not UTF-8")
            }
        };
        match case.as_str() {
            // Nondefault publications close the widening gate: Off; and
            // "min4" (the #364 min override ALONE, mode default) makes a
            // 2 MiB move below-min -> `nh`, while a 64 B -> TOP move sits
            // EXACTLY on the 4 MiB threshold -> eligible -> `hg` on the
            // advised payload prefix, still ordinary geometry (gate closed).
            "off" | "min4" => {
                let tuple = match case.as_str() {
                    "off" => tuple_with(|t| t.mode = LargeThpMode::Off),
                    _ => tuple_with(|t| t.huge_page_realloc_min_bytes = Some(4 * MIB)),
                };
                assert!(
                    ThpRuntime::publish(&tuple),
                    "the {case} tuple publishes without conflict in a fresh child"
                );
                let mut ac = fresh_core();
                let seed = seeded(&mut ac, &case);
                // SAFETY: live seed above, consumed by the non-null return.
                let dest = unsafe { move_leg(&mut ac, seed, START, PROBED, &case) };
                assert_ordinary(&ac, dest, PROBED, &case);
                assert_nh_no_hg(dest as usize, &case);
                if case == "min4" {
                    // Exactly-at-threshold leg: the 4 MiB request meets its
                    // own realloc minimum (request >= min), so the payload
                    // prefix carries `hg` (at least the first full 2 MiB
                    // granule) and no `nh` — while the published tuple keeps
                    // the widening gate closed (ordinary mapping).
                    let seed2 = seeded(&mut ac, "the min4 exact leg");
                    // SAFETY: live seed above, consumed by the non-null return.
                    let dest =
                        unsafe { move_leg(&mut ac, seed2, START, TOP, "the min4 exact leg") };
                    assert_ordinary(&ac, dest, TOP, "the min4 exact-threshold leg");
                    let prefix_flags = smaps_flags(dest as usize + PROBED - 1);
                    assert!(
                        has_flag(&prefix_flags, "hg") && !has_flag(&prefix_flags, "nh"),
                        "the exactly-at-threshold prefix must carry `hg` without `nh`, \
                         got VmFlags: {prefix_flags}"
                    );
                }
                core::mem::forget(ac);
            }
            // Eligible Auto (min 0): eight held moves, eight tickets — one
            // SELECTED control must exist. Reset -> moves -> snapshot; each
            // record is cross-checked against the selector's INDEPENDENT
            // decision.
            "auto-min0" => {
                assert!(
                    ThpRuntime::publish(&tuple_with(|t| {
                        t.mode = LargeThpMode::Auto;
                        t.min_bytes = 0;
                    })),
                    "the Auto tuple publishes without conflict in a fresh child"
                );
                let mut ac = fresh_core();
                let mut dests = [std::ptr::null_mut::<u8>(); 8];
                ThpRuntime::ticket_log_reset();
                for dest in &mut dests {
                    let seed = seeded(&mut ac, "the Auto move");
                    // SAFETY: live seed above, consumed by the non-null return.
                    *dest = unsafe { move_leg(&mut ac, seed, START, PROBED, "the Auto move") };
                }
                let (entries, cursor) = ThpRuntime::ticket_log_snapshot();
                assert_eq!(cursor, 8, "each eligible Auto move must consume one ticket");
                assert!(
                    ThpRuntime::ticket_log_capture_supported(&entries, cursor),
                    "ticket capture must be supported and untruncated"
                );
                for &record in &entries[..8] {
                    assert_eq!(
                        record & 2 != 0,
                        ThpRuntime::control_decision_for_ordinal(record >> 2),
                        "recorded decision must match the selector for ordinal {}",
                        record >> 2
                    );
                }
                let picked = entries[..8]
                    .iter()
                    .position(|&record| record & 2 != 0)
                    .expect("one of the eight Auto controls must be selected");
                let dest = dests[picked];
                assert_nh_no_hg(dest as usize, "the selected Auto control");
                assert_ordinary(&ac, dest, PROBED, "the selected Auto control");
                core::mem::forget(ac);
            }
            // Runtime setter (versioned, unlike the write-once tuple):
            // default -> Off closes the gate for NEW reservations while an
            // ALREADY ROOMY mapping keeps its room, span and pins — and
            // must still GROW IN PLACE under Off, tail untouched.
            "setter" => {
                let mut ac = fresh_core();
                let seed = seeded(&mut ac, "the roomy default move");
                // SAFETY: live seed above, consumed by the non-null return.
                let roomy = unsafe { move_leg(&mut ac, seed, START, MIB, "default roomy move") };
                // Default (unpublished) policy: roomy SEGMENT-rounded room,
                // default `nh` prefix pin.
                let room = growth_room_capacity(MIB);
                assert_eq!(
                    ac.dbg_reserved_capacity_of(roomy),
                    room,
                    "roomy default reservation"
                );
                assert!(ac.dbg_span_usable_of(roomy) < room, "must be ENLARGED");
                assert_nh_no_hg(roomy as usize, "the default-policy prefix");
                let span_before = ac.dbg_span_usable_of(roomy);

                // Toggle: default -> Off keeps this mapping's room, span and
                // pins; only NEW reservations see the policy.
                let v1 =
                    SeferAlloc::set_huge_page_policy(HugePagePolicy::new().mode(LargeThpMode::Off))
                        .expect("publish Off through the runtime setter");
                assert!(v1 >= 1, "the setter must have published (version {v1})");
                assert_eq!(
                    ac.dbg_reserved_capacity_of(roomy),
                    growth_room_capacity(MIB),
                    "the already roomy mapping must KEEP its growth room"
                );
                assert_eq!(
                    ac.dbg_span_usable_of(roomy),
                    span_before,
                    "the already roomy mapping must KEEP its span"
                );
                assert_nh_no_hg(roomy as usize, "the prefix under Off");

                // GROW in place under Off (no fresh reservation/advice);
                // tail probed by NUMERIC address, never an OOB pointer.
                // SAFETY: `roomy` is a live 1 MiB allocation made above with
                // this layout and is consumed by the non-null return.
                let grown = unsafe { ac.realloc(roomy, layout_of(MIB), TOP) };
                assert!(
                    !grown.is_null(),
                    "the in-place 1 MiB -> 4 MiB growth must not OOM"
                );
                write_marker(grown);
                assert_eq!(
                    grown, roomy,
                    "the growth must commit into the reserved room in place"
                );
                assert_eq!(
                    ac.dbg_reserved_capacity_of(grown),
                    growth_room_capacity(MIB),
                    "the reserved room must survive the in-place growth"
                );
                let tail_flags = smaps_flags(grown as usize + TOP - 1);
                assert!(
                    !has_flag(&tail_flags, "nh") && !has_flag(&tail_flags, "hg"),
                    "the previously unadvised tail must stay untouched, got VmFlags: {tail_flags}"
                );
                core::mem::forget(ac);
            }
            // Off -> Always: the Off-era mapping is freed, its span comes
            // back through the Large cache as the SAME pointer, and the
            // original `nh` pin persists (cache reuse never re-advises).
            // Always is published with min 0: had the span been re-advised,
            // `hg` would appear — so `nh`/`!hg` after the toggle is real
            // evidence. PROBED keeps a full 2 MiB granule in the payload.
            "off-always" => {
                let v1 =
                    SeferAlloc::set_huge_page_policy(HugePagePolicy::new().mode(LargeThpMode::Off))
                        .expect("publish Off through the runtime setter");
                assert!(v1 >= 1);
                let mut ac = fresh_core();
                ac.dbg_set_large_cache_budget(Some(4 * MIB));
                let seed = seeded(&mut ac, "the Off move");
                // SAFETY: live seed above, consumed by the non-null return.
                let off_mapping = unsafe { move_leg(&mut ac, seed, START, PROBED, "Off move") };
                assert_ordinary(&ac, off_mapping, PROBED, "the Off-policy mapping");
                assert_nh_no_hg(off_mapping as usize, "the Off-policy mapping");
                // SAFETY: the live Off-era mapping, freed exactly once; the
                // pinned budget admits its span to the cache.
                unsafe { ac.dealloc(off_mapping, layout_of(PROBED)) };

                let v2 = SeferAlloc::set_huge_page_policy(
                    HugePagePolicy::new()
                        .mode(LargeThpMode::Always)
                        .min_bytes(0),
                )
                .expect("publish Always through the runtime setter");
                assert!(v2 > v1, "versions must be strictly monotonic: {v2}");
                let seed2 = ac.alloc(layout_of(START));
                assert!(!seed2.is_null(), "Always-era seed must succeed");
                // SAFETY: live seed above, consumed by the non-null return.
                let reused = unsafe { move_leg(&mut ac, seed2, START, PROBED, "reuse move") };
                assert_eq!(
                    reused, off_mapping,
                    "the freed Off-era span must come back through the Large cache"
                );
                assert_nh_no_hg(reused as usize, "the reused Off-era span");
                core::mem::forget(ac);
            }
            // DEFAULT tuple (unpublished): Always, min 8 MiB, PayloadPrefix,
            // gate OPEN. A direct 64 B -> 8 MiB move is eligible and roomy;
            // `hg` inside the payload, extra tail unadvised. A SEPARATE
            // fresh 64 B -> TOP move stays below the 8 MiB default minimum:
            // the gate is still open, so its capacity is ENLARGED (it
            // supports the default 8 MiB + header threshold) but its span
            // stays ORDINARY (it cannot reach the 8 MiB minimum) and it is
            // unadvised: `nh !hg` on the prefix, no flags on the extra tail.
            "default-positive" => {
                let mut ac = fresh_core();
                let seed = seeded(&mut ac, "the default positive move");
                let big = 8 * MIB;
                // SAFETY: live seed above, consumed by the non-null return.
                let dest = unsafe { move_leg(&mut ac, seed, START, big, "default positive move") };
                let room = growth_room_capacity(big);
                assert_eq!(
                    ac.dbg_reserved_capacity_of(dest),
                    room,
                    "roomy default reservation"
                );
                assert!(ac.dbg_span_usable_of(dest) < room, "must be ENLARGED");
                let payload_flags = smaps_flags(dest as usize);
                assert!(
                    has_flag(&payload_flags, "hg") && !has_flag(&payload_flags, "nh"),
                    "the eligible default payload must carry `hg`, got VmFlags: {payload_flags}"
                );
                let tail_flags = smaps_flags(dest as usize + ac.dbg_span_usable_of(dest));
                assert!(
                    !has_flag(&tail_flags, "hg") && !has_flag(&tail_flags, "nh"),
                    "the extra tail must stay unadvised, got VmFlags: {tail_flags}"
                );
                // Below-min negative: separate fresh seed, 64 B -> TOP
                // (default min 8 MiB).
                let seed2 = seeded(&mut ac, "the default below-min move");
                // SAFETY: live seed above, consumed by the non-null return.
                let neg =
                    unsafe { move_leg(&mut ac, seed2, START, TOP, "the default below-min move") };
                assert_eq!(
                    ac.dbg_reserved_capacity_of(neg),
                    growth_room_capacity(TOP),
                    "the widened below-min destination must reserve the full growth room"
                );
                let (span, _) = ordinary_geometry(TOP);
                assert_eq!(
                    ac.dbg_span_usable_of(neg),
                    span,
                    "the ordinary span cannot reach the default 8 MiB minimum"
                );
                assert_nh_no_hg(neg as usize, "the default below-min prefix");
                let neg_tail = smaps_flags(neg as usize + span);
                assert!(
                    !has_flag(&neg_tail, "nh") && !has_flag(&neg_tail, "hg"),
                    "the below-min extra tail must stay unadvised, got VmFlags: {neg_tail}"
                );
                core::mem::forget(ac);
            }
            other => panic!("unknown narrowed policy fixture case: {other}"),
        }
    }
}

/// #701: a SUCCESSFUL Large SHRINK (move leg — in-place shrink stays
/// declined, perf item 83 NO-GO) must land on an ORDINARY `usable` span:
/// the shrink's `growth=false` suppresses the widening; asserted against
/// the runtime-measured ORDINARY control geometry.
#[test]
fn large_shrink_move_lands_on_ordinary_span() {
    let _serial = serial();
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");

    let first = ac.alloc(layout_of(START));
    assert!(!first.is_null(), "initial allocation must succeed");
    write_marker(first);

    // Grow 64 B -> 4 MiB (the last leg rides the growth-room reservation).
    let top = large_realloc_chain(&mut ac, first, START, TOP);
    check_marker(top, "grown to TOP");

    // Shrink 4 MiB -> 3 MiB: still Large-classified, takes the move leg with
    // growth=false.
    let shrunk_size = 3 * MIB;
    let old_layout = layout_of(TOP);
    // SAFETY: `top` is a live allocation made with `old_layout` in this test
    // and is consumed by the non-null realloc return.
    let shrunk = unsafe { ac.realloc(top, old_layout, shrunk_size) };
    assert!(
        !shrunk.is_null(),
        "the Large shrink move must succeed (no injected OOM)"
    );
    check_marker(shrunk, "shrink move");

    // The shrink must MOVE off the enlarged growth-room span onto an
    // ordinary mapping carrying the ORDINARY control geometry — runtime-
    // measured, never a literal, never a growth-room span.
    let shrunk_geometry = ordinary_geometry(shrunk_size);
    assert_ne!(
        shrunk, top,
        "the shrink must move off the enlarged growth-room span"
    );
    assert_eq!(
        ac.dbg_span_usable_of(shrunk),
        shrunk_geometry.0,
        "the shrink destination must carry the ordinary span_usable"
    );
    assert_eq!(
        ac.dbg_reserved_capacity_of(shrunk),
        shrunk_geometry.1,
        "the shrink destination must be an ordinary mapping with the ordinary capacity"
    );

    // SAFETY: live allocation above, freed exactly once.
    unsafe { ac.dealloc(shrunk, layout_of(shrunk_size)) };
}

/// #701: a Large SHRINK under FORCED move-leg OOM must take the in-place
/// fallback (R6-CR-3): the ORIGINAL pointer is returned, the block stays
/// usable at the new size, and the injected failure must not disturb the
/// growth-room machinery. Uses the registry `HeapCore::realloc` path under
/// `production`'s `alloc-global`.
#[test]
fn large_shrink_forced_oom_falls_back_in_place() {
    use sefer_alloc::registry::{bootstrap, HeapRegistry};

    let _serial = serial();
    let _no_oom = NoLargeOom;
    let _ = bootstrap::ensure();

    let old_layout = layout_of(2 * TOP); // 8 MiB Large block
    let new_size = TOP; // shrink to 4 MiB, still Large-classified

    let mut lease =
        HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep).expect("claim");
    let heap = lease.core();
    let ptr = (*heap).alloc(old_layout);
    assert!(!ptr.is_null(), "8 MiB Large allocation must succeed");
    write_marker(ptr);

    AllocCore::dbg_set_inject_large_alloc_oom(true);
    // SAFETY: `ptr` is live in this heap with precisely `old_layout`; the
    // shrink move leg allocates 4 MiB, which the hook forces to fail.
    let resized = unsafe { (*heap).realloc(ptr, old_layout, new_size) };
    AllocCore::dbg_set_inject_large_alloc_oom(false);
    assert!(
        !resized.is_null(),
        "a Large shrink under forced move-leg OOM must keep the block in place"
    );
    assert_eq!(
        resized.addr(),
        ptr.addr(),
        "the in-place fallback must return the ORIGINAL pointer"
    );
    check_marker(resized, "forced-OOM in-place shrink");

    // The block must still be a live allocation at the SHRUNK layout: free it
    // with the new size (a wrong effective size would trip the free path).
    // SAFETY: live allocation above, freed exactly once.
    unsafe { (*heap).dealloc(resized, layout_of(new_size)) };
}
