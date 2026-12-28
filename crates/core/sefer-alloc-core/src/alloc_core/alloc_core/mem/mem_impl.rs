//! GlobalAlloc-face entry points of [`AllocCore`] (split out of `mem.rs`).
//!
//! Holds `alloc`, `alloc_zeroed`, `dealloc`, and `realloc`, plus two
//! `alloc-global` without `fastbin` entries that skip work the caller already
//! did: `alloc_with_class` (size class) and `dealloc_with_base` (base key).
//! They do not exist under `production`.

#[cfg(feature = "alloc-global")]
use super::OwnedBlock;
use core::alloc::Layout;

#[cfg(feature = "alloc-stats")]
use super::super::counters::LARGE_ZERO_PASS_CALLS;
#[cfg(all(feature = "alloc-stats", feature = "virgin-zero-skip"))]
use super::super::counters::SMALL_ZERO_PASS_CALLS;
#[cfg(feature = "bench-internals")]
use super::super::counters::{note_realloc_call, note_realloc_move_classified};
use crate::alloc_core::alloc_core::AllocCore;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
use crate::alloc_core::config::policy::large_thp_runtime::ThpRuntime;
use crate::alloc_core::node::Node;
use crate::alloc_core::os;
use crate::alloc_core::policy::large_thp_runtime::ReservationOrigin;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
use crate::alloc_core::segment_header::SegmentHeader;
use crate::alloc_core::segment_header::{BlockKind, SegmentKind};
use crate::alloc_core::size_classes::AllocKind;

impl AllocCore {
    /// Address-only read-only identity resolution; no cache or metadata write.
    // R6-T16: consumers are the fastbin magazine/free debug-assert paths and the `alloc-global ∧ internals` diag accessors — nothing else.
    #[cfg(any(
        feature = "fastbin",
        all(feature = "alloc-global", feature = "internals")
    ))]
    // P2.2 cross-crate exposure: the root `sefer-alloc` crate's fastbin debug-assert paths and `internals` diag queries reach this through the `sefer_alloc_core::alloc_core::AllocCore` re-export.
    #[doc(hidden)]
    #[inline]
    pub fn canonical_root_for(&self, ptr: *mut u8) -> Option<*mut u8> {
        let found = self.table.canonical_base_of(os::segment_base_of_ptr(ptr));
        // `large-region`: runs have no hash entry.
        #[cfg(feature = "large-region")]
        let found = match found {
            None if !self.region.set.is_null() => self.region_root_of(ptr),
            found => found,
        };
        found
    }
    /// Resolve an address supplied by a caller into this core's stored
    /// reservation root and a physical block pointer derived from that root.
    /// The returned block is dereferenceable only to the extent established
    /// by the allocation/layout contract; membership alone is not enough.
    /// P2.2 cross-crate exposure: the root crate's `dealloc_batch_small`
    /// consumes the witness; in-crate callers are `dealloc`/`realloc`.
    #[doc(hidden)]
    #[inline]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub fn canonical_block_of(&mut self, ptr: *mut u8) -> Option<(*mut u8, *mut u8)> {
        // X-null: no hot null check. Null's key is 0; the memo stores only
        // real bases or `LAST_EMPTY_KEY` and the table only segment bases
        // (never 0), so null always misses -> `None`, and every miss tail
        // (e.g. `publish_foreign`) null-checks before any action.
        let candidate = os::segment_base_of_ptr(ptr);
        #[cfg(not(feature = "large-region"))]
        let base = self.table.canonical_base_of_mut(candidate)?;
        // `large-region`: runs have no hash entry; only a miss looks there.
        #[cfg(feature = "large-region")]
        let base = match self.table.canonical_base_of_mut(candidate) {
            Some(base) => base,
            None if self.region.set.is_null() => return None,
            None => return self.region_block_of(ptr),
        };
        // X-span (T22): for non-Large segments the offset is just the low
        // SEGMENT bits of the address. Non-Large roots are registered under
        // their own SEGMENT-aligned base as the key (`reserve_small_segment`
        // and the primordial bootstrap reserve SEGMENT-aligned), so
        // `root == candidate` and `ptr - root == ptr & (SEGMENT - 1)`.
        // That equality is what makes the mask exact (debug-asserted below);
        // `off < SEGMENT` keeps `block` inside `root`'s reservation.
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        let off = if unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) }
            == SegmentKind::Large
        {
            // R6-MS-1 (T22): bound the caller-derived offset BEFORE
            // `Node::deref`'s `add` — a foreign address sharing the 4 MiB key
            // window must reject without forming an out-of-bounds witness.
            let off = ptr.addr().wrapping_sub(base.addr());
            // SAFETY: `base` is the aligned base of a live registered segment with an initialized header; the read follows the header's `span_usable` field discipline.
            if off
                >= unsafe { crate::alloc_core::segment_header::SegmentHeader::span_usable_at(base) }
            {
                return None;
            }
            off
        } else {
            debug_assert_eq!(
                base.addr(),
                candidate.addr(),
                "X-span: non-Large root must equal its SEGMENT-aligned key"
            );
            ptr.addr() & (os::SEGMENT - 1)
        };
        // NOTE: the root == key assert is non-Large only — a Large root need
        // NOT equal the raw key-window base (biased payload keys); there the
        // `off >= span` guard and the byte/bitmap checks keep this safe.
        let block = Node::deref(base, off);
        Some((base, block))
    }

    /// AS-1: the segment table's tier-1 memo `(key, root)`.
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        not(feature = "hardened")
    ))]
    #[doc(hidden)] // P2.2: root-crate `dealloc_fast` fast-lane memo peek.
    #[inline(always)]
    pub fn tier1_memo(&self) -> (usize, *mut u8) {
        self.table.memo()
    }

    /// WILD-2: `SegmentTable::probe_arm`, the lane's second chance after a memo miss.
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        not(feature = "hardened")
    ))]
    #[doc(hidden)] // P2.2: root-crate `dealloc_fast` lane second-chance probe.
    #[inline(always)]
    pub fn tier1_probe_arm(&mut self, key: usize) -> Option<*mut u8> {
        self.table.probe_arm(key)
    }

    /// Task #247: `SegmentTable::bank_probe_arm`, the lane's bank probe after a
    /// second-chance miss.
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        not(feature = "hardened")
    ))]
    #[doc(hidden)] // root-crate `dealloc_fast` lane bank probe.
    #[inline(always)]
    pub fn tier1_bank_probe_arm(&mut self, key: usize) -> Option<*mut u8> {
        self.table.bank_probe_arm(key)
    }

    /// `free-lane-own-bank`: `SegmentTable::own_bank_payload`, the lane's one lookup.
    #[cfg(all(
        feature = "free-lane-own-bank",
        feature = "alloc-global",
        feature = "fastbin",
        not(feature = "hardened")
    ))]
    #[doc(hidden)] // root-crate `dealloc_fast` lane lookup.
    #[inline(always)]
    pub fn tier1_own_bank_payload(&self, addr: usize) -> Option<*mut u8> {
        self.table.own_bank_payload(addr)
    }

    /// WILD-2: count a free accepted by the lane's second chance, and, as the
    /// chain's own_cache hit would, one Tier-1 hit.
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        feature = "bench-internals",
        not(feature = "hardened")
    ))]
    #[doc(hidden)] // P2.2: root-crate `dealloc_fast` second-chance counter.
    #[inline(always)]
    pub fn note_lane_second_chance() {
        crate::alloc_core::alloc_core::tier1_bump(
            &crate::alloc_core::alloc_core::CONTAINS_BASE_TIER1_HITS,
        );
        crate::alloc_core::alloc_core::tier1_bump(
            &crate::alloc_core::alloc_core::counters::LANE_SECOND_CHANCE_HITS,
        );
    }

    /// AS-1: count a fast-lane memo hit as the chain's tier-1 hit would.
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        feature = "bench-internals",
        not(feature = "hardened")
    ))]
    #[doc(hidden)] // P2.2: root-crate `dealloc_fast` tier-1 hit counter.
    #[inline(always)]
    pub fn note_tier1_hit() {
        crate::alloc_core::alloc_core::tier1_bump(
            &crate::alloc_core::alloc_core::CONTAINS_BASE_TIER1_HITS,
        );
    }

    #[cfg(feature = "alloc-global")]
    #[doc(hidden)] // P2.2: root-crate free/realloc routing consumes the witness.
    #[inline(always)]
    pub fn owned_block_of(&mut self, ptr: *mut u8) -> Option<OwnedBlock> {
        self.canonical_block_of(ptr)
            .map(|(root, block)| OwnedBlock::new(root, block))
    }

    /// Allocate `layout.size()` bytes satisfying `layout.align()`.
    ///
    /// Returns a non-null `*mut u8` on success, or null on OOM. The memory is
    /// **uninitialised** (matching `GlobalAlloc::alloc`); see
    /// [`alloc_zeroed`](Self::alloc_zeroed) for zeroed memory.
    ///
    /// Zero-size layouts are not supported (they violate the `GlobalAlloc`
    /// contract; we round up to `MIN_BLOCK` and serve normally).
    #[must_use]
    #[inline(always)]
    pub fn alloc(&mut self, layout: Layout) -> *mut u8 {
        let size = layout
            .size()
            .max(crate::alloc_core::size_classes::MIN_BLOCK);
        let align = layout.align();
        match Self::classify(size, align) {
            AllocKind::Small { class_idx } => self.alloc_small(class_idx),
            // `.0` discards the freshness bool — the plain `alloc` path is
            // uninitialised-memory by contract; only `alloc_zeroed` consults
            // the bool. Behaviour is byte-identical to the pre-tuple call.
            // SAFETY (`alloc_large` # Safety): `layout` is a canonical
            // caller-supplied `Layout`, so `align = layout.align()` is a
            // power of two and (`size`, `align`) — with `size`
            // small-clamp-adapted exactly as the Safety text permits — is one
            // for which `Layout::from_size_align` succeeds.
            #[allow(unsafe_code)] // P2.2: item-scoped; `alloc_large` contract above.
            AllocKind::Large => unsafe {
                self.alloc_large(
                    size,
                    align,
                    ReservationOrigin::Alloc,
                    #[cfg(feature = "large-realloc-growth-room")]
                    false,
                )
                .0
            },
        }
    }

    /// Like [`alloc`](Self::alloc) with the size class the caller already
    /// computed (`SizeClasses::class_for(size.max(MIN_BLOCK), align)`), so it
    /// is not derived twice. Without `fastbin` every alloc reaches here;
    /// under `production` this does not exist and `alloc` is unchanged.
    ///
    /// R25-1 audit (P2.2): a caller-supplied `class` that does NOT equal
    /// `SizeClasses::class_for(size.max(MIN_BLOCK), layout.align())` makes the
    /// Small arm return a block SMALLER than `layout.size()` (the class, not
    /// the layout, decides the block; `layout` is then unused on that arm).
    /// The caller would overrun the block — undetectable here without a
    /// hot-path re-derivation this entry exists to avoid. The precondition is
    /// therefore a caller obligation, not a runtime check: `unsafe fn` with
    /// the contract below.
    ///
    /// # Safety
    ///
    /// - When `class` is `Some(class_idx)`, `class_idx` MUST equal
    ///   `SizeClasses::class_for(size.max(MIN_BLOCK), layout.align())` for
    ///   `size = layout.size()`; the `layout` is trusted to describe the
    ///   request the class was derived from.
    /// - When `class` is `None`, the caller asserts `layout` classifies as
    ///   `AllocKind::Large` (otherwise the returned block may be smaller than
    ///   `layout.size()`), and `layout` obeys the [`alloc`](Self::alloc)
    ///   size/align contract.
    /// P2.2 cross-crate exposure: root-crate `HeapCore::alloc`/batch paths.
    #[cfg(all(feature = "alloc-global", not(feature = "fastbin")))]
    #[must_use]
    #[doc(hidden)]
    #[inline(always)]
    #[allow(unsafe_code)] // R25-1: `unsafe fn` boundary (class-for-layout caller contract).
    pub unsafe fn alloc_with_class(&mut self, layout: Layout, class: Option<usize>) -> *mut u8 {
        match class {
            Some(class_idx) => self.alloc_small(class_idx),
            None => {
                let size = layout
                    .size()
                    .max(crate::alloc_core::size_classes::MIN_BLOCK);
                // SAFETY (`alloc_large` # Safety): same canonical-`Layout`
                // argument as `alloc` above; explicit block per the P2.2
                // convention even inside this already-`unsafe fn`.
                #[allow(unsafe_code)] // P2.2: item-scoped; contract above.
                unsafe {
                    self.alloc_large(
                        size,
                        layout.align(),
                        ReservationOrigin::Alloc,
                        #[cfg(feature = "large-realloc-growth-room")]
                        false,
                    )
                }
                .0
            }
        }
    }

    /// Allocate `layout.size()` bytes of **zeroed** memory.
    ///
    /// # Fresh-reservation skip (task #221 / R8-8)
    ///
    /// For a Large-classified request, consults `alloc_large`'s freshness
    /// signal: a genuinely fresh OS reservation is already zero-filled by the
    /// OS (Windows `VirtualAlloc` MEM_COMMIT / Unix zero-filled `mmap`), so the
    /// explicit `Node::zero` pass is SKIPPED — this is the win for large
    /// calloc-heavy requests. A `large_cache` HIT (a reused segment that may
    /// hold the prior occupant's bytes) is NOT fresh and is zeroed explicitly.
    /// Small-classified requests are always zeroed explicitly (the small path
    /// is out of scope for the freshness skip — see the task header) UNLESS
    /// the opt-in `virgin-zero-skip` feature (R12-10, task #261) is enabled,
    /// in which case the identical freshness-skip discipline applies to a
    /// genuinely virgin (never-before-served) bump-carved block — see
    /// `alloc_small_with_virgin`'s doc for
    /// the exact virginity predicate. A free-list-served (reused) block is
    /// NEVER treated as virgin and is always zeroed explicitly, exactly as
    /// before this feature existed.
    #[must_use]
    pub fn alloc_zeroed(&mut self, layout: Layout) -> *mut u8 {
        let size = layout
            .size()
            .max(crate::alloc_core::size_classes::MIN_BLOCK);
        let align = layout.align();
        match Self::classify(size, align) {
            AllocKind::Small { class_idx } => {
                #[cfg(feature = "virgin-zero-skip")]
                {
                    let (ptr, is_virgin) = self.alloc_small_with_virgin(class_idx);
                    if !ptr.is_null() && !is_virgin {
                        #[cfg(feature = "alloc-stats")]
                        SMALL_ZERO_PASS_CALLS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
                        Node::zero(ptr, size);
                    }
                    ptr
                }
                #[cfg(not(feature = "virgin-zero-skip"))]
                {
                    let ptr = self.alloc_small(class_idx);
                    if !ptr.is_null() {
                        Node::zero(ptr, size);
                    }
                    ptr
                }
            }
            AllocKind::Large => {
                // SAFETY (`alloc_large` # Safety): same canonical-`Layout`
                // argument as `alloc` above — `align` is a power of two and
                // (`size`, `align`) (small-clamp-adapted) is
                // `Layout::from_size_align`-valid.
                #[allow(unsafe_code)] // P2.2: item-scoped; contract above.
                let (ptr, is_fresh) = unsafe {
                    self.alloc_large(
                        size,
                        align,
                        ReservationOrigin::Alloc,
                        #[cfg(feature = "large-realloc-growth-room")]
                        false,
                    )
                };
                if !ptr.is_null() && !is_fresh {
                    #[cfg(feature = "alloc-stats")]
                    LARGE_ZERO_PASS_CALLS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
                    Node::zero(ptr, size);
                }
                ptr
            }
        }
    }

    /// Deallocate memory previously returned by [`alloc`](Self::alloc) (or
    /// `alloc_zeroed`/`realloc`).
    ///
    /// This is an **`unsafe fn`**: it trusts its caller to honour the
    /// [`GlobalAlloc::dealloc`](core::alloc::GlobalAlloc::dealloc)-shaped contract (see
    /// `# Safety`). The crate's former posture was a *safe* `pub fn` with an
    /// M2 "defensive-free" guard (matching `free()` in mimalloc/glibc); that
    /// posture was **reversed in R6-MS-1/2** after the round5
    /// `memory_safety_review` produced concrete safe-Rust counterexamples
    /// proving the defensive checks insufficient — a same-class in-place
    /// realloc that *resurrects* a freed block (two live allocations at one
    /// address), a fully-overlapping `copy_nonoverlapping(p, p, n)` in the
    /// realloc move leg, and an interior `dealloc` of a Large segment
    /// releasing the whole reservation of a still-live neighbour. Marking the
    /// entry point `unsafe fn` makes a contract violation *documented caller
    /// UB* rather than an unsound *safe* API. The M2 defensive paths
    /// (foreign-pointer no-op, bitmap guard) are **retained as
    /// defence-in-depth** — they no longer carry the soundness argument, but
    /// they still make many accidental misuses benign at runtime.
    ///
    /// See `docs/agent_reviews_round5/memory_safety_review.md` (R5-MS-1/MS-2)
    /// for the full exploit catalogue and `CHANGELOG.md` (R6-MS-1/2) for the
    /// migration.
    ///
    /// **Phase 13.3 — arithmetic own-thread free.** The hot path is now pure
    /// arithmetic + (at most) one field-specific header byte read, NOT a
    /// full-struct `SegmentHeader::read_at`. Specifically:
    ///   - `segment_base_of_ptr(ptr)` — an address key, never dereferenced.
    ///   - `canonical_block_of(ptr)` — the foreign-pointer guard and
    ///     allocator-owned metadata root/block in one cache-filling lookup.
    // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
    ///   - `unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) }` — ONE byte field read (via
    ///     `offset_of!`) to distinguish Large from Small/Primordial. This is
    ///     the minimum read necessary: Large blocks are freed by marking the
    ///     segment (no class free list), Small/Primordial go to the BinTable;
    ///     without distinguishing them we'd misroute. `kind` is written once
    ///     at segment init and immutable thereafter, so this byte read cannot
    ///     race an owner write on the disjoint `bump` field (the §11
    ///     root-cause analysis).
    ///   - the size class is derived from the caller-supplied `Layout` via
    ///     `Self::classify` — pure arithmetic, no `page_map` lookup (§13:
    ///     `page_map` is unreliable for mixed-class pages, and own-thread
    ///     free HAS the `Layout`, so deriving from it is both cheaper AND
    ///     correct).
    ///
    /// The `SEGMENT_MAGIC` full-struct sanity check is intentionally absent
    /// here: it lives ONLY on the defensive cross-thread routing path
    /// (`HeapCore::dealloc_routing` under `alloc-xthread`), where a foreign
    /// pointer could in principle resolve to a registered-but-not-ours base.
    /// On the trusted own-thread path, canonical table membership is the sole guard and
    /// the `Layout` is authoritative for the class — a full header load would
    /// be a dependent load on the free critical path with no correctness gain.
    ///
    /// # Safety
    ///
    /// The caller must uphold the [`GlobalAlloc::dealloc`](::core::alloc::GlobalAlloc::dealloc) contract for `ptr`
    /// and `layout`. Concretely:
    ///
    /// - `ptr` is **null** OR the exact **start** pointer of a currently-LIVE
    ///   allocation owned by *this* `AllocCore`, returned by a prior
    ///   [`alloc`](Self::alloc)/[`alloc_zeroed`](Self::alloc_zeroed)/
    ///   [`realloc`](Self::realloc). It MUST NOT be an interior pointer
    ///   (`base + interior_offset`): the foreign/interior defences are
    ///   best-effort, not a soundness guarantee. Recognized own-thread Large
    ///   non-payload addresses are rejected before consuming the live credit.
    /// - `layout` exactly matches the layout the allocation was made with.
    /// - The allocation is freed **at most once**: a double-free, and any
    ///   re-issue of `ptr` after this call (before a later `alloc` happens to
    ///   reuse its address for a new owner), is UB.
    /// - `ptr` is not a foreign / already-released-unmapped base (a pointer
    ///   from another allocator or a segment whose OS reservation has been
    ///   released).
    ///
    /// Null `ptr` is always safe (early return). The M2 defensive paths
    /// (foreign-pointer no-op, bitmap guard) make several of these accidental
    /// violations benign *at runtime*, but they are NOT a substitute for
    /// honouring the contract — a violation this method cannot detect is UB.
    #[inline]
    #[allow(unsafe_code)] // R6-MS-1/2: `unsafe fn` boundary (caller-pointer contract).
    pub unsafe fn dealloc(&mut self, ptr: *mut u8, layout: Layout) {
        if ptr.is_null() {
            return;
        }
        // The caller pointer is only an address key. Metadata and free-list
        // access use the root-derived block, never that key's provenance.
        let Some((base, block)) = self.canonical_block_of(ptr) else {
            // Count an unresolved address once, including a biased Large
            // pre-payload address whose numeric key differs from the issued key.
            #[cfg(any(feature = "alloc-global", feature = "alloc-stats"))]
            crate::alloc_core::FOREIGN_OR_UNROUTABLE_FREES
                .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
            return;
        };
        // SAFETY: the caller owns the live block; `base` is the table's
        // stored, live reservation root, not a pointer derived from `ptr`.
        unsafe { self.dealloc_at_base(block, layout, base) };
    }

    /// The `kind_at`-onward tail of [`dealloc`](Self::dealloc), shared with
    /// `dealloc_with_base` (that sibling exists only when the `fastbin`
    /// feature is disabled, so it is not linked here). `#[inline(always)]`
    /// keeps `dealloc`'s compiled code identical to before the split.
    ///
    /// Shared with the fastbin own-thread Large free (PF-10).
    ///
    /// P2.2 cross-crate exposure: the root crate's
    /// `dealloc_own_thread_with_base` substrate tail calls this directly.
    ///
    /// # Safety
    /// Same contract as [`dealloc`](Self::dealloc) for `ptr`/`layout`, plus:
    /// `base` MUST be the table's canonical, live reservation root at the
    /// segment address of `ptr`, not merely an address-equal lookup key.
    #[doc(hidden)]
    #[inline(always)]
    #[allow(unsafe_code)] // R6-MS-1/2 sibling: shares `dealloc`'s caller-pointer contract.
    pub unsafe fn dealloc_at_base(&mut self, ptr: *mut u8, layout: Layout, base: *mut u8) {
        // Field-specific `kind` read (Phase 13.3): a single byte at its
        // `offset_of!` offset, NOT a full-struct `read_at`. Distinguishes
        // Large (free = mark segment) from Small/Primordial (free = push to
        // BinTable). `kind` is immutable after init, so this byte read is
        // race-free against the owner's disjoint `bump` writes.
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        match unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) } {
            SegmentKind::Large => self.dealloc_large_at_base(ptr, base),
            SegmentKind::Small | SegmentKind::Primordial => {
                // Derive the class from the caller's `Layout` (pure
                // arithmetic via `SIZE2CLASS`) — NOT from `page_map`. §13 of
                // RACE_DRAIN_RECLAIM.md: `page_map` records only the FIRST
                // class to touch a page, so it returns the wrong class for
                // any later block of a different class in the same page. The
                // own-thread freer HAS the original `Layout`, so classifying
                // from it is both cheaper (no page_map load) AND correct.
                let size = layout
                    .size()
                    .max(crate::alloc_core::size_classes::MIN_BLOCK);
                let align = layout.align();
                let class = crate::alloc_core::size_classes::SizeClasses::class_for(size, align);
                // Ph3b: the physical-kind witness resolves this arm from the
                // header's `kind` byte — the same read the enclosing `match`
                // just made, so no second authority — while the caller's
                // layout only fills `class`. An unresolvable class on a
                // Small/Primordial segment degrades to `Unknown` (the same
                // no-op reject the former `classify`-based `AllocKind::Large`
                // arm produced) instead of guessing.
                // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
                match unsafe { crate::alloc_core::segment_header::BlockKind::of(base, class) } {
                    BlockKind::Small { class_idx } => self.dealloc_small(base, ptr, class_idx),
                    // Primordial carries no class of its own: the BinTable
                    // free that serves it is the Small segment's.
                    BlockKind::Primordial => {
                        let Some(class_idx) = class else {
                            return;
                        };
                        self.dealloc_small(base, ptr, class_idx);
                    }
                    // Unreachable inside this arm — the witness can only
                    // report Large/Unknown for a kind the enclosing match
                    // already excluded — but the no-op is the sound answer
                    // for either.
                    BlockKind::Large | BlockKind::Unknown => {}
                }
            }
            // L-5 (UBFIX-11): table lookup already proved `base` is one of
            // OUR registered segments, but the `kind` BYTE at that base has
            // been corrupted to something other than the three legitimate
            // discriminants (0/1/2) — `kind_at`'s strict decode maps that to
            // `Unknown` rather than guessing. Neither the Large branch (which
            // would release/cache the OS reservation) nor the Small/
            // Primordial branch (which would write a BinTable/free-list
            // header into the payload) is safe to run against a segment
            // whose real kind we cannot trust — no-op is the only sound
            // choice: do not touch this segment's payload or reservation at
            // all. Same reject-not-guess posture as the H-1 payload
            // lower-bound guard (UBFIX-3).
            SegmentKind::Unknown => {}
        }
    }

    /// Own-thread dealloc with an already-proven `base` (the non-fastbin
    /// sibling of `HeapCore::dealloc_own_thread_with_base`): skips recomputing
    /// `segment_base_of_ptr` and `contains_base`, which the caller
    /// (`dealloc_routing` or a realloc leg) already proved. Does not exist
    /// under `production`.
    ///
    /// # Safety
    /// Same contract as [`dealloc`](Self::dealloc) for `ptr`/`layout`, plus:
    /// `base` is an address-equal key for `ptr` already verified by the
    /// caller. This method resolves the table's stored root before any access.
    /// P2.2 cross-crate exposure: root-crate `dealloc_own_thread_with_base`.
    #[cfg(all(feature = "alloc-global", not(feature = "fastbin")))]
    #[doc(hidden)]
    #[inline]
    #[allow(unsafe_code)] // R6-MS-1/2 sibling: `unsafe fn` boundary (caller-pointer contract).
    pub unsafe fn dealloc_with_base(&mut self, ptr: *mut u8, layout: Layout, base: *mut u8) {
        let Some((root, block)) = self.canonical_block_of(ptr) else {
            return;
        };
        if root.addr() != base.addr() {
            return;
        }
        // SAFETY: caller owns the live block and `root` is the stored root
        // corresponding to the already-verified address key.
        unsafe { self.dealloc_at_base(block, layout, root) };
    }

    /// Shrink/grow an allocation in place or by alloc + copy + dealloc.
    ///
    /// Two in-place fast paths are attempted first (shared with
    /// `try_realloc_inplace_known_base`, which `HeapCore::realloc`
    /// calls so its alloc leg can route through the magazine-aware
    /// `HeapCore::alloc`):
    ///
    /// **OPT-F — in-place small→small realloc:** when both the old and new
    /// sizes resolve to the SAME size class (`new_class_idx == old_class_idx`),
    /// the block physically fits the new size without any data movement, so we
    /// return the original pointer unchanged: no alloc, no copy, no dealloc.
    /// The block's live-count and alloc-bitmap stay intact. The `==` (not
    /// `<=`) rule is load-bearing — see `realloc_inplace_fast_path_known_base`'s comment
    /// and `tests/regression_realloc_cross_class_shrink.rs`.
    ///
    /// **OPT-G — in-place Large→Large realloc:** when the block lives in a
    /// Large segment and the grown size (clamped to `MIN_BLOCK`) still fits
    /// the segment's `span_usable`, we update the header's `large_size` and
    /// return the same pointer. Shrinks fall through to the slow path
    /// (reclaims RSS). The stored size is clamped to `MIN_BLOCK` to match
    /// the allocator's effective request size on the alloc path.
    ///
    /// On growth the new tail is **uninitialised** (matching `GlobalAlloc`).
    /// Returns null on failure, leaving the old allocation intact. Null `ptr`
    /// returns null without touching state.
    ///
    /// A **foreign pointer** (its computed segment base is not one of ours)
    /// also returns null without touching state, symmetric with
    /// [`dealloc`](Self::dealloc)'s foreign-pointer no-op. This is a
    /// substrate-level (`AllocCore`) entry point with no cross-heap concept:
    /// unlike `HeapCore::realloc` (which has a design-load-bearing foreign-leg
    /// for `alloc-xthread` — a pointer from another live heap in the SAME
    /// process is legitimate there and `dealloc` routes it cross-thread), a
    /// pointer this `AllocCore` does not recognise is never legitimate.
    ///
    /// This is an **`unsafe fn`** (R6-MS-1/2): the move leg's
    /// `Node::copy_nonoverlapping` reads
    /// `old_layout.size()` bytes out of `ptr`, and trusts the caller's
    /// `old_layout`/`ptr` exactly as `GlobalAlloc::realloc` does. The crate's
    /// former posture was a safe `pub fn` bounded by
    /// `safe_payload_read_span`; that was
    /// reversed after the round5 review showed the same-class in-place branch
    /// resurrecting a freed block and the foreign/move legs being reachable
    /// from safe code. See `# Safety` and `CHANGELOG.md` (R6-MS-1/2).
    ///
    /// # Safety
    ///
    /// The caller must uphold the [`GlobalAlloc::realloc`](::core::alloc::GlobalAlloc::realloc) contract for `ptr`
    /// and `old_layout`:
    ///
    /// - `ptr` is **null** OR the exact **start** pointer of a currently-LIVE
    ///   allocation owned by *this* `AllocCore`, made with a `Layout` whose
    ///   size/align match `old_layout`. It MUST NOT be an interior pointer.
    /// - `old_layout` exactly matches the allocation's layout; in particular
    ///   `old_layout.size()` must not exceed the block's true size (the move
    ///   leg copies that many bytes out of `ptr`).
    /// - On success (`!null` return) the OLD `ptr` is freed by this call — it
    ///   MUST NOT be used or re-freed afterwards. On null return `ptr` is left
    ///   intact and still owned by the caller.
    /// - `ptr` is not a foreign / already-released-unmapped base.
    ///
    /// Null `ptr` is always safe (early return).
    #[allow(unsafe_code)] // R6-MS-1/2: `unsafe fn` boundary (caller-pointer contract).
    pub unsafe fn realloc(&mut self, ptr: *mut u8, old_layout: Layout, new_size: usize) -> *mut u8 {
        if ptr.is_null() {
            return core::ptr::null_mut();
        }
        // Task #366 (bench-internals only): count this API-level attempt here;
        // `HeapCore::realloc` never delegates here — entries never overlap.
        #[cfg(feature = "bench-internals")]
        note_realloc_call();
        // OPT-F / OPT-G: try the in-place fast paths first (Large grow-in-span
        // and Small same-class). The detection logic lives in ONE place —
        // `realloc_inplace_fast_path_known_base` — shared with `try_realloc_inplace_known_base`
        // (which `HeapCore::realloc` calls so its alloc leg can route through
        // the magazine-aware `HeapCore::alloc`). Keeping a single source of
        // truth here closes the unmarked duplication/divergence hazard flagged
        // in the X-arc retrospective (C2): a bugfix applied to one copy but
        // not the other would silently disagree.
        let Some((base, block)) = self.canonical_block_of(ptr) else {
            // Foreign/unregistered pointer: NOT a legitimate move-leg
            // candidate at the substrate level (see doc comment above and F1
            // in the UB/memory-safety audit). Symmetric with `dealloc`'s
            // foreign-pointer no-op — return null instead of falling through
            // to `self.alloc` + `Node::copy_nonoverlapping(ptr, ..)`, which
            // would read `old_layout.size()` bytes from an address we never
            // registered.
            return core::ptr::null_mut();
        };
        #[cfg(any(feature = "misuse-checks", debug_assertions))]
        // SAFETY: `base` is the canonical live reservation root just
        // returned by `canonical_block_of` (table membership resolved,
        // mapping live for the duration of the call); the header read stays
        // within the live mapped header; `block`/`ptr` is never dereferenced.
        if unsafe { Self::large_payload_mismatch(base, block) } {
            crate::alloc_core::state_byte::StateByte::shadow_reject(
                b"sefer-alloc: misuse check rejected a realloc of an interior pointer in safe mode\n",
            );
            return core::ptr::null_mut();
        }
        if let Some(p) =
            self.realloc_inplace_fast_path_known_base(base, block, old_layout, new_size)
        {
            return p;
        }
        // In-place fast paths did not apply: alloc a fresh block, copy the
        // preserved prefix, and free the old block.
        // R2-1 (soundness, defence-in-depth under the `unsafe fn` contract /
        // R6-MS-1/2): the move leg copies `min(old_layout.size(), new_size)`
        // bytes OUT of `ptr`, but `contains_base(base)` proved only that the
        // segment is ours & mapped — NOT that it is as large as `old_layout`
        // claims. A caller bug (e.g. 8 MiB claimed for a 16-byte block) must
        // not become an OOB READ (the write side is always safe: `copy <=
        // new_size <= the fresh allocation`). Reject (null, `ptr` untouched)
        // when the claimed old size exceeds the segment's actual committed
        // span — always a same-thread read of the owner-only commit frontier
        // (R2-02; `contains_base` proved `base` is one of THIS
        // single-threaded `AllocCore`'s own segments) — see
        // `safe_payload_read_span`'s doc.
        #[cfg(any(feature = "misuse-checks", debug_assertions))]
        // SAFETY: `canonical_block_of` resolved `base` as one of this owner's
        // live registered segments (the `safe_payload_read_span` # Safety
        // ownership requirement); `block` is the root-derived payload.
        if old_layout.size() > unsafe { AllocCore::safe_payload_read_span(base, block) } {
            crate::alloc_core::state_byte::StateByte::shadow_reject(
                b"sefer-alloc: misuse check rejected a realloc with an oversized old layout in safe mode\n",
            );
            return core::ptr::null_mut();
        }
        let new_layout = match Layout::from_size_align(new_size, old_layout.align()) {
            Ok(l) => l,
            Err(_) => return core::ptr::null_mut(),
        };
        // Task #332 stage A (corrected): the single `classify` lives inside
        // `alloc_realloc_move` (Small arm: NO second classification; Large
        // destination routed with origin `ReallocMove`).
        let new_ptr = self.alloc_realloc_move(
            new_layout,
            #[cfg(feature = "large-realloc-growth-room")]
            (new_size > old_layout.size()),
        );
        if new_ptr.is_null() {
            return core::ptr::null_mut();
        }
        // A successful move makes the old Large mapping's first-life THP
        // control stale; failed allocation leaves its token untouched. The
        // token is read BEFORE the clear so the invalidation is attributed
        // to its token-derived group (successful control vs premise
        // failure) exactly once; a zero token was never a control
        // observation and is not sampled. The old recorded large size is
        // read BEFORE the clear so an unknown token's defensive error is
        // attributed to the reallocated mapping's own request size.
        #[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        if unsafe { crate::alloc_core::segment_header::SegmentHeader::kind_at(base) }
            == SegmentKind::Large
        {
            #[allow(unsafe_code)] // R25-1: scoped unsafe block, owner-realloc contract.
            // SAFETY: `base` is the aligned base of this owner's live segment
            // with an initialized header; the field is plain and owner-only.
            let token = unsafe { SegmentHeader::thp_observation_at(base) };
            if token != 0 {
                // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the mapping stays live through this read (`SegmentHeader::read_at` # Safety).
                let size =
                    unsafe { crate::alloc_core::segment_header::SegmentHeader::read_at(base) }
                        .large_size;
                ThpRuntime::note_realloc_invalidated_by_token(token, size);
            }
            #[allow(unsafe_code)] // R25-1: scoped unsafe block, owner-realloc contract.
            // SAFETY: `base` is the aligned base of this owner's live segment
            // with an initialized header; the field is plain, owner-written only.
            let () = unsafe { SegmentHeader::set_thp_observation_at(base, 0) };
        }
        let copy = old_layout.size().min(new_size);
        Node::copy_nonoverlapping(block, new_ptr, copy);
        // Task #392 (bench-internals only): successful move — classify the
        // `alloc_realloc_move` destination (Small/Large ReallocMove origin);
        // the attempt itself was counted at this fn's entry.
        #[cfg(feature = "bench-internals")]
        note_realloc_move_classified(new_size, old_layout.align(), copy as u64);
        // SAFETY: `block` is the root-derived form of the caller's live
        // allocation. Its true size bounds the move-leg read, and `new_ptr`
        // holds the copied prefix. Freeing it once completes the realloc.
        unsafe { self.dealloc_at_base(block, old_layout, base) };
        new_ptr
    }
}
