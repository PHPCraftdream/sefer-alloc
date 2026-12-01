#![cfg(all(
    feature = "production",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]

//! Task #256 step 3A — retained-decommit reset invalidation (design §4.7,
//! §6b item 2), reset-fixture portion; step 3B adds the routed class-code
//! route/control tests below (scalar tile issue, grouped tile batch route,
//! per-block >= 4 KiB route, sub-tile leaf controls, coexisting-record
//! preservation, forced prepare failure-before-mutation).
//!
//! Route evidence: the tile-vs-leaf route of every issue is pinned by
//! `SmallSidecar::leaf_prepared_for_test` (address-keyed global-directory
//! lookup, internals-gated): a tile-mode start must encode a class with NO
//! promoted leaf (the tile store is infallible and bypasses promotion),
//! while a sub-1 KiB start must encode through a promoted leaf byte.
//!
//! Geometry (verified against the sources, not assumed):
//! * A fresh routed core carves first from the PRIMORDIAL segment (payload
//!   start 124 KiB), while the retain-decommit hook and the reset geometry
//!   (`small_meta_end`) are Small-only. So the fixture fills the Primordial
//!   payload with live 16 B carves until the next carve reserves a fresh
//!   Small segment; that segment's first carve (a live 16 B "stray") lands
//!   exactly at its payload start `P = SMALL_META_END` and fixes the bump.
//! * `Layout::small_meta_end()` is PAGE-aligned, hence 1024-aligned, so `P`
//!   is 1024-aligned. 64 live 16 B carves then advance the bump from
//!   `P + 512` to `P + 1536`, and the tile carve aligns up to `P + 2048` —
//!   a tile-record start ≥ 1 KiB into the segment payload (§6b item 2).
//! * After the retained reset the bump is `P` again, so the reissued 1 KiB
//!   tile extent is `[P, P + 1024)`: it covers the stale small granule at
//!   `P + 512` as an INTERIOR granule (record local = 0, granule % 64 = 32 →
//!   leaf fallback), while `P + 1024` (after-cut, a stale small START
//!   granule) and the stale tile record's granule `P + 2048` (its own tile
//!   slot) must all stay unencoded. Each post-reissue probe is a genuine
//!   counterfactual against stale state, not a coincidental hit.
//!
//! Provenance: after `dealloc` + payload decommit the saved block pointers are
//! logically dead. Every stale probe passes only the ADDRESS
//! (`ptr::without_provenance_mut`): `class_at_global_address_for_test` is
//! address-keyed by construction, and the `dbg_*_for` hooks resolve the
//! segment through the table's stored canonical root, never through the
//! caller pointer's provenance (`dbg_force_decommit_retain_for` # Safety
//! explicitly permits a saved raw pointer after logical free while the
//! reservation stays owned and mapped).

use std::alloc::Layout;
use std::vec::Vec;

use sefer_alloc::registry::segment_route::{RouteRegistration, SmallSidecar};
use sefer_alloc::{AllocCore, SegmentLayout};

/// Primordial payload start (verified in the reset fixture: a fresh routed
/// core carves first from the PRIMORDIAL segment at this segment offset).
const PRIM_PAYLOAD_START: usize = 124 * 1024;

fn seg_off(p: *mut u8) -> usize {
    p.addr() & (SegmentLayout::SEGMENT - 1)
}

/// The class whose block size is EXACTLY `block` bytes (pinned via
/// `dbg_block_size`, not assumed from the table layout).
fn exact_class(block: usize) -> u8 {
    let c = SegmentLayout::class_for(block, 16)
        .unwrap_or_else(|| panic!("no class with block size >= {block}")) as u8;
    assert_eq!(
        AllocCore::dbg_block_size(usize::from(c)),
        block,
        "expected an exact {block}-byte class"
    );
    c
}

fn class_at_addr(address: usize) -> Option<u8> {
    RouteRegistration::class_at_global_address_for_test(address)
}

fn class_at(ptr: *mut u8) -> Option<u8> {
    class_at_addr(ptr.addr())
}

/// Address-only view of a logically-dead saved block pointer (provenance-free
/// probe key; the hooks below resolve everything through the owner table).
fn addr_only(ptr: *mut u8) -> *mut u8 {
    core::ptr::without_provenance_mut::<u8>(ptr.addr())
}

#[test]
fn retained_decommit_resets_tile_and_leaf_class_state() {
    let mut core = AllocCore::dbg_new_routed_for_test().expect("routed core");
    // Tile-mode classes start at 1024-byte blocks (>= 1 KiB extent); the
    // small class must be strictly below that so the two state surfaces are
    // disjoint (leaf-byte vs tile-record).
    let small_class = SegmentLayout::class_for(16, 16).expect("small class") as u8;
    let tile_class = SegmentLayout::class_for(1024, 16).expect("tile class") as u8;
    assert!(
        usize::from(tile_class) < AllocCore::dbg_small_class_count(),
        "1024 B must be a SMALL (tile-mode) class"
    );
    assert_ne!(small_class, tile_class);
    let tile_block = AllocCore::dbg_block_size(usize::from(tile_class));
    assert_eq!(tile_block, 1024, "tile class block size pin");
    let meta_end = SegmentLayout::SMALL_META_END;
    let segment_mask = SegmentLayout::SEGMENT - 1;
    let seg_off = |p: *mut u8| p.addr() & segment_mask;
    debug_assert_eq!(meta_end % 1024, 0, "payload start must be 1024-aligned");

    // 1. Reach a fresh SMALL segment. `dbg_new_routed_for_test` carves first
    //    from the PRIMORDIAL segment (payload start 124 KiB), and the
    //    retain-decommit hook + reset geometry are Small-only. Fill the
    //    Primordial payload with LIVE 16 B carves (never freed: freeing would
    //    feed freelists and disturb bump determinism) until the next carve
    //    reserves a fresh Small segment. Its first carve (a live 16 B
    //    "stray") lands exactly at its payload start P = SMALL_META_END; the
    //    public alloc path's 31-block refill batch frees its extra carves
    //    onto the 16-class freelist, so the bump ends at P + 32*16 = P + 512
    //    — deterministically INSIDE the future reissued tile extent
    //    [P, P+1024).
    let fill_layout = Layout::from_size_align(16, 16).unwrap();
    let mut prim_fillers: Vec<*mut u8> = Vec::new();
    let stray;
    loop {
        // GlobalAlloc-face routed issue (the real reserve-on-full path; the
        // scalar carve hook alone returns None instead of reserving).
        let p = core.alloc(fill_layout);
        assert!(!p.is_null(), "filler alloc");
        if seg_off(p) == meta_end {
            stray = p;
            break;
        }
        prim_fillers.push(p);
    }
    assert_eq!(
        seg_off(stray) - meta_end,
        0,
        "fresh Small segment carve must start at the payload start"
    );

    // 2. Seed BOTH old state surfaces by actual routed issue paths (bump is
    //    at P + 512 after the live stray):
    //    - 64 live 16 B carves: starts P+512, P+528, ..., P+1520. The start
    //      at P+512 sits INTERIOR to the future reissued tile extent
    //      [P, P+1024) (granule local 32, not 0).
    //    - 1 tile carve: bump P+1536 aligns up to P+2048 — a tile-record
    //      start >= 1 KiB into the segment payload.
    const SMALL_CARVES: usize = 1024 / 16;
    let mut smalls: Vec<*mut u8> = Vec::with_capacity(SMALL_CARVES);
    for i in 0..SMALL_CARVES {
        let p = core
            .dbg_r11_scalar_carve_for_test(usize::from(small_class))
            .unwrap_or_else(|| panic!("small carve {i}"));
        assert_eq!(
            seg_off(p) - meta_end,
            512 + i * 16,
            "small carve bump geometry"
        );
        smalls.push(p);
    }
    let tile = core
        .dbg_r11_scalar_carve_for_test(usize::from(tile_class))
        .expect("tile carve");
    assert_eq!(seg_off(tile) - meta_end, 2048, "old tile start >= 1 KiB in");

    let stale_interior = addr_only(smalls[0]); // P + 512, interior to [P, P+1024)
    let stale_tile_start = addr_only(tile); // P + 2048

    // Both surfaces live before any reset: leaf byte at the interior granule
    // and the exact-local tile record at the tile start.
    assert_eq!(
        class_at(stale_interior),
        Some(small_class),
        "old promoted-leaf class byte missing"
    );
    assert_eq!(
        class_at(stale_tile_start),
        Some(tile_class),
        "old tile record missing"
    );

    // 3. Free/drain to live_count == 0 (the live stray included; the
    //    Primordial fillers stay live and keep that segment out of the way,
    //    and the seed segment is the current carve target, so the emptying
    //    does NOT trigger the automatic decommit/pool path).
    // SAFETY: all are live carves of this exclusively owned core.
    unsafe {
        core.dealloc(tile, Layout::from_size_align(1024, 16).unwrap());
        for &p in &smalls {
            core.dealloc(p, Layout::from_size_align(16, 16).unwrap());
        }
        core.dealloc(stray, Layout::from_size_align(16, 16).unwrap());
    }
    assert_eq!(
        core.dbg_live_count_for(stale_interior),
        Some(0),
        "segment not drained"
    );

    // 4. Force the retained decommit reset (owner route-slot bridge). The
    //    hook takes an address-only key; the segment reservation stays owned
    //    and mapped (only the payload pages are returned to the OS).
    assert!(
        // SAFETY: the segment at this address has live_count == 0 (asserted
        // above) and is an exclusively owned, mapped Small reservation of
        // this core with no pending payload accesses.
        unsafe { core.dbg_force_decommit_retain_for(stale_tile_start) },
        "dbg_force_decommit_retain_for must find the drained segment"
    );

    // 5. BOTH old state surfaces are 0 immediately after the reset, BEFORE
    //    any reissue: the tile-first `encoded` reader must return None for
    //    both granules (tile record 0 AND leaf byte 0; any stale surface
    //    would encode — a stale tile record at P+2048 would encode there,
    //    a stale leaf byte at P+512 would encode small_class).
    assert_eq!(
        class_at(stale_interior),
        None,
        "stale promoted-leaf class byte survived the retained reset"
    );
    assert_eq!(
        class_at(stale_tile_start),
        None,
        "stale tile record survived the retained reset"
    );

    // 6. Bump reset / BinTable NULL / state-byte zero (available accessors).
    let state = core
        .dbg_r11_issue_state_for_test(usize::from(small_class))
        .expect("issue state");
    assert_eq!(state.0, meta_end, "bump not reset to the payload start");
    assert_eq!(
        state.2,
        u32::MAX,
        "class free list not emptied (expected FREE_LIST_NULL)"
    );
    assert_eq!(
        core.dbg_freelist_head_for(stale_tile_start, usize::from(small_class)),
        u32::MAX,
        "bin head for the drained segment not NULL"
    );
    // The state-byte region lives in the metadata pages, never decommitted;
    // the address-only probe reads it through the table's canonical root.
    assert_eq!(
        core.dbg_state_byte_state_for(stale_interior),
        Some(0),
        "state byte not zeroed by the retained reset"
    );

    // 7. Reissue a >= 1 KiB extent: carving restarts at the reset bump P, so
    //    the extent [P, P+1024) covers the stale small granule at P+512 as an
    //    INTERIOR granule, and its after-cut granule P+1024 is a stale small
    //    START granule (old leaf byte, cleared).
    let reissued = core
        .dbg_r11_scalar_carve_for_test(usize::from(tile_class))
        .expect("reissue after reset");
    assert_eq!(seg_off(reissued), meta_end, "reissue must restart at P");
    assert_eq!(
        class_at(reissued),
        Some(tile_class),
        "fresh tile record missing at the exact reissued start"
    );
    // Exact-start rejection at the stale small granule: it is interior to the
    // reissued tile, so only a correct exact-local tile record + zero leaf
    // byte yields None here — a whole-tile-encoded record would return
    // tile_class and a stale leaf byte would return small_class.
    // SAFETY: offset 512 stays inside the 4 MiB live segment.
    let interior = unsafe { reissued.add(512) };
    assert_eq!(
        class_at(interior),
        None,
        "interior granule must not encode a class (exact-start rejection)"
    );
    // After-cut rejection at P+1024, a stale small START granule: a stale
    // leaf byte there would encode small_class.
    // SAFETY: offset 1024 stays inside the 4 MiB live segment.
    let after_cut = unsafe { reissued.add(tile_block) };
    assert_eq!(
        class_at(after_cut),
        None,
        "granule after the cut must not encode a class"
    );
    // The stale tile-record granule P+2048 lives in its own tile slot,
    // untouched by the reissue's record at P — it must STILL be None after
    // the reissue (no revival of the cleared record).
    assert_eq!(
        class_at(stale_tile_start),
        None,
        "cleared tile record revived after reissue"
    );

    // 8. Remote publish + owner cut of the reissued block itself. The exact
    //    start of this core's currently routed 1 KiB tile-class extent is
    //    transferred exactly once to the terminal publication (never
    //    dealloc'd afterward).
    // SAFETY: `reissued` is one live issued tile-class allocation of this
    // exclusively owned core, and its start is the exact start of the routed
    // tile record; ownership transfers exactly once here and the block is
    // never used or freed again by this test.
    assert!(unsafe { core.dbg_publish_small_sidecar_free(reissued) });
    // One owner drain must consume exactly ONE pending record: the owner's
    // `BitmapCut::pop` resolves the cut through the tile-first `encoded`
    // reader at the exact start with the correct class (tile_class), while
    // the stale P+2048 record is cleared (step 7) and cannot contribute a
    // second pending record.
    assert_eq!(
        core.dbg_drain_sidecar_ingress(),
        1,
        "owner cut must accept the tile record class and reclaim exactly one pending record"
    );
    // Owner proof that the cut used the CORRECT class: the tile-class bin
    // head now holds the reclaimed block's segment-relative offset (the
    // reissued extent starts at P, so 0; `FREE_LIST_NULL` would mean the
    // drain put it on no list / failed to resolve it). The hook also proves
    // the segment stays table-resident after the drain — it returns
    // `FREE_LIST_NULL` for any pointer whose segment is not in the table.
    // Residency is expected: `dec_live_and_maybe_decommit` excludes
    // `base == small_cur` from the decommit/pool path, and the reissued
    // block sits on the current carve target (small_cur), so the drained
    // segment is neither released nor unmapped.
    assert_eq!(
        core.dbg_freelist_head_for(reissued, usize::from(tile_class)),
        (seg_off(reissued) - meta_end) as u32,
        "drained tile block must sit on the tile-class bin at its segment-relative offset"
    );
}

// ---------------------------------------------------------------------------
// Step 3B — routed class-code route/control tests (design §6b).
// ---------------------------------------------------------------------------

/// Scalar tile-route control (>= 1 KiB issue via the private scalar carve,
/// the same substrate `HotHeap::alloc` reaches through the magazine miss).
///
/// Counterfactual: before the task-#256 tile-record store, a >= 1 KiB start
/// went through leaf promotion and a leaf byte; then the start granule would
/// still encode (leaf byte) but `leaf_prepared_for_test(start)` would be
/// TRUE — the assertions below are red on the pre-task code, and any
/// regression that routes tile-mode issues back through the leaf path
/// (promotion + leaf byte) turns `leaf_prepared_for_test` true again.
#[test]
fn scalar_tile_issue_records_and_rejects_interior_starts() {
    let mut core = AllocCore::dbg_new_routed_for_test().expect("routed core");
    let cls_1k = exact_class(1024);
    let cls_2k = exact_class(2048);
    let tile_block_1k = AllocCore::dbg_block_size(usize::from(cls_1k));
    assert_eq!(tile_block_1k, 1024);

    // 1 KiB scalar carve: bump starts at the Primordial payload start, which
    // is 1024-aligned, so the carve lands exactly there (tile local 0).
    let t1 = core
        .dbg_r11_scalar_carve_for_test(usize::from(cls_1k))
        .expect("1 KiB scalar carve");
    assert_eq!(seg_off(t1), PRIM_PAYLOAD_START, "first carve geometry");
    assert_eq!(class_at(t1), Some(cls_1k), "tile record at the exact start");
    // Exact-start rejection: interior granules (tile-local 1, 32, 63) must
    // fall back to the (never-promoted) leaf and answer None — a
    // whole-tile-encoded record would encode every granule of the block.
    for off in [16usize, 512, 1008] {
        // SAFETY: each offset stays inside the 4 MiB live segment.
        assert_eq!(
            class_at(unsafe { t1.add(off) }),
            None,
            "interior granule +{off} of a 1 KiB block must not encode"
        );
    }
    assert!(
        !SmallSidecar::leaf_prepared_for_test(t1.addr()),
        "tile-mode scalar issue must not promote a leaf"
    );

    // 2048 scalar control: bump (prim + 1024) aligns up to prim + 2048. The
    // block spans TWO tiles; only its start tile gets a record, so the
    // interior granule at +1024 (start granule of the SECOND tile, tile-local
    // 0, no record) must also answer None.
    let t2 = core
        .dbg_r11_scalar_carve_for_test(usize::from(cls_2k))
        .expect("2 KiB scalar carve");
    assert_eq!(seg_off(t2), PRIM_PAYLOAD_START + 2048, "2 KiB alignment");
    assert_eq!(class_at(t2), Some(cls_2k));
    // SAFETY: offset 1024 stays inside the 4 MiB live segment.
    assert_eq!(
        class_at(unsafe { t2.add(1024) }),
        None,
        "second tile of a 2 KiB block must not encode"
    );
    assert!(!SmallSidecar::leaf_prepared_for_test(t2.addr()));
}

/// Grouped tile class strictly [1024, 4096): the production refill batch
/// path (`try_carve_batch` → `IssueRun::prepare_range` grouped preflight →
/// `select_leaf` no-op → `issue_leaf_group` tile branch), driven through the
/// public test hook `dbg_carve_batch` (`carve_batch` itself is private).
///
/// Counterfactual: on the pre-task code this class issued leaf bytes through
/// the cursor path, so every start would promote its leaf and
/// `leaf_prepared_for_test` would be TRUE and `mixed_leaves_for_test` > 0;
/// both assertions below are red there, pinning the actual grouped tile
/// branch (`issue_leaf_group`'s `tile_mode()` early return) rather than a
/// coincidental encoding.
#[test]
fn grouped_tile_class_batch_route_uses_tile_records() {
    let mut core = AllocCore::dbg_new_routed_for_test().expect("routed core");
    let cls = exact_class(1024);
    let bs = AllocCore::dbg_block_size(usize::from(cls));
    assert!(
        (1024..4096).contains(&bs),
        "1024 class must be a GROUPED tile-mode class (granule stride < 256)"
    );

    const N: usize = 4;
    let mut slots: Vec<*mut u8> = Vec::new();
    slots.resize_with(N, || core::ptr::null_mut());
    let n = core.dbg_carve_batch(usize::from(cls), &mut slots);
    assert_eq!(n, N, "batch must carve the full requested run");

    for (i, &p) in slots.iter().enumerate() {
        assert!(!p.is_null());
        assert_eq!(
            seg_off(p),
            PRIM_PAYLOAD_START + i * bs,
            "batch blocks must be sequential bump carves"
        );
        assert_eq!(
            class_at(p),
            Some(cls),
            "grouped tile issue must record block {i}'s start"
        );
        // Exact-start rejection inside the grouped route: interior granules
        // (tile-local 1 and 63) fall back to the unprepared leaf → None.
        // SAFETY: both offsets stay inside the 4 MiB live segment.
        assert_eq!(class_at(unsafe { p.add(16) }), None);
        assert_eq!(class_at(unsafe { p.add(bs - 16) }), None);
        assert!(
            !SmallSidecar::leaf_prepared_for_test(p.addr()),
            "grouped tile issue must bypass leaf promotion entirely"
        );
    }
    let state = core
        .dbg_r11_issue_state_for_test(usize::from(cls))
        .expect("issue state");
    assert_eq!(
        state.0,
        PRIM_PAYLOAD_START + N * bs,
        "batch bump must advance exactly N blocks"
    );
    assert_eq!(state.1, N as u32, "batch live credit must be exactly N");
}

/// >= 4 KiB per-block route control: `granule_stride >= 256` selects the
/// `IssueRun::issue_per_block` preflight (`prepare_for` tautology) and the
/// per-block `commit` → `issue_tile` Release store, via `dbg_carve_batch`.
///
/// Counterfactual: pre-task, the per-block commit stored a leaf byte (leaf
/// promotion TRUE at every start); the leaf-prepared negations below are red
/// there. A silent skip of the per-block commit would leave `class_at`
/// None at every start (also red).
#[test]
fn per_block_tile_class_batch_route_uses_tile_records() {
    let mut core = AllocCore::dbg_new_routed_for_test().expect("routed core");
    let cls = exact_class(4096);
    let bs = AllocCore::dbg_block_size(usize::from(cls));
    assert!(
        bs >= 4096,
        "4096 class must take the per-block preflight route"
    );

    let mut slots: [*mut u8; 2] = [core::ptr::null_mut(); 2];
    let n = core.dbg_carve_batch(usize::from(cls), &mut slots);
    assert_eq!(n, 2, "per-block batch must carve the full run");
    for (i, &p) in slots.iter().enumerate() {
        assert_eq!(seg_off(p), PRIM_PAYLOAD_START + i * bs, "block {i} start");
        assert_eq!(class_at(p), Some(cls), "per-block tile record at block {i}");
        // Interior granule of the block's FIRST tile (tile-local 32) and the
        // start granule of the block's SECOND tile (tile-local 0, never
        // recorded): both must reject exactly.
        // SAFETY: both offsets stay inside the 4 MiB live segment.
        assert_eq!(class_at(unsafe { p.add(512) }), None);
        assert_eq!(class_at(unsafe { p.add(1024) }), None);
        assert!(
            !SmallSidecar::leaf_prepared_for_test(p.addr()),
            "per-block tile route must not promote leaves"
        );
    }
}

/// Sub-1 KiB controls: the SAME hooks on a grouped < 1 KiB class (batch and
/// scalar) must take the OPPOSITE route — promoted leaf byte at the exact
/// start, exact-start rejection of interior granules, no tile record.
///
/// Counterfactual: if the tile-mode predicate (block size >= 1024) ever
/// leaked below 1 KiB, these classes would issue tile records and
/// `leaf_prepared_for_test` would go FALSE — red; if the leaf path lost its
/// exact-start discipline (whole-block byte fill), the interior probes would
/// encode — red.
#[test]
fn sub_tile_grouped_and_scalar_leaf_route_controls() {
    let mut core = AllocCore::dbg_new_routed_for_test().expect("routed core");
    let cls = exact_class(256);
    let bs = AllocCore::dbg_block_size(usize::from(cls));
    assert!(bs < 1024, "control class must be strictly sub-tile");

    // Grouped (batch) control: two sequential 256 B bump carves.
    let mut slots: [*mut u8; 2] = [core::ptr::null_mut(); 2];
    assert_eq!(core.dbg_carve_batch(usize::from(cls), &mut slots), 2);
    for (i, &p) in slots.iter().enumerate() {
        assert_eq!(seg_off(p), PRIM_PAYLOAD_START + i * bs);
        assert_eq!(class_at(p), Some(cls), "leaf byte at block {i} start");
        // SAFETY: offset 16 stays inside the 4 MiB live segment.
        assert_eq!(
            class_at(unsafe { p.add(16) }),
            None,
            "interior granule of a 256 B block must not encode"
        );
        assert!(
            SmallSidecar::leaf_prepared_for_test(p.addr()),
            "sub-tile issue must go through a promoted leaf"
        );
    }

    // Scalar control: the next 256 B carve continues the bump.
    let s = core
        .dbg_r11_scalar_carve_for_test(usize::from(cls))
        .expect("scalar sub-tile carve");
    assert_eq!(seg_off(s), PRIM_PAYLOAD_START + 2 * bs);
    assert_eq!(class_at(s), Some(cls));
    // SAFETY: offset 16 stays inside the 4 MiB live segment.
    assert_eq!(class_at(unsafe { s.add(16) }), None);
    assert!(SmallSidecar::leaf_prepared_for_test(s.addr()));
}

/// Owner-issue coexistence control: a sub-1 KiB start issued into a tile
/// that simultaneously holds a DIFFERENT pending large start (small tile
/// local != large tile local) must preserve the large record — this is the
/// exact-local guard of `clear_tile_if_this_start`, exercised on the real
/// owner issue path.
///
/// COUNTERFACTUAL CORRECTION (task #256 step 3B, replaces the previous
/// revision of this test): the earlier fixture claimed that a large start at
/// `PRIM_PAYLOAD_START` and a small start at `PRIM_PAYLOAD_START + 1024`
/// shared one 1 KiB tile. That is geometrically WRONG: the tile index is
/// `offset / 1024`, so `P + 1024` is the START of the NEXT tile (index+1),
/// not the same tile as `P` — the old same-tile assertion could never have
/// held as written. It also seeded the large record as a LIVE carve rather
/// than the required still-PENDING large start. This revision is
/// source-valid and uses the actual requirement: a smaller block re-issued
/// into a tile that holds a different STILL-PENDING large start.
///
/// Geometry (recomputed from the sources):
/// * `P = PRIM_PAYLOAD_START = 124 KiB`, 1024-aligned. The owner's first
///   16-byte `alloc` carves at `P` and its REFILL_BATCH = 31 extras leave
///   the bump at `P + 512` (the 31 extras `P+16..P+512` sit on the 16-class
///   free list).
/// * The 1504 B class is an EXACT geometric class (table row
///   `... 1200, 1504, 1888 ...`), pinned at runtime via `exact_class`.
///   `P % 1504 = 640`, so `align_up(P + 512, 1504) = P + 864`: the large
///   block `[P + 864, P + 864 + 1504)` does NOT overlap the small `[P, P+16)`.
/// * Tile indices: `(P + 864) / 1024 == P / 1024` — SAME tile; tile-local
///   granules differ (small local 0, large local 864/16 = 54).
/// * Pending words: granules are offsets/16 = 7936 (P) and 7990 (P+864);
///   `7936 / 64 == 7990 / 64 == 124` — both pending bits share ONE sidecar
///   pending word, so the final single drain must consume BOTH records.
///
/// Counterfactual: an unconditional tile clear on the leaf-side issue
/// transition (or a local comparison bug) would zero the large start's
/// record, and `class_at(large)` would flip from Some to None after the
/// small re-issue — red. Without the small issue there is nothing to clear,
/// so the large assertion alone would be green on any code; the pairing is
/// the test.
#[test]
fn small_issue_in_large_tile_preserves_coexisting_large_record() {
    let mut core = AllocCore::dbg_new_routed_for_test().expect("routed core");
    let small_class = exact_class(16);
    let large_class = exact_class(1504);

    // 1. Owner allocs the 16-byte small at the prim payload start; the refill
    //    leaves the 16-class bump at P + 512. A FOREIGN (remote) publish of
    //    the live small block plus one owner drain fully cuts/reclaims it, so
    //    P becomes an ordinary free-list block — the re-issue later is a real
    //    re-use, not a live coexistence.
    let layout_16 = Layout::from_size_align(16, 16).unwrap();
    let small = core.alloc(layout_16);
    assert!(!small.is_null());
    assert_eq!(seg_off(small), PRIM_PAYLOAD_START, "first 16 B carve at P");
    assert_eq!(
        class_at(small),
        Some(small_class),
        "leaf byte at the live small start"
    );
    // SAFETY: `small` is one live allocation of this core, transferred exactly
    // once here; no dealloc runs for it.
    assert!(unsafe { core.dbg_publish_small_sidecar_free(small) });
    assert_eq!(
        core.dbg_drain_sidecar_ingress(),
        1,
        "drain must cut/reclaim the single pending small record"
    );

    // 2. Large start: a scalar carve of the exact 1504 B class from the bump
    //    at P + 512 aligns up to P + 864 (P % 1504 == 640).
    let large = core
        .dbg_r11_scalar_carve_for_test(usize::from(large_class))
        .expect("1504 B scalar carve");
    let large_start = PRIM_PAYLOAD_START + 864;
    assert_eq!(
        seg_off(large),
        large_start,
        "align_up(P+512, 1504) == P+864"
    );
    assert_eq!(
        class_at(large),
        Some(large_class),
        "tile record at the exact 1504 B start"
    );
    // Non-overlap + same-tile invariants, from source arithmetic.
    assert!(
        small.addr() + 16 <= large.addr(),
        "small [P, P+16) must precede the large [P+864, ...) extent"
    );
    assert_eq!(
        small.addr() / 1024,
        large.addr() / 1024,
        "fixture error: the two starts must share tile index addr/1024"
    );
    assert_ne!(
        small.addr() % 1024 / 16,
        large.addr() % 1024 / 16,
        "tile-local granules must differ (0 vs 54)"
    );

    // 3. FOREIGN publish of the LARGE block — pending, NOT drained yet.
    // SAFETY: `large` is one live carve of this core, transferred exactly
    // once here; no dealloc runs for it.
    assert!(unsafe { core.dbg_publish_small_sidecar_free(large) });
    assert_eq!(
        class_at(large),
        Some(large_class),
        "the large record must still read while pending"
    );

    // 4. Owner re-issues a 16-byte block: it must pop the reclaimed P block.
    //    Bounded trial: any non-matching (live) block popped first is set
    //    aside and safely returned to the core afterwards; the reclaimed P
    //    sits on the same finite 16-class free list, so the loop terminates.
    let mut others: Vec<*mut u8> = Vec::new();
    let small_again = loop {
        let p = core.alloc(layout_16);
        assert!(!p.is_null(), "16-class free list must still serve blocks");
        if p == small {
            break p;
        }
        others.push(p);
        assert!(
            others.len() < 64,
            "reclaimed P block never re-issued: free-list ordering changed"
        );
    };
    assert_eq!(seg_off(small_again), PRIM_PAYLOAD_START, "re-issue at P");
    assert_eq!(small_again.addr() / 1024, large.addr() / 1024, "same tile");
    // SAFETY: every trial block is a live 16 B allocation of this core.
    for &p in &others {
        unsafe { core.dealloc(p, layout_16) };
    }
    // The preserved large record and the fresh small leaf byte coexist in one
    // tile (locals 0 vs 54): the small leaf-side issue's
    // `clear_tile_if_this_start(0)` must NOT match the pending large local 54.
    assert_eq!(
        class_at(large),
        Some(large_class),
        "small re-issue must not clear the coexisting PENDING large record (different tile-local)"
    );
    assert_eq!(
        class_at(small_again),
        Some(small_class),
        "fresh leaf byte at the re-issued small start"
    );

    // 5. Publish the re-issued small, then ONE owner drain: both pending bits
    //    (granules 7936 and 7990) share pending word 124, so a single pass
    //    must consume BOTH records — exactly the same-tile / two-pending-
    //    records condition this test exists for. Both blocks are now owned by
    //    the drain; they are NEVER dealloc'd (that would double-free).
    // SAFETY: `small_again` is one live allocation, transferred exactly once.
    assert!(unsafe { core.dbg_publish_small_sidecar_free(small_again) });
    assert_eq!(
        core.dbg_drain_sidecar_ingress(),
        2,
        "one drain must cut both same-word pending records (P and P+864)"
    );
}

/// Forced prepare failure-before-mutation on the production batch carve
/// (`try_carve_batch` → routed `IssueRun::prepare_range` →
/// `ClassLeaves::prepare_range`): existing fault injection
/// (`SmallSidecar::fail_prepare_after_for_test`, the same thread-local
/// countdown the B4-R3 test arms) makes the FIRST leaf promotion refuse, so
/// `prepare_range` returns false and `try_carve_batch` must `Err(())` BEFORE
/// the recommit, bump, live credit, output slot, or class store of anything.
///
/// Documented limitation (counterfactual scope): the tile-mode grouped and
/// per-block preflights are INFALLIBLE BY DESIGN (task #256 §3.4 — geometry
/// validation + one infallible Release store), so there is no resource
/// failure to inject on the tile routes; the failure-before-mutation
/// guarantee for tile records is carried by the prepare_range preflight
/// ordering itself, which this test proves on the leaf class that shares the
/// exact same run machinery (same `try_carve_batch` entry, same
/// prepare-before-mutate contract).
#[test]
fn forced_prepare_failure_rolls_back_before_any_mutation() {
    let mut core = AllocCore::dbg_new_routed_for_test().expect("routed core");
    let cls = exact_class(256);
    let bs = AllocCore::dbg_block_size(usize::from(cls));

    // Live anchor (routed public alloc path) fixes the segment and gives the
    // owner-state probe an address key; its refill leaves the bump at a
    // deterministic point we read back instead of assuming.
    let anchor = core.alloc(Layout::from_size_align(16, 16).unwrap());
    assert!(!anchor.is_null());
    // SAFETY: the caller exclusively owns this routed heap and its live
    // anchor throughout the read (owner_state_for_test # Safety).
    let before =
        unsafe { SmallSidecar::owner_state_for_test(anchor.addr(), usize::from(cls)) }.unwrap();
    let bump_before = before.0;

    // Would-be batch starts: the bump aligned up to the block size (this is
    // exactly `try_carve_batch`'s own alignment computation).
    let seg_base = anchor.addr() & !(SegmentLayout::SEGMENT - 1);
    let aligned = (bump_before + bs - 1) & !(bs - 1);
    let start1 = core::ptr::without_provenance_mut::<u8>(seg_base + aligned);
    let start2 = core::ptr::without_provenance_mut::<u8>(seg_base + aligned + bs);

    SmallSidecar::fail_prepare_after_for_test(1);
    let mut slots: [*mut u8; 2] = [core::ptr::null_mut(); 2];
    let n = core.dbg_carve_batch(usize::from(cls), &mut slots);
    assert_eq!(
        n, 0,
        "the injected prepare failure must reject the whole run"
    );
    assert_eq!(
        SmallSidecar::prepare_failures_remaining_for_test(),
        0,
        "the refusal must come from the injected countdown"
    );
    // Failure BEFORE mutation: bump, live credit and bin head untouched,
    // output slots unwritten, no class code prepared at either would-be
    // start (no leaf promoted, no tile record).
    // SAFETY: exclusive owner, live anchor, as above.
    let after =
        unsafe { SmallSidecar::owner_state_for_test(anchor.addr(), usize::from(cls)) }.unwrap();
    assert_eq!(
        after, before,
        "owner state must be untouched by the failed run"
    );
    assert!(
        slots.iter().all(|p| p.is_null()),
        "output must be unwritten"
    );
    assert_eq!(class_at(start1), None);
    assert_eq!(class_at(start2), None);
    assert!(!SmallSidecar::leaf_prepared_for_test(start1.addr()));

    // Recovery: countdown consumed, the identical retry issues normally.
    let mut retry: [*mut u8; 2] = [core::ptr::null_mut(); 2];
    assert_eq!(core.dbg_carve_batch(usize::from(cls), &mut retry), 2);
    assert_eq!(
        seg_off(retry[0]),
        aligned,
        "retry restarts at the same bump"
    );
    assert_eq!(class_at(retry[0]), Some(cls));
    assert_eq!(class_at(retry[1]), Some(cls));
}
