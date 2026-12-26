//! Owner-only route handles, allocated through System to avoid `GlobalAlloc` recursion.
#![allow(unsafe_code)]

use core::ptr;
#[cfg(feature = "bench-internals")]
use core::sync::atomic::{AtomicUsize, Ordering};
use std::alloc::{GlobalAlloc, Layout, System};

// Diagnostic totals only, never publication/synchronization. Snapshots are
// meaningful at quiescent checkpoints; totals wrap like AtomicUsize::fetch_add.
#[cfg(feature = "bench-internals")]
static SYSTEM_TOTALS: [AtomicUsize; 4] = [const { AtomicUsize::new(0) }; 4];

use crate::alloc_core::fatal::fatal;
use crate::alloc_core::node::Node;
use crate::alloc_core::os::SEGMENT;
use crate::alloc_core::remote_bitmap::{ClassLeaves, LeafCursor};
use crate::alloc_core::segment_header::SegmentHeader;
use crate::alloc_core::segment_header::SegmentKind;
use crate::alloc_core::segment_route::{RouteDirectory, RouteKind, RouteRegistration, RouteScan};
use crate::alloc_core::size_classes::MIN_BLOCK;

use super::issue_transaction::IssueTransaction;
use super::MAX_SEGMENTS;

pub(super) struct RouteSlots {
    slots: *mut Option<RouteRegistration<'static>>,
    cap: usize,
    owner: usize,
}

impl RouteSlots {
    #[cfg(feature = "bench-internals")]
    pub(super) fn system_totals() -> (usize, usize, usize, usize) {
        (
            SYSTEM_TOTALS[0].load(Ordering::Relaxed),
            SYSTEM_TOTALS[1].load(Ordering::Relaxed),
            SYSTEM_TOTALS[2].load(Ordering::Relaxed),
            SYSTEM_TOTALS[3].load(Ordering::Relaxed),
        )
    }

    #[cfg(feature = "bench-internals")]
    pub(super) fn slot_bytes() -> usize {
        core::mem::size_of::<Option<RouteRegistration<'static>>>()
    }

    #[cfg_attr(feature = "numa-aware", allow(dead_code))]
    pub(super) fn owner(&self) -> usize {
        self.owner
    }

    pub(super) fn new(owner: u32, primordial: *mut u8, segment_len: usize) -> Option<Self> {
        let mut slots = Self {
            slots: ptr::null_mut(),
            cap: 0,
            owner: owner as usize,
        };
        let route = slots.prepare(
            1,
            primordial,
            segment_len,
            SegmentKind::Primordial,
            primordial,
            0,
        )?;
        slots.put(0, route);
        Some(slots)
    }

    fn ensure_capacity(&mut self, needed: usize) -> Option<()> {
        if needed <= self.cap {
            return Some(());
        }
        let cap = needed.checked_next_power_of_two()?.max(8);
        if cap > MAX_SEGMENTS {
            return None;
        }
        let layout = Layout::array::<Option<RouteRegistration<'static>>>(cap).ok()?;
        // SAFETY: System bypasses the installed global allocator. The allocation
        // is private until every slot has been initialized below.
        let fresh = unsafe { System.alloc(layout) }.cast::<Option<RouteRegistration<'static>>>();
        if fresh.is_null() {
            return None;
        }
        #[cfg(feature = "bench-internals")]
        {
            SYSTEM_TOTALS[0].fetch_add(1, Ordering::Relaxed);
            SYSTEM_TOTALS[2].fetch_add(layout.size(), Ordering::Relaxed);
        }
        for i in 0..cap {
            // SAFETY: i < cap, the allocation has the exact Option layout,
            // and each slot is written once before any read.
            unsafe { fresh.add(i).write(None) };
        }
        for i in 0..self.cap {
            // SAFETY: owner-exclusive access; old[i] is initialized and moved
            // exactly once into initialized fresh[i]. None has no destructor.
            unsafe { fresh.add(i).write(self.slots.add(i).read()) };
        }
        if self.cap != 0 {
            let old_layout = Layout::array::<Option<RouteRegistration<'static>>>(self.cap)
                .unwrap_or_else(|_| fatal(b"route_slots: route-slot array layout overflow\n"));
            // SAFETY: all handles were moved; System owns this exact allocation.
            unsafe { System.dealloc(self.slots.cast(), old_layout) };
            #[cfg(feature = "bench-internals")]
            {
                SYSTEM_TOTALS[1].fetch_add(1, Ordering::Relaxed);
                SYSTEM_TOTALS[3].fetch_add(old_layout.size(), Ordering::Relaxed);
            }
        }
        self.slots = fresh;
        self.cap = cap;
        Some(())
    }

    pub(super) fn prepare(
        &mut self,
        needed: usize,
        base: *mut u8,
        len: usize,
        kind: SegmentKind,
        payload: *mut u8,
        slot: u32,
    ) -> Option<RouteRegistration<'static>> {
        self.ensure_capacity(needed)?;
        let kind = match kind {
            SegmentKind::Primordial => RouteKind::Primordial,
            SegmentKind::Small => RouteKind::Small,
            SegmentKind::Large => RouteKind::Large,
            SegmentKind::Unknown => return None,
        };
        RouteDirectory::global()
            .register_route(base, len, payload, self.owner, kind, slot)
            .ok()
    }

    pub(in super::super) fn payload(&self, index: usize) -> usize {
        if index >= self.cap {
            fatal(b"route_slots: payload index out of range\n");
        }
        // SAFETY: owner-only access to an initialized slot, index < cap.
        unsafe { &*self.slots.add(index) }
            .as_ref()
            .unwrap_or_else(|| fatal(b"route_slots: payload of empty route slot\n"))
            .payload()
    }

    pub(super) fn put(&mut self, index: usize, route: RouteRegistration<'static>) {
        if index >= self.cap {
            fatal(b"route_slots: put index out of range\n");
        }
        // SAFETY: owner-only access, initialized slot, and index < cap.
        let slot = unsafe { &mut *self.slots.add(index) };
        if slot.is_some() {
            fatal(b"route_slots: put into occupied route slot\n");
        }
        *slot = Some(route);
    }

    /// SC-6 owner half: re-arm the live small route in slot `index`.
    #[cfg_attr(feature = "numa-aware", allow(dead_code))]
    pub(super) fn arm_small(&self, index: usize, base: *mut u8) {
        if index >= self.cap {
            fatal(
                b"route_slots: arm index out of range
",
            );
        }
        // SAFETY: owner-only access to an initialized slot in the live array.
        let route = unsafe { &*self.slots.add(index) }
            .as_ref()
            .unwrap_or_else(|| {
                fatal(
                    b"route_slots: arm on empty route slot
",
                )
            });
        if route.root() != base {
            fatal(
                b"route_slots: arm base does not match route root
",
            );
        }
        route.arm_ingress();
        // Only notified drains arm, so single-threaded drains never copy.
        #[cfg(feature = "class-run-records")]
        if let Some(sidecar) = route.small_sidecar() {
            // SAFETY: `base` is the matching route's root, a live segment of
            // this owner with an initialized header.
            let bump =
                unsafe { crate::alloc_core::segment_header::SegmentMeta::new(base) }.bump_of();
            sidecar.classes().note_foreign_drain(bump);
        }
    }

    pub(super) fn issue_small(&self, index: usize, base: *mut u8, offset: u32, class: u8) {
        if index >= self.cap {
            fatal(b"route_slots: issue_small index out of range\n");
        }
        // SAFETY: owner-only access to an initialized slot in the live array.
        let route = unsafe { &*self.slots.add(index) }
            .as_ref()
            .unwrap_or_else(|| fatal(b"route_slots: issue_small on empty route slot\n"));
        // Commit cannot allocate: the owner completed every fallible prepare.
        if route.root() != base
            || !route
                .small_sidecar()
                .is_some_and(|sidecar| sidecar.prepared(offset, class))
            || !route.issue_small(offset, class)
        {
            fatal(b"route_slots: small issue commit rejected\n");
        }
    }

    #[cfg_attr(not(debug_assertions), inline(always))]
    pub(super) fn prepare_small_issue(
        &self,
        index: usize,
        base: *mut u8,
        offset: u32,
        class: u8,
    ) -> Option<IssueTransaction> {
        if index >= self.cap {
            fatal(b"route_slots: prepare index out of range\n");
        }
        // SAFETY: owner-only access to an initialized live route slot.
        let route = unsafe { &*self.slots.add(index) }
            .as_ref()
            .unwrap_or_else(|| fatal(b"route_slots: prepare on empty route slot\n"));
        if route.root() != base {
            fatal(b"route_slots: prepare base does not match route root\n");
        }
        let prepared = route.prepare_small(offset, class);
        if !prepared && route.small_sidecar().is_none() {
            fatal(b"route_slots: prepare_small failed without sidecar\n");
        }
        prepared.then_some(IssueTransaction::prepared(index, base, offset, class))
    }

    // `#[inline]` keeps this setup caller-local for `AllocCore::try_carve_batch`.
    // Without the tuned set after crate extraction, LLVM emitted ~2 more
    // instructions per block in the issue loop. CI ghost-zero-cost probe Ir
    // selected this set; remeasure before changing it.
    /// Run-level twin of [`Self::prepare_small_issue`]: the fatal guards (live
    /// slot, matching root, Small sidecar) run ONCE per refill batch; the
    /// per-block OOM moves to `RoutedIssueRun::prepare_for` (leaf changes).
    #[inline]
    pub(super) fn prepare_small_issue_run(
        &self,
        base: *mut u8,
        class: u8,
        block_size: usize,
    ) -> RoutedIssueRun<'_> {
        // SAFETY: `base` is the aligned base of a live registered segment
        // with an initialized header (owner-side issue path).
        let index = unsafe { SegmentHeader::segment_id_at(base) } as usize;
        if index >= self.cap {
            fatal(b"route_slots: issue run index out of range\n");
        }
        // SAFETY: owner-only access to an initialized live route slot.
        let route = unsafe { &*self.slots.add(index) }
            .as_ref()
            .unwrap_or_else(|| fatal(b"route_slots: issue run on empty route slot\n"));
        if route.root() != base {
            fatal(b"route_slots: issue run base does not match route root\n");
        }
        let sidecar = route
            .small_sidecar()
            .unwrap_or_else(|| fatal(b"route_slots: issue run on non-Small route\n"));
        // The caller passes this class's already-resolved size.
        let tile_mode = usize::from(class) < crate::alloc_core::size_classes::SMALL_CLASS_COUNT
            && block_size >= 1024;
        RoutedIssueRun {
            classes: sidecar.classes(),
            class,
            cursor: None,
            tile_mode,
            #[cfg(feature = "class-run-records")]
            first_word: 0,
        }
    }

    pub(super) fn scan_small_from(
        &self,
        index: usize,
        base: *mut u8,
        high_water: usize,
        word: usize,
    ) -> Option<RouteScan<'_>> {
        if index >= self.cap {
            fatal(b"route_slots: scan index out of range\n");
        }
        // SAFETY: owner-only read of an initialized live route slot.
        let route = unsafe { &*self.slots.add(index) }
            .as_ref()
            .unwrap_or_else(|| fatal(b"route_slots: scan on empty route slot\n"));
        if route.root() != base {
            fatal(b"route_slots: scan base does not match route root\n");
        }

        let sidecar = route.small_sidecar()?;
        // B4 U31 trigger observer (OPEN_ITEMS item 90): pure Relaxed
        // fetch_adds; no RMW on `Entry.refs` and no ordering effect on the
        // scan path. Base `refs` is 1 (owner reference); == 1 means no pins
        // (including R1 TLS pin-cache pins) are held anywhere.
        #[cfg(feature = "bench-internals")]
        {
            use core::sync::atomic::Ordering;
            crate::alloc_core::B4_U31_SCAN_SEGMENTS.fetch_add(1, Ordering::Relaxed);
            if route.dbg_entry_refs_relaxed() == 1 {
                crate::alloc_core::B4_U31_SCAN_HOLDERS_BASE.fetch_add(1, Ordering::Relaxed);
            }
        }
        sidecar.scan_from(high_water, word)
    }

    pub(super) fn claim_large_pending(&self, index: usize, base: *mut u8) -> bool {
        if index >= self.cap {
            fatal(b"route_slots: claim index out of range\n");
        }
        // SAFETY: owner-only read of an initialized live route slot.
        let route = unsafe { &*self.slots.add(index) }
            .as_ref()
            .unwrap_or_else(|| fatal(b"route_slots: claim on empty route slot\n"));
        if route.root() != base {
            fatal(b"route_slots: claim base does not match route root\n");
        }
        route.claim_large_pending().is_some()
    }

    /// Owner-only retained-decommit reset (task #256 §4.7): clear the sidecar
    /// class state of the live Small route in slot `index`, validated against
    /// `base`. Owner route-slot path only — never a global directory scan.
    pub(super) fn reset_small_sidecar(&self, index: usize, base: *mut u8) {
        if index >= self.cap {
            fatal(b"route_slots: sidecar reset index out of range\n");
        }
        // SAFETY: owner-only access to an initialized live route slot.
        let route = unsafe { &*self.slots.add(index) }
            .as_ref()
            .unwrap_or_else(|| fatal(b"route_slots: sidecar reset on empty route slot\n"));
        if route.root() != base {
            fatal(b"route_slots: sidecar reset base does not match route root\n");
        }
        let sidecar = route
            .small_sidecar()
            .unwrap_or_else(|| fatal(b"route_slots: sidecar reset on non-Small route\n"));
        sidecar.reset_class_codes();
    }

    pub(super) fn remove(&mut self, index: usize) {
        if index >= self.cap {
            fatal(b"route_slots: remove index out of range\n");
        }
        // SAFETY: owner-only access to an initialized slot in the live array.
        let slot = unsafe { &mut *self.slots.add(index) };
        if slot.take().is_none() {
            fatal(b"route_slots: remove of empty route slot\n");
        }
    }

    pub(super) fn close_all(&mut self) {
        for i in 0..self.cap {
            // SAFETY: owner-only access to initialized slots in the live array.
            let slot = unsafe { &mut *self.slots.add(i) };
            let _ = slot.take();
        }
    }
}

/// Whole-batch issue run over one route's class leaves: the fatal route
/// guards run once in [`RouteSlots::prepare_small_issue_run`], leaf backing
/// is resolved once per 256-granule leaf CHANGE, and each block costs one
/// Release store ([`Self::commit`]).
pub(super) struct RoutedIssueRun<'a> {
    classes: &'a ClassLeaves,
    class: u8,
    cursor: Option<LeafCursor>,
    /// Tile-mode classification of `class`, computed ONCE at construction
    /// (task #256 grow64 hot path): the per-block loops below read the cached
    /// bool instead of re-evaluating the size threshold (§3.4/§4.6).
    tile_mode: bool,
    /// The first page's run word planned by `prepare_range`, taken by
    /// `issue_fresh_run`; 0 = its starts are coded in the prepared leaf.
    #[cfg(feature = "class-run-records")]
    first_word: u64,
}

impl RoutedIssueRun<'_> {
    #[cfg(not(feature = "class-run-records"))]
    /// Tile-mode predicate for this run's class (task #256 §3.4/§4.6): the
    /// cutoff is the class's block size (>= 1024 B), never a class index.
    /// Tile runs bypass every leaf operation (no promote, no cursor, no leaf
    /// stores); their only mutation is the owner's Release tile-record store.
    /// The predicate is evaluated ONCE in `prepare_small_issue_run` and
    /// cached in `Self::tile_mode`; per-block code reads the cached bool.
    // These `#[inline]` hints give `AllocCore::try_carve_batch` caller-local
    // copies for block issue. Without the tuned set after crate extraction,
    // LLVM emitted ~2 more instructions per block. CI ghost-zero-cost probe
    // Ir selected these methods, not the whole impl; remeasure before changes.
    /// Fallible per-block half: promote the block's leaf if the run has not
    /// seen it yet (OOM-shaped `false`, same as the per-block prepare).
    #[inline]
    pub(super) fn prepare_for(&mut self, offset: u32) -> bool {
        let off = offset as usize;
        let granule = off / MIN_BLOCK;
        if off >= SEGMENT || !off.is_multiple_of(MIN_BLOCK) {
            return false;
        }
        // Tile-mode run (>= 4 KiB per-block preflight reaches here through
        // `IssueRun::prepare_for`): geometry is the only validation and the
        // tile store is infallible, so the per-block prepare is a tautology —
        // no leaf promotion, no resource failure (task #256 §3.4).
        if self.tile_mode {
            return true;
        }
        // The hoist: same-leaf blocks cost two shifts + compare, zero atomics.
        if self
            .cursor
            .as_ref()
            .is_some_and(|c| c.leaf_idx() == LeafCursor::leaf_index(granule))
        {
            #[cfg(all(feature = "internals", feature = "bench-internals"))]
            if ClassLeaves::fail_prepare_injected() {
                return false;
            }
            return true;
        }
        match self.classes.prepare_leaf(granule, self.class) {
            Some(cursor) => {
                self.cursor = Some(cursor);
                true
            }
            None => false,
        }
    }

    /// Prepare all start leaves in ascending order before any issue mutation.
    #[inline]
    pub(super) fn prepare_range(&mut self, start: u32, stride: u32, count: usize) -> bool {
        if count == 0 {
            return true;
        }
        if start as usize >= SEGMENT
            || !(start as usize).is_multiple_of(MIN_BLOCK)
            || (stride as usize) < MIN_BLOCK
            || !(stride as usize).is_multiple_of(MIN_BLOCK)
            // `count - 1 > (SEGMENT - 1 - start) / stride`, div-free (P590):
            // `a > b / s` ⟺ `a * s > b` for `s > 0`; overflow is `>` too.
            || (count - 1)
                .checked_mul(stride as usize)
                .is_none_or(|span| span > SEGMENT - 1 - start as usize)
        {
            return false;
        }
        // Tile-mode grouped preflight (task #256 §3.4): the full range
        // geometry is validated above and the tile-record store is
        // infallible, so there is NO resource failure to preflight — return
        // true without touching leaves (leaf promote is bypassed).
        if self.tile_mode {
            return true;
        }
        let granule = start as usize / MIN_BLOCK;
        let stride = stride as usize / MIN_BLOCK;
        #[cfg(feature = "class-run-records")]
        {
            // The geometry above is the whole argument check.
            let word = self.classes.plan_run(granule, stride, count, self.class);
            self.first_word = word.unwrap_or(0);
            word.is_some()
        }
        #[cfg(not(feature = "class-run-records"))]
        self.classes
            .prepare_range(granule, stride, count, self.class)
    }

    /// # Safety
    /// `granule_in_leaf` is a valid start in the selected cursor's leaf.
    #[inline]
    pub(super) unsafe fn commit_leaf_local(&mut self, granule_in_leaf: usize) {
        // Tile-mode runs never select a leaf cursor; their run issue goes
        // through `issue_fresh_run`'s tile branch, so this leaf-local half is
        // unreachable for them (a silent skip would drop the class record).
        if self.tile_mode {
            fatal(b"route_slots: commit_leaf_local on tile-mode run\n");
        }
        let cursor = self
            .cursor
            .as_ref()
            .unwrap_or_else(|| fatal(b"route_slots: batch issue commit without selected leaf\n"));
        // SAFETY: the caller's checked ascending group bounds this local index.
        unsafe {
            self.classes
                .issue_local(cursor, granule_in_leaf, self.class)
        };
    }

    #[cfg(not(feature = "class-run-records"))]
    /// Issue a whole FRESH bump-carved run in one call (P590; replaces the
    /// caller's per-leaf `select_leaf` + `issue_leaf_group` loop with the same
    /// stores in the same ascending block order). Block `i` goes to slot `i`,
    /// or slot `n - 1 - i` under `reverse_slots` (the MAG contract).
    ///
    /// # Safety
    /// `start`/`stride` describe `slots.len()` fresh monotonic bump-carved
    /// starts (never issued at those offsets before; see
    /// `ClassLeaves::issue_local`) wholly within the live segment `base`, each
    /// start leaf prepared by [`Self::prepare_range`]; `slots` holds one
    /// exclusively writable slot per block. The caller owns the blocks and the
    /// route for this entire call.
    #[inline]
    pub(super) unsafe fn issue_fresh_run(
        &mut self,
        base: *mut u8,
        start: u32,
        stride: u32,
        slots: &mut [*mut u8],
        reverse_slots: bool,
    ) {
        let stride = stride as usize;
        let mut block_off = start as usize;
        // Tile-mode run: one Release tile-record store per block start instead
        // of a leaf byte (leaf promote bypassed entirely, task #256 §4.2.1).
        // No leaf is involved, so the run is one pass, not a pass per leaf.
        if self.tile_mode {
            if reverse_slots {
                for slot in slots.iter_mut().rev() {
                    *slot = Node::deref(base, block_off);
                    self.classes.issue_tile(block_off / MIN_BLOCK, self.class);
                    block_off += stride;
                }
            } else {
                for slot in slots.iter_mut() {
                    *slot = Node::deref(base, block_off);
                    self.classes.issue_tile(block_off / MIN_BLOCK, self.class);
                    block_off += stride;
                }
            }
            return;
        }
        let n = slots.len();
        let local_stride = stride / MIN_BLOCK;
        let mut issued = 0;
        while issued < n {
            let granule = block_off / MIN_BLOCK;
            let local_granule = granule % 256;
            // Starts left in this leaf, `min(rest, leaf_room / stride + 1)`:
            // `(rest - 1) * stride <= leaf_room` is that bound without a `div`
            // (exact), so a run inside one leaf divides nothing.
            let (rest, leaf_room) = (n - issued, 255 - local_granule);
            let count = if (rest - 1) * local_stride <= leaf_room {
                rest
            } else {
                leaf_room / local_stride + 1
            };
            // Resolved once per leaf; an unprepared leaf traps, never stores.
            let cursor = self
                .classes
                .prepared_cursor(granule)
                .unwrap_or_else(|| fatal(b"route_slots: batch issue commit on unprepared leaf\n"));
            let group = if reverse_slots {
                &mut slots[n - issued - count..n - issued]
            } else {
                &mut slots[issued..issued + count]
            };
            // SAFETY: `count` keeps every start of the group in this cursor's leaf.
            unsafe {
                self.issue_leaf_group(&cursor, base, block_off, stride, group, reverse_slots)
            };
            block_off += count * stride;
            issued += count;
            self.cursor = Some(cursor);
        }
    }

    #[cfg(not(feature = "class-run-records"))]
    /// # Safety
    /// Every block start described by `start_offset` and `stride` is within
    /// `cursor`'s prepared leaf and the live segment; `slots` contains one
    /// exclusively writable pointer slot per block.
    #[inline]
    unsafe fn issue_leaf_group(
        &self,
        cursor: &LeafCursor,
        base: *mut u8,
        start_offset: usize,
        stride: usize,
        slots: &mut [*mut u8],
        reverse_slots: bool,
    ) {
        let mut block_off = start_offset;
        let mut local_granule = (start_offset / MIN_BLOCK) % 256;
        let local_stride = stride / MIN_BLOCK;
        if reverse_slots {
            for slot in slots.iter_mut().rev() {
                *slot = Node::deref(base, block_off);
                // SAFETY: group geometry keeps every local granule in the leaf.
                unsafe { self.classes.issue_local(cursor, local_granule, self.class) };
                block_off += stride;
                local_granule += local_stride;
            }
        } else {
            for slot in slots.iter_mut() {
                *slot = Node::deref(base, block_off);
                // SAFETY: group geometry keeps every local granule in the leaf.
                unsafe { self.classes.issue_local(cursor, local_granule, self.class) };
                block_off += stride;
                local_granule += local_stride;
            }
        }
    }

    /// Run records have no leaf cursor to hoist: the per-block protocol is
    /// `ClassLeaves::prepare` and `issue`.
    #[cfg(feature = "class-run-records")]
    #[inline]
    pub(super) fn prepare_for(&mut self, offset: u32) -> bool {
        let off = offset as usize;
        off < SEGMENT
            && off.is_multiple_of(MIN_BLOCK)
            && self.classes.prepare(off / MIN_BLOCK, self.class)
    }

    #[cfg(feature = "class-run-records")]
    #[inline]
    pub(super) fn commit(&mut self, offset: u32) {
        let off = offset as usize;
        debug_assert!(off < SEGMENT && off.is_multiple_of(MIN_BLOCK));
        if !self.classes.issue(off / MIN_BLOCK, self.class) {
            fatal(b"route_slots: batch issue commit on unprepared leaf\n");
        }
    }

    /// Run-record twin of `issue_fresh_run`: one descriptor per page instead
    /// of one class store per block, then the pointers with no atomics.
    ///
    /// # Safety
    /// As the per-block form: `start`/`stride` describe `slots.len()` fresh
    /// monotonic bump-carved starts wholly within the live segment `base`,
    /// prepared by [`Self::prepare_range`]; the caller owns the blocks and the
    /// route for this entire call.
    #[cfg(feature = "class-run-records")]
    #[inline]
    pub(super) unsafe fn issue_fresh_run(
        &mut self,
        base: *mut u8,
        start: u32,
        stride: u32,
        slots: &mut [*mut u8],
        reverse_slots: bool,
    ) {
        let (start, stride, n) = (start as usize, stride as usize, slots.len());
        if self.tile_mode {
            let mut block_off = start;
            for _ in 0..n {
                self.classes.issue_tile(block_off / MIN_BLOCK, self.class);
                block_off += stride;
            }
        } else {
            let word = core::mem::take(&mut self.first_word);
            self.classes
                .issue_run(word, start / MIN_BLOCK, stride / MIN_BLOCK, n, self.class);
        }
        // Slot 0 first either way: a reversed fill walks the offsets down.
        let (mut block_off, step) = if reverse_slots {
            (
                (start + n * stride).wrapping_sub(stride),
                stride.wrapping_neg(),
            )
        } else {
            (start, stride)
        };
        // Four per step, so the loop costs little even if not vectorised. No
        // atomics here, unlike the per-block form.
        let (quads, rest) = slots.as_chunks_mut::<4>();
        for quad in quads {
            for slot in quad {
                *slot = Node::deref(base, block_off);
                block_off = block_off.wrapping_add(step);
            }
        }
        for slot in rest {
            *slot = Node::deref(base, block_off);
            block_off = block_off.wrapping_add(step);
        }
    }

    /// Debug witness: the start granule at `offset` holds this run's class
    /// code (see [`IssueRun::code_present`](super::issue_transaction::IssueRun::code_present)).
    #[cfg(debug_assertions)]
    pub(super) fn code_present(&self, offset: u32) -> bool {
        self.classes.encoded(offset as usize / MIN_BLOCK) == self.class + 1
    }

    #[cfg(not(feature = "class-run-records"))]
    /// Infallible per-block half: one Release class store. On a leaf CHANGE
    /// (non-monotonic freelist offsets, or a skipped prepare) the leaf is
    /// re-resolved first, and a never-promoted leaf fatals — a skipped
    /// prepare cannot silently store.
    #[inline]
    pub(super) fn commit(&mut self, offset: u32) {
        let off = offset as usize;
        debug_assert!(off < SEGMENT, "batch issue commit offset out of segment");
        debug_assert!(
            off.is_multiple_of(MIN_BLOCK),
            "batch issue commit offset not block aligned"
        );
        let granule = off / MIN_BLOCK;
        // Tile-mode per-block commit (`IssueRun::commit` -> here; the fresh
        // carve issues tiles in `issue_fresh_run`): one Release tile-record
        // store, no leaf access, no cursor (task #256 §4.2.1).
        if self.tile_mode {
            self.classes.issue_tile(granule, self.class);
            return;
        }
        let same_leaf = self
            .cursor
            .as_ref()
            .is_some_and(|c| c.leaf_idx() == LeafCursor::leaf_index(granule));
        if !same_leaf {
            let cursor = self
                .classes
                .resolve_leaf(granule)
                .unwrap_or_else(|| fatal(b"route_slots: batch issue commit on unprepared leaf\n"));
            self.cursor = Some(cursor);
        }
        self.classes
            .issue_in(self.cursor.as_ref().unwrap(), granule, self.class);
    }
}

impl Drop for RouteSlots {
    fn drop(&mut self) {
        self.close_all();
        if self.cap == 0 {
            return;
        }
        let layout = Layout::array::<Option<RouteRegistration<'static>>>(self.cap)
            .unwrap_or_else(|_| fatal(b"route_slots: route-slot array layout overflow\n"));
        // SAFETY: all handles were dropped; System owns this exact allocation.
        unsafe { System.dealloc(self.slots.cast(), layout) };
        #[cfg(feature = "bench-internals")]
        {
            SYSTEM_TOTALS[1].fetch_add(1, Ordering::Relaxed);
            SYSTEM_TOTALS[3].fetch_add(layout.size(), Ordering::Relaxed);
        }
    }
}
