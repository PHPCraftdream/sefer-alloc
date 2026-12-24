#![cfg(all(
    feature = "production",
    feature = "internals",
    feature = "bench-internals"
))]

//! Ph3a batch-input witnesses: `try_drain_freelist_batch` and
//! `try_carve_batch` run EVERY fallible prepare before the first mutation, so
//! a prepare refusal returns `Err` (the `0` the `carve_batch`/
//! `drain_freelist_batch` wrappers surface) with the output buffer, the
//! freelist head, the bitmap, the live credits and the bump cursor all
//! untouched — while a successful batch commits exactly `k` blocks, `k` being
//! the chain/room length, never the caller's slice length.

use core::alloc::Layout;
use sefer_alloc::registry::heap_registry::HeapRegistry;
use sefer_alloc::registry::segment_route::RouteRegistration;
use sefer_alloc::registry::segment_route::SmallSidecar;
use sefer_alloc::{AllocCore, SegmentLayout};

const CLASS0: usize = 16;
const CLASS1: usize = 32;
const FREE_BLOCKS: usize = 100;
const OUT_LEN: usize = 260;
const SMALL_OUT: usize = 8;
const LEAF: usize = 4096;
const FREE_LIST_NULL: u32 = u32::MAX;

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 16).unwrap()
}

fn release(core: &mut AllocCore, ptr: *mut u8, size: usize) {
    // SAFETY: each caller passes one still-owned allocation and its exact layout.
    unsafe { core.dealloc(ptr, layout(size)) };
}

/// Drain a freelist that is SHORTER than the output slice: the chain (not the
/// slice) bounds the batch, and every committed step stays consistent.
fn batch_drain_shorter_chain_commits_exactly_the_chain_length() {
    let mut core = AllocCore::dbg_new_routed_for_test().unwrap();
    let anchor = core.dbg_r11_scalar_carve_for_test(0).unwrap();
    // Position the first freed block near a leaf edge so the freed subset
    // crosses a leaf while all other carved allocations remain live.
    let mut probes = Vec::new();
    while {
        let bump = core.dbg_r11_issue_state_for_test(0).unwrap().0;
        (bump % LEAF + (FREE_BLOCKS - 1) * CLASS0) / LEAF == 0
    } {
        probes.push(core.dbg_r11_scalar_carve_for_test(0).unwrap());
    }
    // A chain longer than `FREE_BLOCKS` so the freelist really is the bound.
    let mut blocks = [core::ptr::null_mut(); OUT_LEN];
    assert_eq!(core.dbg_carve_batch(0, &mut blocks), OUT_LEN);
    // The FREED subset is the first FREE_BLOCKS in push/free order; that subset, not all carved blocks, must span leaves.
    let first_leaf = blocks[0].addr() / LEAF;
    assert!(
        blocks[..FREE_BLOCKS]
            .iter()
            .any(|ptr| ptr.addr() / LEAF != first_leaf),
        "the freed chain must span more than one leaf"
    );
    // Free exactly the first FREE_BLOCKS; the rest stay live and allocated.
    for ptr in &blocks[..FREE_BLOCKS] {
        release(&mut core, *ptr, CLASS0);
    }
    let state = core.dbg_r11_issue_state_for_test(0).unwrap();
    let directory = core.dbg_directory_get_bit(0, 0);
    let system = SmallSidecar::system_totals_for_test();

    let mut out = [anchor; OUT_LEN];
    // SAFETY: `anchor` is a live allocation of this exclusively owned core.
    let k = unsafe { core.dbg_drain_freelist_batch(anchor, 0, &mut out) };

    assert_eq!(k, FREE_BLOCKS, "a partial drain commits the chain length");
    assert_eq!(
        core.dbg_r11_issue_state_for_test(0).unwrap().0,
        state.0,
        "drain never moves the bump cursor",
    );
    assert_eq!(
        core.dbg_live_count_for(anchor),
        Some(state.1 + k as u32),
        "live credits grow by exactly k, not by out.len()",
    );
    assert_eq!(
        core.dbg_freelist_head_for(anchor, 0),
        FREE_LIST_NULL,
        "the exhausted chain must end at FREE_LIST_NULL",
    );
    // Every issued block ends bitmap-allocated, and no never-freed block was
    // ever free in the first place.
    for ptr in &blocks[..FREE_BLOCKS] {
        assert!(!core.dbg_is_free_for(*ptr));
    }
    for ptr in &blocks[FREE_BLOCKS..] {
        assert!(!core.dbg_is_free_for(*ptr));
    }
    // The single non-empty -> empty transition is the only directory change.
    match (directory, core.dbg_directory_get_bit(0, 0)) {
        (None, after) => assert_eq!(after, None),
        (Some(true), after) => assert_eq!(after, Some(false)),
        (Some(false), after) => assert_eq!(after, Some(false)),
    }
    assert_eq!(
        SmallSidecar::system_totals_for_test().0 - system.0,
        0,
        "a drain of already-prepared blocks allocates no sidecar storage",
    );

    for ptr in &out[..k] {
        release(&mut core, *ptr, CLASS0);
    }
    for ptr in &blocks[FREE_BLOCKS..] {
        release(&mut core, *ptr, CLASS0);
    }
    for ptr in probes {
        release(&mut core, ptr, CLASS0);
    }
    release(&mut core, anchor, CLASS0);
}

#[cfg(not(feature = "class-run-records"))]
/// Carve into a slice longer than the segment's remaining room: the batch
/// commits `room` blocks and stops, never overrunning the segment end.
fn batch_carve_short_room_commits_exactly_the_room() {
    let mut core = AllocCore::dbg_new_routed_for_test().unwrap();
    let anchor = core.dbg_r11_scalar_carve_for_test(0).unwrap();
    let mut fills: Vec<*mut u8> = Vec::new();
    loop {
        let (bump, ..) = core.dbg_r11_issue_state_for_test(1).unwrap();
        let aligned = (bump + CLASS1 - 1) & !(CLASS1 - 1);
        let room = (SegmentLayout::SEGMENT - aligned) / CLASS1;
        assert!(room > 0, "the fill loop must stop before the segment ends");
        if room < OUT_LEN {
            break;
        }
        let mut fill = vec![core::ptr::null_mut(); OUT_LEN];
        let carved = core.dbg_carve_batch(1, &mut fill);
        assert!(carved > 0);
        fills.extend_from_slice(&fill[..carved]);
    }
    // The batch under test must start inside an already-promoted leaf: a
    // fresh-leaf first issue legitimately spills sidecar storage, and this
    // test bounds the batch by the segment's room, not by sidecar promotion.
    // Probes stay live so the batch remains a pure bump carve.
    let mut probes: Vec<*mut u8> = Vec::new();
    while core
        .dbg_r11_issue_state_for_test(1)
        .unwrap()
        .0
        .is_multiple_of(LEAF)
    {
        probes.push(core.dbg_r11_scalar_carve_for_test(1).unwrap());
    }
    let state = core.dbg_r11_issue_state_for_test(1).unwrap();
    let aligned = (state.0 + CLASS1 - 1) & !(CLASS1 - 1);
    let room = (SegmentLayout::SEGMENT - aligned) / CLASS1;
    let system = SmallSidecar::system_totals_for_test();
    let table_before = core.dbg_table_count();

    let mut out = [anchor; OUT_LEN];
    let n = core.dbg_carve_batch(1, &mut out);

    assert_eq!(n, room, "a partial carve commits the segment's room");
    assert!(n > 0 && n < OUT_LEN, "the fixture must really be partial");
    assert_eq!(
        core.dbg_r11_issue_state_for_test(1).unwrap().0,
        aligned + n * CLASS1,
        "the bump advances by exactly n blocks",
    );
    assert_eq!(
        core.dbg_live_count_for(anchor),
        Some(state.1 + n as u32),
        "live credits grow by exactly n",
    );
    for ptr in &out[..n] {
        assert!(!ptr.is_null());
        assert!(!core.dbg_is_free_for(*ptr), "carved blocks stay allocated");
    }
    for slot in &out[n..] {
        assert_eq!(*slot, anchor, "untouched output slots keep their pattern");
    }
    assert_eq!(
        core.dbg_table_count(),
        table_before,
        "a carve needs no new segment",
    );
    // The start leaf is already material; each further leaf the batch's block
    // starts enter spills one 256-byte class leaf (256 one-byte codes).
    let fresh_leaves = (aligned + (n - 1) * CLASS1) / LEAF - aligned / LEAF;
    assert_eq!(
        SmallSidecar::system_totals_for_test().0 - system.0,
        fresh_leaves * 256,
        "only leaves first entered by the batch spill sidecar storage",
    );

    for ptr in &out[..n] {
        release(&mut core, *ptr, CLASS1);
    }
    for &ptr in fills.iter().chain(probes.iter()) {
        release(&mut core, ptr, CLASS1);
    }
    release(&mut core, anchor, CLASS0);
}

/// A prepare refusal inside the carve producer returns `Err` (surfaced as `0`)
/// with the output buffer still holding the caller's pattern, then a retry
/// after the one-shot disarm commits a full batch. G1-K1: the drain producer
/// consults no prepare (its blocks keep the class code of their first issue),
/// so an armed refusal survives a whole drain and lands on the next carve.
fn batch_prepare_refusal_rolls_back_state_and_leaves_the_output_pattern() {
    // (a) drain producer over a non-empty chain: the refusal is not consumed.
    {
        let mut core = AllocCore::dbg_new_routed_for_test().unwrap();
        let anchor = core.dbg_r11_scalar_carve_for_test(0).unwrap();
        let mut blocks = [core::ptr::null_mut(); SMALL_OUT];
        assert_eq!(core.dbg_carve_batch(0, &mut blocks), SMALL_OUT);
        for ptr in blocks {
            release(&mut core, ptr, CLASS0);
        }
        let state = core.dbg_r11_issue_state_for_test(0).unwrap();
        let system = SmallSidecar::system_totals_for_test();
        let table_before = core.dbg_table_count();

        SmallSidecar::fail_prepare_after_for_test(1);
        let mut out = [anchor; SMALL_OUT];
        // SAFETY: `anchor` is a live allocation of this exclusively owned core.
        let k = unsafe { core.dbg_drain_freelist_batch(anchor, 0, &mut out) };
        assert_eq!(k, SMALL_OUT, "drain ignores an armed prepare refusal");
        assert_eq!(
            core.dbg_live_count_for(anchor),
            Some(state.1 + k as u32),
            "live credits grow by exactly the drained batch size",
        );
        assert_eq!(SmallSidecar::system_totals_for_test(), system);
        assert_eq!(core.dbg_table_count(), table_before);

        // The refusal is still armed: the next carve's first prepare takes it.
        let mut carved = [anchor; SMALL_OUT];
        assert_eq!(
            core.dbg_carve_batch(0, &mut carved),
            0,
            "the drain must not have consumed the armed refusal",
        );
        assert_eq!(carved, [anchor; SMALL_OUT], "the pattern must survive");
        SmallSidecar::fail_prepare_after_for_test(0);

        for ptr in &out[..k] {
            release(&mut core, *ptr, CLASS0);
        }
        release(&mut core, anchor, CLASS0);
    }
    // (b) carve producer from the bump cursor.
    {
        let mut core = AllocCore::dbg_new_routed_for_test().unwrap();
        let anchor = core.dbg_r11_scalar_carve_for_test(0).unwrap();
        let state = core.dbg_r11_issue_state_for_test(1).unwrap();
        let system = SmallSidecar::system_totals_for_test();
        let table_before = core.dbg_table_count();

        SmallSidecar::fail_prepare_after_for_test(1);
        let mut out = [anchor; SMALL_OUT];
        let n = core.dbg_carve_batch(1, &mut out);

        assert_eq!(n, 0, "an uncommitted prepare must carve nothing");
        assert_eq!(out, [anchor; SMALL_OUT], "the pattern must survive");
        assert_eq!(core.dbg_r11_issue_state_for_test(1), Some(state));
        assert_eq!(SmallSidecar::system_totals_for_test(), system);
        assert_eq!(core.dbg_table_count(), table_before);

        let mut retry = [anchor; SMALL_OUT];
        let k = core.dbg_carve_batch(1, &mut retry);
        assert_eq!(k, SMALL_OUT, "the retry carves the full batch");
        assert_eq!(
            core.dbg_live_count_for(anchor),
            Some(state.1 + k as u32),
            "live credits grow by exactly the committed batch size",
        );
        for ptr in &retry[..k] {
            release(&mut core, *ptr, CLASS1);
        }
        release(&mut core, anchor, CLASS0);
    }
}

fn batch_addresses_and_classes_match_scalar_carves() {
    const N: usize = 800;
    let mut batch_core = AllocCore::dbg_new_routed_for_test().unwrap();
    let mut scalar_core = AllocCore::dbg_new_routed_for_test().unwrap();
    let batch_anchor = batch_core.dbg_r11_scalar_carve_for_test(0).unwrap();
    let scalar_anchor = scalar_core.dbg_r11_scalar_carve_for_test(0).unwrap();
    let before = batch_core.dbg_r11_issue_state_for_test(0).unwrap();
    let mut batch = vec![batch_anchor; N];
    assert_eq!(batch_core.dbg_carve_batch(0, &mut batch), N);
    let scalar: Vec<_> = (0..N)
        .map(|_| scalar_core.dbg_r11_scalar_carve_for_test(0).unwrap())
        .collect();
    let segment_mask = SegmentLayout::SEGMENT - 1;
    assert_eq!(
        batch
            .iter()
            .map(|p| p.addr() & segment_mask)
            .collect::<Vec<_>>(),
        scalar
            .iter()
            .map(|p| p.addr() & segment_mask)
            .collect::<Vec<_>>(),
    );
    assert!(batch
        .iter()
        .any(|p| p.addr() / LEAF != batch[0].addr() / LEAF));
    for ptr in &batch {
        assert_eq!(
            RouteRegistration::class_at_global_address_for_test(ptr.addr()),
            Some(0)
        );
    }
    assert_eq!(
        batch_core.dbg_r11_issue_state_for_test(0),
        Some((
            before.0 + N * CLASS0,
            before.1 + N as u32,
            before.2,
            before.3
        )),
        "frontier is unchanged absent lazy commit",
    );
    for ptr in batch {
        release(&mut batch_core, ptr, CLASS0);
    }
    for ptr in scalar {
        release(&mut scalar_core, ptr, CLASS0);
    }
    release(&mut batch_core, batch_anchor, CLASS0);
    release(&mut scalar_core, scalar_anchor, CLASS0);
}

fn prepare_countdown_is_consumed_per_block_ordinal() {
    const N: usize = 520;
    let mut core = AllocCore::dbg_new_routed_for_test().unwrap();
    let anchor = core.dbg_r11_scalar_carve_for_test(0).unwrap();
    let mut out = vec![anchor; N];
    SmallSidecar::fail_prepare_after_for_test(N + 17);
    assert_eq!(core.dbg_carve_batch(0, &mut out), N);
    assert_eq!(SmallSidecar::prepare_failures_remaining_for_test(), 17);
    let state = core.dbg_r11_issue_state_for_test(0).unwrap();
    SmallSidecar::fail_prepare_after_for_test(300);
    let mut refused = vec![anchor; N];
    assert_eq!(core.dbg_carve_batch(0, &mut refused), 0);
    assert!(refused.iter().all(|ptr| *ptr == anchor));
    assert_eq!(core.dbg_r11_issue_state_for_test(0), Some(state));
    assert_eq!(SmallSidecar::prepare_failures_remaining_for_test(), 0);
    SmallSidecar::fail_prepare_after_for_test(0);
    for ptr in out {
        release(&mut core, ptr, CLASS0);
    }
    release(&mut core, anchor, CLASS0);
}

#[cfg(not(feature = "class-run-records"))]
fn later_leaf_spill_failure_keeps_only_prior_promotion() {
    const N: usize = 800;
    let mut core = AllocCore::dbg_new_routed_for_test().unwrap();
    let anchor = core.dbg_r11_scalar_carve_for_test(0).unwrap();
    let state = core.dbg_r11_issue_state_for_test(0).unwrap();
    let system = SmallSidecar::system_totals_for_test();
    let candidate_offsets: Vec<_> = (0..N)
        .map(|i| (anchor.addr() & !(SegmentLayout::SEGMENT - 1)) + (state.0 + i * CLASS0))
        .collect();
    let first_new_leaf = candidate_offsets
        .iter()
        .copied()
        .find(|addr| {
            addr / LEAF != ((anchor.addr() & !(SegmentLayout::SEGMENT - 1)) + state.0) / LEAF
        })
        .expect("batch crosses into a new leaf");
    let failed_leaf = first_new_leaf + LEAF;
    let mut out = vec![anchor; N];
    SmallSidecar::fail_spill_after_for_test(2);
    assert_eq!(core.dbg_carve_batch(0, &mut out), 0);
    assert!(out.iter().all(|ptr| *ptr == anchor));
    assert_eq!(core.dbg_r11_issue_state_for_test(0), Some(state));
    assert_eq!(SmallSidecar::system_totals_for_test().0 - system.0, 256);
    assert!(SmallSidecar::leaf_prepared_for_test(first_new_leaf));
    assert!(!SmallSidecar::leaf_prepared_for_test(failed_leaf));
    for addr in &candidate_offsets {
        assert_eq!(
            RouteRegistration::class_at_global_address_for_test(*addr),
            None
        );
    }
    let after_refusal = SmallSidecar::system_totals_for_test();
    SmallSidecar::fail_spill_after_for_test(0);
    assert_eq!(core.dbg_carve_batch(0, &mut out), N);
    assert_eq!(
        SmallSidecar::system_totals_for_test().0 - after_refusal.0,
        2 * 256,
        "retry promotes only the two leaves still missing"
    );
    assert!(SmallSidecar::leaf_prepared_for_test(first_new_leaf));
    assert!(SmallSidecar::leaf_prepared_for_test(failed_leaf));
    for addr in &candidate_offsets {
        assert_eq!(
            RouteRegistration::class_at_global_address_for_test(*addr),
            Some(0)
        );
    }
    for ptr in out {
        release(&mut core, ptr, CLASS0);
    }
    release(&mut core, anchor, CLASS0);
}

fn fail_prepare_and_spill_simultaneously_prepare_refusal_wins() {
    let mut core = AllocCore::dbg_new_routed_for_test().unwrap();
    let state = core.dbg_r11_issue_state_for_test(0).unwrap();
    let mut out = [core::ptr::null_mut(); SMALL_OUT];
    SmallSidecar::fail_prepare_after_for_test(1);
    SmallSidecar::fail_next_spills_for_test(1);
    assert_eq!(SmallSidecar::prepare_failures_remaining_for_test(), 1);
    assert_eq!(core.dbg_carve_batch(0, &mut out), 0);
    assert_eq!(out, [core::ptr::null_mut(); SMALL_OUT]);
    assert_eq!(core.dbg_r11_issue_state_for_test(0), Some(state));
    assert_eq!(SmallSidecar::prepare_failures_remaining_for_test(), 0);
    assert_eq!(SmallSidecar::spill_failures_remaining_for_test(), 1);
    SmallSidecar::fail_prepare_after_for_test(0);
    SmallSidecar::fail_next_spills_for_test(0);
}

fn stride_skips_intermediate_leafs() {
    const SIZE: usize = 8192;
    const COUNT: usize = 5;
    let mut core = AllocCore::dbg_new_routed_for_test().unwrap();
    let class = SegmentLayout::class_for(SIZE, 16).expect("8192-byte small class");
    let mut out = [core::ptr::null_mut(); COUNT];
    assert_eq!(core.dbg_carve_batch(class, &mut out), COUNT);
    let base = out[0].addr() & !(SegmentLayout::SEGMENT - 1);
    for ptr in out {
        let offset = ptr.addr() - base;
        assert_eq!(
            RouteRegistration::class_at_global_address_for_test(ptr.addr()),
            Some(class as u8)
        );
        assert_eq!(offset % SIZE, 0);
        if offset + 4096 < SegmentLayout::SEGMENT {
            assert_eq!(
                RouteRegistration::class_at_global_address_for_test(base + offset + 4096),
                None,
                "untouched intermediate leaf remains unpublished"
            );
        }
    }
    for ptr in out {
        release(&mut core, ptr, SIZE);
    }
}

fn magazine_allocations_preserve_ascending_class_and_credit_order() {
    const ADDITIONAL: usize = 1700;
    let mut lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("heap lease");
    let core = lease.core();
    let mut pointers = Vec::with_capacity(ADDITIONAL + 1);
    let anchor = core.alloc(layout(CLASS0));
    pointers.push(anchor);
    assert!(!anchor.is_null());
    let (bump_before, live_before, _) =
        unsafe { SmallSidecar::owner_state_for_test(anchor.addr(), 0).expect("owner metadata") };

    for _ in 0..ADDITIONAL {
        pointers.push(core.alloc(layout(CLASS0)));
    }
    assert!(pointers.iter().all(|p| !p.is_null()));
    assert!(pointers
        .windows(2)
        .all(|w| w[1].addr() == w[0].addr() + CLASS0));
    let segment_base = anchor.addr() & !(SegmentLayout::SEGMENT - 1);
    assert!(pointers
        .iter()
        .all(|p| p.addr() & !(SegmentLayout::SEGMENT - 1) == segment_base));
    for ptr in &pointers {
        assert_eq!(
            RouteRegistration::class_at_global_address_for_test(ptr.addr()),
            Some(0)
        );
    }

    let (bump_after, live_after, _) =
        unsafe { SmallSidecar::owner_state_for_test(anchor.addr(), 0).expect("owner metadata") };
    assert!(bump_after > bump_before, "MAG refills must carve blocks");
    assert!(live_after > live_before, "MAG refills must add credits");
    assert_eq!(
        (bump_after - bump_before) / CLASS0,
        (live_after - live_before) as usize,
        "the carved blocks equal the bump and live-credit deltas"
    );

    let known_live = pointers.pop().expect("allocated pointer");
    // SAFETY: `known_live` is a live allocation owned by this heap lease.
    unsafe { core.dealloc(known_live, layout(CLASS0)) };
    assert!(core.dbg_tcache_contains(0, known_live));
    // The compact layout of release builds has no state byte.
    if let Some(state) = core.dbg_state_byte_state_for(known_live) {
        assert_eq!(state, 1);
    }
    let live_before_reuse = unsafe {
        SmallSidecar::owner_state_for_test(anchor.addr(), 0)
            .expect("owner metadata")
            .1
    };
    let tcache_before_reuse = core.dbg_tcache_count(0);
    let reused = core.alloc(layout(CLASS0));
    assert_eq!(reused, known_live, "alloc must return the tcache pointer");
    assert_eq!(core.dbg_tcache_count(0), tcache_before_reuse - 1);
    assert!(!core.dbg_tcache_contains(0, reused));
    assert!(!core.dbg_is_free_for(reused));
    assert_eq!(
        unsafe {
            SmallSidecar::owner_state_for_test(anchor.addr(), 0)
                .expect("owner metadata")
                .1
        },
        live_before_reuse,
        "tcache reuse does not alter owner live credits"
    );
    pointers.push(reused);

    // SAFETY: every pointer is a distinct live allocation owned by this lease.
    for ptr in pointers {
        unsafe { core.dealloc(ptr, layout(CLASS0)) };
    }
    lease.core().dbg_flush_all();
}

// One test by design: `SmallSidecar::system_totals_for_test` is process-wide,
// so the scenarios must run sequentially inside a single test (the same
// pattern `r11_p3_small_sidecar_preflight.rs` uses).
#[test]
fn batch_issue_transactions_commit_only_the_prepared_run() {
    batch_drain_shorter_chain_commits_exactly_the_chain_length();
    #[cfg(not(feature = "class-run-records"))]
    batch_carve_short_room_commits_exactly_the_room();
    batch_prepare_refusal_rolls_back_state_and_leaves_the_output_pattern();
    batch_addresses_and_classes_match_scalar_carves();
    prepare_countdown_is_consumed_per_block_ordinal();
    #[cfg(not(feature = "class-run-records"))]
    later_leaf_spill_failure_keeps_only_prior_promotion();
    fail_prepare_and_spill_simultaneously_prepare_refusal_wins();
    stride_skips_intermediate_leafs();
    magazine_allocations_preserve_ascending_class_and_credit_order();
}
