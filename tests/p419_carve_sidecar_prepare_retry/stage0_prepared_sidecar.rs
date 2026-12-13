//! Task #406 Stage-0 mechanism oracle (`stage0_prepared_sidecar` module),
//! split out of `tests/p419_carve_sidecar_prepare_retry.rs` via a
//! `#[path]`-included nested module so the parent integration test file
//! stays under the 1000-line cap. Task #406 sentinel fix: the re-exec
//! wrapper `#[test]` moved into the parent target file, so the libtest
//! harness name is the plain target-file-qualified
//! `stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place`;
//! this module keeps only the oracle body (`pub(super)` for the parent
//! wrapper to call).
//!
//! Crate-level cfg (`carve-first` + `internals`) is inherited from the
//! parent file's inner attributes; the oracle-specific gates
//! (`lazy-commit-fault-injection`, `bench-internals`, `not(numa-aware)`,
//! `windows`, `not(miri)`) are carried on the items below unchanged.

#[cfg(all(
    feature = "lazy-commit-fault-injection",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
use super::probe;
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
use sefer_alloc_core::alloc_core::size_classes::SizeClasses;
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
use sefer_alloc_core::alloc_core::state_byte::StateByte;
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
use sefer_alloc_core::alloc_core::{AllocCore, CarveFirstOutcome, SegmentLayout};
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
use std::alloc::Layout;

/// Task #406 — Stage-0 MECHANISM oracle: a grow-commit failure after the
/// room check must leave the carve run's PREPARED sidecar leaf state intact
/// (retained, accepted) while NOTHING else moves — no block issued (every
/// class code in the failed range stays absent and every `out` slot stays
/// null), no owner state (bump/live/head) change, no committed-frontier
/// change, no extra grow commit and — under `virgin-zero-skip` — the virgin
/// mask stays 0 — and the SAME-range retry must then succeed in place
/// from the exact pre-failure bump reusing the already-prepared leaves (no
/// extra promotion: the prepared-leaf set over the range is identical
/// before and after the retry).
///
/// PLATFORM / COMMIT-FAILURE LEG: gated `windows`, NOT `numa-aware`, NOT
/// `miri`; the fault hook injects failures ONLY into the lazy backend's
/// `commit_pages` growth path, never the eager `try_recommit` path (so the
/// oracle runs on the genuine lazy-commit leg, R2-19).
///
/// POSITIONING (task #406 review fix — FRESH-LEAF geometry): the earlier
/// revision approached the frontier with 512 B target-class probes, which
/// themselves prepare the leaf-mode sidecar leaves below the frontier — the
/// fault run's prepare then had nothing left to freshly promote, so the
/// test could not prove that a commit miss RETAINS newly promoted backing.
/// The positioning now uses a TILE-mode cursor class (4096 B >= the 1 KiB
/// `TILE_MODE_MIN_BYTES` threshold): tile-mode prepare is an infallible
/// tautology (see `leaf_classes.rs`) and promotes NO leaf state, and the
/// segment bump cursor is SHARED across classes (`SegmentMeta::bump_of`),
/// so single tile carves move the same bump the target class carves from.
/// Each cursor carve is performed only while `frontier - aligned_start >=
/// CURSOR_SIZE` (its end stays at or before the frontier, never a grow);
/// because the committed frontier is grow-chunk aligned and every cursor
/// start is tile-aligned, the loop lands EXACTLY on `bump == frontier`.
/// One more detail: the final cursor tile STARTS at `frontier - 4096`
/// strictly BELOW the frontier, and every earlier cursor/control issue
/// start is also below the frontier, so the target run's 512 B block
/// starts — beginning exactly AT the frontier — contain no prior issue
/// start (the class-code alias check is sound: a tile start only carries
/// its own tile-local record at its own start).
///
/// Class: 512 B leaf-mode target (< the 1 KiB tile-mode threshold, one
/// sidecar leaf = 4096 B = 8 blocks); RUN = 8 so the failing run spans
/// EXACTLY ONE fresh, never-prepared leaf `[frontier, frontier + 4096)`:
/// `prepare_range` must promote that post-frontier leaf BEFORE
/// `commit_pages` fails, which is precisely the retained-backing state the
/// oracle then observes (`leaf_prepared_for_test` flips false → true across
/// the FAILED attempt and stays true through the retry).
#[cfg(all(
    feature = "lazy-commit-fault-injection",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    windows,
    not(miri)
))]
pub(super) fn stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place_child_body() {
    use sefer_alloc::registry::segment_route::{RouteRegistration, SmallSidecar};

    const CLASS_SIZE: usize = 512;
    const CLASS_ALIGN: usize = 16;
    /// Sidecar leaf span: 4096 B == 8 blocks of the target class.
    const LEAF: usize = 4096;
    /// TILE-mode cursor class used ONLY for positioning (task #406 review
    /// fix): 4096 B >= `TILE_MODE_MIN_BYTES` (1024), so its prepare is an
    /// infallible tautology — a cursor carve NEVER promotes leaf-mode state
    /// and can never pre-prepare the fault run's fresh leaf.
    const CURSOR_SIZE: usize = 4096;
    const CURSOR_ALIGN: usize = 8;
    /// Target run: 8 x 512 == 4096 == exactly ONE fresh leaf, capped far
    /// below `u16::BITS` so the run still carries a caller-owned virgin
    /// mask under `virgin-zero-skip`.
    const RUN: usize = 8;

    /// Direct probe that retains the FULL `out` array (the shared `probe`
    /// helper truncates to the served prefix and discards the rest — on a
    /// faulted run every slot must stay null, so the full array is needed)
    /// and, under `virgin-zero-skip`, a caller-owned virgin mask.
    #[allow(unused_mut, unused_variables)]
    fn probe_full(
        core: &mut AllocCore,
        class_idx: usize,
        len: usize,
    ) -> (CarveFirstOutcome, Vec<*mut u8>, u16) {
        let mut out: Vec<*mut u8> = vec![core::ptr::null_mut(); len];
        assert!(
            out.iter().all(|s| s.is_null()),
            "fresh scratch must start null"
        );
        #[cfg(feature = "virgin-zero-skip")]
        let mut mask: u16 = 0;
        #[cfg(not(feature = "virgin-zero-skip"))]
        let mask: u16 = 0;
        // SAFETY: the test's LIVE arm of the attempt's `# Safety` contract:
        // `out` is fresh unwritten scratch, `class_idx` is a valid class
        // index, and every served slot is handed straight to the test as a
        // unique live LIVE-issued block (freed exactly once with the exact
        // class layout).
        let outcome = unsafe {
            core.carve_first_magazine_attempt(
                class_idx,
                &mut out,
                StateByte::LIVE,
                #[cfg(feature = "virgin-zero-skip")]
                Some(&mut mask),
            )
        };
        (outcome, out, mask)
    }

    let class_idx = SizeClasses::class_for(CLASS_SIZE, CLASS_ALIGN).unwrap();
    let cursor_class = SizeClasses::class_for(CURSOR_SIZE, CURSOR_ALIGN).unwrap();
    let block = SizeClasses::block_size(class_idx);
    assert_eq!(block, CLASS_SIZE);
    assert_eq!(SizeClasses::block_size(cursor_class), CURSOR_SIZE);
    // Class-mode sanity: the cursor class is tile-mode (infallible prepare,
    // no leaf promotion), the target class is leaf-mode (fallible, hook
    // visible), and the target run spans exactly one fresh leaf.
    const {
        assert!(CURSOR_SIZE >= 1024, "cursor class must be tile-mode");
        assert!(CLASS_SIZE < 1024, "target class must be leaf-mode");
    }
    assert_eq!(
        RUN * block,
        LEAF,
        "the failing run must span exactly one leaf"
    );

    /// Move the SEGMENT-SHARED bump cursor to exactly the committed
    /// frontier with single tile-mode cursor carves (task #406 review fix).
    /// The bump is shared across classes (`SegmentMeta::bump_of`), and a
    /// tile probe aligns the bump up to its own block size internally, so
    /// the loop tracks `aligned_start = align_up(bump, CURSOR_SIZE)` and
    /// carves only while `frontier - aligned_start >= CURSOR_SIZE` — the
    /// carve's end stays at or before the frontier (positioning itself can
    /// never trigger a grow commit). Because the committed frontier is
    /// grow-chunk aligned (hence tile-aligned) and every cursor start is
    /// tile-aligned, the residual gap at loop exit is provably 0: the bump
    /// sits EXACTLY at the frontier, in tile-mode (leaf-promotion-free)
    /// territory the whole way.
    fn position_bump_at_frontier(
        core: &mut AllocCore,
        anchor: *mut u8,
        cursor_class: usize,
        cursor_blocks: &mut Vec<*mut u8>,
        guard: &mut usize,
    ) -> usize {
        loop {
            let frontier = core.dbg_committed_payload_end_for(anchor).unwrap();
            assert_eq!(
                frontier % CURSOR_SIZE,
                0,
                "the committed frontier must be tile-aligned or the exact-at-frontier geometry is not deterministic"
            );
            // SAFETY: the test exclusively owns the standalone core and its
            // blocks; the read is owner metadata only (shared bump).
            let bump = unsafe { SmallSidecar::owner_state_for_test(anchor.addr(), cursor_class) }
                .expect("segment still routed")
                .0;
            let aligned_start = bump.div_ceil(CURSOR_SIZE) * CURSOR_SIZE;
            assert!(
                aligned_start <= frontier,
                "the bump cursor must never sit past the committed frontier"
            );
            let gap = frontier - aligned_start;
            if gap < CURSOR_SIZE {
                assert_eq!(
                    gap, 0,
                    "a tile-aligned frontier makes any residual gap impossible, got {gap}"
                );
                return frontier;
            }
            let (_, got) = probe(core, cursor_class, 1);
            assert_eq!(got.len(), 1);
            assert_eq!(
                got[0].addr() % SegmentLayout::SEGMENT,
                aligned_start,
                "the tile cursor carve must serve at the aligned start"
            );
            cursor_blocks.push(got[0]);
            *guard += 1;
            assert!(*guard < 400_000, "frontier never approached");
        }
    }

    // Fresh non-primordial segment (task #406 blocker fix): the core must be
    // constructed THROUGH the route-registering test surface
    // (`dbg_new_routed_for_test`, internals-gated) — plain `AllocCore::new()`
    // registers no global route, so every later
    // `SmallSidecar::owner_state_for_test` /
    // `RouteRegistration::class_at_global_address_for_test` global lookup
    // would fail. The primordial segment starts fully committed; past it,
    // lazy segments commit incrementally.
    let mut core =
        AllocCore::dbg_new_routed_for_test().expect("routed standalone primordial reservation");
    let mut pin = core.alloc(Layout::from_size_align(16, 8).unwrap());
    assert!(!pin.is_null());
    let mut guard = 0;
    while core.dbg_committed_payload_end_for(pin).unwrap() == SegmentLayout::SEGMENT {
        let next = core.alloc(Layout::from_size_align(16, 8).unwrap());
        assert!(!next.is_null());
        pin = next;
        guard += 1;
        assert!(guard < 200_000, "never left the primordial segment");
    }

    let mut cursor_blocks: Vec<*mut u8> = Vec::new();

    // POSITION pass 1: bring the shared bump exactly to the FIRST lazy
    // frontier (tile-mode carves only — no leaf state promoted anywhere).
    position_bump_at_frontier(&mut core, pin, cursor_class, &mut cursor_blocks, &mut guard);

    // CONTROL (unarmed): the RUN-block target-class carve starting exactly
    // AT the frontier crosses it, grow-commits and SUCCEEDS — proving (a)
    // the armed fault below is the ONLY reason the fault run fails and (b)
    // the global route directory resolves this standalone core's segments
    // (every later owner/leaf lookup depends on it).
    let (control, out_ctrl, _mask_ctrl) = probe_full(&mut core, class_idx, RUN);
    assert_eq!(control, CarveFirstOutcome::Served(RUN));
    assert!(
        out_ctrl.iter().all(|p| !p.is_null()),
        "the control run must fill every requested output slot"
    );
    let ctrl: Vec<*mut u8> = out_ctrl;
    // The control run committed a new grow chunk and advanced the bump past
    // its own blocks; from here on `pin` tracks the LAST control block so
    // every frontier read and every positioning carve below sees the
    // CURRENT frontier and bump (same segment: the control run fit the
    // segment room, see the guard comment below).
    pin = ctrl[RUN - 1];
    let seg_mask = SegmentLayout::SEGMENT - 1;
    let seg_base = pin.addr() & !seg_mask;
    // Task #406 (segment-geometry guard): a Windows standalone core may
    // route several segments, so EVERY observer read below must target the
    // SAME segment the fault run carves from. `pin` is always the latest
    // carved block in this segment (the positioning carves break exactly AT
    // the committed frontier, never past the segment end), and the control
    // and fault runs fit inside the remaining room (GROW_CHUNK >> RUN *
    // block), so `pin`, the control blocks, the cursor tiles and the
    // fault-run range all share `seg_base`.
    let assert_same_segment = |what: &str, addr: usize| {
        assert_eq!(
            addr & !seg_mask,
            seg_base,
            "{what} must live in the fault-run segment (seg_base {seg_base:#x}), got {addr:#x}"
        );
    };
    for &p in &ctrl {
        assert_same_segment("control block", p.addr());
    }
    // The control run consumed exactly ONE grow commit (its range started
    // at the frontier, so the crossing is proven, not assumed).
    let grows_after_control = core.dbg_grow_commit_count();
    assert!(
        grows_after_control >= 1,
        "the control run must have crossed the frontier and grown"
    );
    // SAFETY: this test exclusively owns the standalone core and every
    // block it carved; the read is owner metadata only.
    let st_ctrl = unsafe { SmallSidecar::owner_state_for_test(pin.addr(), class_idx) }
        .expect("standalone core segments must be resolvable in the global route directory");
    let _ = st_ctrl;

    // POSITION pass 2: bring the shared bump exactly to the NEXT committed
    // frontier so the fault run genuinely requires a grow commit.
    position_bump_at_frontier(&mut core, pin, cursor_class, &mut cursor_blocks, &mut guard);

    // Pre-failure snapshot: owner state (bump, live, head), committed
    // frontier, grow-commit count, and the prepared-leaf set over the
    // range the failing run is about to cover.
    assert_same_segment("fault-run anchor pin", pin.addr());
    let frontier_before = core.dbg_committed_payload_end_for(pin).unwrap();
    let grows_before = core.dbg_grow_commit_count();
    // SAFETY: exclusive ownership as above.
    let st_before = unsafe { SmallSidecar::owner_state_for_test(pin.addr(), class_idx) }
        .expect("segment still routed");
    let (bump_before, _live_before, _head_before) = st_before;
    // The whole point of the tile-cursor positioning (task #406 review
    // fix): the shared bump sits EXACTLY at the committed frontier, so the
    // failing run starts at the frontier in a FRESH, never-prepared leaf.
    assert_eq!(
        bump_before, frontier_before,
        "positioning must leave the shared bump exactly at the committed frontier"
    );
    assert!(
        bump_before + RUN * block <= SegmentLayout::SEGMENT,
        "the fault run must still fit the segment (no capacity miss)"
    );
    let leaf_set = |bump: usize| -> Vec<bool> {
        (0..RUN)
            .map(|k| {
                let addr = seg_base + ((bump + k * block) & !(LEAF - 1));
                SmallSidecar::leaf_prepared_for_test(addr)
            })
            .collect()
    };
    let prepared_before = leaf_set(bump_before);
    assert!(
        prepared_before.iter().all(|p| !*p),
        "every leaf of the fault run's range must be UNPREPARED before the attempt (fresh-leaf geometry), got {prepared_before:?}"
    );
    // Named post-frontier leaf observer (task #406): the run starts exactly
    // at the tile-aligned frontier, so it covers exactly ONE leaf — the
    // never-prepared leaf just past the committed frontier.
    assert_eq!(
        bump_before % LEAF,
        0,
        "the frontier-anchored bump must start a fresh leaf"
    );
    let target_leaf = seg_base + (bump_before & !(LEAF - 1));
    assert_eq!(
        target_leaf,
        seg_base + frontier_before,
        "the target leaf must begin exactly at the committed frontier"
    );
    assert!(
        !SmallSidecar::leaf_prepared_for_test(target_leaf),
        "the post-frontier target leaf must be unprepared before the faulted attempt"
    );

    // Task #406: the ACTUAL class-code observer — before the failing run's
    // prepare, no block in the range it is about to cover may carry a class
    // code. Sound against code/tile aliasing: every earlier issue start
    // (control 512 B blocks and cursor tiles) lies STRICTLY below the
    // frontier, and each start only carries its own record, while the
    // target starts begin exactly AT the frontier.
    let class_codes_before: Vec<Option<u8>> = (0..RUN)
        .map(|k| {
            let addr = seg_base + bump_before + k * block;
            assert_same_segment("fault-run block", addr);
            RouteRegistration::class_at_global_address_for_test(addr)
        })
        .collect();
    assert!(
        class_codes_before.iter().all(|c| c.is_none()),
        "every block of the failed run's range must be class-code absent before the prepare, got {class_codes_before:?}"
    );

    // FAULT: one-shot grow-commit failure. Room existed (the positioning
    // loop + control proved the geometry), so the outcome is a
    // `PreparedCommitMiss` — never `CapacityMiss`, never `ResourceFailure`.
    // Backing/promotion oracle (task #406 strengthening): snapshot the
    // process-lifetime sidecar backing counters immediately before the
    // fault. A leaf promotion shows up as one logical 256-byte request in
    // `system_totals_for_test` (field .0 bytes / call counter .3), and a
    // leaf-slab chunk request in `chunk_totals_for_test`. The pre-fault
    // snapshot bounds what the FAILED attempt's prepare may charge (at most
    // ONE logical 256-byte leaf-promotion request — retained, accepted),
    // and the post-miss snapshot is the baseline the SAME-range retry is
    // then held against: across the commit miss and the retry, NO further
    // backing allocation/promotion happens (the retry reuses the retained
    // prepared leaves; no slab chunk is allocated and none is freed).
    let system_before = SmallSidecar::system_totals_for_test();
    let chunks_before = SmallSidecar::chunk_totals_for_test();
    core.dbg_arm_commit_fail(1);
    let (outcome, out_fault, mask_fault) = probe_full(&mut core, class_idx, RUN);
    assert_eq!(
        outcome,
        CarveFirstOutcome::PreparedCommitMiss,
        "armed grow-commit failure with room present must be a PreparedCommitMiss"
    );
    assert!(
        out_fault.iter().all(|s| s.is_null()),
        "a commit miss must leave every output slot null (nothing issued, nothing written)"
    );
    #[cfg(feature = "virgin-zero-skip")]
    assert_eq!(
        mask_fault, 0,
        "a commit miss must leave the caller's virgin mask at 0"
    );
    #[cfg(not(feature = "virgin-zero-skip"))]
    let _ = mask_fault;

    // Mechanism, part 1 — NOTHING else moved:
    let st_after = unsafe { SmallSidecar::owner_state_for_test(pin.addr(), class_idx) }
        .expect("segment still routed");
    assert_eq!(
        st_after, st_before,
        "the commit miss must not mutate bump, live count or freelist head"
    );
    assert_eq!(
        core.dbg_committed_payload_end_for(pin).unwrap(),
        frontier_before,
        "the commit miss must not move the committed frontier"
    );
    assert_eq!(
        core.dbg_grow_commit_count(),
        grows_before,
        "the failed grow commit must not be counted as a completed grow"
    );

    // Mechanism, part 2 — the PREPARED sidecar leaf state SURVIVES the
    // commit failure (retained, accepted): every leaf the failed run's
    // prepare covered is still prepared, and no additional state above
    // appears anywhere else in the request range; every class code in the
    // range stays absent (nothing was issued).
    let prepared_after_fail = leaf_set(bump_before);
    for (k, prepared) in prepared_after_fail.iter().enumerate() {
        assert!(
            *prepared,
            "leaf {k} of the failed run's range must stay prepared (retained-published-leaf acceptance)"
        );
    }
    // The fresh leaf was promoted by the FAILED attempt's prepare and
    // RETAINED through the commit miss (the exact mechanism under test).
    assert!(
        SmallSidecar::leaf_prepared_for_test(target_leaf),
        "the commit miss must RETAIN the freshly promoted post-frontier leaf"
    );
    for k in 0..RUN {
        assert!(
            RouteRegistration::class_at_global_address_for_test(seg_base + bump_before + k * block)
                .is_none(),
            "class code of fault-run block {k} must stay absent after the commit miss"
        );
    }

    // Backing/promotion oracle, part 1 (task #406 strengthening): across
    // the failed attempt the ONLY admissible backing charge is the ONE
    // retained logical leaf-promotion request (256 bytes) — nothing else
    // was allocated and NOTHING was freed.
    let system_after_miss = SmallSidecar::system_totals_for_test();
    let chunks_after_miss = SmallSidecar::chunk_totals_for_test();
    assert!(
        system_after_miss.0 - system_before.0 <= 256,
        "the failed attempt's retained prepare must charge at most one logical leaf request, got +{} bytes",
        system_after_miss.0 - system_before.0
    );
    assert_eq!(
        system_after_miss.4, system_before.4,
        "the failed attempt must not free any sidecar backing"
    );
    assert_eq!(
        chunks_after_miss.1, chunks_before.1,
        "the failed attempt must not free any leaf-slab chunk"
    );

    // Same-range retry, hook discharged (one-shot): succeeds IN PLACE from
    // the exact pre-failure bump, and the prepared-leaf set is IDENTICAL —
    // no extra promotion (the retry reused the retained prepared leaves).
    let (retry, out_retry, mask_retry) = probe_full(&mut core, class_idx, RUN);
    assert_eq!(retry, CarveFirstOutcome::Served(RUN));
    assert!(
        out_retry.iter().all(|p| !p.is_null()),
        "the retry must fill every requested output slot"
    );
    let got: Vec<*mut u8> = out_retry;
    assert_eq!(
        got[0].addr(),
        seg_base + bump_before,
        "the retry must carve the SAME range from the exact pre-failure bump"
    );
    #[cfg(feature = "virgin-zero-skip")]
    assert_eq!(
        mask_retry,
        ((1u32 << RUN) - 1) as u16,
        "the retry serves {RUN} virgin blocks, so the low {RUN} mask bits must be set"
    );
    #[cfg(not(feature = "virgin-zero-skip"))]
    let _ = mask_retry;
    for k in 0..RUN {
        assert_eq!(
            RouteRegistration::class_at_global_address_for_test(seg_base + bump_before + k * block),
            Some(class_idx as u8),
            "after the retry, fault-run block {k} must carry the issued class code"
        );
    }
    let prepared_after_retry = leaf_set(bump_before);
    assert_eq!(
        prepared_after_retry, prepared_after_fail,
        "the in-place retry must not promote any leaf beyond the retained prepared set"
    );
    let st_retry = unsafe { SmallSidecar::owner_state_for_test(pin.addr(), class_idx) }
        .expect("segment still routed");
    assert_eq!(st_retry.0, bump_before + RUN * block);
    assert_eq!(st_retry.1, st_before.1 + RUN as u32);
    assert_same_segment("retry anchor pin", pin.addr());
    // Backing/promotion oracle, part 2 (task #406 strengthening): across the
    // same-range retry NO backing allocation/promotion happened at all and
    // no slab chunk was allocated or freed — the retained prepared leaf set
    // absorbed the retry entirely in place.
    assert_eq!(
        SmallSidecar::system_totals_for_test(),
        system_after_miss,
        "the same-range retry must not promote any leaf beyond the retained prepared set (no new backing request)"
    );
    assert_eq!(
        SmallSidecar::chunk_totals_for_test(),
        chunks_after_miss,
        "the same-range retry must not allocate or free any leaf-slab chunk"
    );

    // SAFETY: every carved block (control + retry) is a live LIVE-issued
    // block of exactly this layout, freed exactly once.
    let layout = Layout::from_size_align(CLASS_SIZE, CLASS_ALIGN).unwrap();
    for &p in &ctrl {
        unsafe { core.dealloc(p, layout) };
    }
    for &p in &got {
        unsafe { core.dealloc(p, layout) };
    }
    // SAFETY: every tile-mode positioning cursor block is a live LIVE-issued
    // block of exactly the 4096 B cursor layout, freed exactly once (task
    // #406 review fix: track ALL cursor blocks for deallocation).
    let cursor_layout = Layout::from_size_align(CURSOR_SIZE, CURSOR_ALIGN).unwrap();
    for &p in &cursor_blocks {
        unsafe { core.dealloc(p, cursor_layout) };
    }
}

// Task #406 sentinel fix: the re-exec wrapper test moved into the parent
// target file (`tests/p419_carve_sidecar_prepare_retry.rs`) so the libtest
// harness name resolves directly to the target file (no module-qualified
// path in the CI grep); only the oracle body module remains here.
