// Several items here are consumed only by the root `sefer-alloc` crate
// (cross-crate re-exports), so the in-crate dead-code lint is a false positive.
#![allow(dead_code)]
use crate::alloc_core::segment_header::{SegmentHeader, SegmentKind, SegmentMeta, FREE_LIST_NULL};
use crate::alloc_core::segment_layout::word_bit;
use crate::alloc_core::segment_table::{SegmentTable, MAX_SEGMENTS};
use crate::alloc_core::size_classes::SMALL_CLASS_COUNT;

/// Threshold (in registered segment-table slots) at which the directory
/// sidecar is materialised. Below this count, the linear scan visits so few
/// segments that the directory's fixed overhead is not justified.
///
/// Originally 32, chosen from `docs/perf/R7_DIRECTORY_BASELINE.md` §3: at
/// S=32 the scan costs ~442 ns mean and the p99 touches 1 us — a clear win
/// for the then ~100 ns directory lookup, while the A6 GO gate (`S <= 16 not
/// worse than 2%`) was satisfied by definition (S < 32 kept the linear scan).
///
/// ## Why 4 (P590)
///
/// The ~100 ns lookup cost that justified 32 was the word walk. With the
/// O(1) per-class negative summary ([`SegmentDirectory::class_set_bits`])
/// a negative directory lookup — the common case of a growing heap — is one
/// owner load, cheaper than visiting even ONE segment header in the linear
/// scan, and a positive lookup walks `ceil(count / 64)` words (one word
/// below 64 slots). Below the threshold every refill miss scans every
/// active Small segment: a heap holding S < 32 segments paid O(S) header
/// visits per refill miss (measured by CI run 49584144241: ~696 Ir per
/// discovery in `grow64` at scale 0.125, where the fill stays near 32
/// segments and the directory hardly materialised). At 4 the
/// pre-directory scan is bounded by three segments for every heap size (the
/// sidecar is materialised as soon as `table.count() >= 4`), while a heap
/// that never reaches four segments (the primordial one included) never
/// reserves the sidecar (one ~28 KiB VM span per heap, pages touched only
/// for classes in use).
pub const DIRECTORY_MATERIALIZE_THRESHOLD: u32 = 4;

/// R8-2 (task #215) / R9-8 (task #230): once the directory is materialised, a
/// genuine directory MISS (no candidate validated) for a GIVEN class is trusted
/// authoritative for this many consecutive misses OF THAT CLASS before a full
/// linear-scan re-validation pass runs, for standalone tables. Routed tables
/// always use the fallback/rescue scan after a negative lookup; they do not use
/// the trusted-negative cadence. The streak is tracked
/// PER-CLASS (`AllocCore::directory_miss_streak: [u8; SMALL_CLASS_COUNT]`), so a
/// drift-affected class trips its OWN rescan promptly regardless of how often
/// other (healthy) classes miss — directly bounding the worst case of a
/// directory-invariant violation to `DIRECTORY_MISS_FULL_SCAN_PERIOD` wasted
/// segments for the drifted class (not diluted by cross-class traffic, as the
/// pre-R9-8 single shared counter was).
///
/// This bounds the cost of any undiscovered incremental-sync drift (task #214's
/// test suite establishes the directory tracks true state correctly in every
/// tested scenario, but a periodic safety net catches anything that isn't) —
/// see `AllocCore::find_segment_with_free_impl`'s directory-miss handling, and
/// the R9-8 rescue scan that runs before OOM as a second backstop.
///
/// ## Why 64 (was 256 pre-R9-8)
///
/// Pre-R9-8 the streak was a SINGLE `u32` shared across every size class, so
/// 256 was the TOTAL across all classes — a drifted class that was only a
/// fraction of miss traffic could wait far longer than 256 of ITS OWN misses
/// before the shared counter tripped a rescan. R9-8 makes the counter
/// per-class, so this constant is now the PER-CLASS threshold. A shorter value
/// than 256 is defensible because a single class's own miss traffic is a much
/// smaller fraction of total allocator activity than all classes combined: 64
/// per-class achieves comparable wall-clock detection latency to the old global
/// 256 under realistic multi-class load (a drifted class contributing ~1/4 of
/// misses trips at its own 64th miss ≈ the same wall-clock point the global
/// 256 would have), while STRICTLY improving detection for a low-activity
/// drifted class (which the shared counter could starve indefinitely under busy
/// healthy-class traffic). Worst case caps at 64 wasted 4 MiB segments = 256 MiB
/// of address space (4× tighter than the pre-R9-8 1 GiB), before the R9-8
/// rescue scan backstops the OOM path on top. For a SINGLE active class, 64
/// trips 4× sooner than the old 256 — strictly better detection latency (the
/// R9-8 requirement "equivalent-or-better when one class is active"), at the
/// cost of ~1/64 ≈ 1.5% of that class's misses running a re-validation scan
/// that (for a healthy directory) finds nothing — negligible.
///
/// Must fit in a `u8` (the per-class streak storage); the const-assert in
/// `AllocCore` pins this.
///
/// ## P590: the FLOOR of a segment-count-scaled period
///
/// A re-validation pass visits every active Small segment, so at a fixed
/// period of 64 its amortised cost grows with the heap: `S / 64` header
/// visits per trusted miss (about four per refill miss for a 1 GiB heap of
/// ~260 segments — each visit a cache-cold header read at a 4 MiB stride).
/// Since P590 the effective period is the slot high-water count clamped to
/// `[DIRECTORY_MISS_FULL_SCAN_PERIOD, DIRECTORY_MISS_FULL_SCAN_PERIOD_MAX]`
/// (`find_segment_with_free_impl`), which keeps the amortised re-validation
/// cost at <= one header visit per trusted miss up to 255 slots (~1 GiB).
/// For a table of at most 64 slots the period is exactly this constant — the
/// R9-8 behaviour and analysis above are unchanged there. Above it the
/// drift bound loosens in proportion to the heap: at most
/// `DIRECTORY_MISS_FULL_SCAN_PERIOD_MAX` (255) refill misses of one drifted
/// class before its re-validation, i.e. at most one refill batch per
/// trusted miss and never more misses than the heap has segment slots
/// (capped at 255), with the R9-8 OOM rescue scan still on top.
pub const DIRECTORY_MISS_FULL_SCAN_PERIOD: u32 = 64;

/// P590: the CEILING of the segment-count-scaled re-validation period (see
/// [`DIRECTORY_MISS_FULL_SCAN_PERIOD`]'s P590 section) — the largest value
/// the `u8` per-class streak can reach (`saturating_add`).
pub const DIRECTORY_MISS_FULL_SCAN_PERIOD_MAX: u32 = u8::MAX as u32;

// R9-8: the per-class streak is stored as `u8` (keeps it at
// `SMALL_CLASS_COUNT` bytes total). Pin at compile time that the period never
// exceeds `u8::MAX` so a future bump cannot silently wrap the per-class counter.
const _: () = assert!(
    DIRECTORY_MISS_FULL_SCAN_PERIOD <= DIRECTORY_MISS_FULL_SCAN_PERIOD_MAX
        && DIRECTORY_MISS_FULL_SCAN_PERIOD_MAX <= u8::MAX as u32,
    "the scaled re-validation period must fit in the u8 per-class streak storage"
);

/// Number of `u64` words per class in the `class_nonempty` bitmap.
/// `MAX_SEGMENTS = 4096`, so 4096 / 64 = 64 words cover the full slot space.
pub const WORDS_PER_CLASS: usize = MAX_SEGMENTS / 64;

// Compile-time check: MAX_SEGMENTS must be a multiple of 64 for the bitmap
// to cover every slot exactly (no partial word at the tail).
const _: () = assert!(
    MAX_SEGMENTS.is_multiple_of(64),
    "MAX_SEGMENTS must be a multiple of 64 for the directory bitmap"
);

// ── R11-6 / R12-2: NUMA node-indexed directory dimensions ──────────────────
//
// Under `numa-aware`, the directory gains an outer `[NODE_BITMAPS]` dimension
// indexing per-node bitmaps (R10-6 §3.2 Approach A). `MAX_NODES` is the
// number of distinct real-node buckets the directory can track SIMULTANEOUSLY;
// bucket index `MAX_NODES` is the "unknown/overflow" bucket. Under
// non-`numa-aware`, `NODE_BITMAPS == 1` (single bucket, byte-for-byte the
// pre-R11-6 layout).
//
// ### R12-2: compact dense mapping (P0 design-defect fix)
//
// `numa-shim` scans up to 64 real OS node ids (`crates/platform/numa-shim/src/lib.rs`
// `cpu_to_numa_node`), but pre-R12-2 `node_bucket` used the raw OS `node_id`
// as a DIRECT array index clamped at `MAX_NODES = 8`: every node id `>= 8`
// fell into the shared unknown bucket regardless of how many distinct nodes
// were actually observed. On a >8-node host this silently defeated the R11-6
// locality optimisation for every thread pinned to node 8+ (a thread on node
// 9 would prefer a node-10 segment over its own node-9 segment, because both
// physically land in the same unknown bucket and the scan visits unknown
// before ascending foreign buckets).
//
// The fix keeps `MAX_NODES = 8` REAL-node buckets (the R10-6 §3.2 sizing:
// typical hosts have <=8 active nodes, and the sidecar is a per-`AllocCore`
// lazy-materialised structure — see the module doc's memory table) but
// decouples the bucket INDEX from the raw OS node id. `node_ids[MAX_NODES]`
// records, in first-seen order, which OS node id owns each bucket slot; a
// node id is assigned the next free slot the first time a segment on that
// node is registered. Only once MORE than `MAX_NODES` DISTINCT node ids have
// actually been observed does a node fall back to the shared unknown bucket
// — the degradation R10-6 always intended, now gated on real multi-node
// fan-out rather than on the numeric value of the OS node id. This keeps the
// non-NUMA and typical (<=8-active-node) NUMA memory footprint identical to
// pre-R12-2 (`MAX_NODES = 8` is unchanged), while correctly preserving
// locality for hosts that expose node ids 8..63 as long as no single process
// touches more than 8 of them concurrently — the common case even on large
// machines, since a process is usually confined to a handful of nodes by
// `cpuset`/`taskset`/scheduler affinity.
//
// Raising `MAX_NODES` to 64 instead (`NODE_BITMAPS = 65`) was rejected: it
// multiplies the per-`AllocCore` sidecar from ~56 KiB to ~400 KiB (default
// class config; ~64 KiB to ~448 KiB under `medium-classes`) for EVERY heap
// that crosses the 32-segment materialisation threshold under `numa-aware`,
// even on hosts that only ever populate 2-3 buckets — a 7x fixed tax paid by
// the common case to cover a rare one. The dense map pays for what is
// actually used.

/// Maximum number of distinct NUMA node buckets in the directory. R10-6 §3.2
/// recommends 8 (covers current x86 server topologies with typical process
/// node affinity). `numa-shim` itself scans up to 64 raw OS node ids, but
/// R12-2's dense `node_ids` map means this is a cap on DISTINCT nodes
/// concurrently tracked by one directory, not a cap on the raw OS node id
/// space — see the module-level R12-2 note above.
#[cfg(feature = "numa-aware")]
pub const MAX_NODES: usize = 8;

/// Number of per-node bitmaps in the directory: `MAX_NODES` real-node buckets
/// plus one "unknown node" bucket (for `NO_NODE_RAW` / out-of-range ids, and
/// for any node id observed after all `MAX_NODES` slots are already taken by
/// other distinct nodes). Under non-`numa-aware`, degenerates to 1 (the
/// single pre-R11-6 bucket) so non-NUMA memory is byte-for-byte unaffected.
#[cfg(not(feature = "numa-aware"))]
pub const NODE_BITMAPS: usize = 1;

#[cfg(feature = "numa-aware")]
pub const NODE_BITMAPS: usize = MAX_NODES + 1;

/// Sentinel for an unused slot in [`SegmentDirectory::node_ids`] (no OS node
/// id has claimed this bucket yet). Distinct from any real node id and from
/// `NO_NODE_RAW`'s `u32::MAX` is unnecessary to avoid — `NO_NODE_RAW` never
/// reaches the registration path (`node_bucket_mut` short-circuits it to the
/// unknown bucket before touching `node_ids`), so reusing `u32::MAX` here is
/// safe and keeps the sentinel space small.
#[cfg(feature = "numa-aware")]
const NODE_SLOT_EMPTY: u32 = u32::MAX;

// ── R13-2 (task #272): bucket-slot reuse ────────────────────────────────────
//
// R12-2's `node_ids` registration table is append-only: a node claims a free
// slot on first use and NEVER releases it, even after every segment on that
// node is gone. On a host (or a long-lived heap) that observes more than
// `MAX_NODES` DISTINCT node ids over its lifetime — migration across cgroups,
// a scheduler that rebalances threads across NUMA nodes over time, or simply
// a long-running process that eventually touches a 9th node — every node
// past the 8th permanently lands in the shared unknown bucket, even once
// several of the first 8 buckets have gone completely idle (every class of
// that bucket empty, i.e. the node currently owns zero live segments for this
// heap). This defeats the R11-6 locality optimisation forever for any such
// heap, which is exactly the kind of long-lived-heap regression the R10-6/
// R11-6/R12-2 line of work was meant to fix, not reintroduce.
//
// Fix: track, per REAL-node bucket (`[0, MAX_NODES)`; the shared unknown
// bucket `MAX_NODES` is never reused — see below), a live count of SET bits
// across every `(class, word)` cell in that bucket's `WORDS_PER_CLASS *
// SMALL_CLASS_COUNT` bitmap. `set_bit`/`clear_bit` inspect the PREVIOUS value
// of the bit they are about to touch (not the caller's claimed empty/non-empty
// transition) before updating the counter, so the counter is correct
// regardless of caller discipline — in particular it stays correct across
// `rebuild_from_table` (which calls `set_bit` unconditionally for every
// non-empty class head found, with no prior "was this a transition" check)
// and the test-only `dbg_directory_force_clear_bit` hook (which manufactures
// a clear outside the normal empty/non-empty invariant). When a real-node
// bucket's counter reaches 0 — every bit in that bucket's ENTIRE bitmap is
// now clear, i.e. every class on every segment ever attributed to that node
// is empty — the bucket's `node_ids` slot is freed (`NODE_SLOT_EMPTY`) and
// immediately eligible for `node_bucket_mut` to hand to the next
// never-before-seen node, exactly as if that slot had never been claimed.
//
// This is authoritative, not a false-negative hazard: the counter tracks the
// SAME bits `dbg_directory_get_bit`/the directory scan reads, so "counter is
// 0" and "no candidate bit is set anywhere in this bucket" are the same fact
// by construction — freeing the slot cannot hide a live segment the directory
// scan itself would still have found (there is nothing left for the scan to
// find in that bucket). The existing periodic full-scan self-heal
// (`DIRECTORY_MISS_FULL_SCAN_PERIOD`) and OOM rescue scan remain the
// independent backstop for any UNRELATED directory-invariant drift; this
// mechanism does not touch or weaken either.
//
// The unknown bucket (`MAX_NODES`) is deliberately excluded from reuse: it is
// not owned by a single node id (`node_ids` has no slot for it — it is the
// overflow/`NO_NODE_RAW` catch-all), so there is no `node_ids` entry to free
// and no reuse to perform for it.
#[cfg(feature = "numa-aware")]
const _: () = assert!(
    MAX_NODES <= u32::MAX as usize,
    "MAX_NODES must fit the active-bit counter width used below"
);

/// Per-class segment directory — the owner-only `class_nonempty` bitmap.
///
/// One file, one export (CLAUDE.md). See the module doc for the full design.
///
/// The struct is `repr(C)` so its layout is deterministic for the
/// `aligned_vmem::reserve_aligned` in-place-init pattern (OS-zeroed pages
/// are a fully valid initial state: every bit zero = "no class in any
/// segment is nonempty" = the pre-rebuild state).
///
/// R11-6: under `numa-aware`, `class_nonempty_by_node` gains an outer
/// `[NODE_BITMAPS]` dimension indexing per-node bitmaps. Under
/// non-`numa-aware`, `NODE_BITMAPS == 1` so the field is byte-for-byte the
/// pre-R11-6 flat 2-D bitmap.
#[repr(C)]
pub struct SegmentDirectory {
    /// `class_nonempty_by_node[node_bucket][class_idx][word]`: bit `j` is set
    /// iff segment-table slot `word * 64 + j` is a live Small/Primordial
    /// segment with `BinTable::head(class_idx) != FREE_LIST_NULL` and
    /// `node_id` mapping to `node_bucket`.
    ///
    /// Plain `u64` (not `AtomicU64`): owner-only, single-writer — see the
    /// module doc.
    pub class_nonempty_by_node: [[[u64; WORDS_PER_CLASS]; SMALL_CLASS_COUNT]; NODE_BITMAPS],

    /// R12-2: dense OS-node-id -> bucket-index registration table.
    /// `node_ids[b] == NODE_SLOT_EMPTY` means bucket `b` has not been claimed
    /// by any node yet; otherwise `node_ids[b]` is the OS node id that owns
    /// bucket `b`. Populated in first-seen order by `node_bucket_mut`. OS-zero
    /// pages are NOT a valid initial state for this field (zero is a real
    /// node id), so [`SegmentDirectory`] cannot be used purely as a
    /// zero-initialized OS page for `numa-aware` builds — see
    /// `init_node_ids_raw`, called once right after the sidecar is reserved.
    #[cfg(feature = "numa-aware")]
    pub node_ids: [u32; MAX_NODES],

    /// R13-2 (task #272): live count of SET bits across bucket `b`'s entire
    /// `class_nonempty_by_node[b]` bitmap (every class, every word). Indexed
    /// `[0, MAX_NODES)` — the shared unknown bucket (`MAX_NODES`) has no
    /// counter slot (it is never reused; see the module-level R13-2 note).
    /// `set_bit`/`clear_bit` increment/decrement this on an ACTUAL bit-value
    /// change (checked against the previous value, not the caller's claimed
    /// transition); when a real bucket's count reaches 0 its `node_ids` slot
    /// is freed for reuse by a future never-before-seen node. OS-zero pages
    /// ARE a valid initial state (all bits clear => all counts 0), so this
    /// field, unlike `node_ids`, needs no explicit re-init on first
    /// materialisation. The already-materialised `dbg_rebuild_directory`
    /// re-run path zeroes this field itself, in lock-step with its raw
    /// zeroing of the bit storage, before re-deriving both via
    /// `rebuild_from_table` (see that call site's R13-2 comment).
    #[cfg(feature = "numa-aware")]
    pub active_bits_by_node: [u32; MAX_NODES],

    /// P590: per-class count of SET bits across EVERY node bucket's
    /// `class_nonempty_by_node[..][class_idx]` word array — the O(1)
    /// negative summary of the directory scan. `class_set_bits[c] == 0`
    /// is the same fact as "every word of class `c`, in every bucket, is
    /// zero", so a directory lookup that reads 0 here returns exactly what
    /// the full word walk would have returned (no candidate) without
    /// copying or folding a single word.
    ///
    /// Maintained in lock-step by every bit mutator (`set_bit`,
    /// `clear_bit`, `clear_bit_all_nodes`, `clear_slot`) on an ACTUAL bit
    /// change, checked against the previous value (never the caller's
    /// claimed transition) — the same discipline as
    /// [`active_bits_by_node`](Self::active_bits_by_node), so idempotent
    /// re-sets (`rebuild_from_table`) and out-of-invariant clears
    /// (`dbg_directory_force_clear_bit`) keep it exact. It summarises the
    /// BITS, not the true bin state: bit drift is still caught only by the
    /// periodic re-validation scan and the OOM rescue scan, exactly as
    /// before. OS-zeroed pages are a valid initial state (all bits clear
    /// => all counts 0). Appended after every pre-existing field so the
    /// bitmap's offsets are unchanged. The bound (`MAX_SEGMENTS *
    /// NODE_BITMAPS`) fits `u32`.
    pub class_set_bits: [u32; SMALL_CLASS_COUNT],
}

const _: () = assert!(
    MAX_SEGMENTS * NODE_BITMAPS <= u32::MAX as usize,
    "class_set_bits must count every bit of one class across all buckets"
);

impl SegmentDirectory {
    /// R12-2: initialise the dense node-id registration table to "all slots
    /// empty". MUST be called once, immediately after the sidecar is
    /// reserved (OS-zeroed pages are not a valid initial state for
    /// `node_ids`: `0` is a legitimate real node id, so leaving the field
    /// OS-zeroed would make bucket 0 permanently pre-claimed by node id `0`
    /// even before any segment on node 0 was ever seen — harmless in effect
    /// since node 0 IS the first node most hosts report, but not the
    /// documented "unclaimed" contract this table relies on). No-op under
    /// non-`numa-aware` (no registration table exists).
    ///
    /// R17-1 (task #318): raw-pointer variant of this repair, callable as the
    /// `fixup` closure passed to `sidecar::reserve_zeroed_with` — that
    /// function hands `fixup` a `*mut SegmentDirectory` over freshly
    /// OS-zeroed, not-yet-fully-valid bytes, so the fixup MUST NOT
    /// materialise a `&mut SegmentDirectory` before this repair has run (see
    /// `reserve_zeroed_with`'s `# Safety` contract). Writes `node_ids`
    /// through `core::ptr::addr_of_mut!` + a raw `write`, never through a
    /// reference to `*p` or to any field of `*p`.
    ///
    /// # Safety
    ///
    /// `unsafe fn`: `p` must be non-null, properly aligned for
    /// `SegmentDirectory`, and valid for writes to its `node_ids` field (the
    /// same freshly-reserved-span contract `reserve_zeroed_with` establishes
    /// for its `fixup` parameter); no reference to `*p` may be live for the
    /// duration of this call.
    #[cfg(feature = "numa-aware")]
    #[allow(unsafe_code)]
    #[inline]
    pub unsafe fn init_node_ids_raw(p: *mut Self) {
        // SAFETY: caller contract (this function's own `# Safety` doc)
        // establishes `p` non-null, properly aligned, and valid for writes to
        // `node_ids`, with no live reference to `*p`. `addr_of_mut!` derives
        // a raw pointer to the `node_ids` field WITHOUT creating an
        // intermediate `&mut SegmentDirectory` or `&mut [u32; MAX_NODES]`
        // over the not-yet-fully-valid value, and `write` overwrites those
        // bytes outright (never reads or drops them), matching `node_ids`'s
        // own not-valid-at-all-zero contract documented on the field.
        unsafe {
            core::ptr::addr_of_mut!((*p).node_ids).write([NODE_SLOT_EMPTY; MAX_NODES]);
        }
    }

    /// Non-`numa-aware` counterpart of [`init_node_ids_raw`](Self::init_node_ids_raw):
    /// no registration table exists, so the repair is a no-op — but the
    /// function still exists (and is still `unsafe fn`, matching its sibling)
    /// so `os::reserve_directory_sidecar` has exactly one call shape to make
    /// regardless of `numa-aware`.
    ///
    /// # Safety
    ///
    /// No preconditions beyond `p` being non-null (never dereferenced) — kept
    /// `unsafe fn` for signature parity with the `numa-aware` variant above,
    /// which does have real preconditions.
    #[cfg(not(feature = "numa-aware"))]
    #[allow(unsafe_code)]
    #[inline]
    pub unsafe fn init_node_ids_raw(_p: *mut Self) {}

    /// R12-2: map a segment `node_id` to its directory bucket index,
    /// REGISTERING a new bucket for a never-before-seen node id if a free
    /// slot remains. Used ONLY by [`set_bit`](Self::set_bit) — the sole write
    /// path that can discover a previously-unseen node (a segment is stamped
    /// with its node id and then bits are set for it; `clear_bit` uses the
    /// read-only `node_bucket` instead, see its own doc comment for why —
    /// R13-2/task #272 fix).
    ///
    /// `NO_NODE_RAW` (`u32::MAX`) and any node id once all `MAX_NODES` slots
    /// are claimed by OTHER distinct nodes map to the shared unknown bucket
    /// (`MAX_NODES`). Under non-`numa-aware`, always returns 0 (the single
    /// bucket) regardless of `node_id`.
    ///
    /// ## R13-2: slots can be reused
    ///
    /// A "free slot" is not only one that has NEVER been claimed — it also
    /// includes a slot a PREVIOUSLY-registered node released because every
    /// bit it ever set went back to 0 (see
    /// [`active_bits_by_node`](Self::active_bits_by_node) and `set_bit`'s /
    /// `clear_bit`'s bookkeeping). Reuse is transparent to this function: a
    /// freed slot reads back as `NODE_SLOT_EMPTY`, identical to a slot that
    /// was never claimed, so the "claim the next free slot" search below
    /// picks it up the same way either way.
    ///
    /// ## Registration order is real-time, not table-slot order
    ///
    /// A node claims its bucket the first time one of ITS classes transitions
    /// empty -> non-empty (the first `set_bit` call that actually reaches
    /// this function for that node) — NOT the first time a segment on that
    /// node is created. A segment created early but fully consumed by the
    /// time the directory materialises contributes no bits (and claims no
    /// bucket) until something is later freed into it. This means bucket
    /// assignment is a function of ALLOCATION HISTORY, not segment-table
    /// slot order — callers that need a REPRODUCIBLE mapping (e.g. a
    /// from-scratch rebuild) MUST reuse the EXISTING `node_ids` table rather
    /// than resetting it, or they can derive a different (still individually
    /// correct, but not bucket-stable) assignment. See `rebuild_from_table`'s
    /// doc comment and `AllocCore::dbg_rebuild_directory`'s R12-2 note for
    /// why this matters (it broke, and then fixed, the per-bucket oracle
    /// test).
    #[inline]
    fn node_bucket_mut(&mut self, node_id: u32) -> usize {
        #[cfg(not(feature = "numa-aware"))]
        {
            let _ = node_id;
            0
        }
        #[cfg(feature = "numa-aware")]
        {
            if node_id == crate::alloc_core::segment_header::NO_NODE_RAW {
                return MAX_NODES;
            }
            // Already registered?
            if let Some(idx) = self.node_ids.iter().position(|&n| n == node_id) {
                return idx;
            }
            // First-seen: claim the next free slot, if any.
            if let Some(idx) = self.node_ids.iter().position(|&n| n == NODE_SLOT_EMPTY) {
                self.node_ids[idx] = node_id;
                return idx;
            }
            // All MAX_NODES slots already claimed by OTHER distinct nodes:
            // overflow into the shared unknown bucket (the R10-6 degradation,
            // now correctly gated on actually-observed node fan-out).
            MAX_NODES
        }
    }

    /// R12-2: read-only counterpart of `node_bucket_mut` — looks up a node
    /// id's bucket WITHOUT registering a new one. Used by `get_bit` and (R13-2,
    /// task #272) `clear_bit`: a node that owns no bit yet (either because it
    /// has never been seen, or because its bucket was just freed by the R13-2
    /// reuse mechanism — see `active_bits_by_node`) has nothing to clear, so
    /// registering a fresh bucket for it here would be pure waste of a scarce
    /// slot for a no-op. The scan-order bucket-list construction in
    /// `alloc_core_small.rs` goes through `os::read_directory_node_bucket`
    /// instead, to preserve the R12-1 no-live-reference discipline. A node id
    /// not found in `node_ids` maps to the shared unknown bucket, matching
    /// `node_bucket_mut`'s overflow behaviour — clearing a bit that was never
    /// set in the unknown bucket is itself a harmless no-op (the bit is
    /// already 0). `numa-aware`-only: under non-`numa-aware` there is only
    /// bucket 0 and both callers use `node_bucket_mut`'s trivial `0` return
    /// directly, so this method would otherwise be dead code.
    #[cfg(feature = "numa-aware")]
    #[inline]
    fn node_bucket(&self, node_id: u32) -> usize {
        if node_id == crate::alloc_core::segment_header::NO_NODE_RAW {
            return MAX_NODES;
        }
        match self.node_ids.iter().position(|&n| n == node_id) {
            Some(idx) => idx,
            None => MAX_NODES,
        }
    }

    /// R13-2 (task #272) TEST-ONLY: read-only forwarder for `node_bucket`,
    /// backing `AllocCore::dbg_directory_node_bucket_for`. Kept as a thin
    /// wrapper (rather than widening `node_bucket`'s own visibility) so the
    /// production call sites of `node_bucket` stay `fn`-private and this
    /// test-only entry point is the one, clearly-named, place a test reaches
    /// through.
    #[cfg(all(
        feature = "alloc-segment-directory",
        feature = "numa-aware",
        feature = "internals"
    ))]
    #[inline]
    pub fn node_bucket_ro(&self, node_id: u32) -> usize {
        self.node_bucket(node_id)
    }

    /// Set the bit for slot `slot_idx` in class `class_idx` in the bitmap for
    /// the node derived from `node_id`. R11-6/R12-2: `node_id` selects the
    /// per-node bucket under `numa-aware` (registering a new bucket for a
    /// never-before-seen node id, see `node_bucket_mut`); under
    /// non-`numa-aware` it is ignored (single bucket).
    ///
    /// R13-2 (task #272): under `numa-aware`, if this call ACTUALLY flips the
    /// bit from 0 to 1 (idempotent re-sets of an already-set bit — e.g. a
    /// `rebuild_from_table` pass re-deriving a bit the incremental path had
    /// already set — do not double-count), bumps `active_bits_by_node[nb]`
    /// for a real-node bucket (`nb < MAX_NODES`; the shared unknown bucket has
    /// no counter slot and is never reused, see the module-level R13-2 note).
    ///
    /// P590: in every configuration, an actual 0 -> 1 flip also bumps the
    /// per-class summary `class_set_bits[class_idx]`; every clear path
    /// decrements it on an actual 1 -> 0 flip.
    #[inline]
    pub fn set_bit(&mut self, node_id: u32, class_idx: usize, slot_idx: usize) {
        debug_assert!(class_idx < SMALL_CLASS_COUNT);
        debug_assert!(slot_idx < MAX_SEGMENTS);
        let nb = self.node_bucket_mut(node_id);
        let (word, bit) = word_bit(slot_idx);
        let mask = 1u64 << bit;
        let cell = &mut self.class_nonempty_by_node[nb][class_idx][word];
        // R13-2: only `numa-aware` maintains the active-bit counter (there is
        // no bucket-reuse concept under a single flat bucket). P590: the
        // previous-value check now runs in every configuration because the
        // per-class summary `class_set_bits` must count actual 0 -> 1 flips
        // only (a re-set of an already-set bit is a no-op for it too).
        let was_set = *cell & mask != 0;
        *cell |= mask;
        if !was_set {
            // P590: the O(1) per-class negative summary counts actual flips.
            self.class_set_bits[class_idx] += 1;
            #[cfg(feature = "numa-aware")]
            if nb < MAX_NODES {
                self.active_bits_by_node[nb] += 1;
            }
        }
    }

    /// Clear the bit for slot `slot_idx` in class `class_idx` in the bitmap for
    /// the node derived from `node_id`.
    ///
    /// R13-2 (task #272): uses the READ-ONLY `node_bucket` lookup (never
    /// `node_bucket_mut`) — a node that has never published a non-empty class
    /// has no bit to clear here regardless, so registering a fresh bucket for
    /// it would only waste one of the limited `MAX_NODES` registration slots
    /// on a guaranteed no-op (this was the pre-R13-2 defect: a drain that
    /// reclaims into a class's bin table and then synchronously re-empties it
    /// in the same pass calls `clear_bit` for a node that never got as far as
    /// `set_bit`, needlessly burning a slot). Under `numa-aware`, if this call
    /// ACTUALLY flips the bit from 1 to 0, decrements
    /// `active_bits_by_node[nb]` for a real-node bucket; when that counter
    /// reaches 0 (every bit this bucket ever set is now clear — the node owns
    /// no live non-empty class anywhere), the bucket's `node_ids` slot is
    /// freed (`NODE_SLOT_EMPTY`) for a future never-before-seen node to claim
    /// via `node_bucket_mut`.
    #[inline]
    pub fn clear_bit(&mut self, node_id: u32, class_idx: usize, slot_idx: usize) {
        debug_assert!(class_idx < SMALL_CLASS_COUNT);
        debug_assert!(slot_idx < MAX_SEGMENTS);
        #[cfg(not(feature = "numa-aware"))]
        let nb = self.node_bucket_mut(node_id);
        #[cfg(feature = "numa-aware")]
        let nb = self.node_bucket(node_id);
        let (word, bit) = word_bit(slot_idx);
        let mask = 1u64 << bit;
        let cell = &mut self.class_nonempty_by_node[nb][class_idx][word];
        let was_set = *cell & mask != 0;
        *cell &= !mask;
        if was_set {
            self.note_class_bit_cleared(class_idx);
            #[cfg(feature = "numa-aware")]
            if nb < MAX_NODES {
                debug_assert!(
                    self.active_bits_by_node[nb] > 0,
                    "clear_bit: active_bits_by_node[{nb}] underflow — a bit was \
                     observed set but the bucket's active-bit counter was already 0"
                );
                self.active_bits_by_node[nb] -= 1;
                if self.active_bits_by_node[nb] == 0 {
                    // Every bit this bucket ever set is now clear: free the
                    // slot for reuse by a future never-before-seen node.
                    self.node_ids[nb] = NODE_SLOT_EMPTY;
                }
            }
        }
    }

    /// P590: one set bit of `class_idx` was just observed flipping to 0 —
    /// keep the O(1) per-class negative summary exact.
    #[inline]
    fn note_class_bit_cleared(&mut self, class_idx: usize) {
        debug_assert!(
            self.class_set_bits[class_idx] > 0,
            "class_set_bits[{class_idx}] underflow — a bit was observed set \
             but the class summary was already 0"
        );
        self.class_set_bits[class_idx] -= 1;
    }

    /// Read the bit for slot `slot_idx` in class `class_idx` in the bitmap for
    /// the node derived from `node_id`. Only used by
    /// `AllocCore::dbg_directory_get_bit_for_node`, itself `numa-aware`-only
    /// (per-node reads are meaningless in the single-bucket non-NUMA
    /// layout — `dbg_directory_get_bit`/`dbg_directory_get_bit_bucket` cover
    /// that case instead).
    #[cfg(all(
        feature = "alloc-segment-directory",
        feature = "numa-aware",
        feature = "internals"
    ))]
    #[inline]
    pub fn get_bit(&self, node_id: u32, class_idx: usize, slot_idx: usize) -> bool {
        debug_assert!(class_idx < SMALL_CLASS_COUNT);
        debug_assert!(slot_idx < MAX_SEGMENTS);
        let nb = self.node_bucket(node_id);
        let (word, bit) = word_bit(slot_idx);
        (self.class_nonempty_by_node[nb][class_idx][word] >> bit) & 1 != 0
    }

    /// R11-6: clear the bit for `(class_idx, slot_idx)` across ALL node
    /// buckets. Used when the caller cannot determine the segment's node
    /// (e.g. clearing a stale bit whose base is null — the segment was
    /// recycled). Under non-`numa-aware` (`NODE_BITMAPS == 1`) this is
    /// identical to `clear_bit`.
    ///
    /// R13-2 (task #272): maintains `active_bits_by_node` in lock-step with
    /// `clear_bit`, iterating every real-node bucket (the unknown bucket has
    /// no counter). Without this, a bit cleared through THIS path (rather
    /// than `clear_bit`) would never decrement the owning bucket's counter,
    /// so a bucket that becomes genuinely idle via a null-base clear could
    /// never reach 0 and would stay permanently unreusable — silently
    /// reintroducing the append-only defect this task fixes, just for one
    /// specific clear path instead of all of them.
    #[inline]
    pub fn clear_bit_all_nodes(&mut self, class_idx: usize, slot_idx: usize) {
        debug_assert!(class_idx < SMALL_CLASS_COUNT);
        debug_assert!(slot_idx < MAX_SEGMENTS);
        let (word, bit) = word_bit(slot_idx);
        let mask = !(1u64 << bit);
        for nb in 0..NODE_BITMAPS {
            let cell = &mut self.class_nonempty_by_node[nb][class_idx][word];
            let was_set = *cell & !mask != 0;
            *cell &= mask;
            if was_set {
                // P590: keep the per-class negative summary exact.
                self.note_class_bit_cleared(class_idx);
                #[cfg(feature = "numa-aware")]
                if nb < MAX_NODES {
                    debug_assert!(
                        self.active_bits_by_node[nb] > 0,
                        "clear_bit_all_nodes: active_bits_by_node[{nb}] underflow"
                    );
                    self.active_bits_by_node[nb] -= 1;
                    if self.active_bits_by_node[nb] == 0 {
                        self.node_ids[nb] = NODE_SLOT_EMPTY;
                    }
                }
            }
        }
    }

    /// Clear ALL classes for a given slot across ALL node buckets (used on
    /// segment recycle — A2 scope, but the primitive belongs here alongside
    /// the other bit ops). R11-6: iterates all node buckets so a reused slot
    /// does not inherit stale bits from any node's bitmap.
    ///
    /// R13-2 (task #272): maintains `active_bits_by_node` in lock-step — see
    /// `clear_bit_all_nodes`'s doc comment for why this matters (segment
    /// recycle, the caller of this function, is exactly the common case that
    /// drives a node's bucket to genuine idleness, so this path bypassing the
    /// counter would defeat the reuse mechanism for the case it matters most).
    #[inline]
    pub fn clear_slot(&mut self, slot_idx: usize) {
        debug_assert!(slot_idx < MAX_SEGMENTS);
        let (word, bit) = word_bit(slot_idx);
        let mask = !(1u64 << bit);
        for nb in 0..NODE_BITMAPS {
            for c in 0..SMALL_CLASS_COUNT {
                let cell = &mut self.class_nonempty_by_node[nb][c][word];
                let was_set = *cell & !mask != 0;
                *cell &= mask;
                if was_set {
                    // P590: keep the per-class negative summary exact.
                    self.note_class_bit_cleared(c);
                    #[cfg(feature = "numa-aware")]
                    if nb < MAX_NODES {
                        debug_assert!(
                            self.active_bits_by_node[nb] > 0,
                            "clear_slot: active_bits_by_node[{nb}] underflow"
                        );
                        self.active_bits_by_node[nb] -= 1;
                        if self.active_bits_by_node[nb] == 0 {
                            self.node_ids[nb] = NODE_SLOT_EMPTY;
                        }
                    }
                }
            }
        }
    }

    /// Full rebuild: walk every registered segment, read each class's
    /// `BinTable` head, set the exact `class_nonempty` bits.
    ///
    /// Called on first materialisation, and again by the TEST-ONLY
    /// `AllocCore::dbg_rebuild_directory` self-heal-verification hook. Skips
    /// null (recycled) slots and non-Small/Primordial (Large) segments.
    ///
    /// R11-6: under `numa-aware`, reads each segment's `node_id_of()` and
    /// routes each set bit through `set_bit`, which places it in the correct
    /// per-node bucket (registering a new bucket via `node_bucket_mut` if
    /// this is the first time this node id is seen SINCE `node_ids` was last
    /// initialised — see `init_node_ids_raw`). Under non-`numa-aware`, all
    /// bits go in bucket 0.
    ///
    /// R12-2: the CALLER decides whether `node_ids` should be reset before
    /// this runs. First materialisation resets it (via `init_node_ids_raw`,
    /// called once in `maybe_materialize_directory`) because there is no
    /// prior mapping to preserve. A LATER rebuild of an already-materialised
    /// directory (`dbg_rebuild_directory`) must NOT reset `node_ids` — doing
    /// so re-derives bucket assignments in TABLE-SLOT order, which can
    /// disagree with the REAL-TIME order the incremental `set_bit` path
    /// established (a node's bucket claim happens on its first non-empty
    /// class transition, not its first segment's creation — see
    /// `node_bucket_mut`'s doc comment) and silently reassigns bucket
    /// identities out from under any caller correlating bucket index across
    /// rebuilds (this is exactly what broke the §7.3 per-bucket oracle
    /// during R12-2 development).
    ///
    /// The `table` reference is the owning `AllocCore`'s `SegmentTable` — the
    /// rebuild reads from it, never writes it. The directory (`&mut self`)'s
    /// BIT storage is expected to already be zeroed by the caller (either
    /// freshly OS-zeroed on first materialisation, or explicitly zeroed by
    /// `dbg_rebuild_directory` before this call) — only non-empty heads need
    /// to be SET here, no pre-clear needed.
    /// # Safety
    ///
    /// scans raw header bytes via `unsafe` (the header store may live in
    /// process-shared memory, so this must not form references to it); the
    /// caller guarantees the table and every registered segment's header are
    /// mapped, initialized, and not concurrently mutated.
    #[allow(unsafe_code)]
    pub unsafe fn rebuild_from_table(&mut self, table: &SegmentTable) {
        let n = table.count() as usize;
        for i in 0..n {
            let base = table.base_at(i);
            if base.is_null() {
                continue;
            }
            if !matches!(
                // SAFETY: per the fn contract, `base` is a live, mapped,
                // owner-exclusive segment header.
                unsafe { SegmentHeader::kind_at(base) },
                SegmentKind::Small | SegmentKind::Primordial
            ) {
                continue;
            }
            let meta = SegmentMeta::new(base);
            let bt = meta.bin_table();
            // R11-6: derive the node bucket from the segment header under
            // numa-aware; non-numa-aware uses bucket 0 (node_id_of is
            // cfg-gated out).
            #[cfg(feature = "numa-aware")]
            let node_id = meta.node_id_of();
            #[cfg(not(feature = "numa-aware"))]
            let node_id = 0u32;
            for c in 0..SMALL_CLASS_COUNT {
                if bt.head(c) != FREE_LIST_NULL {
                    self.set_bit(node_id, c, i);
                }
            }
        }
    }
}
