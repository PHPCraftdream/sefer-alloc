//! Task #388 (P336) — the HeapCore-side **carve-first** magazine-refill
//! prototype (Stages 1–2), compiled ONLY under
//! `all(feature = "alloc-global", feature = "fastbin", feature =
//! "carve-first")` (the manifest makes `carve-first` imply the other two).
//!
//! Selection discipline: these helpers are reached ONLY from
//! `refill_magazine_slow` / `refill_magazine_slow_virgin`, which call them
//! ONLY when
//!
//! 1. the process-level first-config-wins `carve_first` bool is true (the
//!    `registry::carve_first_flag` readback — outside `HeapCore`, which never
//!    grows), and
//! 2. the refill is a **MAG refill** (`issue_state == StateByte::MAG`, which
//!    both miss siblings hardcode) — the scalar batch-API LIVE refill arm and
//!    every magazine HIT are untouched: not one extra instruction or branch.
//!
//! The selection sits BEFORE the miss path's first discovery
//! (`drain_large_sidecar_ingress_hot_bounded`), after the depot-reload arm.
//!
//! # Stage 0 → outer helper protocol (P419 §1/§2)
//!
//! The Stage-0 probe (`AllocCore::carve_first_magazine_attempt`) and the
//! tagged legacy refill wrappers (`AllocCore::refill_class_bump[_virgin]_
//! state_tagged`) classify every refill step into exactly four outcomes;
//! the outer helpers map them:
//!
//! - `Served(n)` — **short success** (this includes a non-empty prefix that
//!   a later resource failure interrupted: the prefix is kept, never
//!   re-filled): mark/finish the magazine; NO rescue, NO retry.
//! - `CapacityMiss` — a CLEAN, nothing-mutated miss ("no room"). For the
//!   Stage-0 carve this means the previous order (the ordinary legacy
//!   free-before-bump refill) runs next; for the legacy refill itself it
//!   arms the §1.4 outer rescue-retry predicate below. CapacityMiss ALSO
//!   covers the clean reserve route: a failed small-segment reservation
//!   (reserve exhaustion / reservation-table / reservation-OOM) with a zero
//!   prefix is a capacity miss — the rescue drain runs and a single retry
//!   is allowed — NOT a resource failure.
//! - `PreparedCommitMiss` (task #406) — a grow-commit / recommit
//!   (commit-charge) `Ok(0)` after the room check passed: no block was
//!   carved or issued and no block issue-state, class code, mask, `out`
//!   slot, bump, live, head or committed-frontier state changed (the carve
//!   run's prepared sidecar leaves are retained, accepted state; no
//!   partial-prepare hazard). Task #406 (verified against
//!   `try_carve_batch`): this is NOT universally "nothing mutated" — under
//!   `small-segment-lazy-commit` the conservative `decommitted` flag can
//!   clear (`true → false`) BEFORE the failing `commit_pages`, so on the
//!   commit-fault production path this flag may change (the eager
//!   `try_recommit` failure arm is not injected by the test hook). The
//!   caller's fall-through to the ordinary legacy refill is safe with no
//!   rollback: the Stage-0 plain/virgin matches route it through the SAME
//!   single existing fallback counter and legacy plain/virgin tail as
//!   `CapacityMiss` (never a rollback at Stage 0); inside the legacy tail's
//!   tagged matches it is treated DEFENSIVELY as a final stop/rollback —
//!   never a rescue.
//! - `ResourceFailure` — **rollback**: return null immediately. The implicit
//!   second refill is prevented EVERYWHERE on this path. The definition is
//!   outcome-source-specific:
//!   - Stage 0 (`carve_first_magazine_attempt`): a sidecar-prepare failure
//!     ONLY (`Err(())`, possibly a partial prepare — not proven
//!     retry-idempotent; silently re-running one would repeat a carve after
//!     a partial sidecar prepare, the #342 review blocker). A bare
//!     commit-charge `Ok(0)` is `PreparedCommitMiss` above. A reservation
//!     failure is NOT in this class.
//!   - The tagged legacy refill helpers (`refill_class_bump[_virgin]_
//!     state_tagged`): ANY terminal tagged-refill resource failure —
//!     INCLUDING a room-present commit/recommit `Ok(0)` after the room
//!     check passed, which the tagged loop (`try_carve_batch` via
//!     `alloc_core_small_refill_impl.rs:330-347,400-418`) labels
//!     `ResourceFailure` and stops on, in addition to a sidecar `Err(())`
//!     prepare refusal. Only the Stage-0 probe alone labels a room-present
//!     `Ok(0)` as `PreparedCommitMiss`.
//!     `PreparedCommitMiss` is produced ONLY by the Stage-0 probe; the tagged
//!     wrapper does not generate it today (the tagged matches keep a
//!     DEFENSIVE arm for it against future/source changes).
//!
//! # Exact outer rescue-retry predicate (P419 §1.4)
//!
//! The ONE allowed retry fires only when **all** of: (a) the first refill
//! outcome is a CLEAN miss — `CapacityMiss` ONLY (P420 §1.4, task #406: the
//! tagged rescue-retry gate is strictly CapacityMiss; `PreparedCommitMiss` is
//! NOT admitted here — Stage 0 folds a first-refill `PreparedCommitMiss` into
//! the same single fallback counter + legacy tail as `CapacityMiss`, but that
//! folding happens at the Stage-0 caller only, and inside the legacy tail's
//! tagged matches a `PreparedCommitMiss` is defensively a final
//! stop/rollback to null, never a rescue or a §1.4 retry) — never
//! `ResourceFailure`; (b) the rescue drain
//! made progress (`drain_large_sidecar_ingress_rescue()` returns `usize`,
//! progress means `> 0`); (c) no prefix is held (the first refill served
//! zero blocks, so the retry starts from a clean request — the magazine
//! count/prefix is still zero); (d) it is the first and only retry in this
//! call. The retry is itself the tagged refill, so a resource failure inside
//! it can never loop: it rolls back to null. Ordinary free-before-bump
//! ordering is preserved — the tagged refill runs the UNCHANGED legacy loop.
//!
//! With the runtime bool false (including the whole `carve-first`-enabled
//! build running with the flag unpublished), the miss siblings keep their
//! existing `refill_with_large_rescue` refill/retry behavior and count — the
//! pre-#388 codegen for the flag-false path is unchanged.

use crate::alloc_core::state_byte::StateByte;
use crate::alloc_core::CarveFirstOutcome;
use crate::alloc_core::VirginMask;
use crate::registry::carve_first_flag;
use crate::registry::heap_core::state::tcache::FREE_PARK_CAP;
use crate::registry::heap_core::HeapCore;

/// Static plain/virgin tail dispatch for the carve-first outcome decision
/// (task #418): the plain/virgin difference is ONLY the threaded virgin mask
/// and the corresponding finish — no dyn, static monomorphized dispatch.
trait CarveFirstTail {
    type Out;
    fn serve(heap: &mut HeapCore, c: usize, n: usize, mask: VirginMask) -> Self::Out;
    fn rollback() -> Self::Out;
}

struct CarveFirstTailPlain;
#[cfg(feature = "virgin-zero-skip")]
struct CarveFirstTailVirgin;

impl CarveFirstTail for CarveFirstTailPlain {
    type Out = *mut u8;
    #[inline(always)]
    fn serve(heap: &mut HeapCore, c: usize, n: usize, _mask: VirginMask) -> *mut u8 {
        heap.finish_magazine_refill(c, n)
    }
    #[inline(always)]
    fn rollback() -> *mut u8 {
        ::core::ptr::null_mut()
    }
}

#[cfg(feature = "virgin-zero-skip")]
impl CarveFirstTail for CarveFirstTailVirgin {
    type Out = (*mut u8, bool);
    #[inline(always)]
    fn serve(heap: &mut HeapCore, c: usize, n: usize, mask: VirginMask) -> (*mut u8, bool) {
        heap.finish_magazine_refill_virgin_mask(c, n, mask)
    }
    #[inline(always)]
    fn rollback() -> (*mut u8, bool) {
        (::core::ptr::null_mut(), false)
    }
}

#[cfg(all(feature = "alloc-global", feature = "fastbin", feature = "carve-first"))]
impl HeapCore {
    /// The ONE outcome decision shared by every carve-first match (task
    /// #418, collapsing the four plain/virgin Stage-0 and legacy-tail
    /// matches), statically specialized per call shape: `STAGE0` notes the
    /// issue count and folds `PreparedCommitMiss` into the clean-miss
    /// fallback; `RETRY` (the single §1.4 retry) treats every non-Served
    /// outcome as the same final rollback. `Ok` is a terminal value;
    /// `Err(())` is the clean-miss continue — the §1.4 predicate at the
    /// legacy-tail caller, the fallback-counter + legacy-tail route at the
    /// Stage-0 caller. `#[inline(always)]`: every call site is a `#[cold]`
    /// `#[inline(never)]` entry point, so each monomorphized decision folds
    /// fully into its caller — no added call or branch in the hot HIT path.
    #[inline(always)]
    fn carve_first_outcome_tail<T: CarveFirstTail, const STAGE0: bool, const RETRY: bool>(
        &mut self,
        outcome: CarveFirstOutcome,
        c: usize,
        mask: VirginMask,
    ) -> Result<T::Out, ()> {
        match outcome {
            CarveFirstOutcome::Served(n) => {
                if STAGE0 {
                    carve_first_flag::note_issue(n);
                }
                Ok(T::serve(self, c, n, mask))
            }
            CarveFirstOutcome::ResourceFailure => {
                // Rollback: no blocks, NO legacy re-run, NO implicit second
                // refill (possibly-partial prepare / honest OOM is not
                // proven retry-idempotent).
                carve_first_flag::note_rollback();
                Ok(T::rollback())
            }
            CarveFirstOutcome::PreparedCommitMiss => {
                if STAGE0 {
                    // Clean fall-through (task #406: rides the SAME single
                    // fallback counter and legacy tail as a CapacityMiss —
                    // never a rollback at Stage 0).
                    Err(())
                } else {
                    // Defensive (task #406): the tagged legacy refill itself
                    // never produces `PreparedCommitMiss` today, but if it
                    // ever surfaces here it must be a final stop/rollback —
                    // NEVER a rescue or a §1.4 retry.
                    carve_first_flag::note_rollback();
                    Ok(T::rollback())
                }
            }
            CarveFirstOutcome::CapacityMiss => {
                if RETRY {
                    // A capacity miss on the retry is a final miss; no
                    // second retry exists.
                    carve_first_flag::note_rollback();
                    Ok(T::rollback())
                } else {
                    Err(())
                }
            }
        }
    }
    /// Carve-first plain MAG refill (task #388): the selection target of
    /// `refill_magazine_slow` when the runtime bool is true. Depot reload has
    /// already been tried by the caller; this helper is the pre-discovery
    /// carve attempt plus the three-outcome outer protocol (module doc).
    ///
    /// # Safety
    ///
    /// The nested `unsafe` call into `AllocCore::carve_first_magazine_attempt`
    /// is made with `issue_state == StateByte::MAG`: every served slot stays
    /// parked in THIS heap's own tcache magazine (`cur.slots`), and the
    /// `finish_magazine_refill` tail (below, with the same `n`) flips the
    /// single issued block MAG → LIVE before it reaches any user — the MAG
    /// arm of the attempt's `# Safety` contract. `c` is a valid class index
    /// from the caller's class table and `cur.slots[0..want]` are fresh,
    /// unwritten magazine slots (empty-magazine refill invariant).
    #[cold]
    #[inline(never)]
    #[allow(unsafe_code)] // P2.2: nested unsafe MAG call into the substrate attempt.
    pub(super) fn refill_magazine_slow_carve_first(&mut self, c: usize) -> *mut u8 {
        // TEST-ONLY (P419 MAG oracle): record the PRE-OP state of THIS
        // candidate refill from the owned `&mut self`, immediately at
        // Stage-0 entry — before any discovery or carve mutates
        // bump/frontier/magazine/depot. Thread-local write; see
        // `HeapCore::dbg_record_carve_first_state_for_test` (no unsafe). Gated
        // to the oracle features so the flag-false / non-oracle codegen is
        // untouched.
        #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-global",
            feature = "fastbin"
        ))]
        self.dbg_record_carve_first_state_for_test(c);
        let want = FREE_PARK_CAP[c] as usize;
        carve_first_flag::note_attempt();
        // Stage 0: carve against the CURRENT segment's bump cursor BEFORE any
        // discovery (no bounded sidecar drain has run on this miss).
        let outcome = {
            let cur = &mut self.tcache.classes[c];
            // SAFETY: (P2.2) the MAG arm of the substrate attempt's `# Safety`
            // contract is upheld exactly: `issue_state` is `StateByte::MAG`;
            // every served slot stays parked in THIS heap's own tcache
            // magazine (`cur.slots`), and `finish_magazine_refill` (below,
            // with the same `n`) flips the single issued block MAG → LIVE
            // before it reaches any user. `c` is a valid class index from the
            // caller's class table and `cur.slots[0..want]` are fresh,
            // unwritten magazine slots (empty-magazine refill invariant).
            unsafe {
                self.core.carve_first_magazine_attempt(
                    c,
                    &mut cur.slots[0..want],
                    StateByte::MAG,
                    // The plain refill carries no virgin mask; the parameter
                    // itself exists only under `virgin-zero-skip`.
                    #[cfg(feature = "virgin-zero-skip")]
                    None,
                )
            }
        };
        // Stage 0 decision (task #418): the outcome match is the shared,
        // statically specialized `carve_first_outcome_tail` below.
        match self.carve_first_outcome_tail::<CarveFirstTailPlain, true, false>(outcome, c, 0) {
            Ok(ptr) => ptr,
            Err(()) => {
                carve_first_flag::note_rescue_fallback();
                self.refill_magazine_slow_legacy_tail(c)
            }
        }
    }

    /// The feature-enabled **legacy refill with the exact tagged contract**:
    /// the ordinary free-before-bump refill order (bounded Large-only drain
    /// → the UNCHANGED legacy loop via the tagged wrapper → tail), where the
    /// single allowed rescue-retry fires only under the full P419 §1.4
    /// predicate: first result `CapacityMiss` ONLY (P420 §1.4 / task #406:
    /// the tagged retry match admits no other outcome — a `PreparedCommitMiss`
    /// is folded into the same fallback counter + legacy tail by the Stage-0
    /// caller BEFORE this predicate ever sees it, and if one ever surfaced in
    /// the tagged matches it is DEFENSIVELY a final stop/rollback, never a
    /// rescue or a retry), rescue drain progress `> 0`,
    /// zero prefix, exactly once. A `ResourceFailure` anywhere — the
    /// Stage-0 sidecar-prepare refusal, or inside the tagged legacy loop
    /// any terminal resource failure (a sidecar `Err(())` prepare refusal,
    /// or a room-present commit/recommit `Ok(0)` after the room check,
    /// which the tagged loop labels `ResourceFailure`, NOT
    /// `PreparedCommitMiss`) — NEVER triggers the retry.
    /// `PreparedCommitMiss` (a room-present commit-charge `Ok(0)`) is
    /// classified by the Stage-0 probe ONLY; it is folded by the Stage-0
    /// caller into the fallback + legacy tail and, were one ever to surface
    /// in the tagged matches, it is DEFENSIVELY a final stop/rollback (the
    /// tagged wrapper generates none today) — also never a retry (the
    /// pre-#388 `refill_with_large_rescue` retried on ANY zero, which is
    /// exactly the defect this tagged path fixes for the enabled flag; the
    /// bool=false path keeps the unchanged legacy helper).
    #[cold]
    #[inline(never)]
    pub(super) fn refill_magazine_slow_legacy_tail(&mut self, c: usize) -> *mut u8 {
        // Bounded Large-only probe; Small discovery occurs in the refill.
        // (The depot-reload / depot-tick arms already ran in the caller and
        // did not reload — identical to the legacy body's position.)
        self.drain_large_sidecar_ingress_hot_bounded();
        // PF-7: `FREE_PARK_CAP[c]` equals `refill_n_for_class(block_size(c))`
        // by construction; read the table instead of dividing.
        let want = FREE_PARK_CAP[c] as usize;
        // First refill, tagged all the way through (free-before-bump order
        // preserved by the unchanged legacy loop).
        let outcome = {
            let cur = &mut self.tcache.classes[c];
            // SAFETY (P2.2): the MAG arm of the tagged refill's contract —
            // identical to the closure `refill_magazine_slow` runs: MAG issue
            // state, slots parked in THIS heap's own magazine,
            // `finish_magazine_refill` flips the issued block before any user
            // sees it, `c` a valid class index, `cur.slots[0..want]` fresh
            // magazine slots (empty-magazine refill invariant).
            #[allow(unsafe_code)]
            // P2.2: MAG arm of the tagged refill's LIVE/MAG publication contract (documented above).
            unsafe {
                self.core
                    .refill_class_bump_state_tagged(c, &mut cur.slots[0..want], StateByte::MAG)
            }
        };
        // First-refill decision (task #418): the shared statically
        // specialized `carve_first_outcome_tail`; `Err(())` (a clean
        // `CapacityMiss` only) falls into the §1.4 predicate below.
        if let Ok(ptr) =
            self.carve_first_outcome_tail::<CarveFirstTailPlain, false, false>(outcome, c, 0)
        {
            return ptr;
        }
        // §1.4 predicate: rescue drain progress, zero prefix, one retry.
        let progress = self.drain_large_sidecar_ingress_rescue();
        if progress == 0 {
            carve_first_flag::note_rollback();
            return ::core::ptr::null_mut();
        }
        carve_first_flag::note_rescue_fallback();
        // The ONE retry — itself tagged, so a resource failure inside it can
        // never loop.
        let retry = {
            let cur = &mut self.tcache.classes[c];
            // SAFETY (P2.2): the MAG arm of the tagged refill's contract, as
            // above (the magazine is still empty — the first refill served
            // nothing — so `cur.slots[0..want]` are still fresh slots).
            #[allow(unsafe_code)]
            // P2.2: MAG arm of the tagged refill's LIVE/MAG publication contract (documented above).
            unsafe {
                self.core
                    .refill_class_bump_state_tagged(c, &mut cur.slots[0..want], StateByte::MAG)
            }
        };
        // Retry decision (task #418): the shared statically specialized
        // `carve_first_outcome_tail`; with `RETRY` every non-Served outcome
        // is already the same final rollback, so `Err(())` is unreachable.
        match self.carve_first_outcome_tail::<CarveFirstTailPlain, false, true>(retry, c, 0) {
            Ok(ptr) => ptr,
            Err(()) => ::core::ptr::null_mut(),
        }
    }

    /// Carve-first virgin MAG refill (task #388): the selection target of
    /// `refill_magazine_slow_virgin` when the runtime bool is true. Preserves
    /// the per-slot virgin mask protocol: carved bits flow from the Stage-0
    /// probe, the legacy refill's bits from the tagged virgin wrapper, and
    /// the retained-mask / issued-bit tail is byte-identical to the pre-#388
    /// sibling's zeroing discipline.
    ///
    /// # Safety
    ///
    /// Same MAG contract as `refill_magazine_slow_carve_first` (documented
    /// at its `# Safety` section): the nested `unsafe` call into
    /// `AllocCore::carve_first_magazine_attempt` upholds the MAG arm of the
    /// attempt's `# Safety` contract; the `virgin_out` mask is cleared inside
    /// the probe and only bits below a Served prefix may be set (R2-15), and
    /// the virgin-tracking finish tail flips the issued block MAG → LIVE
    /// before it reaches any user.
    #[cfg(feature = "virgin-zero-skip")]
    #[cold]
    #[inline(never)]
    #[allow(unsafe_code)] // P2.2: nested unsafe MAG call into the substrate attempt.
    pub(super) fn refill_magazine_slow_carve_first_virgin(&mut self, c: usize) -> (*mut u8, bool) {
        // TEST-ONLY (P419 MAG oracle): pre-op snapshot of THIS candidate
        // refill, immediately at Stage-0 entry (same protocol as the plain
        // sibling above; see `HeapCore::dbg_record_carve_first_state_for_test`).
        #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-global",
            feature = "fastbin"
        ))]
        self.dbg_record_carve_first_state_for_test(c);
        let want = FREE_PARK_CAP[c] as usize;
        carve_first_flag::note_attempt();
        let mut virgin_mask: VirginMask = 0;
        // Stage 0: virgin-tracking carve attempt BEFORE any discovery.
        let outcome = {
            let cur = &mut self.tcache.classes[c];
            // SAFETY: (P2.2) the MAG arm of the substrate attempt's `# Safety`
            // contract (see the plain helper); the `virgin_out` mask is
            // cleared inside the probe and only bits below a Served prefix
            // may be set (R2-15).
            unsafe {
                self.core.carve_first_magazine_attempt(
                    c,
                    &mut cur.slots[0..want],
                    StateByte::MAG,
                    Some(&mut virgin_mask),
                )
            }
        };
        // Stage 0 decision (task #418): the shared statically specialized
        // `carve_first_outcome_tail` (virgin mask threaded to the finish).
        match self.carve_first_outcome_tail::<CarveFirstTailVirgin, true, false>(
            outcome,
            c,
            virgin_mask,
        ) {
            Ok(pair) => pair,
            Err(()) => {
                carve_first_flag::note_rescue_fallback();
                self.refill_magazine_slow_legacy_tail_virgin(c)
            }
        }
    }

    /// Feature-enabled legacy virgin-tracking refill with the exact tagged
    /// contract — the virgin sibling of
    /// [`Self::refill_magazine_slow_legacy_tail`] (same §1.4 predicate, same
    /// no-retry-after-resource-failure rule, free-before-bump order and
    /// virgin-mask/zeroing behavior preserved by the unchanged legacy loop).
    /// (`alloc-xthread` is implied here by `alloc-global`, which gates the
    /// whole module.)
    #[cfg(feature = "virgin-zero-skip")]
    #[cold]
    #[inline(never)]
    pub(super) fn refill_magazine_slow_legacy_tail_virgin(&mut self, c: usize) -> (*mut u8, bool) {
        // Bounded Large-only probe; Small discovery occurs in the refill.
        self.drain_large_sidecar_ingress_hot_bounded();
        let want = FREE_PARK_CAP[c] as usize;
        let mut virgin_mask: VirginMask = 0;
        // First refill, tagged, virgin mask threaded like the sibling's
        // closure.
        let outcome = {
            let cur = &mut self.tcache.classes[c];
            // SAFETY (P2.2): the MAG arm of the tagged virgin refill's
            // contract — identical to the closure in
            // `refill_magazine_slow_virgin`, including the empty-magazine
            // fresh-slot invariant.
            #[allow(unsafe_code)]
            // P2.2: MAG arm of the tagged virgin refill's LIVE/MAG publication contract (documented above).
            unsafe {
                self.core.refill_class_bump_virgin_state_tagged(
                    c,
                    &mut cur.slots[0..want],
                    &mut virgin_mask,
                    StateByte::MAG,
                )
            }
        };
        // First-refill decision (task #418): the shared statically
        // specialized `carve_first_outcome_tail`; `Err(())` (a clean
        // `CapacityMiss` only) falls into the §1.4 predicate below.
        if let Ok(pair) = self.carve_first_outcome_tail::<CarveFirstTailVirgin, false, false>(
            outcome,
            c,
            virgin_mask,
        ) {
            return pair;
        }
        // §1.4 predicate: rescue drain progress, zero prefix, one retry.
        let progress = self.drain_large_sidecar_ingress_rescue();
        if progress == 0 {
            carve_first_flag::note_rollback();
            return (::core::ptr::null_mut(), false);
        }
        carve_first_flag::note_rescue_fallback();
        // The ONE retry — itself tagged.
        let retry = {
            let cur = &mut self.tcache.classes[c];
            // SAFETY (P2.2): the MAG arm of the tagged virgin refill's
            // contract, as above (the magazine is still empty — the first
            // refill served nothing — and the mask was left cleared by the
            // wrapper on the zero outcome, so the retry re-threads it
            // exactly like the sibling's closure).
            #[allow(unsafe_code)]
            // P2.2: MAG arm of the tagged virgin refill's LIVE/MAG publication contract (documented above).
            unsafe {
                self.core.refill_class_bump_virgin_state_tagged(
                    c,
                    &mut cur.slots[0..want],
                    &mut virgin_mask,
                    StateByte::MAG,
                )
            }
        };
        // Retry decision (task #418): the shared statically specialized
        // `carve_first_outcome_tail`; with `RETRY` every non-Served outcome
        // is already the same final rollback, so `Err(())` is unreachable.
        match self.carve_first_outcome_tail::<CarveFirstTailVirgin, false, true>(
            retry,
            c,
            virgin_mask,
        ) {
            Ok(pair) => pair,
            Err(()) => (::core::ptr::null_mut(), false),
        }
    }

    /// Virgin-mask tail shared by the carve-first virgin helper and its
    /// legacy fallback: stores the retained blocks' virgin bits (indices
    /// `0..new_cnt`), reports the issued bit, then runs the mark/count tail —
    /// byte-identical to the post-refill tail of the pre-#388
    /// `refill_magazine_slow_virgin` ("bits >= count are 0" invariant
    /// maintained at every mutation site).
    #[cfg(feature = "virgin-zero-skip")]
    #[inline]
    fn finish_magazine_refill_virgin_mask(
        &mut self,
        c: usize,
        n: usize,
        virgin_mask: VirginMask,
    ) -> (*mut u8, bool) {
        debug_assert!(n >= 1, "carve-first virgin tail requires n >= 1");
        let new_cnt = n - 1;
        let retained_bits_mask: VirginMask = if new_cnt >= VirginMask::BITS as usize {
            VirginMask::MAX
        } else {
            (1 << new_cnt) - 1
        };
        self.tcache.classes[c].virgin_mask = virgin_mask & retained_bits_mask;
        let issued_bit: VirginMask = 1 << new_cnt;
        let is_virgin = (virgin_mask & issued_bit) != 0;
        let issued = self.finish_magazine_refill(c, n);
        (issued, is_virgin)
    }
}
