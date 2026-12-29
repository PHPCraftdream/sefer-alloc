//! AS-1: the own-thread small free accept-only fast lane. It either commits
//! exactly the effects of `small_free_guard`'s `Accept` plus the magazine
//! push, or writes nothing and tail-calls the unchanged chain
//! (`dealloc_routing`), which re-derives everything and classifies the reject.
//!
//! Under `free-lane-own-bank` the lane finds the block's segment with one
//! own-segment bank lookup instead of memo, `own_cache` and bank in turn, and
//! writes neither the memo nor `own_cache`. The bank answers only for the
//! payload of a Small or Primordial segment, so the lane reads no kind byte.

#[cfg(not(feature = "free-lane-own-bank"))]
use crate::alloc_core::segment_header::{Layout as SegLayout, SegmentHeader, SegmentKind};
#[cfg(all(feature = "free-lane-own-bank", not(feature = "hardened")))]
use crate::alloc_core::size_classes::{SizeClasses, SIZE2CLASS, SIZE_CLASS_TABLE};
use crate::alloc_core::size_classes::{MIN_BLOCK, MIN_BLOCK_SHIFT, SMALL_ALIGN_S2C_LEN};
use crate::registry::heap_core::state::tcache::FREE_PARK_CAP;
use crate::registry::heap_core::HeapCore;
use core::alloc::Layout;
use sefer_segment::segment::bitmap::live_tag::LiveTag;

/// Payload start by kind byte; every kind but Primordial (0) and Small (1)
/// maps to `usize::MAX`, so one compare rejects both the kind and an offset
/// below the payload.
#[cfg(not(feature = "free-lane-own-bank"))]
static LANE_PS: [usize; 256] = {
    let mut t = [usize::MAX; 256];
    t[SegmentKind::Primordial as usize] = SegLayout::primordial_meta_end();
    t[SegmentKind::Small as usize] = SegLayout::small_meta_end();
    t
};

impl HeapCore {
    /// Accept an own-thread small free on the tier-1 memo hit (on the bank hit
    /// under `free-lane-own-bank`), or hand the free to the unchanged chain.
    /// Every exit is a tail call.
    #[inline(always)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub(super) fn dealloc_fast(&mut self, ptr: *mut u8, layout: Layout) {
        let (size, align) = (layout.size(), layout.align());
        // `size - 1` wraps for size 0, which the chain classifies as before.
        let seed = size.wrapping_sub(1) >> MIN_BLOCK_SHIFT;
        // Past the small-align bound `class_for` rejects the size.
        if align > MIN_BLOCK || seed >= SMALL_ALIGN_S2C_LEN - 1 {
            #[cfg(all(feature = "free-lane-own-bank", not(feature = "hardened")))]
            return lane_overaligned(ptr, layout, self);
            #[cfg(not(all(feature = "free-lane-own-bank", not(feature = "hardened"))))]
            return lane_miss(ptr, layout, self);
        }
        // The tag's range bounds `c < SMALL_CLASS_COUNT`.
        let tag = LiveTag::of_seed(seed);
        self.dealloc_fast_accept(tag, ptr, layout);
    }

    #[inline(always)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    fn dealloc_fast_accept(&mut self, tag: LiveTag, ptr: *mut u8, layout: Layout) {
        let (size, align) = (layout.size(), layout.align());
        let c = tag.class();
        #[cfg(not(feature = "free-lane-own-bank"))]
        let root = {
            let key = ptr.addr() & !(crate::alloc_core::os::SEGMENT - 1);
            let (memo_key, root) = self.core.tier1_memo();
            if memo_key != key {
                return lane_second_chance(ptr, layout, self);
            }
            root
        };
        #[cfg(feature = "free-lane-own-bank")]
        let Some(first) = self.core.tier1_own_bank_payload(ptr.addr()) else {
            return lane_miss(ptr, layout, self);
        };
        // The payload lies in one aligned segment: masking gives its root.
        #[cfg(feature = "free-lane-own-bank")]
        let root = first
            .wrapping_add(ptr.addr().wrapping_sub(first.addr()))
            .wrapping_sub(ptr.addr() & (crate::alloc_core::os::SEGMENT - 1));
        // `block == ptr` by address, with the table root's provenance; `ptr`
        // is dead from here, so the exits below hold no extra register.
        let off = ptr.addr().wrapping_sub(root.addr());
        let block = root.wrapping_add(off);
        // `free-lane-own-bank`: the lookup already excluded other kinds and the
        // segment's metadata.
        // Memo lane: Large and Unknown kinds map to MAX, so `off == MAX` passes
        // here and fails the granule bound below.
        // SAFETY: The aligned key cannot match the empty sentinel. A memo hit
        // supplies the live canonical root; removal invalidates the memo. This
        // owner heap borrow protects the initialized kind byte during the read.
        #[cfg(not(feature = "free-lane-own-bank"))]
        let kind = unsafe { SegmentHeader::kind_byte_at(root) } as usize;
        #[cfg(not(feature = "free-lane-own-bank"))]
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
        // SAFETY: The owner memo or bank supplies the live small/primordial root;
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
        let cnt = self.tcache.counts[c] as usize;
        if cnt >= FREE_PARK_CAP[c] as usize {
            return self.free_magazine_full_fast(c, root, block);
        }
        // SAFETY: In state-byte builds the bound and exact LIVE tag above
        // prove an aligned start of this class. The push commits LIVE -> MAG.
        unsafe { bytes.write_granule(g, tag.mag_byte()) };
        self.tcache.push_at(c, cnt, block);
    }
}

/// WILD-2: the lane's memo-miss lookup path: an exact-base `own_cache` probe,
/// then the bank. Every exact hit runs the same acceptance steps,
/// and misses enter the unchanged chain. Out of line and cold: the memo-hit path
/// is untouched.
#[cfg(not(feature = "free-lane-own-bank"))]
#[cold]
#[inline(never)]
#[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
fn lane_second_chance(ptr: *mut u8, layout: Layout, heap: &mut HeapCore) {
    let seed = layout.size().wrapping_sub(1) >> MIN_BLOCK_SHIFT;
    debug_assert!(layout.align() <= MIN_BLOCK && seed < SMALL_ALIGN_S2C_LEN - 1);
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
#[cfg(not(feature = "free-lane-own-bank"))]
#[cold]
#[inline(never)]
fn lane_bank_chance(ptr: *mut u8, layout: Layout, heap: &mut HeapCore) {
    let seed = layout.size().wrapping_sub(1) >> MIN_BLOCK_SHIFT;
    debug_assert!(layout.align() <= MIN_BLOCK && seed < SMALL_ALIGN_S2C_LEN - 1);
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
#[cfg(not(feature = "free-lane-own-bank"))]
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
    // SAFETY: The exact-base own_cache hit supplies the live, aligned canonical
    // root; removal invalidates the cache entry. The owner heap borrow protects
    // the initialized kind byte during the read.
    let kind = unsafe { SegmentHeader::kind_byte_at(root) } as usize;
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
    let cnt = heap.tcache.counts[c] as usize;
    if cnt >= FREE_PARK_CAP[c] as usize {
        return heap.free_magazine_full_fast(c, root, block);
    }
    // SAFETY: In state-byte builds the bound and exact LIVE tag above
    // prove an aligned start of this class. The push commits LIVE -> MAG.
    unsafe { bytes.write_granule(g, tag.mag_byte()) };
    heap.tcache.push_at(c, cnt, block);
}

/// A block aligned above `MIN_BLOCK`: its class as `class_for` finds it, then the
/// lane. Out of line, so the ordinary path keeps its code (task #723,
/// `docs/perf/T723_RESULTS.md`).
#[cfg(all(feature = "free-lane-own-bank", not(feature = "hardened")))]
#[cold]
#[inline(never)]
fn lane_overaligned(ptr: *mut u8, layout: Layout, heap: &mut HeapCore) {
    let (size, align) = (layout.size(), layout.align());
    if size == 0 || align <= MIN_BLOCK || ptr.addr() & (MIN_BLOCK - 1) != 0 {
        return lane_miss(ptr, layout, heap);
    }

    const MAX_ALIGNED_BLOCK: [usize; usize::BITS as usize] = {
        let mut max = [0; usize::BITS as usize];
        let mut i = 0;
        while i < SIZE_CLASS_TABLE.len() {
            let block = SIZE_CLASS_TABLE[i];
            let mut exponent = 0;
            while exponent <= block.trailing_zeros() as usize {
                max[exponent] = block;
                exponent += 1;
            }
            i += 1;
        }
        max
    };
    let mut seed = ((size - 1) | (align - 1)) >> MIN_BLOCK_SHIFT;
    if seed >= SIZE2CLASS.len() - 1 {
        return lane_miss(ptr, layout, heap);
    }
    let mut searching = false;
    loop {
        let tag = LiveTag::of_seed(seed);
        let block_size = SizeClasses::block_size(tag.class());
        if block_size & (align - 1) == 0 {
            return heap.dealloc_fast_accept(tag, ptr, layout);
        }
        // Once: no small class at this alignment serves a larger request. Below
        // the maximum a divisible class remains, so the search ends.
        if !searching && size > MAX_ALIGNED_BLOCK[align.trailing_zeros() as usize] {
            return lane_miss(ptr, layout, heap);
        }
        searching = true;
        // One below the next multiple of `align` above this class.
        seed = (block_size | (align - 1)) >> MIN_BLOCK_SHIFT;
    }
}

/// The unchanged chain, out of line so the lane keeps no frame. The heap
/// comes last: `ptr` and `layout` stay in the registers they arrived in.
#[cold]
#[inline(never)]
fn lane_miss(ptr: *mut u8, layout: Layout, heap: &mut HeapCore) {
    heap.dealloc_routing(ptr, layout);
}
