//! Shared helpers for the #701 Large-realloc tests
//! (`tests/t701_large_realloc_growth_room.rs`; included via
//! `#[path = "support/t701_cache.rs"] mod t701_cache;` so the file needs no
//! `[[test]]` wiring of its own).
//!
//! Every helper here touches PROCESS-WIDE state (the `dbg_*` reservation /
//! release counters and the injected-refusal counter behind
//! `dbg_refuse_next_reserves`), so every test in the including file must hold
//! [`serial`] for its WHOLE body and install the [`NoRefusals`] drop guard
//! whenever it injects refusals.

#![cfg(all(
    target_os = "linux",
    not(miri),
    feature = "production",
    feature = "alloc-decommit",
    feature = "large-realloc-growth-room",
    feature = "internals",
    not(feature = "numa-aware"),
    not(feature = "large-reserved-capacity")
))]

use std::alloc::Layout;
use std::sync::{Mutex, MutexGuard};

use sefer_alloc::{AllocCore, SegmentLayout};

/// See the module doc: the including file's tests run in parallel threads of
/// one process, so all counter deltas and injections are serialized on this
/// mutex.
pub static SERIAL: Mutex<()> = Mutex::new(());

/// Hold for the WHOLE body of every test in the including file.
pub fn serial() -> MutexGuard<'static, ()> {
    SERIAL.lock().unwrap_or_else(|p| p.into_inner())
}

/// Drop guard: guarantees the injected-refusal counter is cleared even if an
/// assertion in the holding test fails (the counter would otherwise poison
/// every later reservation in the process).
pub struct NoRefusals;

impl Drop for NoRefusals {
    fn drop(&mut self) {
        AllocCore::dbg_refuse_next_reserves(0);
    }
}

/// Same drop-guard discipline for the OOM-injection hook
/// (`AllocCore::dbg_set_inject_large_alloc_oom`): process-global, MUST be
/// cleared even on panic.
pub struct NoLargeOom;

impl Drop for NoLargeOom {
    fn drop(&mut self) {
        AllocCore::dbg_set_inject_large_alloc_oom(false);
    }
}

pub const START: usize = 64;
pub const MIB: usize = 1024 * 1024;
pub const PROBED: usize = 2 * MIB;
pub const TOP: usize = 4 * MIB;
pub const ALIGN: usize = 16;
/// The SEGMENT size, re-exported so the geometry helpers below can express
/// the #701 growth-room rounding without every test importing the layout
/// type itself.
pub const SEGMENT: usize = SegmentLayout::SEGMENT;
pub const MARKER: [u8; 8] = [0x5A, 0xA5, 0x7C, 0xC7, 0x3C, 0xC3, 0x96, 0x69];

pub fn layout_of(size: usize) -> Layout {
    Layout::from_size_align(size, ALIGN).expect("layout")
}

/// CONTROL GEOMETRY of an ORDINARY fresh Large mapping for `size` bytes.
///
/// #701 + `exact-span-large` independence: an ordinary reservation's
/// physical shape depends on the feature regime — with `exact-span-large`
/// the usable span is PAGE-exact (`round_up(header + size, PAGE)`), without
/// it `Segment::reserve` rounds up to a whole [`SEGMENT`]. No test in the
/// including file may therefore hardcode an ordinary span/capacity literal:
/// this helper measures the geometry from a FRESH control `AllocCore` (a
/// plain `Origin::Alloc` allocation, `growth == false`, no cache, no growth
/// room) and returns `(span_usable, reserved_capacity)`.
///
/// Ordinary mappings never reserve growth room, so the two are equal; that
/// invariant is asserted here so a control probe can never silently feed a
/// widened geometry into an ordinary-destination assertion.
pub fn ordinary_geometry(size: usize) -> (usize, usize) {
    let mut probe = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("control-geometry probe primordial");
    let p = probe.alloc(layout_of(size));
    assert!(!p.is_null(), "control probe {size} must not OOM");
    let span = probe.dbg_span_usable_of(p);
    let capacity = probe.dbg_reserved_capacity_of(p);
    // SAFETY: `p` is a live `size`-byte allocation made above, freed once.
    unsafe { probe.dealloc(p, layout_of(size)) };
    drop(probe);
    assert_eq!(
        span, capacity,
        "an ordinary control mapping must not reserve growth room"
    );
    (span, capacity)
}

/// The SEGMENT-ROUNDED reserved capacity of a #701 growth-room reservation
/// for a growing move whose NEW size is `size` bytes.
///
/// The widening arm (see `alloc_large_slow`) reserves
/// `round_up(max(SEGMENT, 2 * size) + hdr_aligned, SEGMENT)`. The aligned
/// Large-header offset satisfies `0 < hdr_aligned <= SEGMENT`, so the room
/// is exactly ONE whole [`SEGMENT`] past the rounded base — an expression
/// that does NOT depend on the header constant and is IDENTICAL with and
/// without `exact-span-large` (only ordinary spans are page-exact; the
/// growth room stays SEGMENT-rounded in both regimes).
pub fn growth_room_capacity(size: usize) -> usize {
    let two = size
        .checked_mul(2)
        .expect("growth-room doubling must not overflow");
    let base = two.max(SEGMENT);
    base.next_multiple_of(SEGMENT) + SEGMENT
}

/// The SEGMENT-ROUNDED frontier span of a #701 growth-room block whose
/// in-place growth has reached `size` bytes:
/// `align_up(header + size, SEGMENT)` with `0 < hdr_aligned <= SEGMENT`,
/// i.e. the next whole [`SEGMENT`] strictly above `size`.
///
/// Regime-independent BY CONSTRUCTION for doubling chains: without
/// `exact-span-large` the fresh growth-room destination stamps this same
/// SEGMENT-rounded usable span verbatim, and with the feature the chain
/// outruns its initial PAGE-exact stamping on the first grow-arm leg —
/// every subsequent in-place grow advances `span_usable` to this
/// SEGMENT-rounded frontier. (A DIRECT single-leg move to `size` under
/// `exact-span-large` does NOT reach the frontier — its destination keeps
/// the PAGE-exact [`ordinary_geometry`] stamping — so this helper must only
/// be used for chains that pass through at least one grow-arm leg.)
pub fn segment_frontier_span(size: usize) -> usize {
    (size / SEGMENT + 1) * SEGMENT
}

/// SAFETY: `ptr` must be a live allocation of at least `MARKER.len()` bytes.
pub fn write_marker(ptr: *mut u8) {
    // SAFETY: caller contract above.
    unsafe {
        for (i, byte) in MARKER.iter().enumerate() {
            ptr.add(i).write(*byte);
        }
    }
}

/// SAFETY: `ptr` must be a live allocation of at least `MARKER.len()` bytes
/// and the prefix must survive every realloc leg.
pub fn check_marker(ptr: *const u8, step: &str) {
    // SAFETY: caller contract above.
    unsafe {
        for (i, byte) in MARKER.iter().enumerate() {
            assert_eq!(
                ptr.add(i).read(),
                *byte,
                "marker byte {i} corrupted at {step}"
            );
        }
    }
}

/// Grow `from` (live at `current_size`) to exactly `to` by doubling; every leg
/// must be non-null and marker-preserving (a move is allowed).
pub fn large_realloc_chain(
    ac: &mut AllocCore,
    from: *mut u8,
    mut current_size: usize,
    to: usize,
) -> *mut u8 {
    let mut current = from;
    while current_size < to {
        let next_size = current_size * 2;
        let old_layout = layout_of(current_size);
        // SAFETY: caller's live allocation, consumed by the non-null return.
        let grown = unsafe { ac.realloc(current, old_layout, next_size) };
        assert!(
            !grown.is_null(),
            "realloc {current_size}->{next_size} must not OOM"
        );
        check_marker(grown, "chain leg");
        current = grown;
        current_size = next_size;
    }
    assert_eq!(current_size, to, "the doubling chain must end at {to}");
    current
}

/// #701 post-drain ordinary retry (Mechanism 2, task #51, see
/// `alloc_core_large.rs`): a growing move whose growth-room reservation AND
/// ordinary fallback reservation are BOTH injected-refused must not fail when
/// the core holds reclaimable retention — the parked ordinary cache entry is
/// drained and the ordinary reserve is retried ONCE (the retry is NOT gated
/// by the injection hook), so the move succeeds on a fresh ordinary mapping
/// carrying exactly the ORDINARY control geometry for the new size.
///
/// Setup makes the retention and the shape deterministic:
/// - a fresh `Keep` core; the 2 MiB PROBED source is allocated FIRST, then a
///   separate 1 MiB ORDINARY block is freed, parking its span in the Large
///   cache (`dbg_large_cache_used() > 0`), which makes
///   `has_reclaimable_retention()` true (`peak_pool.rs`);
/// - TOP (4 MiB) requires a LARGER ordinary span than the parked 1 MiB entry
///   in EVERY regime (`exact-span-large` makes ordinary spans PAGE-exact, so
///   the parked span only shrinks), so the growing move can never be served
///   from the parked slot and must take the reservation path.
///
/// The injected counter is process-wide: the test holds [`serial`] for its
/// whole body and installs [`NoRefusals`]. `ordinary_geometry(TOP)` is
/// measured only AFTER the refusal window closes (it runs its own fresh-core
/// reservations), so it can never pollute the injected counter.
#[test]
fn post_drain_refused_grow_retries_ordinary_after_pool_drain() {
    let _serial = serial();
    let _reset = NoRefusals;
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    // Pin a 4 MiB cache budget so the freed 1 MiB ordinary span is
    // deterministically admitted to the Large cache.
    ac.dbg_set_large_cache_budget(Some(4 * MIB));

    // The PROBED source, allocated FIRST (before anything is parked).
    let source = ac.alloc(layout_of(PROBED));
    assert!(
        !source.is_null(),
        "the 2 MiB source allocation must succeed"
    );
    write_marker(source);

    // A separate ordinary 1 MiB block, freed to PARK its span in the cache.
    let parked = ac.alloc(layout_of(MIB));
    assert!(
        !parked.is_null(),
        "the parked 1 MiB allocation must succeed"
    );
    // SAFETY: `parked` is a live 1 MiB allocation made above, freed once.
    unsafe { ac.dealloc(parked, layout_of(MIB)) };
    assert!(
        ac.dbg_large_cache_used() > 0,
        "the freed 1 MiB block must park in the Large cache"
    );

    // TWO injected refusals: the first nullifies the #701 growth-room
    // reservation at the fresh destination, the second nullifies the
    // ordinary fallback reserve. With retention parked, Mechanism 2 then
    // drains the cache and retries the ordinary reserve UNGATED — success.
    AllocCore::dbg_refuse_next_reserves(2);
    // SAFETY: `source` is a live allocation made with this exact layout
    // above and is consumed by the non-null realloc return.
    let grown = unsafe { ac.realloc(source, layout_of(PROBED), TOP) };
    AllocCore::dbg_refuse_next_reserves(0);
    assert!(
        !grown.is_null(),
        "the post-drain ordinary retry must rescue the refused growing move"
    );
    check_marker(grown, "post-drain retry");
    assert_ne!(
        grown, source,
        "the retry lands on a fresh mapping, not the old block"
    );

    // The retry reserve is the ORDINARY `usable` reserve, so the moved block
    // carries the ordinary control geometry for TOP — never the doubled
    // growth room, in either `exact-span-large` regime.
    let ordinary = ordinary_geometry(TOP);
    assert_eq!(
        ac.dbg_span_usable_of(grown),
        ordinary.0,
        "the post-drain retry destination must carry the ordinary span_usable"
    );
    assert_eq!(
        ac.dbg_reserved_capacity_of(grown),
        ordinary.1,
        "the post-drain retry destination must reserve the ordinary capacity"
    );

    // SAFETY: the live end of the move, allocated above, freed once.
    unsafe { ac.dealloc(grown, layout_of(TOP)) };
    drop(ac);
}

/// Adaptive-accounting mechanics (`large-cache-adaptive`, J14): with the
/// learned policy explicitly ON, the `(extra, live, peak, mistakes, active)`
/// tuple's `live`/`peak` must track live Large bytes EXACTLY, even when an
/// UNRELATED live block stays retained the whole time.
///
/// Required config (mirrors the existing tests): the support-file gate keeps
/// `production` (which pulls in `large-cache-adaptive`, `alloc-decommit` and
/// `large-realloc-growth-room` — the growth-room cfg is what credits in-place
/// legs via `large_cache_note_grow`, `realloc_fastpath.rs:643`) plus
/// `internals` for the `dbg_*` surface, and `CachedPayloadDecommit::Keep` like
/// every other test in the including file. The adaptive sidecar itself
/// materialises lazily on the first overflow of the 8 base cache slots (see
/// `tests/j14_large_cache_adaptive.rs` and
/// `dbg_large_cache_extended_slot_sizes`), so a 9-span warm-up round forces it
/// into existence before any measurement; from then on the ledger starts at 0
/// and `live` rises monotonically until the first free, so `peak == live` at
/// every observation before that free.
///
/// The scenario: a retained 4 MiB block (ledger `live0`) pins the peak while
/// another DIRECT 64 B -> 1 MiB growing move grows on top, and the final 1 MiB ->
/// 4 MiB extension happens IN PLACE (`extended == chain_last`, growth room)
/// charging the ledger to the retained block plus the EXTENDED span. The
/// spans are NOT hardcoded: with `exact-span-large` enabled independently,
/// ordinary spans are PAGE-exact (the chain's fresh growth-room destination
/// stamps its usable span VERBATIM), while without the feature they are
/// SEGMENT-rounded. Either way the chain's fresh destination has a DETERMINISTIC
/// span (measured via `dbg_span_usable_of`), the retained block contributes
/// exactly its own span, and the exact invariants are `live == live0 + s1`
/// after the chain, `live == live0 + extended_span` after the in-place
/// extension (with `peak == live` at every pre-free observation), and
/// `live == live0` after the chain is freed while `peak` keeps its
/// high-water mark (only a decay interval walks it down, and none runs
/// here). The growth-room invariants stay regime-independent: the 1 MiB
/// destination reserves a SEGMENT-rounded 8 MiB capacity, and the in-place
/// extension advances `span_usable` to that same SEGMENT-rounded value.
#[test]
fn adaptive_tuple_tracks_live_and_peak_with_unrelated_block_retained() {
    let _serial = serial();
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    ac.dbg_set_large_cache_adaptive(true);

    // Warm-up: nine 64 B -> 1 MiB growth-room moves, freed one after
    // another. Each move's fresh destination reserves a SEGMENT-rounded
    // 8 MiB `reserved_capacity`; the stamped `span_usable` is regime-
    // dependent (SEGMENT-rounded 4 MiB without `exact-span-large`, PAGE-
    // exact ~1 MiB with it), but in BOTH regimes the slots the ordinary
    // cache ends up holding are at least as big as the raw 1 MiB requests
    // that later legs re-request. Eight fill the base slots; the ninth free
    // overflows them and materialises the adaptive extension sidecar. Every
    // ledger write before the sidecar exists is a no-op and the frees
    // afterwards subtract what they added, so the ledger ends this phase at
    // zero live.
    let warm: Vec<*mut u8> = (0..9)
        .map(|_| {
            let p = ac.alloc(layout_of(START));
            assert!(!p.is_null(), "warm-up 64 B alloc must not OOM");
            // SAFETY: `p` is a live 64 B allocation made above with this
            // exact layout and is consumed by the non-null realloc return.
            let grown = unsafe { ac.realloc(p, layout_of(START), MIB) };
            assert!(!grown.is_null(), "warm-up 64 B -> 1 MiB move must not OOM");
            grown
        })
        .collect();
    // SAFETY: each pointer is a live 1 MiB allocation made above, freed once.
    for p in &warm {
        unsafe { ac.dealloc(*p, layout_of(MIB)) };
    }
    let (_, live_start, _, _, _) = ac
        .dbg_large_cache_adaptive()
        .expect("adaptive sidecar after warm-up");
    assert_eq!(live_start, 0, "the ledger starts at zero after the warm-up");

    // Unrelated live block: a full 4 MiB Large span retained for the whole test.
    let retained = ac.alloc(layout_of(TOP));
    assert!(!retained.is_null(), "retained 4 MiB block must not OOM");
    write_marker(retained);

    let (extra0, live0, peak0, _, _) = ac.dbg_large_cache_adaptive().unwrap();
    assert!(live0 >= TOP, "the retained block's bytes are live: {live0}");
    assert_eq!(peak0, live0, "peak follows live while nothing is freed");
    assert!(
        extra0 <= peak0,
        "the learned extra stays under the program's own peak"
    );

    // Another chain grows WHILE the unrelated block stays live: a DIRECT
    // 64 B -> 1 MiB growing move. The direct shape matters under
    // `exact-span-large`: a doubling chain starting far below 1 MiB takes
    // its own fresh growth-room destination on an intermediate leg, whose
    // 8 MiB capacity then serves the rest of the chain WITHOUT ever
    // touching the warm slots — the direct move goes to the cache (or a
    // fresh verbatim-stamped destination) in ONE leg, so `chain_last`'s
    // geometry below is deterministic in both regimes.
    let second = ac.alloc(layout_of(START));
    assert!(!second.is_null(), "second initial allocation must succeed");
    write_marker(second);
    // SAFETY: `second` is a live 64 B allocation made above with this exact
    // layout and is consumed by the non-null realloc return.
    let chain_last = unsafe { ac.realloc(second, layout_of(START), MIB) };
    assert!(
        !chain_last.is_null(),
        "the direct 64 B -> 1 MiB move must not OOM"
    );
    check_marker(chain_last, "direct chain leg");
    // The fresh growth-room destination: SEGMENT-rounded 8 MiB of reserved
    // capacity in EVERY regime; its usable span is the ordinary control
    // geometry for 1 MiB (stamped VERBATIM into the enlarged reservation —
    // `exact-span-large` makes that PAGE-exact, without the feature it is
    // the SEGMENT-rounded 4 MiB). A single-leg move never advances the
    // frontier, so the PAGE-exact/verbatim stamp survives in both regimes;
    // a cache hit on a warm slot carries the identical value.
    assert_eq!(
        ac.dbg_reserved_capacity_of(chain_last),
        growth_room_capacity(MIB),
        "the chain's destination must reserve SEGMENT-rounded growth room"
    );
    assert_eq!(
        ac.dbg_span_usable_of(chain_last),
        ordinary_geometry(MIB).0,
        "the enlarged destination must stamp the ORDINARY usable span verbatim"
    );
    let s1 = ac.dbg_span_usable_of(chain_last);

    let (_, live1, peak1, _, _) = ac.dbg_large_cache_adaptive().unwrap();
    assert_eq!(
        live1,
        live0 + s1,
        "the chain's live span is exactly its stamped span_usable: {live1}"
    );
    assert_eq!(peak1, live1, "still no frees, so peak == live");

    // The final extension: 1 MiB -> 4 MiB, charging the ledger 4 -> 8 MiB (the
    // retained block plus the extended chain), marker-preserving. Growth room
    // keeps the pointer: the extension happens in place.
    let old_layout = layout_of(MIB);
    // SAFETY: `chain_last` is a live allocation made with `old_layout` in this
    // test and is consumed by the non-null realloc return.
    let extended = unsafe { ac.realloc(chain_last, old_layout, TOP) };
    assert!(!extended.is_null(), "1 MiB -> 4 MiB extension must not OOM");
    assert_eq!(
        extended, chain_last,
        "the 1 MiB -> 4 MiB leg grows in place"
    );
    check_marker(extended, "adaptive extension");

    // #701 growth-room stamping (regime-independent): the in-place extension
    // advances the physical span to the SEGMENT-rounded frontier —
    // `align_up(header + TOP, SEGMENT)` capped at the 8 MiB reserved
    // capacity — which equals the reserved capacity, while the capacity
    // itself never moves.
    assert_eq!(
        ac.dbg_span_usable_of(extended),
        growth_room_capacity(MIB),
        "the in-place extension must advance the span to the SEGMENT-rounded room"
    );
    assert_eq!(
        ac.dbg_reserved_capacity_of(extended),
        growth_room_capacity(MIB),
        "the reserved capacity must stay 8 MiB across the in-place extension"
    );
    let extended_span = ac.dbg_span_usable_of(extended);

    let (_, live2, peak2, _, _) = ac.dbg_large_cache_adaptive().unwrap();
    assert_eq!(
        live2,
        live0 + extended_span,
        "the extension charges live to the retained block plus the extended span"
    );
    assert_eq!(
        peak2, live2,
        "the extension charges the peak to the same total too"
    );

    // Free the chain: `live` returns to exactly the retained block's bytes
    // while the peak keeps its high-water mark.
    // SAFETY: the live end of the chain, allocated above, freed once.
    unsafe { ac.dealloc(extended, layout_of(TOP)) };

    let (_, live3, peak3, _, _) = ac.dbg_large_cache_adaptive().unwrap();
    assert_eq!(
        live3, live0,
        "freeing the chain must leave exactly the retained block's bytes live"
    );
    assert_eq!(
        peak3, peak2,
        "the peak keeps its high-water mark without a decay interval"
    );

    // SAFETY: the retained block, allocated above, freed once.
    unsafe { ac.dealloc(retained, layout_of(TOP)) };
}

/// Drop guard: guarantees the #701 one-shot late-arm hook
/// (`dbg_refuse_after_next_growth_room`) is disarmed even if an assertion in
/// the holding test fails.
pub struct NoLateGrowthRefusal;

impl Drop for NoLateGrowthRefusal {
    fn drop(&mut self) {
        AllocCore::dbg_refuse_after_next_growth_room(false);
    }
}

/// #701 late-arm hook sensitivity: arming the injected-refusal counter AFTER
/// the next SUCCESSFUL growth-room reservation must NOT let the ordinary
/// hook consume it — the roomy destination (`reserved_capacity != usable`)
/// is exempt, so the refusal stays pending for the next ordinary reserve.
///
/// The counterfactual: if the exemption guard were removed, the ordinary
/// hook would spend the armed refusal right after the roomy success (the
/// Mechanism-2 pool-drain retry is ungated and could still rescue the move,
/// but the counter would stay at 0) — the `pending == 1` assertion fails.
#[test]
fn late_hook_roomy_move_leaves_refusal_pending_for_next_ordinary() {
    let _serial = serial();
    let _reset = NoRefusals;
    let _late_reset = NoLateGrowthRefusal;
    let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial");
    ac.dbg_set_large_cache_budget(Some(4 * MIB));

    // The 2 MiB PROBED source, allocated FIRST (before anything is parked).
    let source = ac.alloc(layout_of(PROBED));
    assert!(
        !source.is_null(),
        "the 2 MiB source allocation must succeed"
    );
    write_marker(source);

    // Park a 1 MiB ordinary cache entry (retention for Mechanism 2, unused
    // here: the roomy move must succeed without any retry).
    let parked = ac.alloc(layout_of(MIB));
    assert!(
        !parked.is_null(),
        "the parked 1 MiB allocation must succeed"
    );
    // SAFETY: `parked` is a live 1 MiB allocation made above, freed once.
    unsafe { ac.dealloc(parked, layout_of(MIB)) };
    assert!(
        ac.dbg_large_cache_used() > 0,
        "the parked entry must retain"
    );

    // Control geometry of an ordinary TOP mapping, measured BEFORE anything
    // is armed (an ordinary reserve would spend the armed refusal).
    let (_, ord_cap) = ordinary_geometry(TOP);

    // Arm the late hook, then grow PROBED -> TOP in one move.
    AllocCore::dbg_refuse_after_next_growth_room(true);
    assert_eq!(
        AllocCore::dbg_reserve_refusals_pending(),
        0,
        "arming the late hook must not touch the counter itself"
    );
    // SAFETY: `source` is a live allocation made with this exact layout
    // above and is consumed by the non-null realloc return.
    let grown = unsafe { ac.realloc(source, layout_of(PROBED), TOP) };
    AllocCore::dbg_refuse_after_next_growth_room(false);
    assert!(!grown.is_null(), "the roomy move must not OOM");
    check_marker(grown, "late-hook move");
    assert_ne!(grown, source, "the move must land on a fresh roomy span");
    // The refusal armed AFTER the roomy reservation is still pending: the
    // ordinary hook declined the roomy destination and the move itself
    // consumed nothing.
    assert_eq!(
        AllocCore::dbg_reserve_refusals_pending(),
        1,
        "the armed refusal must survive the successful roomy reservation"
    );
    assert_eq!(
        ac.dbg_reserved_capacity_of(grown),
        growth_room_capacity(TOP),
        "the destination must carry the SEGMENT-rounded growth room"
    );

    // The room is REAL: a further in-place grow past the ORDINARY capacity
    // for TOP must keep the same pointer and no new reservation. The probe
    // size is regime-safe: WITHOUT `exact-span-large` the ordinary TOP span
    // rounds up to a whole SEGMENT (8 MiB), while the growth room is ONE
    // more SEGMENT past `round_up(2 * TOP, SEGMENT)` (12 MiB) — 9 MiB is
    // strictly between them in EVERY regime.
    assert!(
        9 * MIB > ord_cap,
        "control: 9 MiB must exceed the ordinary TOP capacity"
    );
    assert!(
        9 * MIB <= growth_room_capacity(TOP),
        "control: 9 MiB must fit the growth room for TOP"
    );
    // SAFETY: `grown` is a live TOP-byte allocation made above, consumed by
    // the non-null realloc return.
    let wider = unsafe { ac.realloc(grown, layout_of(TOP), 9 * MIB) };
    assert_eq!(
        wider, grown,
        "the roomy span must grow IN PLACE past ordinary capacity"
    );
    assert!(
        ac.dbg_span_usable_of(wider) >= 9 * MIB,
        "the in-place frontier must cover the grown size"
    );
    assert_eq!(
        AllocCore::dbg_reserve_refusals_pending(),
        1,
        "in-place growth must consume no reservation (and no refusal)"
    );

    // Cleanup: disarm/clear every hook, release the live block.
    AllocCore::dbg_refuse_next_reserves(0);
    ac.dbg_set_large_cache_budget(None);
    // SAFETY: the live end of the move chain, allocated above, freed once.
    unsafe { ac.dealloc(wider, layout_of(9 * MIB)) };
}
