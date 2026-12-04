//! AS-1: the own-thread small free accept-only fast lane. It either commits
//! exactly the effects of `small_free_guard`'s `Accept` plus the magazine
//! push, or writes nothing and tail-calls the unchanged chain
//! (`dealloc_routing`), which re-derives everything and classifies the reject.

use crate::alloc_core::segment_header::{Layout as SegLayout, SegmentHeader, SegmentKind};
use crate::alloc_core::size_classes::{MIN_BLOCK, MIN_BLOCK_SHIFT, SIZE2CLASS};
use crate::registry::heap_core::state::tcache::{FREE_PARK_CAP, TCACHE_CAP};
use crate::registry::heap_core::HeapCore;
use core::alloc::Layout;
use sefer_segment::segment::bitmap::live_tag::LiveTag;

/// Payload start by kind byte; every kind but Primordial (0) and Small (1)
/// maps to `usize::MAX`, so one compare rejects both the kind and an offset
/// below the payload.
static LANE_PS: [usize; 256] = {
    let mut t = [usize::MAX; 256];
    t[SegmentKind::Primordial as usize] = SegLayout::primordial_meta_end();
    t[SegmentKind::Small as usize] = SegLayout::small_meta_end();
    t
};

/// #287 S1 (design 279 stage B): the lane's kind byte for `root`, read from
/// the per-segment hot-row mirror (a primordial-resident write-once
/// `{kind, slot}` cell) when the cell's slot identity matches `slot`, and
/// from the authoritative header kind byte otherwise — the exact pre-#287
/// read, kept as the fallback for invalidated/recycled cells and any slot
/// mismatch (the chain-armed memos now carry a valid slot set by
/// `canonical_base_of_mut`, so the fallback no longer exists for them).
/// Unknown/corruption semantics preserved; the header stays authoritative.
/// Both sources feed the same `LANE_PS` payload-start compare.
#[inline(always)]
#[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
fn lane_kind_byte(heap: &HeapCore, slot: u32, root: *mut u8) -> u8 {
    // #287 S1 oracle counters: bench-internals + debug_assertions only (normal
    // test/dev profiles can observe the oracle); optimized bench profiles
    // (`profile.bench`, `debug_assertions = false`) compile the bumps — and
    // the re-exports — out, so the hot lane here is the bare mirror lookup /
    // header fallback with zero counter instrumentation.
    #[cfg(all(feature = "bench-internals", debug_assertions))]
    match heap.core.tier1_hot_row_kind(slot as usize) {
        Some(kind) => {
            crate::alloc_core::note_hot_row_lane_mirror_hit();
            kind as u8
        }
        None => {
            crate::alloc_core::note_hot_row_lane_fallback();
            // SAFETY: the memo/probe supplies the live canonical root; the owner heap borrow protects the initialized kind byte during the read (the pre-#287 fallback read).
            unsafe { SegmentHeader::kind_byte_at(root) }
        }
    }
    #[cfg(not(all(feature = "bench-internals", debug_assertions)))]
    match heap.core.tier1_hot_row_kind(slot as usize) {
        Some(kind) => kind as u8,
        None => {
            // SAFETY: the memo/probe supplies the live canonical root; the owner heap borrow protects the initialized kind byte during the read (the pre-#287 fallback read).
            unsafe { SegmentHeader::kind_byte_at(root) }
        }
    }
}

impl HeapCore {
    /// Accept an own-thread small free on the tier-1 memo hit, or hand the
    /// free to the unchanged chain. Every exit is a tail call.
    #[inline(always)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub(super) fn dealloc_fast(&mut self, ptr: *mut u8, layout: Layout) {
        let (size, align) = (layout.size(), layout.align());
        // `size - 1` wraps for size 0, which the chain classifies as before.
        let seed = size.wrapping_sub(1) >> MIN_BLOCK_SHIFT;
        // The last bucket is past SMALL_MAX: `class_for` rejects it.
        if align > MIN_BLOCK || seed >= SIZE2CLASS.len() - 1 {
            return lane_miss(ptr, layout, self);
        }
        // The tag's range bounds `c < SMALL_CLASS_COUNT`.
        let tag = LiveTag::of_seed(seed);
        let c = tag.class();
        let key = ptr.addr() & !(crate::alloc_core::os::SEGMENT - 1);
        let (memo_key, root, memo_slot) = self.core.tier1_memo();
        if memo_key != key {
            return lane_second_chance(ptr, layout, self);
        }
        // `block == ptr` by address, with the table root's provenance; `ptr`
        // is dead from here, so the exits below hold no extra register.
        let off = ptr.addr().wrapping_sub(root.addr());
        let block = root.wrapping_add(off);
        // Large and Unknown kinds map to MAX: `off == MAX` passes here and
        // fails the granule bound below.
        // #287 S1: the kind comes from the hot-row mirror when the memo
        // carries a valid slot; otherwise this is the exact pre-#287 header
        // read (see `lane_kind_byte`).
        let kind = lane_kind_byte(self, memo_slot, root) as usize;
        if off < LANE_PS[kind] {
            return lane_miss(block, layout, self);
        }
        // `g = off >> 4` when `off % 16 == 0`, else `g >= 2^60`. Both sides are
        // floored to granules: `g < bump >> 4` implies `off < bump`.
        let g = off.rotate_right(MIN_BLOCK_SHIFT);
        // SAFETY: `base` is a canonical registered root obtained under the allocator's table/route ownership protocol; the caller keeps the mapping live for every use of the returned metadata view (`SegmentMeta::new` # Safety).
        let meta = unsafe { crate::alloc_core::segment_header::SegmentMeta::new(root) };
        #[cfg(any(feature = "misuse-checks", debug_assertions))]
        if g >= meta.bump_of() >> MIN_BLOCK_SHIFT {
            return lane_miss(block, layout, self);
        }
        let off = off as u32;
        let bytes = meta.state_byte();
        #[cfg(any(feature = "misuse-checks", debug_assertions))]
        // SAFETY: The owner memo supplies the live small/primordial root;
        // g < bump / MIN_BLOCK <= StateByte::FOOTPRINT.
        if unsafe { bytes.read_granule(g) } != tag.byte() {
            return lane_miss(block, layout, self);
        }
        // Refinement: the lane accepts only what the chain's guard accepts.
        debug_assert_eq!(
            crate::alloc_core::size_classes::SizeClasses::class_for(size.max(MIN_BLOCK), align),
            Some(c),
            "AS-1 lane class differs from the chain's"
        );
        debug_assert!(
            matches!(
                super::dealloc_own_base::small_free_guard(root, block, c, layout),
                super::dealloc_own_base::SmallFreeGuard::Accept { off: o } if o == off
            ),
            "AS-1 lane accepted a free the guard rejects"
        );
        #[cfg(feature = "bench-internals")]
        crate::alloc_core::AllocCore::note_tier1_hit();
        let cnt = self.tcache.classes[c].count as usize;
        if cnt >= FREE_PARK_CAP[c] as usize {
            return self.free_magazine_full_fast(c, root, block);
        }
        // SAFETY: In state-byte builds the bound and exact LIVE tag above
        // prove an aligned start of this class. The push commits LIVE -> MAG.
        unsafe { bytes.write_granule(g, tag.mag_byte()) };
        // `cnt < FREE_PARK_CAP[c] <= TCACHE_CAP`, so `i == cnt`.
        let i = cnt & (TCACHE_CAP - 1);
        self.tcache.classes[c].slots[i] = block;
        self.tcache.classes[c].count = (i + 1) as u8;
        #[cfg(feature = "virgin-zero-skip")]
        {
            self.tcache.classes[c].virgin_mask &= !(1u16 << cnt);
        }
    }
}

/// WILD-2: the lane's exit for a memo miss. The lane has already rejected
/// `align > MIN_BLOCK` and a size past SMALL_MAX, so `seed` indexes a small
/// class. An exact-base `own_cache` hit arms the memo and runs the lane's own
/// acceptance steps on that root (the same checks, in the same order, and the
/// same effects as an accepted memo hit); an `own_cache` miss goes to the bank
/// (`lane_bank_chance`), and every reject is the unchanged chain. Out of line and
/// cold: the memo-hit path is untouched.
#[cold]
#[inline(never)]
#[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
fn lane_second_chance(ptr: *mut u8, layout: Layout, heap: &mut HeapCore) {
    let seed = layout.size().wrapping_sub(1) >> MIN_BLOCK_SHIFT;
    debug_assert!(layout.align() <= MIN_BLOCK && seed < SIZE2CLASS.len() - 1);
    let tag = LiveTag::of_seed(seed);
    let c = tag.class();
    let key = ptr.addr() & !(crate::alloc_core::os::SEGMENT - 1);
    let Some(root) = heap.core.tier1_probe_arm(key) else {
        return lane_bank_chance(ptr, layout, heap);
    };
    lane_second_accept(root, ptr, layout, heap, c, tag)
}

/// Task #247: the lane's third chance, after a memo and `own_cache` miss: an exact
/// hit in the own-segment bank arms the memo and runs the same acceptance steps;
/// anything else is the unchanged chain. A separate cold function, so that the
/// `own_cache` hit path of `lane_second_chance` is the code it was before the bank.
#[cold]
#[inline(never)]
fn lane_bank_chance(ptr: *mut u8, layout: Layout, heap: &mut HeapCore) {
    let seed = layout.size().wrapping_sub(1) >> MIN_BLOCK_SHIFT;
    debug_assert!(layout.align() <= MIN_BLOCK && seed < SIZE2CLASS.len() - 1);
    let tag = LiveTag::of_seed(seed);
    let c = tag.class();
    let key = ptr.addr() & !(crate::alloc_core::os::SEGMENT - 1);
    let Some(root) = heap.core.tier1_bank_probe_arm(key) else {
        return lane_miss(ptr, layout, heap);
    };
    lane_second_accept(root, ptr, layout, heap, c, tag)
}

/// The acceptance steps of the second and third chances on an exact-base root:
/// the same checks, in the same order, as the memo-hit lane.
#[inline(always)]
#[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
fn lane_second_accept(
    root: *mut u8,
    ptr: *mut u8,
    layout: Layout,
    heap: &mut HeapCore,
    c: usize,
    tag: LiveTag,
) {
    let off = ptr.addr().wrapping_sub(root.addr());
    let block = root.wrapping_add(off);
    // #287 S1: the write-once `segment_id` (a COLD header line, never the
    // hot 0..41 line) indexes the hot-row mirror; a mirror miss falls back
    // to the authoritative header kind byte, exactly as before.
    // SAFETY: The exact-base own_cache/bank hit supplies the live, aligned canonical root; removal invalidates the cache entry. The owner heap borrow protects the initialized write-once `segment_id` field during the read.
    let slot = unsafe { SegmentHeader::segment_id_at(root) };
    let kind = lane_kind_byte(heap, slot, root) as usize;
    if off < LANE_PS[kind] {
        return lane_miss(block, layout, heap);
    }
    let g = off.rotate_right(MIN_BLOCK_SHIFT);
    // SAFETY: `base` is a canonical registered root obtained under the allocator's table/route ownership protocol; the caller keeps the mapping live for every use of the returned metadata view (`SegmentMeta::new` # Safety).
    let meta = unsafe { crate::alloc_core::segment_header::SegmentMeta::new(root) };
    #[cfg(any(feature = "misuse-checks", debug_assertions))]
    if g >= meta.bump_of() >> MIN_BLOCK_SHIFT {
        return lane_miss(block, layout, heap);
    }
    let off = off as u32;
    let bytes = meta.state_byte();
    #[cfg(any(feature = "misuse-checks", debug_assertions))]
    // SAFETY: The owner cache supplies the live small/primordial root;
    // g < bump / MIN_BLOCK <= StateByte::FOOTPRINT.
    if unsafe { bytes.read_granule(g) } != tag.byte() {
        return lane_miss(block, layout, heap);
    }
    debug_assert_eq!(
        crate::alloc_core::size_classes::SizeClasses::class_for(
            layout.size().max(MIN_BLOCK),
            layout.align()
        ),
        Some(c),
        "WILD-2 second chance class differs from the chain's"
    );
    debug_assert!(
        matches!(
            super::dealloc_own_base::small_free_guard(root, block, c, layout),
            super::dealloc_own_base::SmallFreeGuard::Accept { off: o } if o == off
        ),
        "WILD-2 second chance accepted a free the guard rejects"
    );
    #[cfg(feature = "bench-internals")]
    crate::alloc_core::AllocCore::note_lane_second_chance();
    let cnt = heap.tcache.classes[c].count as usize;
    if cnt >= FREE_PARK_CAP[c] as usize {
        return heap.free_magazine_full_fast(c, root, block);
    }
    // SAFETY: In state-byte builds the bound and exact LIVE tag above
    // prove an aligned start of this class. The push commits LIVE -> MAG.
    unsafe { bytes.write_granule(g, tag.mag_byte()) };
    let i = cnt & (TCACHE_CAP - 1);
    heap.tcache.classes[c].slots[i] = block;
    heap.tcache.classes[c].count = (i + 1) as u8;
    #[cfg(feature = "virgin-zero-skip")]
    {
        heap.tcache.classes[c].virgin_mask &= !(1u16 << cnt);
    }
}

/// The unchanged chain, out of line so the lane keeps no frame. The heap
/// comes last: `ptr` and `layout` stay in the registers they arrived in.
#[cold]
#[inline(never)]
fn lane_miss(ptr: *mut u8, layout: Layout, heap: &mut HeapCore) {
    heap.dealloc_routing(ptr, layout);
}
