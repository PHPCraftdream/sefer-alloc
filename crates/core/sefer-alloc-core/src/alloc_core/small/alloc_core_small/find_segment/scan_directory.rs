//! R11-6 / R12-1 candidate discovery over the materialised per-class
//! directory sidecar — `scan_directory_candidates` (mechanical split of the
//! former `find_segment/scan.rs`; pure code movement plus the P265
//! high-water bound of task #229 and the P590 O(1) per-class negative
//! summary in front of the walk, no other behavior changed).

#[cfg(feature = "alloc-segment-directory")]
use crate::alloc_core::os;
#[cfg(feature = "alloc-stats")]
use sefer_segment::support::directory_counters as directory_stats;

use crate::alloc_core::alloc_core::AllocCore;

/// Directory words tested per step of the candidate walk (J8).
#[cfg(feature = "alloc-segment-directory")]
const DIRECTORY_SCAN_CHUNK: usize = 8;
#[cfg(feature = "alloc-segment-directory")]
const _: () = assert!(
    crate::alloc_core::segment_directory::WORDS_PER_CLASS.is_multiple_of(DIRECTORY_SCAN_CHUNK)
);

#[cfg(feature = "alloc-segment-directory")]
impl AllocCore {
    /// P590 follow-up: whether the materialised directory records no free
    /// block of `class_idx` anywhere — the per-class summary word (a count
    /// of the class's set bits across all node buckets) is zero. `false`
    /// when no directory is materialised (nothing is known then). One
    /// by-value load; this is the fact [`Self::scan_directory_candidates`]
    /// answers its negative from, shared so the discovery front reads it
    /// without a call frame.
    #[inline(always)]
    #[allow(unsafe_code)] // Guarded, owner-only by-value summary read.
    pub(super) fn directory_class_summary_empty(&self, class_idx: usize) -> bool {
        // SAFETY: `self.directory_sidecar` is checked non-null first and was
        // produced by `reserve_directory_sidecar`; `class_idx` is a valid
        // small class (every caller indexes per-class state with it); the
        // read is by value and no reference escapes.
        !self.directory_sidecar.is_null()
            && unsafe { os::read_directory_class_set_bits(self.directory_sidecar, class_idx) } == 0
    }

    /// P590: the directory lookup's front door — the materialisation check
    /// and the O(1) per-class negative summary stay inline in the discovery
    /// fast path; only a class with at least one set bit pays for the
    /// out-of-line candidate walk ([`Self::scan_directory_walk`]).
    #[inline]
    pub(super) fn scan_directory_candidates(
        &mut self,
        class_idx: usize,
        #[cfg(feature = "numa-aware")] my_node: u32,
        drain: bool,
    ) -> Option<*mut u8> {
        if self.directory_sidecar.is_null() {
            return None;
        }
        // P590: O(1) negative summary. `class_set_bits[class_idx] == 0` is
        // the same fact as "every in-bound word of the walk, in every node
        // bucket, is zero", so the walk would return `None` without
        // validating a single candidate — answer that directly, without the
        // bounded word copy, the bucket list or the chunk folds. Under
        // `alloc-stats` the in-bound window still counts as examined
        // (`bound` words in each of the `NODE_BITMAPS` buckets the walk
        // visits — exactly what the walk would have counted): the summary
        // inspected the whole window in one step, like the J8 zero-chunk
        // skip inspects a chunk.
        if self.directory_class_summary_empty(class_idx) {
            #[cfg(feature = "alloc-stats")]
            directory_stats::directory_words_examined().fetch_add(
                ((self.table.count() as usize)
                    .div_ceil(64)
                    .min(crate::alloc_core::segment_directory::WORDS_PER_CLASS)
                    * crate::alloc_core::segment_directory::NODE_BITMAPS) as u64,
                core::sync::atomic::Ordering::Relaxed,
            );
            return None;
        }
        self.scan_directory_walk(
            class_idx,
            #[cfg(feature = "numa-aware")]
            my_node,
            drain,
        )
    }

    #[inline(never)]
    #[allow(unsafe_code)] // Guarded, owner-only directory reads; both copy by value.
    fn scan_directory_walk(
        &mut self,
        class_idx: usize,
        #[cfg(feature = "numa-aware")] my_node: u32,
        drain: bool,
    ) -> Option<*mut u8> {
        //
        // Query the materialised sidecar's per-class bitmap for set bits:
        // each set bit is a CANDIDATE segment whose BinTable *was* non-empty
        // for `class_idx` at the last transition event. The bitmap can lag,
        // so every candidate is VALIDATED: (1) base_at(slot) != null,
        // (2) kind is Small/Primordial, (3) BinTable head STILL non-null.
        // Routed candidates consume terminal sidecar cuts before the BinTable
        // read; route borrows end before decommit/pool finalization; a valid
        // hit calls `unpool_if_present(base)`.
        //
        // On a directory MISS, R8-2 (task #215) makes the directory
        // AUTHORITATIVE in the common case: return `None` immediately (no
        // O(S) scan); every `DIRECTORY_MISS_FULL_SCAN_PERIOD` misses a
        // periodic re-validation full scan still runs as a safety net (and
        // self-heals drift — see the linear-scan success path).
        //
        // R11-6 (task #234): the node-indexed `class_nonempty_by_node` bitmap
        // makes this lookup active under `numa-aware` too — own node bucket
        // first, then shared unknown, then foreign real-node buckets, the
        // same local-first preference the linear-scan fallback implements
        // independently when the sidecar is not materialised or misses.

        if !self.directory_sidecar.is_null() {
            // R12-1 (task #252): do NOT hold a live `&'static SegmentDirectory`
            // across this loop. `validate_directory_candidate` below can call
            // `publish_empty` / `sync_directory_for_segment_classes`, which
            // materialise a `&'static mut SegmentDirectory` on the SAME
            // allocation (via `deref_directory_sidecar_mut`) to self-heal a
            // stale bit. Holding a live shared reference across that call is
            // aliasing UB under Stacked/Tree Borrows (`&T` and `&mut T` both
            // live over one allocation), independent of the single-threaded
            // owner discipline that makes it data-race-free. Each word-array
            // is instead read BY VALUE via `os::read_directory_class_words`
            // (a bounded raw-pointer `copy_nonoverlapping` into MaybeUninit,
            // copy-by-value, no reference retained) immediately
            // before it is scanned, so no directory reference is ever live
            // across `validate_directory_candidate`. Every bit read this way
            // is already just a CANDIDATE — re-validated (base non-null,
            // kind, BinTable head) below — so reading a possibly-one-word-
            // stale snapshot changes nothing observable.

            // R11-6: scan the per-node bitmaps in NUMA preference order.
            //
            // Non-numa-aware: a single bucket [0] — byte-for-byte the
            // pre-R11-6 flat-bitmap scan (the outer loop runs once).
            //
            // Numa-aware: LOCAL bucket first (matches `my_node`), then the
            // UNKNOWN bucket (`NO_NODE_RAW` / out-of-range segments, treated
            // as local-equivalent — mirroring the linear scan's binding
            // `seg_node != my_node && seg_node != NO_NODE_RAW` semantics
            // precisely: a NO_NODE segment is preferred over any foreign
            // segment, exactly as today), then FOREIGN real-node buckets in
            // ascending order. This preserves the two-pass local-first /
            // foreign-fallback preference the R7 plan (R10-6 §3.1) mandates.
            #[cfg(feature = "numa-aware")]
            let (buckets, n_buckets): (
                [usize; crate::alloc_core::segment_directory::NODE_BITMAPS],
                usize,
            ) = {
                let mut buckets = [0usize; crate::alloc_core::segment_directory::NODE_BITMAPS];
                let mut n = 0usize;
                // R12-2: read-by-value (no live `&SegmentDirectory` retained
                // — see `os::read_directory_node_bucket`'s doc comment,
                // mirroring the R12-1 discipline `read_directory_class_words`
                // established for the word-array reads below).
                // SAFETY (R17-2, task #319): `self.directory_sidecar` is
                // non-null (guarded by the `!self.directory_sidecar.is_null()`
                // check above) and was produced by
                // `reserve_directory_sidecar`, which fully initialises it.
                // `AllocCore`'s owner-only discipline (neither `Send` nor
                // `Sync`) rules out a concurrent writer; the read is by-value,
                // so no reference to the sidecar escapes.
                let my_bucket =
                    unsafe { os::read_directory_node_bucket(self.directory_sidecar, my_node) };
                buckets[n] = my_bucket;
                n += 1;
                // Unknown bucket — local-equivalent (R10-6 §3.2 "treated as
                // acceptable/local-equivalent, matching today's scan"). Scanned
                // BEFORE foreign so a NO_NODE segment is never deprioritised
                // below a foreign one.
                let unknown = crate::alloc_core::segment_directory::MAX_NODES;
                if unknown != my_bucket {
                    buckets[n] = unknown;
                    n += 1;
                }
                // Foreign real-node buckets, ascending.
                for nb in 0..crate::alloc_core::segment_directory::MAX_NODES {
                    if nb != my_bucket {
                        buckets[n] = nb;
                        n += 1;
                    }
                }
                (buckets, n)
            };
            // Single bucket [0] (pre-R11-6 layout) — no mutation needed, so
            // `buckets`/`n_buckets` are bound directly in their final state
            // (avoids an unused `mut` / dead initial-write warning under
            // `not(numa-aware))`, which is the production default).
            #[cfg(not(feature = "numa-aware"))]
            let (buckets, n_buckets): (
                [usize; crate::alloc_core::segment_directory::NODE_BITMAPS],
                usize,
            ) = ([0; crate::alloc_core::segment_directory::NODE_BITMAPS], 1);

            // P265 (task #229): bound the walk to word indices that can name
            // a slot below `SegmentTable::count()` — the slot HIGH-WATER
            // mark. `register` recycles a slot strictly below `count` or
            // appends AT `count` (incrementing it); `unregister`/`recycle`
            // never shrink it; every directory bit is published with
            // `slot_idx = segment_id` < count. A bit at word
            // `>= ceil(count / 64)` can only name never-registered slots, so
            // those words are provably dead and are skipped (and un-counted).
            // The bound comes from the owner-exclusive table: by-value
            // snapshot discipline, candidate ordering, validation, the J8
            // zero skip, and NUMA bucket order are unchanged.
            let bound = (self.table.count() as usize)
                .div_ceil(64)
                .min(crate::alloc_core::segment_directory::WORDS_PER_CLASS);
            for &nb in buckets.iter().take(n_buckets) {
                // R12-1: read this bucket/class's word window BY VALUE — no
                // `&SegmentDirectory` reference is retained across the
                // `validate_directory_candidate` calls below (see the doc
                // comment above and on `os::read_directory_class_words`).
                // P265: the sidecar read itself is BOUNDED — exactly the
                // first `bound` words are copied into the stack slot, the
                // sidecar tail (slots >= count) is never read, and only the
                // initialized prefix is turned into a slice below.
                // SAFETY (R17-2, task #319): `self.directory_sidecar` is
                // non-null (guarded by the
                // `!self.directory_sidecar.is_null()` check above) and was
                // produced by `reserve_directory_sidecar`, which fully
                // initialises it. `AllocCore`'s owner-only discipline (neither
                // `Send` nor `Sync`) rules out a concurrent writer; the read
                // is by-value, so no reference to the sidecar escapes.
                // SAFETY (P265): `bound` is in `0..=WORDS_PER_CLASS` (div_ceil
                // of the count, clamped; zero reads nothing and the walk below
                // does not iterate); `words_buf` is a valid
                // `MaybeUninit<[u64; WORDS_PER_CLASS]>` stack slot, so writing
                // its first `bound` `u64`s is in-bounds, and the `prefix`
                // slice below covers exactly the `bound` words this call
                // initialized — no uninitialised element is ever loaded.
                let mut words_buf = core::mem::MaybeUninit::<
                    [u64; crate::alloc_core::segment_directory::WORDS_PER_CLASS],
                >::uninit();
                unsafe {
                    os::read_directory_class_words(
                        self.directory_sidecar,
                        nb,
                        class_idx,
                        bound,
                        &mut words_buf,
                    );
                }
                // SAFETY (P265): the first `bound` slots of `words_buf` were
                // just initialized by `read_directory_class_words` (its
                // contract), `bound` is fixed for this whole bucket walk, and
                // `prefix` is never used past `bound` — reading only the
                // initialized prefix of a `MaybeUninit` through a raw slice
                // view is sound.
                let prefix =
                    unsafe { core::slice::from_raw_parts(words_buf.as_ptr().cast::<u64>(), bound) };

                // J8: a heap that only grows has almost no set bit for a class, so the
                // walk tests eight words at a time and skips an all-zero block at once.
                // A non-zero block runs the former word-by-word body unchanged (same
                // bits, same order, same early return).
                // P265: only the IN-BOUND slice is loaded/OR-tested — the
                // chunk is truncated to `in_chunk` words BEFORE the zero
                // fold, so no word outside the snapshot prefix (slots >=
                // count) is ever read or examined, in stats or otherwise.
                let mut chunk_start = 0usize;
                while chunk_start < bound {
                    let in_chunk = DIRECTORY_SCAN_CHUNK.min(bound - chunk_start);
                    let chunk = &prefix[chunk_start..chunk_start + in_chunk];
                    if chunk.iter().fold(0u64, |acc, &x| acc | x) == 0 {
                        // R7-A0 / R13-01: the whole (possibly truncated)
                        // chunk was examined and skipped in one step — the
                        // J8 zero-skip `continue`s WITHOUT running the
                        // per-word body (no double count, no candidate scan).
                        #[cfg(feature = "alloc-stats")]
                        directory_stats::directory_words_examined()
                            .fetch_add(in_chunk as u64, core::sync::atomic::Ordering::Relaxed);
                        chunk_start += DIRECTORY_SCAN_CHUNK;
                        continue;
                    }
                    for (k, &word_val) in chunk.iter().enumerate() {
                        let w = chunk_start + k;
                        let mut bits = word_val;
                        // R7-A0 / R13-01: count each word examined — including
                        // all-zero words — before the zero-word skip below.
                        #[cfg(feature = "alloc-stats")]
                        directory_stats::directory_words_examined()
                            .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
                        if bits == 0 {
                            continue;
                        }

                        while bits != 0 {
                            let j = bits.trailing_zeros() as usize;
                            bits &= bits - 1; // clear lowest set bit
                            let slot_idx = w * 64 + j;

                            // Validate this candidate (base, kind, sidecar drain,
                            // BinTable head) — the SINGLE choke point shared with
                            // the non-NUMA path so the criteria are byte-for-byte
                            // identical.
                            if let Some(base) =
                                self.validate_directory_candidate(class_idx, slot_idx, drain)
                            {
                                return Some(base);
                            }
                        }
                    }
                    chunk_start += DIRECTORY_SCAN_CHUNK;
                }
            }
        }
        None
    }
}
