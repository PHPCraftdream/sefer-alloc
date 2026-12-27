//! Small-segment reservation — `reserve_small_segment` (cursor-publishing
//! wrapper) and `reserve_small_segment_impl` (cursor-free body; mechanical
//! split of the former flat `alloc_core_small.rs`; pure code movement, no
//! behavior changed).

#[cfg(feature = "numa-aware")]
use crate::alloc_core::numa;
// oxx R2-05: needed under `small-segment-lazy-commit` too now — that arm
// calls the accounting seam `Segment::reserve_small_lazy` instead of a raw
// `aligned_vmem::reserve_aligned_lazy(...)`.
#[cfg(not(feature = "numa-aware"))]
use crate::alloc_core::os::Segment;
use crate::alloc_core::os::{self, SEGMENT};
use crate::alloc_core::segment_header::{
    BinTable, Layout as SegLayout, SegmentHeader, SegmentKind, SegmentMeta,
};
#[cfg(not(feature = "numa-aware"))]
use core::sync::atomic::{AtomicU64, Ordering};
// R12-11 (task #262): `PageMap::init_in_place` is diagnostic-only (see its
// doc) and its sole call site in this file is gated behind `page-map-diag`.
#[cfg(feature = "page-map-diag")]
use crate::alloc_core::segment_header::PageMap;

use crate::alloc_core::alloc_core::{base_add, AllocCore};

/// TH-1: small-segment reservations of this process so far.
#[cfg(not(feature = "numa-aware"))]
pub(crate) static SMALL_SEGMENTS_RESERVED: AtomicU64 = AtomicU64::new(0);
/// TH-1 (bench-internals): small segments the huge-page hint was issued for.
#[cfg(all(feature = "bench-internals", not(feature = "numa-aware")))]
pub(crate) static THP_HINTED_SMALL_SEGMENTS: AtomicU64 = AtomicU64::new(0);
/// TH-1: default small-segment count from which a new segment gets the
/// transparent-huge-page hint (the 1st ORDINARY segment: every ordinary
/// small-segment reservation of the process is hinted; the primordial
/// mapping is not an ordinary reservation).
#[cfg(not(feature = "numa-aware"))]
const THP_AFTER_SMALL_SEGMENTS: u64 = 1;
/// "No config published yet": the default applies.
#[cfg(not(feature = "numa-aware"))]
const THP_AFTER_UNSET: u64 = u64::MAX;
/// Process-wide threshold published by the first config (`0` = never hint).
#[cfg(not(feature = "numa-aware"))]
static THP_AFTER: AtomicU64 = AtomicU64::new(THP_AFTER_UNSET);

/// Publish the configured huge-page threshold; the first call wins and a
/// later different value is ignored. Returns `false` for an ignored value.
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub(crate) fn publish_huge_page_after(segments: usize) -> bool {
    match THP_AFTER.compare_exchange(
        THP_AFTER_UNSET,
        segments as u64,
        Ordering::Relaxed,
        Ordering::Relaxed,
    ) {
        Ok(_) => true,
        Err(current) => current == segments as u64,
    }
}

/// The threshold in force: the published one, else the default.
#[cfg(not(feature = "numa-aware"))]
#[inline]
pub(crate) fn huge_page_after() -> u64 {
    match THP_AFTER.load(Ordering::Relaxed) {
        THP_AFTER_UNSET => THP_AFTER_SMALL_SEGMENTS,
        v => v,
    }
}

/// P693 (task #693): process-wide opt-in flag (default OFF) advising the
/// PRIMORDIAL small segment at bootstrap, exactly like TH-1 advises the
/// ordinary small segments. The primordial is not an ordinary reservation,
/// so TH-1's process-wide reservation counter never reaches it; this flag
/// closes that gap for a measured short-thread deployment. Published by the
/// first config BEFORE the first primordial reservation, so the first
/// materialisation honours it (`AllocCore::new_with_config_and_owner`).
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
static PRIMORDIAL_THP: core::sync::atomic::AtomicBool = core::sync::atomic::AtomicBool::new(false);

/// Publish the primordial THP flag; the first call wins and a later
/// different value is ignored. Returns `false` for an ignored value
/// (the caller counts a process-config conflict, like
/// [`publish_huge_page_after`]).
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
pub(crate) fn publish_primordial_huge_page(on: bool) -> bool {
    match PRIMORDIAL_THP.compare_exchange(false, on, Ordering::Relaxed, Ordering::Relaxed) {
        Ok(_) => true,
        Err(current) => current == on,
    }
}

/// The flag in force (default `false`): read at bootstrap before the first
/// header write of a fresh primordial segment.
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
#[inline]
pub(crate) fn primordial_huge_page() -> bool {
    PRIMORDIAL_THP.load(Ordering::Relaxed)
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
pub(crate) static THP_HINTED_PRIMORDIAL: AtomicU64 = AtomicU64::new(0);

// ── end Phase 3 ──────────────────────────────────────────────────────────
/// `windows-64k-pages`: threshold published by the first config.
#[cfg(all(
    feature = "windows-64k-pages",
    not(feature = "numa-aware"),
    not(feature = "small-segment-lazy-commit")
))]
static WIN64K_AFTER: AtomicU64 = AtomicU64::new(u64::MAX);

/// Publish the 64 KiB-page threshold; the first call wins. Returns `false`
/// for an ignored value.
#[cfg(all(
    feature = "alloc-decommit",
    feature = "windows-64k-pages",
    not(feature = "numa-aware"),
    not(feature = "small-segment-lazy-commit")
))]
pub(crate) fn publish_windows_64k_pages_after(segments: usize) -> bool {
    match WIN64K_AFTER.compare_exchange(
        u64::MAX,
        segments as u64,
        Ordering::Relaxed,
        Ordering::Relaxed,
    ) {
        Ok(_) => true,
        Err(current) => current == segments as u64,
    }
}

/// The next ordinary small segment, with 64 KiB pages from the configured
/// reservation of the process on.
#[cfg(all(
    feature = "windows-64k-pages",
    not(feature = "numa-aware"),
    not(feature = "small-segment-lazy-commit")
))]
fn reserve_small_windows() -> Option<Segment> {
    let after = match WIN64K_AFTER.load(Ordering::Relaxed) {
        u64::MAX => {
            sefer_policy::windows_64k_pages::DEFAULT_WINDOWS_64K_PAGES_AFTER_SEGMENTS as u64
        }
        v => v,
    };
    // Read only, the caller counts after the reservation: racing threads may
    // see one count and start a few segments late.
    if after != 0 && SMALL_SEGMENTS_RESERVED.load(Ordering::Relaxed) + 1 >= after {
        Segment::reserve_small_64k_pages()
    } else {
        Segment::reserve(SEGMENT)
    }
}

impl AllocCore {
    /// Reserve a fresh small segment, initialise its metadata, register it,
    /// and set it as the current small segment. Returns its base.
    ///
    /// Thin wrapper around [`reserve_small_segment_impl`](Self::reserve_small_segment_impl)
    /// that additionally publishes the freshly reserved segment as the live
    /// bump-carve cursor (`self.small_cur`). Every PRODUCTION caller
    /// (`alloc_small`, `alloc_small_with_virgin`, `refill_class_bump_impl`)
    /// needs exactly that: the newly reserved segment becomes the carve
    /// target for the retry that follows. See
    /// `reserve_small_segment_impl`'s own doc for why a measurement-only
    /// caller must NOT go through this wrapper.
    #[inline]
    pub(in crate::alloc_core) fn reserve_small_segment(&mut self) -> Option<*mut u8> {
        let base = self.reserve_small_segment_impl()?;
        #[cfg(feature = "alloc-decommit")]
        let old_cur = self.small_cur;
        self.small_cur = base;
        // oxx R2-01: the segment we are replacing as bump-carve cursor may
        // have gone fully empty WHILE it was still current —
        // `dec_live_and_maybe_decommit` unconditionally skips `base ==
        // small_cur`, so such a segment never gets a pool/release decision
        // at the moment it empties. Once it stops being the cursor, that
        // transition is over and it never gets another chance on its own
        // (only reuse via `find_segment_with_free` would raise `live_count`
        // again). Finalize it here, right at the point the cursor moves on,
        // with the same eligibility test `finalize_orphaned_empty_segments`
        // uses, instead of leaving it a permanent orphan outside
        // `pool_segments` and unreachable by trim. `alloc-decommit`-gated:
        // without it there is no `live_count`/pool tracking to reconcile.
        #[cfg(feature = "alloc-decommit")]
        self.finalize_old_cursor_if_orphaned(old_cur);
        Some(base)
    }

    /// R30-1 (task #450): cursor-free half of
    /// [`reserve_small_segment`](Self::reserve_small_segment)'s
    /// body — reserves+registers+initialises a fresh small segment exactly
    /// as `reserve_small_segment` does, but returns WITHOUT publishing it as
    /// `self.small_cur`.
    ///
    /// ## Why this split exists (soundness fix, R30-1)
    ///
    /// `self.small_cur` is the live bump-carve cursor read by every small
    /// alloc dispatch (`alloc_small`/`alloc_small_with_virgin`'s step 1,
    /// `self.pop_free(self.small_cur, ...)`). `reserve_small_segment`'s
    /// FORMER single body set it unconditionally as its last statement —
    /// correct for the three production callers, which all immediately
    /// retry an allocation against the segment they just reserved. But the
    /// R29-3 measurement hooks (`dbg_decomp_full_cycle`,
    /// `dbg_decomp_reserve_and_keep`) called that same
    /// `reserve_small_segment` purely to measure OS/table/metadata cost,
    /// then immediately released the segment via
    /// `release_or_pool_empty_segment` — which, when the hysteresis pool is
    /// full, genuinely releases the OS reservation and recycles the table
    /// slot. Neither hook restored `small_cur` afterward, so it was left
    /// dangling at an unmapped segment; the next ordinary small alloc on
    /// that heap would read through it (`pop_free(self.small_cur, ...)`) —
    /// a use-after-free. See `docs/CORRECTNESS_OPEN_ITEMS.md` item 5 for the
    /// full confirmed trace.
    ///
    /// This function is the fix: a measurement-only caller that has no
    /// intention of allocating from the segment it just reserved (it only
    /// wants to measure reserve/release cost, or first-touch/decommit cost
    /// on an isolated segment) calls THIS instead of `reserve_small_segment`,
    /// so `self.small_cur` — and therefore every other in-flight allocation
    /// on this heap — is never disturbed. `pub(in crate::alloc_core)` (not further gated
    /// itself): the `bench-internals` gate lives on the `dbg_*` callers in
    /// `alloc_core_small_pool.rs`, matching how `reserve_small_segment`
    /// itself is visibility-scoped.
    ///
    /// Production callers MUST keep using `reserve_small_segment` (the
    /// cursor-publishing wrapper above) — this function is not a drop-in
    /// replacement for them; skipping the cursor publish would leave a
    /// freshly reserved segment unreachable as a carve target.
    #[allow(unsafe_code)] // P2.1 tier-2: SegmentMeta::new + targeted header writes.
    pub(in crate::alloc_core) fn reserve_small_segment_impl(&mut self) -> Option<*mut u8> {
        // Mechanism 2 (task #51): this path is reached only when NO registered
        // segment — including any POOLED empty segment — has a free block of the
        // requested class (`find_segment_with_free` already scanned them all,
        // pooled included, and REMOVED any it reused from the pool). A pooled
        // segment is fully-carved (bump near `SEGMENT` end), so it cannot serve
        // as a FRESH carve target for a class its free list lacks — that is why
        // the pool is drawn from via `find_segment_with_free`'s free-list reuse
        // (the hysteresis win: the emptied segment's blocks are re-served with
        // no OS work), NOT popped as `small_cur` here.
        //
        // R8-10 (task #223): this holds identically under lazy commit.
        // A prior design (B3, R7 Workstream B) popped a pooled segment here as
        // a "clean carve target", relying on pool admission having decommit-
        // reset it (bump at payload_start, free lists cleared,
        // `is_decommitted=true`). That reset was itself the 50-75× regression
        // (see `release_or_pool_empty_segment`'s doc comment) — with admission
        // fixed to never reset, a pooled segment under lazy-commit is a
        // partially-carved segment with a live free list, indistinguishable
        // from the eager leg's pooled segment. It is therefore reused the same
        // way: via `find_segment_with_free`'s free-list path, never popped here.
        //
        // This is the cold small-path clock edge, so trim any stale pooled
        // segment here (cheap: fast early-exit when the pool is empty; one
        // `Instant::now()` at most, only when something is pooled).
        #[cfg(feature = "alloc-decommit")]
        self.maybe_decay_small_pool();
        #[cfg(feature = "peak-retention")]
        self.peak_large_tick_from_small();

        // Phase C (numa-aware): determine the calling thread's NUMA node
        // BEFORE the reservation so we can pass it to `reserve_aligned_on_node`
        // (Windows requires the node at reserve-time via VirtualAllocExNuma;
        // Linux can bind post-mmap, but we unify the paths here). R11-5: this
        // is the cached accessor — typically the same value the most recent
        // `find_segment_with_free` already populated.
        #[cfg(feature = "numa-aware")]
        let my_node = self.current_node_cached();

        // Reserve one SEGMENT's worth of virtual address space.
        // Under numa-aware we call the NUMA-steering path; otherwise the plain
        // OS path.  The returned triple always provides (base, reservation,
        // reservation_len) with the same semantics as Segment::reserve.
        #[cfg(feature = "numa-aware")]
        let (base, reservation, reservation_len) = {
            let reserved = numa::reserve_aligned_on_node(SEGMENT, my_node);
            // Mechanism 2 (task #51 / follow-up): pool-drain-and-retry on OS
            // reservation failure, mirroring `alloc_large`'s identical guard
            // — the pool is a reclaimable soft reserve, never a hard pin
            // under memory pressure, even for a plain small-segment reserve.
            #[cfg(feature = "alloc-decommit")]
            let reserved = match reserved {
                Some(t) => Some(t),
                None if self.has_reclaimable_retention() => {
                    self.reclaim_retention();
                    numa::reserve_aligned_on_node(SEGMENT, my_node)
                }
                None => None,
            };
            let (b, r, rl) = reserved?;
            (b.as_ptr(), r, rl)
        };
        #[cfg(not(feature = "numa-aware"))]
        let (base, reservation, reservation_len) = {
            // B1 (R7 Workstream B): under `small-segment-lazy-commit`
            // (Windows-only lazy path; Unix/miri eager fallback), reserve the
            // 4 MiB segment WITHOUT committing the whole payload. Only the
            // metadata region and the first payload chunk are committed; the
            // rest stays reserved-but-uncommitted. On the eager path
            // (feature-OFF) or under miri/Unix, `reserve_aligned_lazy` falls
            // back to the eager `reserve_aligned` internally, so the
            // observable behavior is identical.
            //
            // The NUMA path (above) always uses the eager
            // `reserve_aligned_on_node` — NUMA reservations go through
            // VirtualAllocExNuma and must not be disturbed (P2 gate).
            //
            // R12-9 (task #260): gated on `small-segment-lazy-commit`
            // specifically — this is the ONE call site that decides whether
            // an ORDINARY (non-primordial) small segment is reserved lazily;
            // enabling ONLY `primordial-lazy-commit` (without
            // `small-segment-lazy-commit`) leaves this arm on the eager
            // `Segment::reserve` path.
            #[cfg(feature = "small-segment-lazy-commit")]
            let mut seg = {
                let meta_end = SegLayout::small_meta_end();
                // initial_commit = metadata pages + first payload chunk,
                // rounded UP to the RUNTIME OS page size via
                // `SegLayout::lazy_initial_commit` (task #1074). The tight sum
                // is aligned only to the COMPILE-TIME `PAGE` (4 KiB) — `meta_end`
                // is a `const fn` and cannot query the real page size — so on a
                // 16/64 KiB-page host it is NOT a `page_size()` multiple and
                // `aligned_vmem::validate_initial_commit` (commit dd6d027,
                // task #1037) rejects the reservation, failing
                // `AllocCore::new()` wholesale (the macOS ARM64 release
                // blocker, CI run 32083383999).
                let initial_commit =
                    SegLayout::lazy_initial_commit(meta_end, aligned_vmem::page_size());
                // `initial_commit <= SEGMENT` by construction: in the
                // default layout the tight sum is 270336 B (264 KiB) —
                // IDENTICAL for the plain and hardened layouts under the B4
                // state-byte geometry (the removed dead bitmaps were the only
                // plain/hardened difference) — and the round-up adds less
                // than one MAX_REALISTIC_PAGE_SIZE (64 KiB); the const-assert
                // at the top of this file pins the sum PLUS that slack within
                // SEGMENT. P504: under the opt-in `compact-segment-prefix` cfg
                // the tight sum is 8192 B + LAZY_FIRST_CHUNK (the 256 KiB
                // StateByte region is absent), so the same bound holds with
                // more slack.
                debug_assert!(initial_commit <= SEGMENT);
                // oxx R2-05: `Segment::reserve_small_lazy` is the accounting
                // seam (mirrors primordial's `Segment::reserve_lazy`) — it
                // counts BOTH the success (`SEGMENTS_RESERVED_TOTAL`) and
                // the OS-refusal (`SEGMENTS_RESERVE_FAILED_TOTAL`) arm; a
                // raw `aligned_vmem::reserve_aligned_lazy(...).inspect(..)`
                // call here counted only the success arm.
                Segment::reserve_small_lazy(initial_commit)
            };
            // `mut` is needed under `alloc-decommit` (the pool-drain-and-retry
            // arm below reassigns `seg`). Silence the unused-mut warning when
            // `alloc-decommit` is off and this binding is never reassigned.
            #[cfg(all(
                not(feature = "small-segment-lazy-commit"),
                not(feature = "windows-64k-pages")
            ))]
            #[allow(unused_mut)]
            let mut seg = Segment::reserve(SEGMENT);
            // Eager commit of the whole segment only: the flag is given at
            // commit time, so the lazy and NUMA arms keep their own path.
            // Ordinary segments only: carved densely, and only from the
            // configured reservation of the process on.
            #[cfg(all(
                not(feature = "small-segment-lazy-commit"),
                feature = "windows-64k-pages"
            ))]
            #[allow(unused_mut)]
            let mut seg = reserve_small_windows();
            #[cfg(feature = "internals")]
            if crate::alloc_core::large::reservation_state::take_reserve_refusal() {
                seg = None;
            }
            // Mechanism 2 (task #51 / follow-up): same pool-drain-and-retry
            // guard as the numa-aware arm above.
            #[cfg(feature = "alloc-decommit")]
            if seg.is_none() && self.has_reclaimable_retention() {
                self.reclaim_retention();
                #[cfg(feature = "small-segment-lazy-commit")]
                {
                    let meta_end = SegLayout::small_meta_end();
                    let initial_commit =
                        SegLayout::lazy_initial_commit(meta_end, aligned_vmem::page_size());
                    seg = Segment::reserve_small_lazy(initial_commit);
                }
                #[cfg(all(
                    not(feature = "small-segment-lazy-commit"),
                    not(feature = "windows-64k-pages")
                ))]
                {
                    seg = Segment::reserve(SEGMENT);
                }
                #[cfg(all(
                    not(feature = "small-segment-lazy-commit"),
                    feature = "windows-64k-pages"
                ))]
                {
                    seg = reserve_small_windows();
                }
            }
            // oxx R2-05: both the lazy (`small-segment-lazy-commit`) and
            // eager arms above now produce an `Option<Segment>` — the lazy
            // arm used to hand back a raw `LazyReservation` and extract its
            // fields inline here; now that `Segment::reserve_small_lazy`
            // does that `into_reservation()` step itself (mirroring
            // `reserve_lazy`/`reserve`), one extraction serves both arms.
            let segment = seg?;
            // TH-1: every ORDINARY small-segment reservation from the
            // huge_page_after()-th one of the process on gets the
            // transparent-huge-page advice. Default 1: the first ordinary
            // reservation (the primordial mapping is not an ordinary
            // reservation and is never advised); `0` never advises. The
            // advice is advisory and a no-op where the platform does not
            // support it (Linux/Android `madvise` only); the
            // `THP_HINTED_SMALL_SEGMENTS` counter below counts advice
            // attempts, not kernel acceptance or residency. With a larger
            // threshold, fresh small segments before the N-th keep 4 KiB
            // pages and their RSS.
            let after = huge_page_after();
            if SMALL_SEGMENTS_RESERVED.fetch_add(1, Ordering::Relaxed) + 1 >= after && after != 0 {
                segment.advise_huge_pages();
                #[cfg(feature = "bench-internals")]
                THP_HINTED_SMALL_SEGMENTS.fetch_add(1, Ordering::Relaxed);
            }
            let b = segment.as_ptr();
            let r = segment.reservation();
            let rl = segment.reservation_len();
            core::mem::forget(segment);
            (b, r, rl)
        };

        // no-panic: register returns None if the segment table is full. We
        // must release the reservation we just made before returning None.
        // SAFETY: `base` is the freshly reserved, exclusively owned segment
        // and the table is initialized (bootstrap-owned registration step).
        #[allow(unsafe_code)]
        let id = match unsafe { self.register_reserved(base, SEGMENT, SegmentKind::Small, base) } {
            Some(id) => id,
            None => {
                // Release the reservation we just made (we own it now).
                os::release_segment(reservation.as_ptr(), reservation_len);
                return None;
            }
        };
        // Lay down the small header + page map + bin table at the fixed
        // offsets. `bump` starts at the small-meta end (past the metadata).
        let meta_end = SegLayout::small_meta_end();
        // R12-11 (task #262): only feeds the diagnostic-only `PageMap::init_in_place`
        // below; unused without `page-map-diag`.
        #[cfg(feature = "page-map-diag")]
        let meta_pages = SegLayout::small_meta_pages();
        let mut meta = unsafe { SegmentMeta::new(base) };
        meta.write_header(SegmentHeader::small(
            id,
            meta_end,
            reservation.as_ptr(),
            reservation_len,
        ));
        // SAFETY: the fresh Small mapping has aligned, exclusively writable terminal
        // storage. Registration exposes routing data, but no block has been issued
        // and the owner has not exposed, read, or borrowed either terminal word.
        unsafe { meta.init_small_terminal() };
        // Phase C (numa-aware): stamp the NUMA node into the header NOW,
        // immediately after writing it. The header constructor set node_id to
        // NO_NODE_RAW; we overwrite it with the actual node. This must happen
        // BEFORE any carve/alloc so that find_segment_with_free sees the real
        // node on the very first scan that includes this segment.
        #[cfg(feature = "numa-aware")]
        meta.set_node_id(my_node);

        // R12-10 (task #261, `virgin-zero-skip`): stamp the payload-virgin
        // bit. This is a genuinely fresh OS reservation (the segment was just
        // registered above; it is not a decommit-reused segment — that path
        // is `decommit_empty_segment_impl`'s `release_follows=false` leg,
        // which stamps its OWN `false` on that different code path). Every
        // real OS backend zero-fills a fresh reservation (Windows
        // `VirtualAlloc` MEM_COMMIT demand-zero; Unix anonymous `mmap`
        // zero-fill), so `true` is correct there. Under `cfg!(miri)`,
        // `crates/aligned-vmem`'s aperture falls back to bare `std::alloc::alloc`,
        // which does NOT zero — so the bit is withheld (`false`) under miri,
        // mirroring `alloc_large_slow`'s identical `cfg!(not(miri))` freshness
        // gate (task #221/R9-1). This must run BEFORE any carve on this
        // segment; the very first thing that reads this bit is
        // `carve_block`/`carve_batch`.
        #[cfg(feature = "virgin-zero-skip")]
        meta.set_payload_virgin(cfg!(not(miri)));

        // B1 (R7 Workstream B): stamp the committed-payload frontier.
        //
        // Three-way split, mirroring the THREE platform-specific
        // `reserve_aligned_lazy_raw` implementations in
        // `crates/aligned-vmem/src/lib.rs` (the OS-level reservation this function
        // just completed via `Segment::reserve_lazy`):
        //
        //   1. `numa-aware` (any platform): `SEGMENT`. NUMA reservations go
        //      through `numa::reserve_aligned_on_node`, which is ALWAYS eager
        //      (P2 gate — `VirtualAllocExNuma` reservations must not be
        //      disturbed by a later partial commit).
        //
        //   2. `small-segment-lazy-commit` AND NOT `numa-aware` AND real
        //      Windows (not miri): the page-rounded `meta_end +
        //      LAZY_FIRST_CHUNK` (task #1074 — rounded UP to the runtime OS
        //      page size, exactly what the reservation committed; on the 4
        //      KiB pages every real Windows host has, identical to the tight
        //      sum). This is the
        //      ONLY platform where `reserve_aligned_lazy_raw` is GENUINELY
        //      lazy — a real 2-phase `VirtualAlloc(MEM_RESERVE)` then
        //      `VirtualAlloc(MEM_COMMIT)` on the metadata + first chunk
        //      prefix. The frontier accurately reflects that partial commit.
        //
        //   3. `small-segment-lazy-commit` AND NOT `numa-aware` AND
        //      Unix/miri: `SEGMENT`. Here `reserve_aligned_lazy_raw` ignores
        //      `_initial_commit` and `mmap`s / `alloc`s the WHOLE segment up
        //      front (Unix has no separate reserve/commit distinction the way
        //      Windows does; miri models no RSS). Understating the frontier
        //      at `meta_end + LAZY_FIRST_CHUNK` here used to be SOUND but
        //      POINTLESS (R8-5, task #218): every carve past the artificial
        //      frontier still ran through B2's grow-on-carve path (bounds
        //      check + a `commit_pages` call that is a correctness no-op on
        //      these platforms per `crates/aligned-vmem`'s own `commit_range_impl`
        //      for unix/miri + an atomic `GROW_COMMIT_COUNT` bump) for zero
        //      behavioral benefit. Stamping `SEGMENT` immediately restores
        //      the feature's promised zero-cost-when-unneeded property on
        //      Unix/miri.
        //
        // B2 wired: grow-on-carve is still live on the genuine Windows-lazy
        // path (case 2) — when a carve would exceed `committed_payload_end`,
        // the carve path commits the next chunk(s) and advances the frontier
        // before advancing bump. The first chunk (LAZY_FIRST_CHUNK) covers
        // initial carving; subsequent chunks are grown incrementally
        // (GROW_CHUNK) by carve_block/carve_batch. B3 will reset the frontier
        // after a decommit; B5 sweeps the chunk sizes.
        //
        // R12-9 (task #260): the OUTER gate here is the SHARED `any(...)`
        // condition, not `small-segment-lazy-commit` alone. Reasoning: the
        // `committed_payload_end` field defaults to `0` at construction
        // (`SegmentHeader::small`'s doc: "the caller (reserve_small_segment)
        // stamps the real value immediately... on the eager path: SEGMENT").
        // Whenever EITHER split sub-feature is on, `carve_block`/
        // `carve_batch`'s shared B2 grow-on-carve check compiles in and reads
        // this field on EVERY carve — including carves into THIS (ordinary
        // small) segment even when `small-segment-lazy-commit` itself is OFF
        // (e.g. `primordial-lazy-commit`-only builds). An unstamped `0`
        // frontier would then look like "nothing committed yet" and trigger
        // a spurious grow-on-carve commit on the very first carve. So this
        // segment MUST always be stamped when grow-on-carve can run at all;
        // the VALUE (lazy vs eager) still depends on `small-segment-lazy-commit`
        // specifically, matching step 1's reservation gate above.
        #[cfg(any(
            feature = "primordial-lazy-commit",
            feature = "small-segment-lazy-commit"
        ))]
        {
            #[cfg(all(feature = "small-segment-lazy-commit", feature = "numa-aware"))]
            meta.set_committed_payload_end(SEGMENT);
            #[cfg(all(
                feature = "small-segment-lazy-commit",
                not(feature = "numa-aware"),
                any(windows, all(target_os = "linux", aligned_vmem_strict_commit)),
                not(miri)
            ))]
            meta.set_committed_payload_end(SegLayout::lazy_initial_commit(
                meta_end,
                aligned_vmem::page_size(),
            ));
            #[cfg(all(
                feature = "small-segment-lazy-commit",
                not(feature = "numa-aware"),
                any(
                    not(any(windows, all(target_os = "linux", aligned_vmem_strict_commit))),
                    miri
                )
            ))]
            meta.set_committed_payload_end(SEGMENT);
            // `small-segment-lazy-commit` OFF (only `primordial-lazy-commit`
            // is on): this segment was reserved EAGERLY (step 1's `else` arm
            // — the plain `Segment::reserve`), so the frontier must be
            // stamped `SEGMENT` unconditionally, on every platform.
            #[cfg(not(feature = "small-segment-lazy-commit"))]
            meta.set_committed_payload_end(SEGMENT);
        }

        // R12-11 (task #262): diagnostic-only bookkeeping — see `PageMap`'s
        // struct doc. Gated behind `page-map-diag` and elided from the
        // default/production segment-reservation path.
        #[cfg(feature = "page-map-diag")]
        #[allow(unsafe_code)] // R25-1: scoped unsafe block, fresh-segment contract.
        // SAFETY: `base + page_map_off()` is the freshly carved page map of
        // a segment this owner just reserved (exclusive access, still
        // unregistered), with `Layout::page_map`'s footprint.
        unsafe {
            PageMap::init_in_place(base_add(base, SegLayout::page_map_off()), meta_pages)
        };
        // SAFETY: forwarded owner-exclusive live-segment/table contract (P2.1 facade).
        #[allow(unsafe_code)]
        unsafe {
            BinTable::init_in_place(base_add(base, SegLayout::bin_table_off()) as *mut u32)
        };
        // B4 (в): the former `AllocBitmap`/`MagazineBitmap` inits
        // (PERF-PASS-2, G5/C1, task #50 virgin-skip) are gone with the bitmaps
        // themselves — the per-granule state byte replaced them. The same
        // virgin-skip discipline applies to the state-byte region: the "never
        // issued" encoding IS zero, so under `cfg(not(miri))` NO init is
        // needed. `base` is a segment JUST reserved fresh from the OS via
        // `Segment::reserve`/`numa::reserve_aligned_on_node` a few lines above
        // (never carved, never decommit-reset), and the OS guarantees fresh
        // pages read as zero (Windows `MEM_COMMIT` demand-zero; POSIX
        // anonymous `mmap` zero-fill — see `crates/aligned-vmem/src/lib.rs`'s
        // reserve paths; the same argument
        // `tests/regression_virgin_bitmap_skip.rs`'s header documents for the
        // former bitmaps). Under `miri` this is NOT skipped: the vmem miri
        // fallback aperture (`std::alloc::alloc`) is NOT guaranteed zeroed, so
        // miri keeps an explicit zero-init.
        //
        // This is NOT the rejected P4(b) `alloc_zeroed` virgin-skip (that NO-GO
        // was about *user-visible payload* virginity, where macOS
        // `MADV_DONTNEED` laziness on a RECYCLED (not freshly-reserved) mapping
        // makes "recycled == zero" an unsound assumption). Here the virgin
        // signal is exact — this function only ever runs immediately after a
        // fresh OS reservation, never on a decommit-reused segment (that path
        // is `decommit_empty_segment_impl`'s `release_follows=false` full
        // reset, which performs its own SCOPED state-byte zeroing, F7/B4) —
        // and it is metadata, not payload the user could have
        // observed/mutated.
        //
        // F7 entering-path audit (state-byte zero coverage on EVERY re-entry
        // into Small/Primordial):
        //   (a) THIS site — fresh `reserve_small_segment`: OS demand-zero
        //       (argument above); explicit init only under `miri`.
        //   (b) `bootstrap::primordial` — same fresh-reserve argument
        //       (`bootstrap.rs`, miri-only explicit init).
        //   (c) retain-decommit reuse — `decommit_empty_segment_impl` zeroes
        //       the SCOPED granule range `[payload_start, bump_before_reset)`.
        //   (d) release → re-reserve — the whole reservation is released to
        //       the OS, so the next reservation of that address range is a
        //       fresh OS commit → path (a).
        //   (e) pooled-segment reuse (`find_segment_with_free`) — NO init is
        //       needed and none happens: pool admission keeps bump/free
        //       lists/state bytes EXACTLY as they were at empty time, every
        //       block the pool hands out already carries its valid FREE state
        //       byte, the bump never recedes so no new granule is ever carved
        //       from a pooled segment, and there is NO Large→Small page
        //       reuse: Large spans live in the Large kind/cache and are
        //       released to the OS (`reservation_state::release_*`), never
        //       re-entering as Small segments (Small memory always enters via
        //       path (a)/(b)/(c)/(d)).
        #[cfg(miri)]
        #[allow(unsafe_code)]
        // R25-1 pass 10: scoped unsafe block, fresh-segment contract.
        // SAFETY: `base` is a segment JUST reserved fresh from the OS (see the
        // F7 audit above): exclusively owned by this thread, never carved, and
        // its state-byte region is explicitly zero-initialized by
        // `init_in_place` immediately after; the region stays mapped for the
        // segment's lifetime.
        unsafe {
            crate::alloc_core::state_byte::StateByte::new(base).init_in_place()
        };
        // R7-A1: check whether the segment count has crossed the directory
        // materialisation threshold. If so, materialize the sidecar and do
        // the one-time rebuild. This is a lazy, one-shot operation: once the
        // pointer is non-null, subsequent calls are a single null-check.
        #[cfg(feature = "alloc-segment-directory")]
        self.maybe_materialize_directory();

        Some(base)
    }
}
