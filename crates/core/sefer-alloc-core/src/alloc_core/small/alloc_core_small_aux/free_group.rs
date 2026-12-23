//! `small-lane-batch`: grouped free-list links.
//!
//! A magazine flush that linked at least [`FreeGroup::MIN_RUN`] same-segment
//! blocks, not one contiguous run of them, splits them, from the top of the list
//! down, into a head followed by `n` blocks `g1..=gn` (`1..=7`,
//! `4 * n <= block_size - 8`):
//!
//! ```text
//! head + 0             link word = addr(g1) | n
//! head + 8 + 4 * i     u32 segment offset of g(i+2), for i < n - 1
//! head + 8 + 4 * (n-1) u32 segment offset of the block after gn, or FREE_LIST_NULL
//! ```
//!
//! `g1..=gn` keep ordinary links, so every free-list reader only has to drop
//! the low bits of a link word ([`FreeGroup::untag`]). The count lives in the
//! head's own link word, which every push rewrites, so a reissued block carries
//! no stale marker. Blocks leave a free list only at its head, so the blocks a
//! head names are still linked below it.

use core::ptr::NonNull;

use crate::alloc_core::config::continuation_bounds::ContinuationBounds;
use crate::alloc_core::fatal::fatal;
use crate::alloc_core::node::{Node, NODE_SIZE};
use crate::alloc_core::segment_header::FREE_LIST_NULL;
use crate::alloc_core::size_classes::MIN_BLOCK;
use crate::alloc_core::small::prefetch_for_write::prefetch_for_write;

const MAX_WORDS: usize = 7;
const WORD: usize = core::mem::size_of::<u32>();

#[inline(always)]
fn max_words(block_size: usize) -> usize {
    ((block_size - NODE_SIZE) / WORD).min(MAX_WORDS)
}

/// A decoded, bounds-checked group below a group head.
pub(in crate::alloc_core) struct FreeGroup {
    /// Segment offsets of `g1..=g[len]`.
    pub(in crate::alloc_core) members: [u32; MAX_WORDS],
    pub(in crate::alloc_core) len: usize,
    /// Offset of the block after the group, or `FREE_LIST_NULL`.
    pub(in crate::alloc_core) tail: u32,
}

impl FreeGroup {
    /// Low bits of a link word; zero in every ordinary link (blocks are
    /// `MIN_BLOCK`-aligned and the segment base is `SEGMENT`-aligned).
    pub(in crate::alloc_core) const TAG_MASK: usize = MIN_BLOCK - 1;
    /// Shortest run that is grouped.
    const MIN_RUN: usize = 4;

    /// The ordinary link of any free block, group head or not.
    #[inline(always)]
    pub(in crate::alloc_core) fn untag(next: *mut u8) -> *mut u8 {
        next.map_addr(|a| a & !Self::TAG_MASK)
    }

    /// The ordinary link behind the link word of a `block_size` block. A word
    /// whose low bits are a count no group of this class can have is returned
    /// as it is: the caller's bounds check rejects it like any misaligned link.
    /// Low bits that are a valid count on a block that heads no group are
    /// dropped unnoticed.
    #[inline(always)]
    pub(in crate::alloc_core) fn untag_checked(next: *mut u8, block_size: usize) -> *mut u8 {
        if next.addr() & Self::TAG_MASK > max_words(block_size) {
            return next;
        }
        Self::untag(next)
    }

    /// Turn an already linked run into groups. `run[0]` was linked first, onto
    /// `old_head`; only group heads are rewritten. A run shorter than
    /// [`Self::MIN_RUN`] is left as it is, and so is a contiguous one, ascending
    /// or descending: there groups only cost instructions.
    ///
    /// Every entry of `run` must be a distinct free block of `block_size` bytes
    /// in the segment at `base`, linked by the caller in this order.
    #[inline(always)]
    pub(in crate::alloc_core) fn seal_run(
        base: *mut u8,
        run: &[*mut u8],
        block_size: usize,
        old_head: u32,
    ) {
        // Endpoints only: a permuted match is skipped too; ordinary links are complete.
        let len = run.len();
        if len < Self::MIN_RUN
            || run[0].addr().abs_diff(run[len - 1].addr()) == (len - 1) * block_size
        {
            return;
        }
        let cap = max_words(block_size) + 1;
        let off = |i: usize| run[i].addr().wrapping_sub(base.addr()) as u32;
        let mut hi = len;
        while hi >= 2 {
            let m = cap.min(hi);
            let n = m - 1;
            let head = Node::deref(base, off(hi - 1) as usize);
            // `i < n <= max_words(block_size)`: the word lies inside the head,
            // a free block the caller has just linked.
            let put = |i: usize, v: u32| {
                Node::write_u32_unaligned(Node::offset(head, NODE_SIZE + WORD * i).cast(), v);
            };
            for i in 0..n - 1 {
                put(i, off(hi - 3 - i));
            }
            put(n - 1, if hi > m { off(hi - m - 1) } else { old_head });
            if let Some(head) = NonNull::new(head) {
                let g1 = Node::deref(base, off(hi - 2) as usize);
                Node::write_next(head, g1.map_addr(|a| a | n));
            }
            #[cfg(feature = "bench-internals")]
            crate::alloc_core::alloc_core::FREE_GROUPS_SEALED
                .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            hi -= m;
        }
    }

    /// Decode the head at `head_off` whose link word `next` has a nonzero tag,
    /// and write-prefetch every block it names.
    ///
    /// Fatal on a count that does not fit the class, a head that does not end
    /// below `bump`, or a named offset outside the segment's carved payload or
    /// not `MIN_BLOCK`-aligned. An in-range wrong offset is not detected, as
    /// with an ordinary link.
    #[inline(always)]
    pub(in crate::alloc_core) fn read(
        segment: *mut u8,
        head_off: u32,
        next: *mut u8,
        block_size: usize,
        bump: usize,
        bounds: ContinuationBounds,
    ) -> Self {
        let n = next.addr() & Self::TAG_MASK;
        // An impossible count is a misaligned link; this check aborts on it.
        let first = Node::continuation_offset_or_fatal(
            segment,
            Self::untag_checked(next, block_size),
            bounds,
        );
        if head_off as usize + block_size > bump {
            fatal(b"node: free-list group header invalid\n");
        }
        let head = Node::deref(segment, head_off as usize);
        let checked = |p: *mut u8| {
            let off = Node::continuation_offset_or_fatal(segment, p, bounds);
            prefetch_for_write(Node::deref(segment, off as usize));
            off
        };
        // `i < n <= max_words(block_size)`: the word lies inside the head
        // block, which ends at or below `bump`.
        let word = |i: usize| {
            Node::read_u32_unaligned(Node::offset(head, NODE_SIZE + WORD * i).cast_const().cast())
        };
        let mut members = [0u32; MAX_WORDS];
        prefetch_for_write(Node::deref(segment, first as usize));
        members[0] = first;
        for (i, member) in members[1..n].iter_mut().enumerate() {
            *member = checked(segment.wrapping_add(word(i) as usize));
        }
        let t = word(n - 1);
        let tail = if t == FREE_LIST_NULL {
            FREE_LIST_NULL
        } else {
            checked(segment.wrapping_add(t as usize))
        };
        Self {
            members,
            len: n,
            tail,
        }
    }
}
