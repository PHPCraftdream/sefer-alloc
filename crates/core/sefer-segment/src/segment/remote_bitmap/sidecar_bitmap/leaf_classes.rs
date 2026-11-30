//! Owner-written class codes in 4 KiB leaves. A class code is stored ONLY in
//! the start granule of an issued block; interior and never-issued granules
//! read 0, so a producer's terminal publication (Acquire, before the
//! pending-bit RMW) drops foreign frees of interior pointers without reading
//! segment state. Producers never write them.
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

use super::{AtomicPtr, AtomicU64, AtomicU8, Ordering};
use crate::alloc_core::fatal::fatal;
use crate::alloc_core::size_classes::SMALL_CLASS_COUNT;

const LEAF_GRANULES: usize = 256;
const LEAVES: usize = 1024;
const PRESENT_WORDS: usize = LEAVES / u64::BITS as usize;
/// Leaves carved from one System request: a filled segment promotes every
/// leaf, so a request per leaf costs ~1k allocations (and as many frees at
/// unlink) per segment cycle.
const CHUNK_LEAVES: usize = 16;
const CHUNK_BYTES: usize = CHUNK_LEAVES * LEAF_GRANULES;
const CHUNKS: usize = LEAVES / CHUNK_LEAVES;

/// First slab-chunk index served by the process-wide huge-page-eligible leaf
/// pool (`leaf_pool`); chunks below it come from `System`, so a heap with few
/// promoted leaves keeps the lean 4 KiB behaviour. `usize::MAX` disables the
/// pool (the sweep's pool-off arm); non-Linux, miri and loom builds never use
/// it (`from_pool`). 4 was measured against 16 and "off"
/// (`docs/perf/P253_G1_LEAFPOOL_LINUX.md`); the `// SWEEP` marker is what
/// `.github/workflows/g1-leafpool-paired.yml` rewrites.
#[cfg(all(target_os = "linux", not(miri), not(loom)))]
const POOL_FROM_CHUNK: usize = 4; // SWEEP

/// Whether chunk `chunk` of a table comes from the pool.
#[cfg(all(target_os = "linux", not(miri), not(loom)))]
const fn from_pool(chunk: usize) -> bool {
    chunk >= POOL_FROM_CHUNK
}
#[cfg(not(all(target_os = "linux", not(miri), not(loom))))]
const fn from_pool(_chunk: usize) -> bool {
    false
}

/// Process-wide pool of `CHUNK_BYTES` leaf chunks carved from 2 MiB aligned
/// slabs that are advised `MADV_HUGEPAGE`: one huge fault instead of 512 small
/// ones for the sidecar class-code tables of dense heaps. Free chunks are kept
/// on an intrusive list (the first word of a free chunk links the next), so the
/// pool never allocates through the global allocator. Slabs live for the
/// process; chunks are recycled by `give`.
#[cfg(all(target_os = "linux", not(miri), not(loom)))]
mod leaf_pool {
    use super::CHUNK_BYTES;
    use std::sync::Mutex;

    const SLAB_BYTES: usize = 2 * 1024 * 1024;

    struct Pool {
        free: *mut u8,
        cur: *mut u8,
        left: usize,
    }

    // SAFETY: the pointers name process-lifetime slab memory that only this
    // module touches, always under the lock.
    unsafe impl Send for Pool {}

    static POOL: Mutex<Pool> = Mutex::new(Pool {
        free: core::ptr::null_mut(),
        cur: core::ptr::null_mut(),
        left: 0,
    });

    /// A `CHUNK_BYTES` chunk (fresh OS pages or recycled), or null when the OS
    /// refuses a slab.
    pub(super) fn take() -> *mut u8 {
        let mut p = POOL.lock().unwrap_or_else(|e| e.into_inner());
        if !p.free.is_null() {
            let chunk = p.free;
            // SAFETY: a free chunk is pool-owned, CHUNK_BYTES long, and its
            // first word holds the next free chunk (written by `give`).
            p.free = unsafe { chunk.cast::<*mut u8>().read() };
            return chunk;
        }
        if p.left == 0 {
            let Some(slab) = aligned_vmem::reserve_aligned(SLAB_BYTES, SLAB_BYTES) else {
                return core::ptr::null_mut();
            };
            let _ = slab.advise_huge_pages();
            // Process-lifetime slab: the reservation is deliberately never released.
            let (base, _, _) = slab.into_parts();
            p.cur = base;
            p.left = SLAB_BYTES;
        }
        let chunk = p.cur;
        // SAFETY: `left >= CHUNK_BYTES`, so the carve stays inside the slab.
        p.cur = unsafe { chunk.add(CHUNK_BYTES) };
        p.left -= CHUNK_BYTES;
        chunk
    }

    /// Return a chunk taken by `take`.
    ///
    /// # Safety
    /// `chunk` came from `take`, is not referenced any more and is given back once.
    pub(super) unsafe fn give(chunk: *mut u8) {
        let mut p = POOL.lock().unwrap_or_else(|e| e.into_inner());
        // SAFETY: the caller grants exclusive ownership of the chunk; its first
        // word becomes the free-list link.
        unsafe { chunk.cast::<*mut u8>().write(p.free) };
        p.free = chunk;
    }
}

#[cfg(all(target_os = "linux", not(miri), not(loom)))]
use leaf_pool::{give as pool_give, take as pool_take};
#[cfg(not(all(target_os = "linux", not(miri), not(loom))))]
fn pool_take() -> *mut u8 {
    core::ptr::null_mut()
}
#[cfg(not(all(target_os = "linux", not(miri), not(loom))))]
unsafe fn pool_give(_chunk: *mut u8) {}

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
}

impl ClassLeaves {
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
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        if FAIL_PREPARE_AFTER
            .try_with(Self::fail_countdown)
            .unwrap_or(false)
        {
            return false;
        }
        if self.prepared(granule, class) {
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
                pool_take().cast::<AtomicU8>()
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
    /// starts. The caller's range geometry is validated before division.
    #[inline]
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
        if start_granule >= limit
            || stride_granules == 0
            || count - 1 > (limit - 1 - start_granule) / stride_granules
            || usize::from(class) >= SMALL_CLASS_COUNT
        {
            return false;
        }
        let mut granule = start_granule;
        let mut remaining = count;
        while remaining != 0 {
            let in_leaf = granule % LEAF_GRANULES;
            let group = remaining.min((LEAF_GRANULES - 1 - in_leaf) / stride_granules + 1);
            if !self.prepare(granule, class) {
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

    /// Per-block batch issue: one Release store, no promotion and no prepared
    /// re-check (that is the point of the run hoist).
    #[inline]
    pub(crate) fn issue_in(&self, cursor: &LeafCursor, granule: usize, class: u8) {
        debug_assert_eq!(cursor.leaf_idx(), LeafCursor::leaf_index(granule));
        debug_assert!(usize::from(class) < SMALL_CLASS_COUNT);
        debug_assert!(granule < LEAVES * LEAF_GRANULES);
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
