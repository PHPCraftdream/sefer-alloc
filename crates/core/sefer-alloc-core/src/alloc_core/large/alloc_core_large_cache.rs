//! Large-cache slot and lazy-decay cluster of [`AllocCore`] (mechanical split of
//! `alloc_core.rs`).
//!
//! This file holds an additional `impl AllocCore { .. }` block carrying the
//! large-cache slot and lazy-decay methods. It is a pure
//! code-movement sibling of `alloc_core.rs`; no behavior changed. The whole
//! module is `alloc-decommit`-gated because every method here is.

#[cfg(feature = "large-cache-extended")]
use super::large_cache_extended;
#[cfg(feature = "large-cache-extended")]
use crate::alloc_core::alloc_core::LARGE_CACHE_OCC_WORDS;
use crate::alloc_core::alloc_core::LARGE_CACHE_SIZE_FACTOR;
use crate::alloc_core::alloc_core::{AllocCore, CachedLarge, LARGE_CACHE_SLOTS};
#[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
use crate::alloc_core::alloc_core::{FORCE_DECAY_CLOCK_READ, MAYBE_DECAY_GUARD_PASSED};
use crate::alloc_core::fatal::fatal;
// P422/task #391: mode dispatch in `maybe_decay_large_cache`; cfg-matched to
// that dispatch (compiled out with the idle feature off).
#[cfg(all(
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
use crate::alloc_core::large_cache_mode::LargeCacheMode;

/// R32-8 (task #499, F9): once `maybe_decay_large_cache`'s headroom fast-exit
/// no longer applies (`used > headroom`), only actually consult the clock
/// every this-many calls — see that function's own doc for the full
/// rationale and the exact granularity trade this buys. 64 chosen as a round
/// power-of-two stride: at the default 1000 ms `decay_interval`, a workload
/// sustaining even a modest few hundred large ops/second keeps the maximum
/// possible tick-lateness (`stride - 1` ops) to a small fraction of the
/// interval, while cutting clock reads on the "guard fails" side by ~64x.
#[cfg(feature = "alloc-decommit")]
pub(super) const DECAY_CLOCK_CHECK_STRIDE: u32 = 64;

/// R34-11 (task #530): cap on how many decay steps a single clock read may
/// fire in catch-up mode. Once the stride throttle
/// ([`DECAY_CLOCK_CHECK_STRIDE`]) lets the clock go unread for many
/// intervals (sparse-traffic regime — see R34-10,
/// `docs/perf/R34_10_SPARSE_DECAY_GATE.md`), a single read can find many
/// intervals due. Without a catch-up loop, only one eviction step fires per
/// read and the retention gap accumulates (R34-10 measured a 4-segment peak
/// persisting for 95% of the run). This cap bounds the work done in one call
/// while comfortably exceeding the worst observed gap: 4 segments of excess
/// drain to headroom in exactly 4 geometric-decay steps (10% per step, each
/// evicting at least one 4 MiB segment — see `run_decay_step`), so 8 gives
/// a 2× margin. Worst case: 8 FIFO eviction scans + at most 8 OS
/// `release_segment` calls per clock read — negligible against the stride's
/// ~64-op amortization. Does NOT change when the clock is read (the R32-8
/// stride benefit is preserved — see the gate), only how many decay steps
/// fire once it is.
#[cfg(feature = "alloc-decommit")]
const DECAY_CATCHUP_MAX_STEPS: u32 = 8;

/// R13-7 (task #277): a slot index into the COMBINED base+extension
/// large-cache index space. `0..LARGE_CACHE_SLOTS` addresses `self
/// .large_cache`; `LARGE_CACHE_SLOTS..LARGE_CACHE_SLOTS +
/// LARGE_CACHE_EXTENDED_SLOTS` addresses `self.large_cache_extension`'s
/// `slots` array (materialising it on first write if needed). With
/// `large-cache-extended` OFF, only the base range exists — every method
/// below degrades to exactly the pre-R13-7 base-8-slots-only behaviour.
pub(super) type CombinedSlot = usize;

/// J14: the occupied COMBINED slots of a masked copy of the occupancy words,
/// lowest index first (`trailing_zeros` + clear-lowest per word).
#[cfg(feature = "large-cache-extended")]
pub(in crate::alloc_core) struct OccupiedSlots {
    words: [u64; LARGE_CACHE_OCC_WORDS],
    w: usize,
}

#[cfg(feature = "large-cache-extended")]
impl Iterator for OccupiedSlots {
    type Item = CombinedSlot;
    #[inline]
    fn next(&mut self) -> Option<CombinedSlot> {
        while self.w < LARGE_CACHE_OCC_WORDS {
            let x = self.words[self.w];
            if x != 0 {
                self.words[self.w] = x & (x - 1);
                return Some(self.w * 64 + x.trailing_zeros() as usize);
            }
            self.w += 1;
        }
        None
    }
}

impl AllocCore {
    /// Task #427 (P481): the historical G11 best-fit scan of the Large cache
    /// (`alloc_core_large.rs`'s `alloc_large` cache arm), moved here VERBATIM
    /// as a structure-limit split (that file sat at its 1000-line cap).
    /// `#[inline]` so the feature-off production build keeps the loop bodies
    /// inline at the single call site, as before the split. Compatibility:
    /// `usable_size >= usable` (big enough) AND `usable_size <= usable *
    /// LARGE_CACHE_SIZE_FACTOR` (not wastefully large); selection: the
    /// SMALLEST `usable_size`, ties to the FIRST (lowest-index) slot — the
    /// historical first-slot tie-break, preserved exactly.
    #[cfg(all(feature = "alloc-decommit", not(feature = "large-dense-levers")))]
    #[inline]
    pub(in crate::alloc_core) fn large_cache_best_fit(&self, usable: usize) -> Option<usize> {
        let mut hit_idx: Option<usize> = None;
        let mut best_usable: usize = usize::MAX;
        // P1-3 (#1985): iterate only OCCUPIED slots via the R32-12
        // occupancy bitmask (same invariant `large_cache_find_free_slot`
        // relies on) instead of an `Option` discriminant load per slot
        // across `large_cache_scan_bound()`.
        #[cfg(not(feature = "large-cache-extended"))]
        {
            // The pre-J14 loop, unchanged: the production build keeps its code.
            let mut occupied = self.large_cache_occupied_within_bound();
            while occupied != 0 {
                let i = occupied.trailing_zeros() as usize;
                occupied &= occupied - 1; // clear the lowest set bit
                if let Some(slot) = self.large_cache_slot_get(i) {
                    if slot.usable_size >= usable
                        && slot.usable_size <= usable.saturating_mul(LARGE_CACHE_SIZE_FACTOR)
                        && slot.usable_size < best_usable
                    {
                        best_usable = slot.usable_size;
                        hit_idx = Some(i);
                    }
                }
            }
        }
        #[cfg(feature = "large-cache-extended")]
        for i in self.large_cache_occupied_slots() {
            if let Some(slot) = self.large_cache_slot_get(i) {
                if slot.usable_size >= usable
                    && slot.usable_size <= usable.saturating_mul(LARGE_CACHE_SIZE_FACTOR)
                    && slot.usable_size < best_usable
                {
                    best_usable = slot.usable_size;
                    hit_idx = Some(i);
                    // J14: an exact fit cannot be beaten and the scan is
                    // lowest-index first, so stopping keeps the result.
                    #[cfg(feature = "large-cache-adaptive")]
                    if best_usable == usable {
                        break;
                    }
                }
            }
        }
        hit_idx
    }

    /// Task #427 (P481, Handle B `prefer_used_large_prefix`): the dense
    /// twin of [`Self::large_cache_best_fit`] — the same scan, extended with
    /// the dense-prefix tie-break, present only under
    /// `feature = "large-dense-levers"`. Among EQUAL best-fit candidates
    /// (same smallest compatible `usable_size`), the slot with the GREATEST
    /// `payload_prefix` history wins the tie; among equal histories the
    /// first slot keeps it. The selector's ON/OFF choice is read ONCE per
    /// call (one Acquire load per large allocation, never per slot); with
    /// the handle OFF the extra arm never fires and the result is exactly
    /// the historical first-slot tie-break.
    ///
    /// Returns `(chosen_slot, prefix_hit)` where `prefix_hit` is
    /// `Some(deviated)` ONLY while the ON selector is active — `deviated`
    /// is `true` exactly when the selector chose a slot the first-slot
    /// tie-break would NOT have (the judge's per-hit deviation signal,
    /// consumed by `note_prefix_hit` at the completed-hit site) — and `None`
    /// while the handle is OFF (so `P481_PREFIX_HITS` counts only hits made
    /// while the selector is ON, matching the counter's documented meaning).
    ///
    /// NOTE (task #427 review fix): under `large-cache-adaptive` the
    /// historical exact-fit early `break` fires ONLY while the selector is
    /// OFF (preserving the historical first-slot tie-break/early exit
    /// byte-exactly). While the selector is ON the break is suppressed so
    /// the scan considers EVERY equal best-fit candidate — otherwise a
    /// later equal-size slot with a greater payload prefix could never win
    /// the tie-break, violating the required maximum-prior-prefix
    /// selection in the `production` feature set. With the selector ON the
    /// chosen candidate is still deterministic: greater prefix wins, equal
    /// prefixes keep the earliest slot.
    #[cfg(feature = "large-dense-levers")]
    pub(in crate::alloc_core) fn large_cache_dense_best_fit(
        &self,
        usable: usize,
    ) -> (Option<usize>, Option<bool>) {
        let prefix_on = crate::alloc_core::large_dense_flags::prefer_used_large_prefix_enabled();
        let mut hit_idx: Option<usize> = None;
        let mut best_usable: usize = usize::MAX;
        let mut best_prefix: u64 = 0;
        // What the historical first-slot tie-break would select: the FIRST
        // slot reaching the running minimum `usable_size` (the strict-`<`
        // arm never updates it on equals). `deviated` is
        // `hit_idx != tie_first_idx` at the end.
        let mut tie_first_idx: Option<usize> = None;
        // The historical strict-`<` arm plus, only while the ON selector is
        // active, an EQUAL best-fit candidate with a strictly greater
        // payload-prefix history. Returns `true` when the slot just taken is
        // an EXACT fit (`usable_size == usable`), for the
        // `large-cache-adaptive` early exit; the captured state is read only
        // after the loops (the closure's borrows end at its last call).
        let mut consider = |slot: &CachedLarge, i: usize| -> bool {
            if slot.usable_size >= usable
                && slot.usable_size <= usable.saturating_mul(LARGE_CACHE_SIZE_FACTOR)
                && slot.usable_size < best_usable
            {
                best_usable = slot.usable_size;
                tie_first_idx = Some(i);
                best_prefix = slot.payload_prefix;
                hit_idx = Some(i);
            } else if prefix_on
                && slot.usable_size >= usable
                && slot.usable_size <= usable.saturating_mul(LARGE_CACHE_SIZE_FACTOR)
                && slot.usable_size == best_usable
                && slot.payload_prefix > best_prefix
            {
                best_prefix = slot.payload_prefix;
                hit_idx = Some(i);
            }
            best_usable == usable
        };
        #[cfg(not(feature = "large-cache-extended"))]
        {
            let mut occupied = self.large_cache_occupied_within_bound();
            while occupied != 0 {
                let i = occupied.trailing_zeros() as usize;
                occupied &= occupied - 1; // clear the lowest set bit
                if let Some(slot) = self.large_cache_slot_get(i) {
                    let _exact = consider(slot, i);
                }
            }
        }
        #[cfg(feature = "large-cache-extended")]
        for i in self.large_cache_occupied_slots() {
            if let Some(slot) = self.large_cache_slot_get(i) {
                // J14: an exact fit cannot be beaten and the scan is
                // lowest-index first, so stopping keeps the result — but
                // ONLY while the dense-prefix selector is OFF (the exact
                // historical early exit; see the doc's NOTE above: with the
                // selector ON the break is suppressed so later equal
                // candidates with a greater payload prefix can win).
                // `consider` must run for EVERY slot (the selector decides
                // the winner); only the early exit depends on the selector.
                #[cfg(feature = "large-cache-adaptive")]
                {
                    let exact = consider(slot, i);
                    if !prefix_on && exact {
                        break;
                    }
                }
                #[cfg(not(feature = "large-cache-adaptive"))]
                let _exact = consider(slot, i);
            }
        }
        (
            hit_idx,
            if prefix_on {
                Some(hit_idx.is_some() && hit_idx != tie_first_idx)
            } else {
                None
            },
        )
    }

    /// Total addressable slots in the combined base+extension index space:
    /// `LARGE_CACHE_SLOTS` (8) when the extension is not materialised (or
    /// the feature is off), `LARGE_CACHE_SLOTS + LARGE_CACHE_EXTENDED_SLOTS`
    /// (40) once it is. Read-only — does NOT materialise the extension (a
    /// scan that finds nothing to do should not pay a reservation cost; see
    /// `large_cache_extended`'s module doc, same "OOM is not allocator OOM,
    /// stay off until genuinely needed" posture `directory_sidecar` uses).
    #[cfg(feature = "alloc-decommit")]
    #[inline]
    #[allow(unsafe_code)] // J14: calls the `unsafe fn deref_large_cache_extension` boundary right
                          // after `self.large_cache_extension` is proven non-null. Sound: the pointer
                          // was produced only by `reserve_large_cache_extension` (typed-initialised),
                          // `AllocCore`'s owner-only discipline rules out a concurrent writer, and the
                          // returned `&LargeCacheExtension` does not outlive this call.
    pub(in crate::alloc_core) fn large_cache_scan_bound(&self) -> CombinedSlot {
        #[cfg(feature = "large-cache-extended")]
        {
            if self.large_cache_extension.is_null() {
                LARGE_CACHE_SLOTS
            } else {
                // SAFETY: see the `#[allow(unsafe_code)]` justification above this
                // function.
                let ext = unsafe {
                    large_cache_extended::deref_large_cache_extension(
                        self.large_cache_extension,
                        self,
                    )
                };
                #[cfg(feature = "large-cache-adaptive")]
                if !self.decay_config.adaptive {
                    return LARGE_CACHE_SLOTS + large_cache_extended::EXTENDED_SLOTS_INITIAL;
                }
                LARGE_CACHE_SLOTS + ext.active
            }
        }
        #[cfg(not(feature = "large-cache-extended"))]
        {
            LARGE_CACHE_SLOTS
        }
    }

    /// Read-only slot access at a COMBINED index (see [`CombinedSlot`]).
    /// `None` if `idx` is out of the currently-materialised range (base
    /// slots are always in range; an extension index is out of range only
    /// if the sidecar has never been materialised, in which case it holds
    /// no entries by construction).
    #[cfg(feature = "alloc-decommit")]
    #[inline]
    #[allow(unsafe_code)] // R14-1 (task #286): calls the `unsafe fn deref_large_cache_extension`
                          // boundary (see its doc) when `large-cache-extended` is on. Sound here:
                          // `self.large_cache_extension` is just proven non-null (produced only
                          // by `reserve_large_cache_extension`, which typed-initialises it), and
                          // `AllocCore`'s owner-only discipline (neither `Send` nor `Sync`) rules
                          // out a concurrent writer. The returned `&LargeCacheExtension` does not
                          // outlive this call.
    pub(in crate::alloc_core) fn large_cache_slot_get(
        &self,
        idx: CombinedSlot,
    ) -> Option<&CachedLarge> {
        if idx < LARGE_CACHE_SLOTS {
            return self.large_cache[idx].as_ref();
        }
        #[cfg(feature = "large-cache-extended")]
        {
            if self.large_cache_extension.is_null() {
                return None;
            }
            // SAFETY: see the `#[allow(unsafe_code)]` justification above this
            // function.
            let ext = unsafe {
                large_cache_extended::deref_large_cache_extension(self.large_cache_extension, self)
            };
            ext.slots[idx - LARGE_CACHE_SLOTS].as_ref()
        }
        #[cfg(not(feature = "large-cache-extended"))]
        {
            None
        }
    }

    /// Take (remove) the entry at a COMBINED index, leaving that slot empty.
    /// Terminates the process via [`fatal`] (no unwinding) if `idx` addresses
    /// an empty slot or an unmaterialised
    /// extension range — callers only ever call this on an index just
    /// proven occupied by
    /// [`Self::large_cache_scan_bound`]/[`Self::large_cache_slot_get`],
    /// mirroring the pre-existing `self.large_cache[i].take().unwrap()`
    /// call sites this replaces.
    ///
    /// R32-12 (task #503, F8 sub-change (2)): one of the two sites (see
    /// `large_cache_occupied`'s own doc) that maintain the occupancy
    /// bitmask in lockstep — clears bit `idx` on every successful take
    /// (i.e. only once the `.expect()`/extension path proves an entry
    /// really was there, so the bitmask is never cleared for a slot that
    /// was already empty).
    #[cfg(feature = "alloc-decommit")]
    #[inline]
    #[allow(unsafe_code)] // R14-1 (task #286): calls the `unsafe fn deref_large_cache_extension_mut`
                          // boundary when `large-cache-extended` is on. Sound: `self
                          // .large_cache_extension` was produced only by
                          // `reserve_large_cache_extension` (typed-initialised), `AllocCore`'s
                          // owner-only discipline (neither `Send` nor `Sync`) rules out a
                          // concurrent reader/writer, and no other reference to the sidecar is
                          // live across this call.
    pub(in crate::alloc_core) fn large_cache_slot_take(
        &mut self,
        idx: CombinedSlot,
    ) -> CachedLarge {
        if idx < LARGE_CACHE_SLOTS {
            let taken = self.large_cache[idx]
                .take()
                .unwrap_or_else(|| fatal(b"large_cache_slot_take: empty base slot\n"));
            self.large_cache_occupied &= !(1u64 << idx);
            return taken;
        }
        #[cfg(feature = "large-cache-extended")]
        {
            // SAFETY: see the `#[allow(unsafe_code)]` justification above this
            // function.
            let ext = unsafe {
                large_cache_extended::deref_large_cache_extension_mut(
                    self.large_cache_extension,
                    &*self,
                )
            };
            let taken = ext.slots[idx - LARGE_CACHE_SLOTS]
                .take()
                .unwrap_or_else(|| fatal(b"large_cache_slot_take: empty extension slot\n"));
            if idx >= 64 {
                ext.occ_hi[idx / 64 - 1] &= !(1u64 << (idx % 64));
            } else {
                self.large_cache_occupied &= !(1u64 << idx);
            }
            taken
        }
        #[cfg(not(feature = "large-cache-extended"))]
        {
            fatal(b"large_cache_slot_take: idx out of base range with extension disabled\n")
        }
    }

    /// R14-5 (task #290, review finding @fm P3): can a deposit of
    /// `usable_size` bytes EVER be admitted under the current byte-budget,
    /// no matter how much the cache is evicted first? Returns `true` only
    /// when the budget is `Some(b)` and `usable_size > b` — i.e. even an
    /// entirely empty cache (`large_cache_used_bytes == 0`, the best case
    /// eviction could ever reach) could not fit this one deposit alone.
    /// `false` whenever the budget is `None` (unbounded) or `usable_size` is
    /// small enough to fit after enough eviction.
    ///
    /// This is a CHEAP, PURELY ARITHMETIC pre-check (no eviction, no sidecar
    /// touch) that both large-dealloc admission call sites
    /// (`alloc_core.rs`'s Large `dealloc` branch,
    /// `alloc_core_large.rs::reclaim_large_segment`) now run BEFORE calling
    /// [`large_cache_find_free_slot`](Self::large_cache_find_free_slot) at
    /// all. Rationale: without this pre-check, a deposit the budget will
    /// unconditionally reject (e.g. `budget_bytes(0)`, or a single span
    /// larger than the whole configured budget) still walked into
    /// `large_cache_find_free_slot`'s base-8 scan and — once the base was
    /// full — MATERIALISED the extension sidecar (a real
    /// `leak_zeroed_pages` OS reservation, paying for a whole page) purely
    /// to discover a free slot for a deposit that was never going to be
    /// admitted regardless of slot availability. Under a workload that
    /// hammers this admission-reject path repeatedly (e.g. a persistently
    /// tight/zero budget with churn well above `LARGE_CACHE_SLOTS`), the old
    /// order paid that reservation cost on every such rejected deposit —
    /// see [`large_cache_find_free_slot`](Self::large_cache_find_free_slot)'s
    /// own doc for why materialisation is not free even beyond the first
    /// paid call, if the reservation had actually failed (a persistent OOM
    /// on the sidecar page).
    ///
    /// Not a FULL feasibility check — it only proves the single-deposit
    /// unconditional-rejection case (budget smaller than one span). It does
    /// NOT attempt to predict the eviction loop's eventual outcome when the
    /// budget is merely tight but not impossible (that still runs the
    /// existing evict-and-retry loop, unchanged).
    #[cfg(feature = "alloc-decommit")]
    #[inline]
    pub(in crate::alloc_core) fn large_cache_deposit_budget_infeasible(
        &self,
        usable_size: usize,
    ) -> bool {
        matches!(self.large_cache_effective_budget(), Some(budget) if usable_size > budget)
    }

    /// P1-3 (#1985, follow-through on R32-12/task #503): the occupancy
    /// bitmask restricted to the currently-addressable COMBINED slots
    /// (`large_cache_scan_bound()`); bits at or above the bound are always
    /// clear. Scan loops iterate only the set bits of this value
    /// (`trailing_zeros` + clear-lowest) instead of walking every slot and
    /// paying one `Option` discriminant load per empty slot — O(popcount),
    /// not O(bound). The bound guard keeps `1 << bound` well-defined even if
    /// a future round ever raised the slot counts to/past `u64::BITS`
    /// (today pinned strictly below by the compile-time assertions on
    /// `large_cache_occupied`); a bound of 0 would yield an empty mask.
    #[cfg(feature = "alloc-decommit")]
    #[inline]
    #[cfg(not(feature = "large-cache-extended"))]
    pub(in crate::alloc_core) fn large_cache_occupied_within_bound(&self) -> u64 {
        let bound = self.large_cache_scan_bound();
        if bound < u64::BITS as usize {
            self.large_cache_occupied & ((1u64 << bound) - 1)
        } else {
            self.large_cache_occupied
        }
    }

    /// J14: the multi-word form of the mask above, as an iterator.
    #[cfg(feature = "large-cache-extended")]
    #[inline]
    pub(in crate::alloc_core) fn large_cache_occupied_slots(&self) -> OccupiedSlots {
        let bound = self.large_cache_scan_bound();
        let mut words = self.large_cache_occ_words();
        for (w, word) in words.iter_mut().enumerate() {
            let lo = w * 64;
            if bound <= lo {
                *word = 0;
            } else if bound < lo + 64 {
                *word &= (1u64 << (bound - lo)) - 1;
            }
        }
        OccupiedSlots { words, w: 0 }
    }

    /// J14: every word of the combined occupancy bitmask: word 0 from
    /// `large_cache_occupied`, the rest from the extension sidecar (all clear
    /// while it is not materialised, when those slots do not exist).
    #[cfg(feature = "alloc-decommit")]
    #[inline]
    #[allow(unsafe_code)]
    // J14: calls the `unsafe fn deref_large_cache_extension` boundary right
    // after `self.large_cache_extension` is proven non-null. Sound: the pointer
    // was produced only by `reserve_large_cache_extension` (typed-initialised),
    // `AllocCore`'s owner-only discipline rules out a concurrent writer, and the
    // returned `&LargeCacheExtension` does not outlive this call.
    #[cfg(feature = "large-cache-extended")]
    fn large_cache_occ_words(&self) -> [u64; LARGE_CACHE_OCC_WORDS] {
        let mut words = [0u64; LARGE_CACHE_OCC_WORDS];
        words[0] = self.large_cache_occupied;
        #[cfg(feature = "large-cache-extended")]
        if !self.large_cache_extension.is_null() {
            // SAFETY: see the `#[allow(unsafe_code)]` justification above this
            // function.
            let ext = unsafe {
                large_cache_extended::deref_large_cache_extension(self.large_cache_extension, self)
            };
            words[1..].copy_from_slice(&ext.occ_hi);
        }
        words
    }

    /// J14: the highest occupied COMBINED slot, `None` when the cache is empty.
    #[cfg(feature = "large-cache-adaptive")]
    #[inline]
    pub(in crate::alloc_core) fn large_cache_highest_occupied(&self) -> Option<CombinedSlot> {
        self.large_cache_occupied_slots().last()
    }

    /// J14: the lowest free COMBINED slot in `from..bound`, from the occupancy
    /// words alone (bit clear ⟺ slot empty).
    #[cfg(all(feature = "alloc-decommit", feature = "large-cache-extended"))]
    #[inline]
    fn large_cache_first_free(
        &self,
        from: CombinedSlot,
        bound: CombinedSlot,
    ) -> Option<CombinedSlot> {
        let words = self.large_cache_occ_words();
        let mut i = from;
        while i < bound {
            let w = i / 64;
            let free = !words[w] & (u64::MAX << (i % 64));
            if free != 0 {
                let j = w * 64 + free.trailing_zeros() as usize;
                return (j < bound).then_some(j);
            }
            i = (w + 1) * 64;
        }
        None
    }

    /// Find a free slot to admit a new deposit into, in the COMBINED index
    /// space: scans the base 8 slots first (no materialisation cost), then —
    /// only if `large-cache-extended` is on and the base is full — lazily
    /// materialises the extension sidecar and scans it. Returns `None` if
    /// every slot in the currently-available space (base, or base+extension
    /// once materialised) is occupied, OR if extension materialisation
    /// itself hit OOM (sidecar OOM is not allocator OOM — the caller's
    /// existing eviction-and-retry loop simply keeps operating within the
    /// base 8 slots, exactly as if this feature did not exist).
    ///
    /// CORRECTNESS NOTE (R14-5, task #290, fixing a stale claim from an
    /// earlier revision of this doc comment): materialisation here is **NOT**
    /// idempotently free after the first call. `self.large_cache_extension`
    /// is only set non-null on a *successful* reservation
    /// (`reserve_large_cache_extension()?`); under a PERSISTENT OOM (the
    /// sidecar's one-page `leak_zeroed_pages` reservation keeps failing —
    /// e.g. the process is genuinely address-space-starved) the pointer
    /// stays null forever, so **every** call that reaches this branch with
    /// the base 8 full pays a full OS reservation ATTEMPT again, not a cheap
    /// no-op null check. Callers on a hot retry loop (the admission loop in
    /// `alloc_core.rs`'s Large-dealloc branch / `alloc_core_large.rs`'s
    /// `reclaim_large_segment`) must not call this when the deposit is
    /// already known to be budget-rejected regardless of slot availability —
    /// see [`AllocCore::large_cache_deposit_budget_infeasible`], which those
    /// callers consult FIRST specifically to avoid paying this reservation
    /// attempt for a deposit that can never be admitted.
    ///
    /// R32-12 (task #503, F8 sub-change (2)): the base-8 scan
    /// (`self.large_cache.iter().position(|s| s.is_none())`, one `Option`
    /// read per slot = up to 7 cache lines at the measured 56 B/slot stride)
    /// is replaced by `large_cache_occupied.trailing_ones()` — the index of
    /// the lowest CLEAR bit in the occupancy bitmask, found without touching
    /// the `large_cache` array at all. `trailing_ones() as usize` is only
    /// used as a slot index when it is `< LARGE_CACHE_SLOTS` (checked
    /// below); a fully-occupied base (all 8 low bits set) yields
    /// `trailing_ones() == 8`, correctly falling through to the extension
    /// arm exactly as the old `.position()` returning `None` did.
    ///
    /// J14: both the base and the extension search read the occupancy words
    /// (`large_cache_first_free`), so the extension no longer walks its slot
    /// array and this function needs no sidecar dereference.
    #[cfg(feature = "alloc-decommit")]
    #[inline]
    pub(in crate::alloc_core) fn large_cache_find_free_slot(&mut self) -> Option<CombinedSlot> {
        #[cfg(feature = "large-cache-extended")]
        if let Some(base_free) = self.large_cache_first_free(0, LARGE_CACHE_SLOTS) {
            return Some(base_free);
        }
        #[cfg(not(feature = "large-cache-extended"))]
        {
            let base_free = self.large_cache_occupied.trailing_ones() as usize;
            if base_free < LARGE_CACHE_SLOTS {
                return Some(base_free);
            }
        }
        #[cfg(feature = "large-cache-extended")]
        {
            if self.large_cache_extension.is_null() {
                // R2-12: the returned token owns the sidecar's VM span and
                // is stored in `self.large_cache_extension_vm` below, so the
                // span is released when this core drops (before R2-12 it
                // was leaked for the process lifetime).
                let (ptr, vm) = large_cache_extended::reserve_large_cache_extension()?;
                self.large_cache_extension = ptr;
                self.large_cache_extension_vm = Some(vm);
            }
            self.large_cache_first_free(LARGE_CACHE_SLOTS, self.large_cache_scan_bound())
        }
        #[cfg(not(feature = "large-cache-extended"))]
        {
            None
        }
    }

    /// Write `entry` into the COMBINED slot `idx` (must currently be empty —
    /// mirrors the pre-existing `self.large_cache[slot_idx] = Some(..)`
    /// assignment this replaces).
    ///
    /// R32-12 (task #503, F8 sub-change (2)): the other of the two sites
    /// (see `large_cache_occupied`'s own doc) that maintain the occupancy
    /// bitmask in lockstep — sets bit `idx` unconditionally, in both the
    /// base and extension arms (the slot transitions None → Some in both
    /// cases; callers only ever call this on a slot just proven empty by
    /// `large_cache_find_free_slot`).
    #[cfg(feature = "alloc-decommit")]
    #[inline]
    #[allow(unsafe_code)] // R14-1 (task #286): calls the `unsafe fn deref_large_cache_extension_mut`
                          // boundary when `large-cache-extended` is on. Sound: `self
                          // .large_cache_extension` was produced only by
                          // `reserve_large_cache_extension` (typed-initialised), `AllocCore`'s
                          // owner-only discipline (neither `Send` nor `Sync`) rules out a
                          // concurrent reader/writer, and no other reference to the sidecar is
                          // live across this call.
    pub(in crate::alloc_core) fn large_cache_slot_set(
        &mut self,
        idx: CombinedSlot,
        entry: CachedLarge,
    ) {
        if idx < LARGE_CACHE_SLOTS {
            self.large_cache[idx] = Some(entry);
            self.large_cache_occupied |= 1u64 << idx;
            return;
        }
        #[cfg(feature = "large-cache-extended")]
        {
            // SAFETY: see the `#[allow(unsafe_code)]` justification above this
            // function.
            let ext = unsafe {
                large_cache_extended::deref_large_cache_extension_mut(
                    self.large_cache_extension,
                    &*self,
                )
            };
            ext.slots[idx - LARGE_CACHE_SLOTS] = Some(entry);
            if idx >= 64 {
                ext.occ_hi[idx / 64 - 1] |= 1u64 << (idx % 64);
            } else {
                self.large_cache_occupied |= 1u64 << idx;
            }
        }
        #[cfg(not(feature = "large-cache-extended"))]
        {
            fatal(b"large_cache_slot_set: idx out of base range with extension disabled\n")
        }
    }

    /// TEST-ONLY (R13-7, task #277): the `usable_size` of each slot in the
    /// EXTENSION sidecar only (base slots stay covered by the pre-existing
    /// [`dbg_large_cache_slot_sizes`](Self::dbg_large_cache_slot_sizes)).
    /// Returns all-`None` if the extension has never been materialised
    /// (never overflowed the base 8 slots, or the feature is off).
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "large-cache-extended")]
    #[allow(unsafe_code)]
    // R14-1 (task #286): calls the `unsafe fn deref_large_cache_extension`
    // boundary, right after `self.large_cache_extension` is proven non-null.
    // Sound: the pointer was produced only by
    // `reserve_large_cache_extension` (typed-initialised), `AllocCore`'s
    // owner-only discipline (neither `Send` nor `Sync`) rules out a
    // concurrent writer, and the returned `&LargeCacheExtension` does not
    // outlive this call.
    ///
    /// J14: the first `EXTENDED_SLOTS_INITIAL` (32) extension slots — the
    /// extension's addressable range until `large-cache-adaptive` grows it.
    pub fn dbg_large_cache_extended_slot_sizes(
        &self,
    ) -> [Option<usize>; large_cache_extended::EXTENDED_SLOTS_INITIAL] {
        let mut out = [None; large_cache_extended::EXTENDED_SLOTS_INITIAL];
        if self.large_cache_extension.is_null() {
            return out;
        }
        // SAFETY: see the `#[allow(unsafe_code)]` justification above this
        // function.
        let ext = unsafe {
            large_cache_extended::deref_large_cache_extension(self.large_cache_extension, self)
        };
        for (o, slot) in out.iter_mut().zip(ext.slots.iter()) {
            *o = slot.as_ref().map(|c| c.usable_size);
        }
        out
    }

    /// TEST-ONLY (R13-7, task #277): whether the large-cache extension
    /// sidecar has been materialised for this `AllocCore`. Always `false`
    /// when `large-cache-extended` is off.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "large-cache-extended")]
    pub fn dbg_large_cache_extension_materialised(&self) -> bool {
        !self.large_cache_extension.is_null()
    }

    /// TEST-ONLY (R13-7, task #277): total addressable slot count in the
    /// combined base+extension space right now (8 if the extension has not
    /// materialised, 40 once it has). Always 8 when `large-cache-extended`
    /// is off.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    pub fn dbg_large_cache_total_slots(&self) -> usize {
        self.large_cache_scan_bound()
    }

    // ── Phase 2 — lazy decay helpers ─────────────────────────────────────────

    /// Check eligible Large operations for lazy decay. Headroom and stride
    /// guards may skip the clock read; when intervals are due, run up to
    /// `DECAY_CATCHUP_MAX_STEPS` catch-up steps. A zero interval selects one
    /// step per eligible call.
    ///
    /// R32-8 (task #499, F9): the ORIGINAL guard here was "is
    /// `large_cache_used_bytes <= headroom_bytes`, skip the clock read
    /// entirely; otherwise ALWAYS read the clock." That shape is a cliff: two
    /// shipped non-default profiles (`LargeCachePolicy::LowHeadroom` /
    /// `::Trimmed64MiB`, `src/alloc_core/profile.rs`) exist SPECIFICALLY to
    /// keep a heap's working set ABOVE `headroom_bytes` during normal
    /// operation — i.e. by design, on the wrong side of that cliff for their
    /// whole intended use case, paying an UNCONDITIONAL
    /// `std::time::Instant::now()` (a `QueryPerformanceCounter` syscall on
    /// Windows) on every large alloc/free. Measured, confound-free
    /// (`docs/perf/R32_8_LARGE_CACHE_DECAY_CLOCK_READ_GATE.md`, fixed
    /// headroom across arms, `FORCE_DECAY_CLOCK_READ` isolates the clock-read
    /// cost from any headroom-driven hit-rate effect): a real, reproducible
    /// **~74-138 ns per call across 5 independent runs** (~150 ns per
    /// steady-state alloc+free cycle, two calls, in the tightest-clustered
    /// runs) — consistent with task #95's own historical ~105 ns/call
    /// anchor.
    ///
    /// **Fix: a cheap monotonic op-counter throttles how OFTEN the clock is
    /// even consulted, once past headroom.** `large_cache_decay_op_count` is
    /// incremented on every call that passes the headroom check; the clock is
    /// only actually read every [`DECAY_CLOCK_CHECK_STRIDE`]-th such call.
    /// Between clock reads, this function assumes the interval has NOT yet
    /// elapsed and returns without decaying.
    ///
    /// **Semantic trade, stated explicitly (per the survey's own
    /// requirement):** this trades DECAY-TICK GRANULARITY for fewer clock
    /// reads. A decay tick that becomes due can now fire up to
    /// `DECAY_CLOCK_CHECK_STRIDE - 1` large ops LATE (i.e. up to that many
    /// alloc/dealloc calls after the `decay_interval` wall-clock deadline
    /// technically passed), instead of firing on the very next call as
    /// before. The stride never fabricates elapsed time, but a delayed read
    /// can batch several due steps; this is not a minimum-spacing or
    /// per-invocation aggressiveness guarantee. On a workload with plenty of
    /// large-op traffic (the exact
    /// regime `LowHeadroom`/`Trimmed64MiB` are chosen for), `stride - 1`
    /// large ops is a small sliver of the 1-second default `decay_interval`;
    /// on a workload with sparse large-op traffic the guard was already
    /// mostly idle-triggered (see the module's event-driven-only design
    /// note), so a modest additional delay changes little in practice. This
    /// throttle applies ONLY on the organic call path — `dbg_force_decay_tick`
    /// (used by tests and R29-13's forced-convergence measurement) explicitly
    /// BYPASSES the stride so a forced tick still fires deterministically on
    /// every call, exactly as before this change (see its own doc for how).
    ///
    /// **R2-18 zero-interval exception:** a caller-configured zero
    /// `decay_interval` bypasses the stride throttle entirely (see the
    /// in-body comment at the gate) and also does not demote the first
    /// eligible event to a timer-priming pass — with a zero deadline any
    /// elapsed time satisfies the check, so the first event primes the timer
    /// AND fires one decay step, matching `LargeCacheConfig`'s
    /// `decay_interval_ms` documentation of "tick on every large alloc/free".
    ///
    /// **R34-11 (task #530) catch-up loop:** when the stride throttle does let
    /// many intervals elapse between clock reads (sparse-traffic regime), a
    /// single read now fires as many decay steps as intervals are due, bounded
    /// by [`DECAY_CATCHUP_MAX_STEPS`] — not just one. R34-10 found that the
    /// old single-step-per-read shape let the retention gap accumulate to 4
    /// segments and persist for 95% of the run; the catch-up loop closes that
    /// persistence. After the batch, the timer advances by `due * interval`
    /// only while excess remains, retaining fractional and capped whole-interval
    /// debt. A batch reaching headroom instead sets the timer to `now`,
    /// discarding debt; full cache trim resets the timer and stride counter.
    /// Below-headroom calls still leave accounting untouched: the first batch
    /// after below-headroom idle can still take eight steps (V5 is deferred).
    ///
    #[cfg(feature = "alloc-decommit")]
    pub(in crate::alloc_core) fn maybe_decay_large_cache(&mut self) {
        // P422/task #391: IdleRelease mode dispatch. The whole branch is
        // cfg-excluded unless the opt-in feature is on (and neither excluded
        // feature is), so with `large-cache-idle-release` OFF the `Lazy`
        // machine code below is byte-for-byte unchanged (strict zero-cost
        // obligation). With the feature ON but the resolved mode `Lazy`,
        // this adds exactly one enum-discriminant compare on the existing
        // Large alloc/free/reclaim decision point — the documented
        // enabled-mode cost (P416 §7; measured separately, not claimed zero).
        // The idle policy deliberately bypasses EVERYTHING below it: its own
        // rules read the clock on every eligible event, must release even at
        // or below the headroom floor (so the fast-exit guard would wrongly
        // suppress them), and never use the stride/catch-up decay-debt
        // machinery (`last_decay_tick` is mode-exclusively reinterpreted as
        // the last-activity timestamp).
        #[cfg(all(
            feature = "large-cache-idle-release",
            not(feature = "large-cache-adaptive"),
            not(feature = "numa-aware")
        ))]
        if matches!(self.large_cache_mode, LargeCacheMode::IdleRelease) {
            self.maybe_idle_release_large_cache();
            return;
        }
        // FAST-PATH EARLY EXIT — avoid touching the clock-read throttle at
        // all when there is provably no work to do. The decay can only ever
        // release bytes when `cached > headroom`. If the cache is at or
        // below the headroom, `run_decay_step` would compute `excess = 0`
        // and bail anyway, so we skip everything past this point entirely.
        //
        // This covers the dominant benchmark workload (alloc+free cycle with
        // one cached span at ~4-16 MiB, far below the 256 MiB default
        // headroom) and restores the ~45 ns cache-hit timing that an
        // unconditional clock read had regressed to ~150 ns. See task #95.
        //
        // Correctness: a true decay opportunity (cached > headroom) only
        // arises *after* a `dealloc` deposit grows `large_cache_used_bytes`
        // past `headroom_bytes`; we then hit this path on the next op and do
        // the proper time-based decision.
        //
        // R32-8/F9 measurement seam: `bench-internals` only, never compiled
        // into a plain `production` build. `FORCE_DECAY_CLOCK_READ` lets the
        // A/B probe force this guard to behave as if it always failed
        // (i.e. skip straight past the fast exit) WITHOUT changing
        // `headroom_bytes` — isolating the clock-read cost from any
        // headroom-driven hit-rate confound (see this function's own doc
        // above).
        #[cfg(feature = "bench-internals")]
        let forced = FORCE_DECAY_CLOCK_READ.load(core::sync::atomic::Ordering::Relaxed);
        #[cfg(not(feature = "bench-internals"))]
        let forced = false;
        #[cfg(not(feature = "large-cache-adaptive"))]
        if !forced && self.large_cache_used_bytes <= self.decay_config.headroom_bytes {
            return;
        }
        #[cfg(feature = "large-cache-adaptive")]
        if !forced
            && self.large_cache_used_bytes <= self.large_cache_retain_target()
            && !self.large_cache_adaptive_pending()
        {
            return;
        }

        // R32-8/F9 STRIDE THROTTLE — past the headroom fast-exit, only
        // actually consult the clock every DECAY_CLOCK_CHECK_STRIDE-th call.
        // The counter is reset to 0 whenever the clock IS read below, so the
        // stride always counts from the most recent real check. Wrapping add
        // is fine — `% DECAY_CLOCK_CHECK_STRIDE` on a wrapped value is still
        // a valid stride position, just not the "true" call count; only the
        // periodicity matters, not the absolute count.
        // R2-18: a caller-configured zero `decay_interval` is documented as
        // "tick on every large alloc/free", so it BYPASSES the stride throttle
        // below — a stride gate in front of a zero wait would demote that
        // promise to "every 64th eligible call". The per-call clock-read cost
        // is confined to callers who explicitly opted into interval = 0.
        let zero_interval = self.decay_config.decay_interval.is_zero();
        self.large_cache_decay_op_count = self.large_cache_decay_op_count.wrapping_add(1);
        if !forced
            && !zero_interval
            && !self
                .large_cache_decay_op_count
                .is_multiple_of(DECAY_CLOCK_CHECK_STRIDE)
            && self.last_decay_tick.is_some()
        {
            // Not yet due for a clock check this stride, AND the timer is
            // already primed (a `None` timer always falls through to prime
            // immediately below — delaying the FIRST-EVER prime would let an
            // unbounded number of large ops pass before decay logic engages
            // at all on a fresh heap, which is a materially different
            // semantic than "decay ticks may fire a little late").
            return;
        }

        #[cfg(feature = "bench-internals")]
        MAYBE_DECAY_GUARD_PASSED.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
        self.large_cache_decay_op_count = 0;
        let now = std::time::Instant::now();
        let elapsed = match self.last_decay_tick {
            Some(t) => now.duration_since(t),
            None => {
                // First call ever: prime the timer but do not decay yet.
                // Without this guard the first alloc_large after a cold start
                // would decay with an arbitrarily large "elapsed" (since the
                // epoch), potentially flushing the cache unnecessarily.
                self.last_decay_tick = Some(now);
                // R2-18: with a zero interval that rationale is moot — any
                // elapsed satisfies a zero deadline — and demoting the first
                // eligible event to a prime-only pass would contradict the
                // documented "tick on every large alloc/free". Fall through
                // with a zero elapsed so the first event primes AND decays.
                if zero_interval {
                    core::time::Duration::ZERO
                } else {
                    return;
                }
            }
        };
        if elapsed < self.decay_config.decay_interval {
            return;
        }
        // R34-11 (task #530): CATCH-UP LOOP. R34-10
        // (`docs/perf/R34_10_SPARSE_DECAY_GATE.md`) found that the stride
        // throttle lets many decay intervals elapse between clock reads in
        // sparse-traffic regimes, but `run_decay_step` fired only ONE step
        // per read — so the throttled arm accumulated a multi-segment
        // retention gap (peak 4 segments) and NEVER caught up (persisted at
        // ≥3 segments for 95% of the run). Fix: once the clock IS read and
        // the interval has elapsed, fire as many steps as intervals are due,
        // bounded by `DECAY_CATCHUP_MAX_STEPS`. Retain fractional and capped
        // whole-interval debt only while excess remains after the batch.
        // This does not change WHEN
        // the clock is read (the R32-8 stride benefit is preserved — see
        // `docs/perf/R34_11_CATCHUP_DECAY_GATE.md`), only HOW MANY decay
        // steps fire once it is.
        let interval = self.decay_config.decay_interval;
        let intervals_due: u32 = if interval.is_zero() {
            // Zero interval (test-only via dbg_set_decay_config): fire one
            // step per call, advancing the timer to now (pre-R34-11 shape).
            self.last_decay_tick = Some(now);
            1
        } else {
            let ratio =
                (elapsed.as_nanos() / interval.as_nanos()).min(DECAY_CATCHUP_MAX_STEPS as u128);
            u32::try_from(ratio).unwrap_or(DECAY_CATCHUP_MAX_STEPS)
        };
        for _ in 0..intervals_due {
            #[cfg(feature = "large-cache-adaptive")]
            self.large_cache_adaptive_interval();
            self.run_decay_step();
        }
        if !interval.is_zero() {
            // Debt is owed only while excess remains; later excess gets a
            // fresh interval once this batch has cleared the old excess.
            #[cfg(not(feature = "large-cache-adaptive"))]
            let at_target = self.large_cache_used_bytes <= self.decay_config.headroom_bytes;
            #[cfg(feature = "large-cache-adaptive")]
            let at_target = self.large_cache_used_bytes <= self.large_cache_retain_target();
            self.last_decay_tick = if at_target {
                Some(now)
            } else {
                self.last_decay_tick.map(|t| t + interval * intervals_due)
            };
        }
    }

    /// Compute the excess over `headroom_bytes` and release `decay_rate_bp /
    /// 10 000` of it back to the OS via FIFO eviction.
    ///
    /// Phase 2 simplification: `live_bytes = 0` (we do not track outstanding
    /// large allocations explicitly). The target is therefore simply
    /// `headroom_bytes`. A future phase can add live-count tracking to tighten
    /// the target when many large blocks are outstanding.
    #[cfg(feature = "alloc-decommit")]
    fn run_decay_step(&mut self) {
        #[cfg(not(feature = "large-cache-adaptive"))]
        let target = self.decay_config.headroom_bytes; // live = 0 in Phase 2
        #[cfg(feature = "large-cache-adaptive")]
        let target = self.large_cache_retain_target(); // headroom + J14 learned extra
        let excess = self.large_cache_used_bytes.saturating_sub(target);
        if excess == 0 {
            return; // Cache is at or below target — nothing to release.
        }
        // release = excess * rate_bp / 10_000.  We use saturating_mul to
        // guard against an absurdly large excess (> usize::MAX / 10_000 on
        // 32-bit — pathological but safe).
        #[cfg(not(feature = "large-cache-adaptive"))]
        let release = excess.saturating_mul(self.decay_config.decay_rate_bp as usize) / 10_000;
        #[cfg(feature = "large-cache-adaptive")]
        let release = excess.saturating_mul(self.large_cache_decay_rate_bp()) / 10_000;
        if release == 0 {
            return;
        }
        self.evict_at_least(release);
    }
}
