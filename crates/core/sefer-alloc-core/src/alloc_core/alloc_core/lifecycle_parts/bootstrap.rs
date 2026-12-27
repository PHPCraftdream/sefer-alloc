//! [`primordial`] — the bootstrap routine that hand-carves the first
//! [`SegmentTable`] from the first segment (the `_mi_heap_main` analogue).
//!
//! At `AllocCore::new`, reserve the primordial segment and initialize its
//! header, page map, bin tables, bitmaps, terminal words, and segment table.
//! Route descriptors and foreign-ingress sidecars are independent metadata.
//!
//! ## This file is pure safe composition

use super::super::os::Segment;
use super::super::segment_header::{Layout, SegmentHeader, SegmentKind};
use super::super::segment_table::{self, SegmentTable};

/// The bootstrap outcome: the primordial [`Segment`] (owned) and the
/// [`SegmentTable`] view over the registry carved in its payload. The
/// primordial segment's metadata (header / page map / bin table) is laid down
/// by `primordial()`; `AllocCore::new` reads it back via `SegmentMeta` when it
/// needs to mutate the primordial as a small segment.
pub(crate) struct Primordial {
    pub segment: Segment,
    pub table: SegmentTable,
}

/// Reserve the primordial segment and hand-carve its self-hosted metadata.
///
/// This is the analogue of mimalloc's `_mi_heap_main` init: it establishes the
/// segment that hosts the registry, after which the allocator is self-hosting.
///
/// Returns `None` only if the OS refuses the primordial reservation (OOM at
/// startup — unrecoverable for an allocator, but we propagate rather than
/// abort so a caller may fall back).
#[allow(unsafe_code)] // P2.1 tier-2: SegmentMeta::new via the header facade.
pub(crate) fn primordial() -> Option<Primordial> {
    // 1. Reserve the primordial segment (SEGMENT-aligned, SEGMENT bytes). This
    //    is the ONLY OS allocation primitive on the bootstrap path; everything
    //    else is safe composition over the segment's bytes.
    //
    // R7-B6 (primordial lazy commit): under `primordial-lazy-commit` AND NOT
    // `numa-aware` (Windows; Unix/miri fall back to the eager, fully-committed
    // path inside `aligned_vmem::reserve_aligned_lazy` itself), commit ONLY
    // the metadata + first-chunk prefix — `primordial_meta_end() +
    // LAZY_FIRST_CHUNK` rounded UP to the runtime OS page size (task #1074) —
    // instead of the whole 4 MiB segment. `primordial_meta_end()` is the exact
    // byte offset past every region this function writes below (header, page
    // map, bin table, [bitmaps under miri], terminal metadata, registry array, hash
    // table, free-list array + top, active-kind index) — see `Layout::primordial_meta_end`'s doc
    // and the const-assert in `segment_header.rs` pinning the sum (with
    // page-rounding slack) within SEGMENT. Everything this
    // function writes therefore lands strictly inside the committed prefix by
    // construction — there is no write-before-commit hazard: the whole
    // metadata region is committed BEFORE any of the writes below run, not
    // committed incrementally alongside them. `LAZY_FIRST_CHUNK` beyond
    // `meta_end` additionally covers the FIRST payload carve (the immediate
    // post-bootstrap allocation reuses the primordial as its first small
    // segment, `AllocCore::new_inner`'s `small_cur = primordial_base`), so
    // that allocation does not need a grow-on-carve commit either. Any carve
    // that grows past this initial frontier goes through the SAME
    // `carve_block`/`carve_batch` grow-on-carve path (`alloc_core_small.rs`)
    // that already handles ordinary small segments — that path reads/writes
    // `committed_payload_end` generically over `SegmentKind::Small |
    // SegmentKind::Primordial` (see e.g. `dealloc_small`'s existing
    // Primordial-aware `payload_start` branch), so no new carve-path code is
    // needed here.
    //
    // `numa-aware` exclusion: the primordial reservation itself never goes
    // through `numa::reserve_aligned_on_node` (it predates NUMA awareness —
    // see `AllocCore::new_inner`'s comment), so there is no P2-gate conflict
    // in the same sense `reserve_small_segment` has. This exclusion is kept
    // anyway for two reasons: (1) it matches the lazy-commit feature
    // doc's own blanket statement in `Cargo.toml` ("Under `numa-aware`, the
    // lazy path is disabled ... to preserve NUMA placement"), so the
    // primordial does not silently become the one exception to a documented,
    // crate-wide policy; (2) it keeps `Segment::reserve` (the plain eager
    // path) reachable under `--all-features` (which enables BOTH
    // both lazy-commit features and `numa-aware`) — without this
    // exclusion `Segment::reserve` would have no remaining caller in that
    // configuration once the small-segment AND primordial paths both moved to
    // their NUMA-gated lazy/eager arms, tripping `-D warnings`' dead-code lint.
    //
    // On the eager path (feature-OFF, `small-segment-lazy-commit`-only, or
    // `numa-aware`), `Segment::reserve` is unchanged — byte-identical to
    // pre-R7-B6 behaviour. R12-9 (task #260): the gate below is
    // `primordial-lazy-commit` specifically (not either
    // lazy-commit feature) — this is the ONE call site that decides whether the
    // primordial segment itself is reserved lazily; enabling ONLY
    // `small-segment-lazy-commit` (without `primordial-lazy-commit`) leaves
    // this arm on the eager `Segment::reserve` path.
    #[cfg(all(feature = "primordial-lazy-commit", not(feature = "numa-aware")))]
    let segment = {
        // Task #1074: round UP to the RUNTIME OS page size. The tight sum is a
        // multiple of the compile-time `PAGE` (4 KiB) only, which
        // `aligned_vmem::validate_initial_commit` (commit dd6d027, task #1037)
        // rejects on any host whose real page size exceeds 4 KiB — this was
        // the macOS ARM64 (16 KiB-page) release blocker that made
        // `AllocCore::new()` return `None` (CI run 32083383999, job `test
        // macos (production)`; B4 layout: 651264 % 16384 = 12288 ≠ 0).
        let initial_commit =
            Layout::lazy_initial_commit(Layout::primordial_meta_end(), aligned_vmem::page_size());
        // Uphold `reserve_lazy`'s full documented contract (non-zero, RUNTIME
        // page-size multiple, `<= SEGMENT`) — all three hold by construction
        // (`lazy_initial_commit` rounds to the runtime page size, and the
        // const-assert in `segment_header.rs` bounds the rounded value with
        // slack), but assert them anyway so a future layout change that broke
        // either fails loudly.
        debug_assert!(
            initial_commit != 0
                && initial_commit.is_multiple_of(aligned_vmem::page_size())
                && initial_commit <= super::super::os::SEGMENT
                && initial_commit >= Layout::primordial_active_kind_end()
        );
        Segment::reserve_lazy(initial_commit)?
    };
    #[cfg(not(all(feature = "primordial-lazy-commit", not(feature = "numa-aware"))))]
    let segment = Segment::reserve(super::super::os::SEGMENT)?;
    // P693 (task #693; opt-in via `LargeCacheConfig::primordial_huge_page`,
    // default OFF — `production` is unchanged): the SAME TH-1 advice the
    // ordinary small segments get (`Reservation::advise_huge_pages`, Linux
    // `madvise(MADV_HUGEPAGE)` over the whole usable span; a no-op on other
    // targets), issued right after the reservation and BEFORE
    // the first header write below, so a fresh heap slot's primordial — the
    // only small segment a short thread usually touches — is THP-eligible
    // from the very first touch instead of faulting 4 KiB at a time (P693:
    // 427 minor faults in the alloc phase against mimalloc's 1). Advisory:
    // the kernel may still keep 4 KiB pages. `numa-aware` stays excluded,
    // matching TH-1's small-segment arm; without `alloc-decommit` there is
    // no config path to publish the flag, so the default (off) applies.
    #[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
    if primordial_huge_page() {
        segment.advise_huge_pages();
        #[cfg(feature = "bench-internals")]
        THP_HINTED_PRIMORDIAL.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
    }
    let base = segment.as_ptr();
    let reservation = segment.reservation();
    let reservation_len = segment.reservation_len();

    // 2. Lay down the small-segment header at offset 0 via the node seam. We
    //    write `bump = 0` here and fix it up after computing the metadata end.
    // SAFETY: `base` is a canonical registered root obtained under the allocator's table/route ownership protocol; the caller keeps the mapping live for every use of the returned metadata view (`SegmentMeta::new` # Safety).
    let mut meta = unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) };
    // `base` is the freshly reserved, exclusively owned primordial segment and
    // `&mut meta` views its offset-0 header; `write_header` only writes that
    // header extent before the segment is published.
    meta.write_header(SegmentHeader::small(
        0,
        0,
        reservation.as_ptr(),
        reservation_len,
    ));

    // 3. Initialise the page map and bin table at their fixed offsets. The
    //    `Node::write_*` primitives (called from `init_in_place`) do the raw
    //    writes; this code only computes offsets.
    //
    // R12-11 (task #262): `PageMap` maintenance is diagnostic-only (see its
    // struct doc) — gated behind `page-map-diag` and elided from the
    // default/production bootstrap path.
    #[cfg(feature = "page-map-diag")]
    let pm_off = Layout::page_map_off();
    let bt_off = Layout::bin_table_off();
    let reg_off = Layout::primordial_registry_off();
    let meta_end = Layout::primordial_meta_end();
    #[cfg(feature = "page-map-diag")]
    let meta_pages = Layout::primordial_meta_pages();

    // SAFETY (caller-side reasoning, encoded as the `init_in_place` contract):
    // `base + pm_off` is within the freshly-reserved segment (compile-time
    // checked: `Layout::primordial_meta_end() + PAGE <= SEGMENT`), and the
    // segment is exclusively owned (single-threaded bootstrap). Each
    // `init_in_place` call writes only its `FOOTPRINT` bytes via `Node`.
    #[cfg(feature = "page-map-diag")]
    #[allow(unsafe_code)] // R25-1: scoped unsafe block, bootstrap contract.
    // SAFETY: `base + pm_off` is the freshly carved page map of the
    // exclusively-owned bootstrap segment (single-threaded bootstrap; the
    // compile-time layout check above), with `Layout::page_map`'s footprint.
    unsafe {
        super::super::segment_header::PageMap::init_in_place(base_plus(base, pm_off), meta_pages)
    };
    // SAFETY: `base + bt_off` lies within the freshly reserved, exclusively owned (single-threaded bootstrap) segment and spans the full `BinTable` footprint (`BinTable::init_in_place` contract).
    unsafe {
        crate::alloc_core::segment_header::BinTable::init_in_place(
            base_plus(base, bt_off) as *mut u32
        )
    };
    // B4 (в): the former `AllocBitmap`/`MagazineBitmap` inits (PERF-PASS-2,
    // G5/C1, task #50 virgin-skip) are gone with the bitmaps themselves — the
    // per-granule state byte replaced them as the authoritative state record.
    // Same virgin-skip discipline for the state-byte region — the
    // "never issued" encoding IS zero, so fresh OS zero pages need no init.
    #[cfg(miri)]
    #[allow(unsafe_code)] // R25-1 pass 10: scoped unsafe block, bootstrap contract.
    // SAFETY: `base` is the freshly-reserved bootstrap segment (exclusively
    // owned, single-threaded bootstrap; same contract as the `PageMap`
    // `init_in_place` above). Under `miri` the state bytes are initialized
    // immediately after by `init_in_place`; the byte region stays mapped for
    // the segment's lifetime.
    unsafe {
        crate::alloc_core::state_byte::StateByte::new(base).init_in_place()
    };
    // 4. Lay down the registry array at `reg_off`. Slot 0 is the primordial
    //    segment's own base (self-reference). The write goes through `Node`.
    let reg_slots = base_plus(base, reg_off) as *mut *mut u8;
    super::super::node::Node::write_struct::<*mut u8>(reg_slots, base);

    // 4b. OPT-B: Initialise the open-addressing hash table at `hash_off`.
    //     The "empty" sentinel is `null_mut()`, so a freshly-materialised
    //     table must start all-null. Then insert the primordial base
    //     (slot 0's value) so `contains_base` works from the very first
    //     allocation.
    let hash_off = Layout::primordial_hash_off();
    let hash_slots = base_plus(base, hash_off) as *mut *mut u8;
    // Zero-fill each slot to null_mut() (= "empty"). R17-3 (task #320):
    // under `cfg(not(miri))` this explicit zero-fill is SKIPPED. `base` is
    // the PRIMORDIAL segment, reserved a few lines above via
    // `Segment::reserve`/`reserve_lazy` (the ONLY OS allocation primitive on
    // this bootstrap path — see the module doc), never carved or decommitted
    // before this point, so the OS guarantees these pages read zero
    // (`mmap`/`VirtualAlloc`) — exactly the all-`null_mut()` "empty" state
    // the loop would write; re-zeroing is a tautology. This is the SAME
    // virgin-page skip the neighbouring state-byte (former
    // `AllocBitmap`/`MagazineBitmap`) init (PERF-PASS-2, G5/C1, task #50)
    // and the page-map/bin-table init already
    // apply to the OTHER primordial regions. R14-7's `MAX_SEGMENTS`
    // 1024→4096 raise quadrupled this loop's trip count (LLVM lowers it to a
    // `memset` of `HASH_CAPACITY * 8 = 2 * MAX_SEGMENTS * 8` bytes); R16-4
    // (task #314) pinned the resulting flat +61.4K Ir startup regression to
    // this `memset` in `claim_lease_with_config` via `callgrind_annotate` (see
    // `docs/perf/R15_1_MAX_SEGMENTS_DRAIN_SCAN_COST.md` §2.3a). Under `miri`
    // the fallback aperture (`std::alloc::alloc`) is NOT guaranteed zeroed,
    // so miri keeps the explicit zero-fill unconditionally — the identical
    // discipline as the bitmap inits above. Task #247: the loop also covers the
    // own-segment bank that follows the table (its zero state is the empty state).
    #[cfg(miri)]
    for i in 0..segment_table::HASH_CAPACITY
        + segment_table::OWN_BANK_FOOTPRINT / core::mem::size_of::<*mut u8>()
    {
        let slot = super::super::node::Node::offset(
            hash_slots as *mut u8,
            i * core::mem::size_of::<*mut u8>(),
        ) as *mut *mut u8;
        super::super::node::Node::write_struct::<*mut u8>(slot, core::ptr::null_mut());
    }
    // Insert the primordial base into the hash table (mirrors slot 0 write).
    // The hash table starts empty, so we hand-probe: start at hash_index(base),
    // find the first empty slot, and write `base`. Since the table is freshly
    // zeroed, slot hash_index(base) is guaranteed empty.
    {
        let key = base.addr() >> segment_table::SEGMENT_SHIFT;
        let start_idx = (key ^ (key >> 13) ^ (key >> 26)) & (segment_table::HASH_CAPACITY - 1);
        let hash_slot = super::super::node::Node::offset(
            hash_slots as *mut u8,
            start_idx * core::mem::size_of::<*mut u8>(),
        ) as *mut *mut u8;
        super::super::node::Node::write_struct::<*mut u8>(
            hash_slot,
            core::ptr::without_provenance_mut(base.addr() | 1),
        );
    }

    // Task #247: the primordial base is entered in the own-segment bank that follows the
    // hash table; its slot is the same direct-mapped function of the base as in `SegmentTable`.
    #[cfg(not(feature = "free-lane-own-bank"))]
    {
        let slot =
            (base.addr() >> segment_table::SEGMENT_SHIFT) & (segment_table::OWN_BANK_SIZE - 1);
        let bank = base_plus(base, Layout::primordial_bank_off());
        let entry =
            super::super::node::Node::offset(bank, slot * core::mem::size_of::<(usize, *mut u8)>())
                as *mut (usize, *mut u8);
        super::super::node::Node::write_struct::<(usize, *mut u8)>(entry, (!base.addr(), base));
    }
    // A segment crate built with the compact bank needs the compact write below.
    #[cfg(not(feature = "free-lane-own-bank"))]
    const _: () = assert!(
        segment_table::OWN_BANK_FOOTPRINT
            == segment_table::OWN_BANK_SIZE * core::mem::size_of::<(usize, *mut u8)>()
    );
    // `free-lane-own-bank`: the compact slot holds the biased first payload address.
    #[cfg(feature = "free-lane-own-bank")]
    {
        let slot =
            (base.addr() >> segment_table::SEGMENT_SHIFT) & (segment_table::OWN_BANK_SIZE - 1);
        let bank = base_plus(base, Layout::primordial_bank_off());
        let entry = super::super::node::Node::offset(bank, slot * core::mem::size_of::<*mut u8>())
            as *mut *mut u8;
        super::super::node::Node::write_struct::<*mut u8>(
            entry,
            base.wrapping_add(Layout::primordial_meta_end() + segment_table::OWN_BANK_BIAS),
        );
    }

    // 4c. Task #135 (Part 1): initialise the free-list index-stack (recycled
    //     slot indices) and its top-of-stack counter. The stack starts EMPTY
    //     (top = 0) — slot 0 (primordial) is live and never recyclable, and
    //     no other slot has been registered yet, so there is nothing to
    //     recycle. Only entries `[0, top)` are ever read, so with `top = 0`
    //     (written unconditionally below) NONE are read at bootstrap; each
    //     entry is first WRITTEN by a real recycle push before it is ever
    //     read, so the index array's initial contents are observationally
    //     irrelevant — the zero-fill below is purely defensive.
    let free_list_off = Layout::primordial_free_list_off();
    let free_top_off = Layout::primordial_free_top_off();
    let free_list_slots = base_plus(base, free_list_off) as *mut u32;
    // R17-3 (task #320): the defensive zero-fill is SKIPPED under
    // `cfg(not(miri))` by the same reasoning as the hash-table loop
    // immediately above and the neighbouring bitmap inits: `base` is the
    // PRIMORDIAL segment's fresh OS-zeroed pages, and (specific to this
    // loop) `top = 0` means no entry is read before its first real write
    // anyway. The skip recovers this loop's half of the +61.4K Ir startup
    // regression R16-4 (task #314) attributed to it (`FREE_LIST_CAPACITY * 4
    // = MAX_SEGMENTS * 4` bytes, LLVM-lowered to a `memset` — see
    // `docs/perf/R15_1_MAX_SEGMENTS_DRAIN_SCAN_COST.md` §2.3a). Under `miri`
    // the fallback aperture (`std::alloc::alloc`) is NOT guaranteed zeroed,
    // so miri keeps the explicit zero-fill unconditionally.
    #[cfg(miri)]
    for i in 0..segment_table::FREE_LIST_CAPACITY {
        let slot = super::super::node::Node::offset(
            free_list_slots as *mut u8,
            i * core::mem::size_of::<u32>(),
        ) as *mut u32;
        super::super::node::Node::write_u32(slot, 0);
    }
    // `top = 0` is the stack's REAL structural initial state (empty), NOT a
    // zero-fill — it is written unconditionally, independent of the
    // cfg(miri)-gated array fill above.
    let free_top_ptr = base_plus(base, free_top_off) as *mut u32;
    super::super::node::Node::write_u32(free_top_ptr, 0);
    let active_kind_ptr = base_plus(base, Layout::primordial_active_kind_off())
        as *mut segment_table::ActiveKindIndex;
    // SAFETY: forwarded owner-exclusive live-segment/table contract (P2.1 facade).
    #[allow(unsafe_code)]
    unsafe {
        segment_table::ActiveKindIndex::init_in_place(active_kind_ptr)
    };

    // 5. Fix up the header: kind = Primordial, bump = meta_end (where payload
    //    carving begins). Mark the page map / bin table / registry pages Meta
    //    in the page map we just wrote.
    let mut hdr = meta.header();
    hdr.kind = SegmentKind::Primordial as u8;
    hdr.bump = meta_end;
    meta.write_header(hdr);
    // SAFETY: the fresh Primordial mapping has aligned, exclusively writable
    // terminal storage with no loans or readers; it has not been published.
    unsafe { meta.init_small_terminal() };

    // B1 (R7 Workstream B) / R7-B6 (primordial lazy commit): stamp the
    // committed-payload frontier, mirroring `reserve_small_segment`'s
    // identical 3-way stamping for ordinary small segments (R8-5, task #218)
    // — this MUST match step 1's reservation gate exactly, since it stamps
    // what step 1 actually committed.
    //
    //   1. `numa-aware` (any platform): `SEGMENT`. The primordial reservation
    //      uses the plain eager `Segment::reserve`, and NUMA reservations
    //      stay fully eager (P2 gate).
    //
    //   2. `primordial-lazy-commit` AND NOT `numa-aware` AND real Windows
    //      (not miri): the page-rounded `meta_end + LAZY_FIRST_CHUNK`
    //      (task #1074 — exactly what `Segment::reserve_lazy` committed; on
    //      the 4 KiB pages every real Windows host has, identical to the
    //      tight sum). `Segment::reserve_lazy`
    //      did a REAL partial commit via the Windows 2-phase
    //      `VirtualAlloc(MEM_RESERVE)` + `VirtualAlloc(MEM_COMMIT)` prefix,
    //      and the frontier accurately reflects it.
    //
    //   3. `primordial-lazy-commit` AND NOT `numa-aware` AND Unix/miri:
    //      `SEGMENT`. `reserve_aligned_lazy` internally ignores
    //      `initial_commit` and `mmap`s / `alloc`s the WHOLE segment up front
    //      (Unix has no separate reserve/commit distinction; miri models no
    //      RSS). Pre-R8-5 the frontier was understated at `meta_end +
    //      LAZY_FIRST_CHUNK` here too — sound but pointless, since B2's
    //      grow-on-carve then ran a `commit_pages` (a correctness no-op on
    //      these platforms) on every carve past the artificial frontier. R8-5
    //      stamps `SEGMENT` immediately, matching the OS-level reality and
    //      restoring the feature's zero-cost-when-unneeded property on
    //      Unix/miri.
    //
    // The genuine Windows-lazy case (2) still goes through B2's grow-on-carve
    // path on later carves past the frontier; this primordial stamp only
    // changes the frontier's STARTING value on Unix/miri, not the grow-on-
    // carve mechanism.
    //
    // R12-9 (task #260): the OUTER gate here is the SHARED `any(...)`
    // condition, not `primordial-lazy-commit` alone — mirroring the
    // identical fix in `reserve_small_segment` (`alloc_core_small.rs`).
    // `committed_payload_end` defaults to `0` at construction; whenever
    // EITHER split sub-feature is on, the shared B2 grow-on-carve check in
    // `carve_block`/`carve_batch` compiles in and reads this field on every
    // carve INTO THE PRIMORDIAL SEGMENT TOO (the primordial is carved via
    // the exact same `carve_block`/`carve_batch` path once bootstrap hands
    // it to `AllocCore::new_inner` as the first `small_cur` — see this
    // function's module doc). If `small-segment-lazy-commit` is on but
    // `primordial-lazy-commit` is off, this stamp must still fire (with the
    // EAGER `SEGMENT` value, since step 1's reservation gate above took the
    // eager `Segment::reserve` arm) — otherwise the unstamped `0` looks like
    // "nothing committed yet" and triggers a spurious grow-on-carve commit
    // on the primordial's very first carve.
    #[cfg(any(
        feature = "primordial-lazy-commit",
        feature = "small-segment-lazy-commit"
    ))]
    {
        #[cfg(all(feature = "primordial-lazy-commit", feature = "numa-aware"))]
        meta.set_committed_payload_end(super::super::os::SEGMENT);
        #[cfg(all(
            feature = "primordial-lazy-commit",
            not(feature = "numa-aware"),
            any(windows, all(target_os = "linux", aligned_vmem_strict_commit)),
            not(miri)
        ))]
        meta.set_committed_payload_end(Layout::lazy_initial_commit(
            meta_end,
            aligned_vmem::page_size(),
        ));
        #[cfg(all(
            feature = "primordial-lazy-commit",
            not(feature = "numa-aware"),
            any(
                not(any(windows, all(target_os = "linux", aligned_vmem_strict_commit))),
                miri
            )
        ))]
        meta.set_committed_payload_end(super::super::os::SEGMENT);
        // `primordial-lazy-commit` OFF (only `small-segment-lazy-commit` is
        // on): the primordial was reserved EAGERLY (step 1's `else` arm), so
        // the frontier must be stamped `SEGMENT` unconditionally.
        #[cfg(not(feature = "primordial-lazy-commit"))]
        meta.set_committed_payload_end(super::super::os::SEGMENT);
    }

    // R12-10 (task #261, `virgin-zero-skip`): stamp the payload-virgin bit.
    // The primordial segment is reserved via `Segment::reserve`/
    // `reserve_lazy` at step 1 above — a genuinely fresh OS reservation,
    // zero-guaranteed on every real backend, exactly like an ordinary small
    // segment's `reserve_small_segment` stamp (see that function's identical
    // comment). `AllocCore::new_inner` immediately reuses this segment as the
    // first `small_cur` carve target, so `carve_block`/`carve_batch` must see
    // the correct bit before the very first post-bootstrap allocation.
    // Withheld under `cfg!(miri)` for the same reason as every other
    // freshness signal on this path (miri's `System.alloc` fallback does not
    // zero).
    #[cfg(feature = "virgin-zero-skip")]
    meta.set_payload_virgin(cfg!(not(miri)));

    // 6. Construct the SegmentTable view. `from_primordial` is safe (it
    //    performs no memory operation — just wraps the pointer + count); the
    //    contract that slot 0 was written is the bootstrap's invariant.
    // SAFETY: forwarded owner-exclusive live-segment/table contract (P2.1 facade).
    #[allow(unsafe_code)]
    let table = unsafe {
        SegmentTable::from_primordial(
            reg_slots,
            1,
            hash_slots,
            free_list_slots,
            free_top_ptr,
            active_kind_ptr,
        )
    };

    Some(Primordial { segment, table })
}

/// `base + off` as a `*mut u8`, routed through the `node` seam (`add` is
/// unsafe; the seam documents the in-bounds contract). The result is
/// dereferenced later only by code that has proven `off` is within the segment
/// bounds.
fn base_plus(base: *mut u8, off: usize) -> *mut u8 {
    super::super::node::Node::offset(base, off)
}

/// P693 (task #693): process-wide opt-in flag (default OFF) advising the
/// PRIMORDIAL small segment at bootstrap, exactly like TH-1 advises the
/// ordinary small segments. The primordial is not an ordinary reservation,
/// so TH-1's process-wide reservation counter never reaches it; this flag
/// closes that gap for a measured short-thread deployment. Published by the
/// first config BEFORE the first primordial reservation, so the first
/// materialisation honours it (`AllocCore::new_with_config_and_owner`).
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
static PRIMORDIAL_THP: core::sync::atomic::AtomicU8 =
    core::sync::atomic::AtomicU8::new(PRIMORDIAL_THP_UNSET);

/// Nothing published yet: distinct from "off", so a first config that leaves
/// the knob off still wins.
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
const PRIMORDIAL_THP_UNSET: u8 = u8::MAX;

/// Publish the primordial THP flag; the first call wins and a later
/// different value is ignored. Returns `false` for an ignored value
/// (the caller counts a process-config conflict, like
/// `publish_huge_page_after`).
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub(crate) fn publish_primordial_huge_page(on: bool) -> bool {
    match PRIMORDIAL_THP.compare_exchange(
        PRIMORDIAL_THP_UNSET,
        u8::from(on),
        core::sync::atomic::Ordering::Relaxed,
        core::sync::atomic::Ordering::Relaxed,
    ) {
        Ok(_) => true,
        Err(current) => current == u8::from(on),
    }
}

/// The flag in force (default `false`): read at bootstrap before the first
/// header write of a fresh primordial segment.
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
#[inline]
pub(crate) fn primordial_huge_page() -> bool {
    PRIMORDIAL_THP.load(core::sync::atomic::Ordering::Relaxed) == 1
}

/// P693 measurement readback: the process-wide primordial THP flag in
/// force, read from the allocator. `true` only once a config with
/// `LargeCacheConfig::primordial_huge_page(true)` won (or agreed with)
/// the first-wins publication and at least one heap has been
/// materialised (the first config publishes BEFORE its primordial
/// reservation, so the first materialisation is enough). This reads the
/// SAME static the bootstrap advice reads (`primordial_huge_page`), so
/// a `true` here means the advice path the P693B harness times is in
/// force. ATTEMPT oracle: the kernel may still refuse the hint; it says
/// nothing about THP acceptance or residency. A plain Relaxed atomic
/// load: no allocation, no locking, no raw-pointer metadata access.
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
impl super::AllocCore {
    #[must_use]
    pub fn primordial_thp_published() -> bool {
        primordial_huge_page()
    }
}

/// Fallback: the flag (and the whole mechanism) do not exist without
/// `alloc-decommit` or under `numa-aware` — it is never in force, so the
/// readback stays `false` instead of disappearing from the API.
#[cfg(any(not(feature = "alloc-decommit"), feature = "numa-aware"))]
impl super::AllocCore {
    /// Always `false`: the mechanism is compiled out of this build.
    #[must_use]
    pub fn primordial_thp_published() -> bool {
        false
    }
}

/// P693 (bench-internals): primordial segments the huge-page hint was issued
/// for. Counts ADVICE ATTEMPTS at bootstrap, not kernel acceptance or
/// residency — the same attempt semantics as `THP_HINTED_SMALL_SEGMENTS`,
/// kept a separate counter so the TH-1 threshold tests
/// (`huge_page_after_threshold` et al.) keep their exact
/// `hinted == reserved - (after - 1)` oracle over ORDINARY segments.
#[cfg(all(
    feature = "bench-internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
pub(crate) static THP_HINTED_PRIMORDIAL: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);
