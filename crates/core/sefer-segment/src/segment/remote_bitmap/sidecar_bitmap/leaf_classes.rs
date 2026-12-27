//! Owner-written class codes in 4 KiB leaves. A class code is stored ONLY in
//! the start granule of an issued block; interior and never-issued granules
//! read 0. With `misuse-checks` the producer rejects such a publication; debug
//! builds without it terminate; otherwise the owner drops the bit while draining.
//! Producers never write class codes.
//!
//! # Construction contract
//! The directory constructs the backing in place with `initialize_at`,
//! which writes the all-zero pattern — the valid initial state (null leaf
//! pointers, zero presence bits). Task #223: on the default OS-zeroed-span
//! path (`SmallSidecarBacking::Vmem`) `initialize_at` is NOT called — the
//! OS already handed back zeroed pages, for which all-zero is a valid
//! state; `initialize_at` remains the `System` fallback construction.
#![allow(unsafe_code)]
use core::ptr;
use core::ptr::NonNull;
use core::sync::atomic::AtomicUsize;
use std::alloc::{GlobalAlloc, Layout, System};
#[cfg(all(feature = "internals", feature = "bench-internals"))]
use std::cell::Cell;

use super::{AtomicPtr, AtomicU16, AtomicU64, AtomicU8, Ordering};
use crate::alloc_core::fatal::fatal;
use crate::alloc_core::leaf_slab::{give as pool_give, take as pool_take};
use crate::alloc_core::size_classes::{SizeClasses, SMALL_CLASS_COUNT};

#[cfg(feature = "class-run-records")]
use super::run_word::RunWord;
#[cfg(feature = "class-run-records")]
#[path = "class_runs.rs"]
mod class_runs;

const LEAF_GRANULES: usize = 256;
const LEAVES: usize = 1024;
const PRESENT_WORDS: usize = LEAVES / u64::BITS as usize;
/// Leaves carved from one System request: a filled segment promotes every
/// leaf, so a request per leaf costs ~1k allocations (and as many frees at
/// unlink) per segment cycle.
const CHUNK_LEAVES: usize = 16;
const CHUNK_BYTES: usize = CHUNK_LEAVES * LEAF_GRANULES;
/// Bench hook input (task #664): the real chunk geometry this module asks
/// its pool for (`CHUNK_LEAVES * LEAF_GRANULES`). `pub(crate)` so
/// `segment_route::pool_hooks` derives its leaf take size from the owning module
/// instead of a hard-coded stride, so bench geometry cannot drift from
/// production geometry. Gated on the full `pool_hooks` module gate so it
/// compiles out everywhere the hook does. NOT stable API.
#[cfg(all(
    feature = "alloc-global",
    feature = "internals",
    feature = "bench-internals",
    target_os = "linux"
))]
pub(crate) const CHUNK_BYTES_FOR_POOL_HOOK: usize = CHUNK_BYTES;
const CHUNKS: usize = LEAVES / CHUNK_LEAVES;
/// One `AtomicU16` record per 1 KiB tile (task #256 storage/layout step 1);
/// a tile is 64 granules (1024 B / MIN_BLOCK), one per pending word.
const TILES: usize = LEAVES * LEAF_GRANULES / TILE_GRANULES;
/// Tile record geometry: a tile covers 64 granules, and the record is
/// `(local << 6) | (class + 1)` with `local = granule % 64` (task #256 §4.1).
const TILE_GRANULES: usize = 64;
// Task #256 follow-up: the tile record is `(local << 6) | (class + 1)`, so the
// class field holds `class + 1` in the record's low six bits — the class count
// must stay within the 63 encodable codes (0 is the empty record).
const _: () = assert!(
    SMALL_CLASS_COUNT <= 63,
    "tile record low six bits hold class + 1: SMALL_CLASS_COUNT exceeds 63"
);
/// Tile-mode cutoff (task #256 §4.2/§4.6): a class whose block size is at
/// least 1024 B has stride >= 64 granules, so at most one >= 1 KiB start can
/// occur in a 64-granule tile — the threshold is the per-class block size,
/// never a precomputed "boundary class".
const TILE_MODE_MIN_BYTES: usize = 1024;

/// First slab-chunk index served by the process-wide huge-page-eligible leaf
/// pool (`leaf_slab`); chunks below it come from `System`, so a heap with few
/// promoted leaves keeps the lean 4 KiB behaviour. 4 was measured against 16
/// and "off" (`docs/perf/P253_G1_LEAFPOOL_LINUX.md`); the `// SWEEP` marker is
/// what `.github/workflows/g1-leafpool-paired.yml` rewrites.
const POOL_FROM_CHUNK: usize = 4; // SWEEP

/// Whether chunk `chunk` of a table comes from the pool: on Linux only.
const fn from_pool(chunk: usize) -> bool {
    cfg!(target_os = "linux") && chunk >= POOL_FROM_CHUNK
}

/// Run-level batch-issue cursor: the leaf a refill batch is currently issuing
/// into, its backing pointer resolved once at the leaf CHANGE (via
/// `ClassLeaves::prepare_leaf` or `ClassLeaves::resolve_leaf`) and reused
/// for every same-leaf granule afterwards. Private to the batch-issue seam.
#[derive(Clone, Copy)]
pub(crate) struct LeafCursor {
    leaf_idx: usize,
    leaf: NonNull<AtomicU8>,
}

impl LeafCursor {
    // `#[inline]` keeps caller-local copies for `AllocCore::try_carve_batch`.
    // Without them after crate extraction, LLVM emitted ~2 more instructions
    // per block in the issue loop. CI ghost-zero-cost probe Ir selected this
    // set; remeasure before changing it.
    /// Leaf index this cursor's backing pointer belongs to.
    #[inline]
    pub(crate) fn leaf_idx(&self) -> usize {
        self.leaf_idx
    }

    /// Leaf index of a granule (one leaf covers `LEAF_GRANULES` granules).
    #[inline]
    pub(crate) fn leaf_index(granule: usize) -> usize {
        granule / LEAF_GRANULES
    }
}

#[cfg(all(feature = "internals", feature = "bench-internals"))]
std::thread_local! {
    static FAIL_SPILL_AFTER: Cell<usize> = const { Cell::new(0) };
    static FAIL_NEXT_SPILLS: Cell<usize> = const { Cell::new(0) };
    static FAIL_PREPARE_AFTER: Cell<usize> = const { Cell::new(0) };
}

#[cfg(feature = "internals")]
static ALLOC_BYTES: AtomicUsize = AtomicUsize::new(0);
#[cfg(feature = "internals")]
static ZEROED_BYTES: AtomicUsize = AtomicUsize::new(0);
#[cfg(feature = "internals")]
static FREE_BYTES: AtomicUsize = AtomicUsize::new(0);
#[cfg(feature = "internals")]
static ALLOC_COUNT: AtomicUsize = AtomicUsize::new(0);
#[cfg(feature = "internals")]
static FREE_COUNT: AtomicUsize = AtomicUsize::new(0);
// Actual leaf chunk requests, System or pool (the counters above count promoted leaves).
#[cfg(feature = "internals")]
static CHUNK_ALLOC_COUNT: AtomicUsize = AtomicUsize::new(0);
#[cfg(feature = "internals")]
static CHUNK_FREE_COUNT: AtomicUsize = AtomicUsize::new(0);

pub(crate) struct ClassLeaves {
    mixed: [AtomicPtr<AtomicU8>; LEAVES],
    /// Owner-private leaf-presence bits, maintained only by `prepare`
    /// (promotion); producers never read them. A set bit implies the leaf
    /// pointer in `mixed` was Release-published.
    present: [AtomicU64; PRESENT_WORDS],
    /// Owner-private slab: System chunks of `CHUNK_LEAVES` leaves each, handed
    /// out in promotion order (a leaf's slot is independent of its index), so
    /// no slot is wasted beyond the last chunk's tail. Never read by
    /// producers; freed only by Drop, like the leaves it holds.
    chunks: [AtomicPtr<AtomicU8>; CHUNKS],
    /// Leaves promoted so far (owner-only): chunk `n / CHUNK_LEAVES`, slot
    /// `n % CHUNK_LEAVES` is the next one.
    promoted: AtomicUsize,
    /// Task #256 (step 2 protocol): one class-code record per 1 KiB tile.
    /// Tile-mode classes (`block_size(class) >= 1024`) store their start's
    /// record here instead of promoting a leaf; the record is
    /// `(local << 6) | (class + 1)` with `local = granule % 64`, and `0`
    /// means "no >= 1 KiB start recorded in this tile". Owner-written
    /// (Release), producer-read (Acquire, exact-local check, leaf fallback).
    tiles: [AtomicU16; TILES],
    /// One [`RunWord`] per 4 KiB page: the fresh sub-1 KiB runs recorded
    /// without a leaf. Owner-written (Release), producer-read (Acquire).
    #[cfg(feature = "class-run-records")]
    runs: [AtomicU64; LEAVES],
    /// Notified drains seen, saturating (owner-only).
    #[cfg(feature = "class-run-records")]
    foreign_drains: AtomicUsize,
    /// Every run-recorded start below this byte offset also has its leaf byte
    /// (owner-only).
    #[cfg(feature = "class-run-records")]
    leaf_coded_to: AtomicUsize,
}

/// Tile-mode predicate (task #256 §4.2.1): derived from the class's block
/// size, never from a class index. Out-of-range classes report `false` so
/// every caller keeps its existing validation order.
#[inline]
const fn tile_mode(class: u8) -> bool {
    let idx = class as usize;
    idx < SMALL_CLASS_COUNT && SizeClasses::block_size(idx) >= TILE_MODE_MIN_BYTES
}

impl ClassLeaves {
    /// Owner-only tile record store for a tile-mode start (Release, task #256
    /// §4.4): written before any leaf-byte store of the same transition and
    /// before the caller's pending publish. One record per tile, one Release
    /// store, no RMW — issue is owner-only.
    #[inline]
    pub(crate) fn issue_tile(&self, granule: usize, class: u8) {
        debug_assert!(granule < LEAVES * LEAF_GRANULES);
        debug_assert!(tile_mode(class));
        let record = (((granule % TILE_GRANULES) << 6) as u16) | (u16::from(class) + 1);
        self.tiles[granule / TILE_GRANULES].store(record, Ordering::Release);
    }

    /// Reader-side tile record load (Acquire, task #256 §4.3/§4.4).
    #[inline]
    fn tile_record(&self, granule: usize) -> u16 {
        self.tiles[granule / TILE_GRANULES].load(Ordering::Acquire)
    }

    /// Owner-only retained-decommit reset (task #256 §4.7, CORRECTED order):
    /// invalidate every class-code surface this sidecar owns — design-note
    /// §4.7 orders step 2 (promoted leaf slots) FIRST and step 3 (tile
    /// records) SECOND, and the earlier tile-first body here violated that.
    /// The order is load-bearing, not cosmetic: a tile-mode start issued over
    /// a prior < 1 KiB start at the SAME local granule (`issue` →
    /// `issue_tile`) writes NO leaf byte, so a stale small-class leaf byte
    /// can coexist under a live tile record. Clearing tile records first
    /// opened a window where `encoded`'s tile load missed the record and the
    /// leaf fallback answered with the WRONG old small class until the leaf
    /// clear landed (observed on a prior large reissue). Leaf-slots-first
    /// keeps the reader on tile-class-or-0 for the whole walk: while the
    /// leaf clear runs the record still overrides every leaf byte, and once
    /// the tile record clears every leaf byte is already gone.
    ///
    /// All 4,096 tile records and all 256 bytes of every promoted leaf are
    /// cleared by PER-SITE Release stores — there is deliberately NO
    /// whole-array bulk clear (no `write_bytes`/`fill`): each store is an
    /// individually inventoried Release site (rule
    /// `class-leaves/reset-clear-ordered-ops`). Leaf allocation/presence/
    /// chunk accounting is left intact: only class STATE is cleared, the
    /// sidecar slab stays owned.
    ///
    /// Ordered-ops inventory: the two per-slot Release clear-store sites and
    /// the two owner-only Relaxed loads are claimed by rules
    /// `class-leaves/reset-clear-ordered-ops` (R2) and
    /// `class-leaves/reset-owner-inventory` (R1); the leaf-walk-BEFORE-tile
    /// cross-loop order itself is pinned by the R3 rule
    /// `class-leaves/reset-leaf-before-tile-clear` — fixtures under
    /// the lint-fixture directories `class_tile_reset_ordered_ops/`,
    /// `class_tile_reset_owner_inventory/` and
    /// `class_tile_reset_leaf_before_tile_clear/`.
    ///
    /// Load orderings: both loads are Relaxed, exactly like `Drop`'s walk of
    /// the same inventory — promotion (`promote`) and this reset both run on
    /// the exclusive owner thread, so the loads need no cross-thread ordering;
    /// the Release STORES below are the side producers pair against (the
    /// `encoded`/`tile_record` readers use Acquire).
    pub(crate) fn reset_class_codes(&self) {
        // Step 2 (§4.7): promoted leaves FIRST — walk the owner presence
        // inventory exactly like `Drop`, then clear the leaf's 256 class
        // bytes with per-slot Release stores.
        for (word, bits) in self.present.iter().enumerate() {
            let mut bits = bits.load(Ordering::Relaxed);
            while bits != 0 {
                let leaf = word * 64 + bits.trailing_zeros() as usize;
                bits &= bits - 1;
                let ptr = self.mixed[leaf].load(Ordering::Relaxed);
                debug_assert!(
                    !ptr.is_null(),
                    "present bit without a leaf pointer: leaf {leaf}"
                );
                for slot in 0..LEAF_GRANULES {
                    // SAFETY: a leaf pointer in `mixed` whose presence bit is
                    // set is valid for LEAF_GRANULES atomic bytes (the same
                    // invariant Drop's teardown walk relies on).
                    unsafe { (*ptr.add(slot)).store(0, Ordering::Release) };
                }
            }
        }
        // Step 3 (§4.7): tile records SECOND — one per-slot Release store of
        // 0 per tile slot. Only now can `encoded`'s tile load miss, and by
        // then every leaf byte is already cleared, so the leaf fallback
        // cannot resurrect a stale small class.
        // The catalog rule class-leaves/reset-leaf-before-tile-clear pins this per-slot store by the
        // receiver text `self.tiles[i]`, so the index form stays.
        #[allow(clippy::needless_range_loop)]
        for i in 0..TILES {
            self.tiles[i].store(0, Ordering::Release);
        }
        // Run words: the reset bump reuses every page.
        #[cfg(feature = "class-run-records")]
        for page in 0..LEAVES {
            self.put_run_word(page, RunWord(0));
        }
        #[cfg(feature = "class-run-records")]
        self.forget_leaf_copy();
    }

    /// Leaf-side issue transition into a tile that may still hold a stale
    /// \>= 1 KiB record naming THIS reissued start (task #256 §4.2.2): clear
    /// the record only when its local granule matches, so a different pending
    /// large start sharing the tile is never cleared. Release-ordered before
    /// the leaf-byte store.
    #[inline]
    fn clear_tile_if_this_start(&self, granule: usize) {
        // Direct Acquire load (not the `tile_record` helper) so this fn owns
        // both ordered operations of the clear transition in its own ordering
        // inventory; the exact-local check keeps the store conditional.
        let record = self.tiles[granule / TILE_GRANULES].load(Ordering::Acquire);
        if record != 0 && usize::from(record >> 6) == granule % TILE_GRANULES {
            self.tiles[granule / TILE_GRANULES].store(0, Ordering::Release);
        }
    }

    /// # Safety
    /// `raw` is a private, aligned, writable ClassLeaves slot in the
    /// System-backed sidecar. No reference or Drop may access it until return.
    pub(crate) unsafe fn initialize_at(raw: *mut Self) {
        // SAFETY: caller grants exclusive writable storage of Self; field
        // addresses are formed without a reference to uninitialized bytes.
        let mixed = unsafe { ptr::addr_of_mut!((*raw).mixed).cast::<AtomicPtr<AtomicU8>>() };
        for i in 0..LEAVES {
            // SAFETY: each index is within its field and written exactly once
            // before the enclosing route is published.
            unsafe { mixed.add(i).write(AtomicPtr::new(ptr::null_mut())) };
        }
        let present = unsafe { ptr::addr_of_mut!((*raw).present).cast::<AtomicU64>() };
        for i in 0..PRESENT_WORDS {
            // SAFETY: disjoint presence field in the same private storage;
            // written once before the enclosing route is published.
            unsafe { present.add(i).write(AtomicU64::new(0)) };
        }
        // SAFETY: disjoint slab field in the same private storage.
        let chunks = unsafe { ptr::addr_of_mut!((*raw).chunks).cast::<AtomicPtr<AtomicU8>>() };
        for i in 0..CHUNKS {
            // SAFETY: written once before the enclosing route is published.
            unsafe { chunks.add(i).write(AtomicPtr::new(ptr::null_mut())) };
        }
        // SAFETY: disjoint counter field, written once before publication.
        unsafe { ptr::addr_of_mut!((*raw).promoted).write(AtomicUsize::new(0)) };
        // SAFETY: disjoint tile-record field in the same private storage;
        // written once before the enclosing route is published.
        let tiles = unsafe { ptr::addr_of_mut!((*raw).tiles).cast::<AtomicU16>() };
        for i in 0..TILES {
            // SAFETY: each index is within its field and written exactly once
            // before the enclosing route is published.
            unsafe { tiles.add(i).write(AtomicU16::new(0)) };
        }
        #[cfg(feature = "class-run-records")]
        {
            // SAFETY: disjoint run-word field in the same private storage.
            let runs = unsafe { ptr::addr_of_mut!((*raw).runs).cast::<AtomicU64>() };
            for i in 0..LEAVES {
                // SAFETY: each index is within its field and written exactly
                // once before the enclosing route is published.
                unsafe { runs.add(i).write(AtomicU64::new(0)) };
            }
            // SAFETY: disjoint counter fields, written once before publication.
            unsafe {
                ptr::addr_of_mut!((*raw).foreign_drains).write(AtomicUsize::new(0));
                ptr::addr_of_mut!((*raw).leaf_coded_to).write(AtomicUsize::new(0));
            }
        }
    }

    #[cfg(feature = "internals")]
    pub(crate) fn leaf_prepared_for_test(&self, granule: usize) -> bool {
        granule < LEAVES * LEAF_GRANULES
            && !self.mixed[granule / LEAF_GRANULES]
                .load(Ordering::Acquire)
                .is_null()
    }

    pub(crate) fn prepared(&self, granule: usize, class: u8) -> bool {
        if granule >= LEAVES * LEAF_GRANULES || usize::from(class) >= SMALL_CLASS_COUNT {
            return false;
        }
        if tile_mode(class) {
            return true;
        }
        #[cfg(feature = "class-run-records")]
        if self.encoded(granule) != 0 || self.run_slot(granule, class) {
            return true;
        }
        self.leaf_prepared(granule)
    }

    #[inline]
    fn leaf_prepared(&self, granule: usize) -> bool {
        // A leaf is prepared once the owner's fallible prepare promoted it;
        // per-granule stores overwrite, so no per-class check remains.
        !self.mixed[granule / LEAF_GRANULES]
            .load(Ordering::Acquire)
            .is_null()
    }

    pub(crate) fn prepare(&self, granule: usize, class: u8) -> bool {
        if granule >= LEAVES * LEAF_GRANULES || usize::from(class) >= SMALL_CLASS_COUNT {
            return false;
        }
        // Tile-mode classes bypass leaf promotion entirely (task #256 §4.2.4):
        // no leaf pointer, no zero-fill, no present bit; the owner's Release
        // record store in `issue` is the only tile mutation. Promotion (and
        // its fault-injection hooks / resource failure paths) stays leaf-only.
        if tile_mode(class) {
            return true;
        }
        #[cfg(feature = "class-run-records")]
        {
            self.prepare_run(granule, Self::stride_of(class), 1, class)
        }
        #[cfg(not(feature = "class-run-records"))]
        self.prepare_leaf_only(granule)
    }

    #[inline]
    fn prepare_leaf_only(&self, granule: usize) -> bool {
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        if FAIL_PREPARE_AFTER
            .try_with(Self::fail_countdown)
            .unwrap_or(false)
        {
            return false;
        }
        if self.leaf_prepared(granule) {
            return true;
        }
        let leaf = granule / LEAF_GRANULES;
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        if FAIL_NEXT_SPILLS.try_with(Self::fail_next).unwrap_or(false)
            || FAIL_SPILL_AFTER
                .try_with(Self::fail_countdown)
                .unwrap_or(false)
        {
            return false;
        }
        self.promote(leaf)
    }

    /// Next unused leaf slot of the slab (null if System refuses a chunk).
    /// Owner-only: no other promotion runs concurrently, so the cursor needs
    /// no ordering of its own (leaf pointers are published by `promote`).
    fn next_leaf_slot(&self) -> *mut AtomicU8 {
        let n = self.promoted.load(Ordering::Relaxed);
        debug_assert!(n < LEAVES, "more promotions than leaves: {n}");
        let (chunk, slot) = (n / CHUNK_LEAVES, n % CHUNK_LEAVES);
        if slot == 0 {
            let layout = Layout::array::<AtomicU8>(CHUNK_BYTES)
                .unwrap_or_else(|_| fatal(b"leaf_classes: sidecar bitmap layout overflow\n"));
            let fresh = if from_pool(chunk) {
                pool_take(CHUNK_BYTES).cast::<AtomicU8>()
            } else {
                // SAFETY: the System span has this exact layout and is
                // owner-private until its slots are initialized and published.
                unsafe { System.alloc(layout) }.cast::<AtomicU8>()
            };
            if fresh.is_null() {
                return fresh;
            }
            #[cfg(feature = "internals")]
            Self::record_chunk_alloc();
            self.chunks[chunk].store(fresh, Ordering::Relaxed);
        }
        let base = self.chunks[chunk].load(Ordering::Relaxed);
        self.promoted.store(n + 1, Ordering::Relaxed);
        // SAFETY: the chunk holds CHUNK_LEAVES slots of LEAF_GRANULES atomics
        // (the stride is in `AtomicU8` elements, not bytes) and
        // `slot < CHUNK_LEAVES`; this slot was never handed out before.
        unsafe { base.add(slot * LEAF_GRANULES) }
    }

    /// Owner-only leaf promotion: rare (once per 256 granules), kept out of
    /// line so the hot `prepare` path stays small.
    #[cold]
    #[inline(never)]
    fn promote(&self, leaf: usize) -> bool {
        // The slot is owner-private until every atomic byte is initialized
        // and its pointer published.
        let fresh = self.next_leaf_slot();
        if fresh.is_null() {
            return false;
        }
        // Counted per leaf (requested bytes of a promoted leaf), not per chunk.
        #[cfg(feature = "internals")]
        Self::record_alloc(LEAF_GRANULES, false);
        // SAFETY: the fresh aligned System span holds LEAF_GRANULES bytes; a
        // zero byte is a valid `core::sync::atomic::AtomicU8`, written once
        // before publication.
        #[cfg(not(loom))]
        unsafe {
            core::ptr::write_bytes(fresh, 0, LEAF_GRANULES)
        };
        // Loom atomics are not plain bytes: construct each one.
        #[cfg(loom)]
        for i in 0..LEAF_GRANULES {
            // SAFETY: i is within the fresh aligned System span; each slot is
            // written once before publication and contains a valid atomic.
            unsafe { fresh.add(i).write(AtomicU8::new(0)) };
        }
        self.mixed[leaf].store(fresh, Ordering::Release);
        // Owner-only promotion bookkeeping: set the presence bit only after the
        // leaf pointer is Release-published, so any future reader that sees the
        // bit also sees the fully initialized leaf. Producers never read it;
        // Drop (also owner-only, after the last pin) walks exactly these bits.
        self.present[leaf / 64].fetch_or(1u64 << (leaf % 64), Ordering::Release);
        true
    }

    // `AllocCore::try_carve_batch` uses these caller-local `#[inline]` copies for
    // block issue. Without the tuned set, extraction cost ~2 instructions/block.
    // CI ghost-zero-cost probe Ir: `promote` stays unmarked; adding `prepared`
    // overshot the lower Ir bound. Remeasure before changing the set.
    /// Batch twin of `Self::prepare`: same guard order and fault-injection
    /// hook placement, but returns the promoted leaf's cursor so a whole
    /// refill run can issue into it without re-resolving per block. `None` is
    /// the identical spill OOM (`prepare` returning false).
    #[inline]
    #[allow(dead_code)]
    pub(crate) fn prepare_leaf(&self, granule: usize, class: u8) -> Option<LeafCursor> {
        if granule >= LEAVES * LEAF_GRANULES || usize::from(class) >= SMALL_CLASS_COUNT {
            return None;
        }
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        if FAIL_PREPARE_AFTER
            .try_with(Self::fail_countdown)
            .unwrap_or(false)
        {
            return None;
        }
        if !self.prepared(granule, class) {
            let leaf = granule / LEAF_GRANULES;
            #[cfg(all(feature = "internals", feature = "bench-internals"))]
            if FAIL_NEXT_SPILLS.try_with(Self::fail_next).unwrap_or(false)
                || FAIL_SPILL_AFTER
                    .try_with(Self::fail_countdown)
                    .unwrap_or(false)
            {
                return None;
            }
            if !self.promote(leaf) {
                return None;
            }
        }
        let leaf_idx = granule / LEAF_GRANULES;
        let ptr = self.mixed[leaf_idx].load(Ordering::Acquire);
        // prepare/promote above succeeded, so the leaf pointer is published.
        NonNull::new(ptr).map(|leaf| LeafCursor { leaf_idx, leaf })
    }

    /// Re-resolve a leaf's cursor without promoting; `None` if the leaf was
    /// never promoted (the batch commit trap: commit never blindly stores
    /// through a stale or absent backing).
    #[inline]
    pub(crate) fn resolve_leaf(&self, granule: usize) -> Option<LeafCursor> {
        if granule >= LEAVES * LEAF_GRANULES {
            return None;
        }
        let leaf_idx = granule / LEAF_GRANULES;
        NonNull::new(self.mixed[leaf_idx].load(Ordering::Acquire))
            .map(|leaf| LeafCursor { leaf_idx, leaf })
    }

    /// Prepare every distinct leaf containing one of `count` ascending block
    /// starts of a leaf-coded class. The caller's range geometry is validated
    /// before division; a tile-coded run returns before this call, so the
    /// loop needs no per-leaf class-size check.
    #[inline]
    #[cfg_attr(feature = "class-run-records", allow(dead_code))]
    pub(crate) fn prepare_range(
        &self,
        start_granule: usize,
        stride_granules: usize,
        count: usize,
        class: u8,
    ) -> bool {
        if count == 0 {
            return true;
        }
        let limit = LEAVES * LEAF_GRANULES;
        // P590: both bounds are div-free (`a > b / s` ⟺ `a * s > b`, `s > 0`;
        // overflow is `>` too), so a run inside one leaf runs no `div`.
        if start_granule >= limit
            || stride_granules == 0
            || (count - 1)
                .checked_mul(stride_granules)
                .is_none_or(|span| span > limit - 1 - start_granule)
            || usize::from(class) >= SMALL_CLASS_COUNT
        {
            return false;
        }
        let mut granule = start_granule;
        let mut remaining = count;
        while remaining != 0 {
            let leaf_room = LEAF_GRANULES - 1 - granule % LEAF_GRANULES;
            // `min(remaining, leaf_room / stride + 1)`; the bound above makes
            // `(remaining - 1) * stride` overflow-free.
            let group = if (remaining - 1) * stride_granules <= leaf_room {
                remaining
            } else {
                leaf_room / stride_granules + 1
            };
            if !self.prepare_leaf_only(granule) {
                return false;
            }
            #[cfg(all(feature = "internals", feature = "bench-internals"))]
            if Self::fail_prepare_range(group - 1) {
                return false;
            }
            granule += group * stride_granules;
            remaining -= group;
        }
        true
    }

    /// Resolve a cursor once at a prepared leaf boundary for grouped issue.
    #[inline]
    pub(crate) fn prepared_cursor(&self, granule: usize) -> Option<LeafCursor> {
        self.resolve_leaf(granule)
    }

    /// # Safety
    /// `granule_in_leaf` is in bounds for the selected leaf's 256 atomics.
    ///
    /// Fresh-monotonic grouped bump-carve issue ONLY (task #256 grow64 hot
    /// path): the body is the original leaf Release store and NOTHING else —
    /// no tile-record load and no `clear_tile_if_this_start`. Soundness: the
    /// grouped caller (`RoutedIssueRun::issue_fresh_run`) issues only
    /// freshly carved, never-previously-issued bump starts in ascending run
    /// strides, so no stale >= 1 KiB record can name them (newly carved
    /// slots are not prior starts); when a segment bump is reused after
    /// retained decommit, `reset_class_codes` clears promoted leaf slots
    /// BEFORE tile slots with Release stores (§4.7 leaf-first order), so a
    /// stale tile record cannot survive into the reused bump — by the time a
    /// leaf byte can be reissued there, the tile slot is already zero. The
    /// same-tile protection stays where free-list / non-monotonic semantics
    /// require it: per-block `issue_in` and scalar `issue` still run
    /// `clear_tile_if_this_start` before their leaf-byte store (§4.2.2).
    #[inline]
    pub(crate) unsafe fn issue_local(
        &self,
        cursor: &LeafCursor,
        granule_in_leaf: usize,
        class: u8,
    ) {
        debug_assert!(granule_in_leaf < LEAF_GRANULES);
        debug_assert!(usize::from(class) < SMALL_CLASS_COUNT);
        // SAFETY: cursor owns a published leaf and granule_in_leaf is supplied
        // by the caller's ascending leaf group.
        unsafe { &*cursor.leaf.as_ptr().add(granule_in_leaf) }.store(class + 1, Ordering::Release);
    }

    /// `issue_local` for the `count` fresh starts `lo, lo + stride, ..` of the
    /// cursor's leaf (a third run of a page under `class-run-records`).
    #[cfg(feature = "class-run-records")]
    fn issue_local_run(
        &self,
        cursor: &LeafCursor,
        lo: usize,
        stride: usize,
        count: usize,
        class: u8,
    ) {
        assert!(lo + count.saturating_sub(1) * stride < LEAF_GRANULES);
        for i in 0..count {
            // SAFETY: asserted above, every start lies in the cursor's leaf.
            unsafe { self.issue_local(cursor, lo + i * stride, class) };
        }
    }

    /// Per-block batch issue: one Release store, no promotion and no prepared
    /// re-check (that is the point of the run hoist).
    #[inline]
    #[cfg_attr(feature = "class-run-records", allow(dead_code))]
    pub(crate) fn issue_in(&self, cursor: &LeafCursor, granule: usize, class: u8) {
        debug_assert_eq!(cursor.leaf_idx(), LeafCursor::leaf_index(granule));
        debug_assert!(usize::from(class) < SMALL_CLASS_COUNT);
        debug_assert!(granule < LEAVES * LEAF_GRANULES);
        // Same-tile transition guard, kept ONLY here and in scalar `issue`
        // (task #256 §4.2.2): the free-list / non-monotonic reissue path can
        // hit a stale >= 1 KiB record naming this start; the grouped fresh
        // monotonic `issue_local` cannot (see its safety doc).
        self.clear_tile_if_this_start(granule);
        // SAFETY: the cursor's leaf pointer was Release-published by the
        // owner's promotion and stays owned through the route's last pin,
        // exactly like `issue()`'s deref; the run holds `&self`, so the leaf
        // cannot be dropped mid-run.
        unsafe { &*cursor.leaf.as_ptr().add(granule % LEAF_GRANULES) }
            .store(class + 1, Ordering::Release);
    }

    pub(crate) fn issue(&self, granule: usize, class: u8) -> bool {
        if granule >= LEAVES * LEAF_GRANULES || usize::from(class) >= SMALL_CLASS_COUNT {
            return false;
        }
        // Tile-mode issue (task #256 §4.2.1): exactly one Release record store
        // per tile, before the caller's publish. No leaf access at all.
        if tile_mode(class) {
            self.issue_tile(granule, class);
            return true;
        }
        #[cfg(feature = "class-run-records")]
        if let Some(issued) = self.issue_start(granule, class) {
            return issued;
        }
        // < 1 KiB reissue into a tile that may still name this start as a
        // stale >= 1 KiB record: clear-on-local-match, then the leaf byte
        // (task #256 §4.2.2).
        self.clear_tile_if_this_start(granule);
        let leaf = granule / LEAF_GRANULES;
        let mixed = self.mixed[leaf].load(Ordering::Acquire);
        if mixed.is_null() {
            // Commit-time issue never promotes: the owner's fallible prepare
            // must have spilled this leaf first (the commit guard aborts
            // otherwise, so this is unreachable on protocol-correct paths).
            return false;
        }
        // SAFETY: the owner published a fully initialized 256-atomic
        // System leaf, retained until the final route pin drops.
        unsafe { &*mixed.add(granule % LEAF_GRANULES) }.store(class + 1, Ordering::Release);
        true
    }

    pub(crate) fn encoded(&self, granule: usize) -> u8 {
        // Runs first: a start not yet copied is coded nowhere else.
        #[cfg(feature = "class-run-records")]
        {
            let code = self.run_word(granule / LEAF_GRANULES).code(granule);
            if code != 0 {
                return code;
            }
        }
        self.leaf_code(granule)
    }

    /// The code in the tile record or leaf byte; the whole lookup without
    /// `class-run-records`.
    #[inline(always)]
    pub(crate) fn leaf_code(&self, granule: usize) -> u8 {
        // Unified reader (task #256 §4.3): Acquire tile-record load on every
        // query (index granule/64 regardless of the local granule); the exact
        // local check makes interior granules and coexisting < 1 KiB starts
        // fall back to the leaf path, which answers them exactly as today.
        let record = self.tile_record(granule);
        if record != 0
            && usize::from(record >> 6) == granule % TILE_GRANULES
            && (record & 0x3F) != 0
        {
            return (record & 0x3F) as u8;
        }
        let leaf = granule / LEAF_GRANULES;
        let mixed = self.mixed[leaf].load(Ordering::Acquire);
        if mixed.is_null() {
            // A never-promoted leaf has no issued start granule.
            0
        } else {
            // SAFETY: the mixed leaf was initialized before its Release
            // publication and remains owned through this route's last pin.
            unsafe { &*mixed.add(granule % LEAF_GRANULES) }.load(Ordering::Acquire)
        }
    }

    #[cfg(feature = "internals")]
    pub(crate) fn mixed_count(&self) -> usize {
        self.mixed
            .iter()
            .filter(|p| !p.load(Ordering::Acquire).is_null())
            .count()
    }

    /// Exhaustive-zero-state surface (`SmallSidecar`'s internals test
    /// accessors forward these): raw leaf-presence word `word` — all-zero
    /// in the documented initial state, before any promotion.
    #[cfg(feature = "internals")]
    pub(crate) fn presence_word_for_test(&self, word: usize) -> u64 {
        assert!(word < PRESENT_WORDS);
        self.present[word].load(Ordering::Acquire)
    }

    /// Exhaustive-zero-state surface: raw mixed-leaf slot address for
    /// `leaf` — null (`0`) in the documented initial state.
    #[cfg(feature = "internals")]
    pub(crate) fn mixed_slot_addr_for_test(&self, leaf: usize) -> usize {
        assert!(leaf < LEAVES);
        self.mixed[leaf].load(Ordering::Acquire) as usize
    }

    /// Exhaustive-zero-state surface: raw chunk-slot address for `chunk` —
    /// null (`0`) in the documented initial state.
    #[cfg(feature = "internals")]
    pub(crate) fn chunk_slot_addr_for_test(&self, chunk: usize) -> usize {
        assert!(chunk < CHUNKS);
        self.chunks[chunk].load(Ordering::Acquire) as usize
    }

    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    pub(crate) fn fail_spill_after(count: usize) {
        let _ = FAIL_NEXT_SPILLS.try_with(|n| n.set(0));
        let _ = FAIL_SPILL_AFTER.try_with(|n| n.set(count));
    }

    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    pub(crate) fn fail_next_spills(count: usize) {
        let _ = FAIL_SPILL_AFTER.try_with(|n| n.set(0));
        let _ = FAIL_NEXT_SPILLS.try_with(|n| n.set(count));
    }

    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    pub(crate) fn spill_failures_remaining() -> usize {
        FAIL_NEXT_SPILLS.try_with(Cell::get).unwrap_or(0)
    }

    /// Per-block prepare fault point for batch runs: a same-leaf block skips
    /// `prepare_leaf`, so the run consumes the `fail_prepare_after` countdown
    /// here to keep the injected refusal on the same block as the scalar path.
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    #[cfg_attr(feature = "class-run-records", allow(dead_code))]
    pub(crate) fn fail_prepare_injected() -> bool {
        FAIL_PREPARE_AFTER
            .try_with(Self::fail_countdown)
            .unwrap_or(false)
    }

    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    pub(crate) fn fail_prepare_remaining() -> usize {
        FAIL_PREPARE_AFTER.try_with(Cell::get).unwrap_or(0)
    }

    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    pub(crate) fn fail_prepare_after(count: usize) {
        let _ = FAIL_PREPARE_AFTER.try_with(|n| n.set(count));
    }

    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    fn fail_prepare_range(count: usize) -> bool {
        FAIL_PREPARE_AFTER
            .try_with(|n| {
                let left = n.get();
                if left == 0 {
                    false
                } else if left <= count {
                    n.set(0);
                    true
                } else {
                    n.set(left - count);
                    false
                }
            })
            .unwrap_or(false)
    }

    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    fn fail_countdown(n: &Cell<usize>) -> bool {
        let left = n.get();
        if left != 0 {
            n.set(left - 1);
        }
        left == 1
    }

    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    fn fail_next(n: &Cell<usize>) -> bool {
        let left = n.get();
        if left != 0 {
            n.set(left - 1);
        }
        left != 0
    }

    #[cfg(feature = "internals")]
    pub(crate) fn record_alloc(bytes: usize, zeroed: bool) {
        ALLOC_BYTES.fetch_add(bytes, Ordering::Relaxed);
        if zeroed {
            ZEROED_BYTES.fetch_add(bytes, Ordering::Relaxed);
        }
        ALLOC_COUNT.fetch_add(1, Ordering::Relaxed);
    }

    #[cfg(feature = "internals")]
    pub(crate) fn record_free(bytes: usize) {
        FREE_BYTES.fetch_add(bytes, Ordering::Relaxed);
        FREE_COUNT.fetch_add(1, Ordering::Relaxed);
    }

    /// Returns every slab chunk to System. Drop-only: `&mut self` is
    /// exclusive, so Relaxed loads of the chunk pointers are sufficient, and
    /// the leaves inside a chunk are never freed individually.
    fn free_chunks(&mut self) {
        let layout = Layout::array::<AtomicU8>(CHUNK_BYTES)
            .unwrap_or_else(|_| fatal(b"leaf_classes: sidecar bitmap layout overflow\n"));
        for (chunk, slot) in self.chunks.iter().enumerate() {
            let ptr = slot.load(Ordering::Relaxed);
            if !ptr.is_null() {
                if from_pool(chunk) {
                    // SAFETY: promotion stored a pool chunk in every non-null
                    // slot from `POOL_FROM_CHUNK` on; Drop runs after unlink,
                    // so no scanner or pin still references its leaves.
                    unsafe { pool_give(ptr.cast()) };
                } else {
                    // SAFETY: promotion stored a genuine System allocation with
                    // this layout in every non-null slot below `POOL_FROM_CHUNK`;
                    // Drop runs after unlink, so no scanner or pin still
                    // references its leaves.
                    unsafe { System.dealloc(ptr.cast(), layout) };
                }
                #[cfg(feature = "internals")]
                Self::record_chunk_free();
            }
        }
    }

    #[cfg(feature = "internals")]
    fn record_chunk_alloc() {
        CHUNK_ALLOC_COUNT.fetch_add(1, Ordering::Relaxed);
    }

    #[cfg(feature = "internals")]
    fn record_chunk_free() {
        CHUNK_FREE_COUNT.fetch_add(1, Ordering::Relaxed);
    }

    /// Actual System chunk requests: (chunk allocations, chunk frees). Unlike
    /// `system_totals`, which counts one logical request per promoted leaf.
    #[cfg(feature = "internals")]
    pub(crate) fn chunk_totals() -> (usize, usize) {
        (
            CHUNK_ALLOC_COUNT.load(Ordering::Relaxed),
            CHUNK_FREE_COUNT.load(Ordering::Relaxed),
        )
    }

    #[cfg(feature = "internals")]
    pub(crate) fn system_totals() -> (usize, usize, usize, usize, usize) {
        (
            ALLOC_BYTES.load(Ordering::Relaxed),
            ZEROED_BYTES.load(Ordering::Relaxed),
            FREE_BYTES.load(Ordering::Relaxed),
            ALLOC_COUNT.load(Ordering::Relaxed),
            FREE_COUNT.load(Ordering::Relaxed),
        )
    }
}

impl Drop for ClassLeaves {
    fn drop(&mut self) {
        for (word, bits) in self.present.iter().enumerate() {
            let mut bits = bits.load(Ordering::Relaxed);
            while bits != 0 {
                let leaf = word * 64 + bits.trailing_zeros() as usize;
                bits &= bits - 1;
                let ptr = self.mixed[leaf].load(Ordering::Relaxed);
                debug_assert!(
                    !ptr.is_null(),
                    "present bit without a leaf pointer: leaf {leaf}"
                );
                // The leaf itself lives in a slab chunk, freed below.
                #[cfg(feature = "internals")]
                Self::record_free(LEAF_GRANULES);
            }
        }
        self.free_chunks();
        #[cfg(debug_assertions)]
        for (leaf, slot) in self.mixed.iter().enumerate() {
            let present =
                self.present[leaf / 64].load(Ordering::Relaxed) & (1u64 << (leaf % 64)) != 0;
            debug_assert_eq!(
                present,
                !slot.load(Ordering::Relaxed).is_null(),
                "leaf presence invariant broken: leaf {leaf}"
            );
        }
    }
}
