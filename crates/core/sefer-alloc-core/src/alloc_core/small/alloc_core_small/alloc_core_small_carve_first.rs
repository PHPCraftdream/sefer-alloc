//! Task #388 (P336) — **carve-first** Stage 0 probe: the substrate half of the
//! additive, feature-gated magazine-refill prototype.
//!
//! This module is compiled ONLY under `feature = "carve-first"` (which the
//! manifest defines as implying `alloc-decommit` + `fastbin`), so a build
//! without the feature sees no item, no field and no branch from this file —
//! the existing scalar refill path (`refill_class_bump_impl` and friends) is
//! byte-identical to the pre-#388 codegen.
//!
//! # What "carve-first" means (Stage 0)
//!
//! The ordinary MAG magazine refill (`HeapCore::refill_magazine_slow`) always
//! walks the free-drain → cursor → discovery order before any bump-carve. The
//! carve-first prototype instead probes the CURRENT segment's bump cursor
//! FIRST (before any sidecar discovery), and classifies the attempt into one
//! of exactly four outcomes (task #406 split the commit-charge `Ok(0)`
//! arm into its own variant) — the distinguishable results a
//! `try_carve_batch`-shaped attempt can produce:
//!
//! - [`CarveFirstOutcome::Served`] — the carve committed a non-empty prefix of
//!   blocks (`n > 0`). This is a **short success**: the caller issues the
//!   prefix and finishes the refill; no rescue, no retry.
//! - [`CarveFirstOutcome::CapacityMiss`] — the current segment cannot fit even
//!   one block of this class at its bump cursor (`aligned_start + block_size >
//!   SEGMENT`, the same head check `try_carve_batch` performs). NOTHING was
//!   mutated: the miss is a clean fall-through to the previous refill order —
//!   the ordinary free-drain → cursor → discovery walk (plus reserve + retry
//!   carve) proceeds exactly as in the pre-#388 scalar path. The caller does
//!   NOT rescue the carve directly; it simply resumes the standard refill.
//! - [`CarveFirstOutcome::PreparedCommitMiss`] (task #406) — room existed
//!   (the head check passed) and the carve run's issue-run prepare
//!   succeeded, but the grow-commit / recommit (commit-charge) step returned
//!   `Ok(0)`: nothing was carved or issued, and no block issue-state, class
//!   code, mask, out slot, bump, live, head or frontier state was mutated.
//!   Task #406 (verified against `try_carve_batch`): the "nothing mutated"
//!   claim is NOT universal — under `small-segment-lazy-commit`
//!   `try_carve_batch` clears the conservative `decommitted` flag
//!   (`true → false`) BEFORE the failing `commit_pages`, so on the
//!   commit-fault production path that flag may change (the eager
//!   `try_recommit` failure arm is not injected by the test hook). Because
//!   it carries NO partial-prepare hazard, the caller's fall-through to the
//!   ordinary refill is safe without rollback, and the Stage-0 caller
//!   routes it through the SAME one-existing-fallback-counter + legacy tail
//!   as `CapacityMiss`.
//! - [`CarveFirstOutcome::ResourceFailure`] — the room existed but the
//!   attempt failed on a resource: the issue-run prepare failed
//!   (`try_carve_batch`'s `Err(())` — possibly a partial prepare, so a retry
//!   is NOT proven idempotent). The caller must NOT trigger an implicit
//!   second refill.
//!
//! The classification is exact because the probe replicates
//! `try_carve_batch`'s own head (room check) BEFORE calling it: with room
//! guaranteed and `out` non-empty, an `Ok(0)` can only come from the
//! recommit / grow-commit failure arms (classified
//! `PreparedCommitMiss`), and `Err(())` only from
//! `prepare_range` (classified `ResourceFailure`).
//!
//! # No scalar path changes
//!
//! Nothing in this module is called from the ordinary refill; the selection
//! lives in the HeapCore miss path (`HeapCore`-side carve-first helpers) and
//! only fires when the process-level `carve_first` bool is true. The
//! `refill_class_bump_impl` body now lives in
//! `alloc_core_small_refill_impl.rs` (mechanical split, moved verbatim); its
//! only additions are `#[cfg(feature = "carve-first")]` tag markers that
//! compile out entirely without the feature, so the pre-#388 codegen of the
//! default refill is unchanged.

use crate::alloc_core::alloc_core::AllocCore;
#[cfg(feature = "virgin-zero-skip")]
use crate::alloc_core::fatal::fatal;
use crate::alloc_core::os::SEGMENT;
use crate::alloc_core::segment_header::{align_up, SegmentMeta};
use crate::alloc_core::size_classes::SizeClasses;

/// Stage-0 outcome of one carve-first magazine-refill attempt (task #388).
///
/// See the module doc for the exact predicate each variant carries. The
/// four outcomes are the ONLY results the attempt can produce; the
/// HeapCore-side outer helper maps them onto serve / fallback+
/// rescue-retry / rollback. Task #406 split the old commit-charge
/// `Ok(0)` arm out of `ResourceFailure` into [`CarveFirstOutcome::
/// PreparedCommitMiss`]; `Err(())` stays `ResourceFailure` and the
/// empty-`out` / no-room cases stay `CapacityMiss`.
#[cfg(feature = "carve-first")]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum CarveFirstOutcome {
    /// A non-empty prefix of `out` was carved and committed with
    /// `issue_state` (short success — the prefix length is the payload).
    Served(usize),
    /// The current segment cannot fit even one block of this class at its
    /// bump cursor. Nothing was mutated; this is a clean fall-through to the
    /// previous refill order (free-drain → cursor → discovery), not a direct
    /// rescue of the carve attempt.
    CapacityMiss,
    /// The attempt failed on a resource after room existed: the issue-run
    /// prepare refused (`try_carve_batch`'s `Err(())` — possibly a partial
    /// prepare). The caller must prevent any retry. A bare commit-charge
    /// `Ok(0)` is NOT this variant (see [`CarveFirstOutcome::
    /// PreparedCommitMiss`]).
    ResourceFailure,
    /// Task #406: room existed (the head check passed and `out` was
    /// non-empty) and the carve ran, but the grow-commit / recommit
    /// (commit-charge) step returned `Ok(0)`: NOTHING was carved, issued or
    /// mutated — no block issue-state, class code, mask, `out` slot, bump,
    /// live, head or committed-frontier change (the carve run's prepared
    /// sidecar leaves are RETAINED, accepted state). CAVEAT (task #406,
    /// verified against `try_carve_batch`): not universally "nothing
    /// mutated" — under `small-segment-lazy-commit` the conservative
    /// `decommitted` flag is cleared (`true → false`) BEFORE the failing
    /// `commit_pages`, so on the commit-fault production path that flag may
    /// change (the eager `try_recommit` failure arm is not injected by the
    /// test hook). Unlike a prepare refusal this is NOT a partial-prepare
    /// hazard: the caller's fallback to the ordinary refill is safe with no
    /// rollback, and the Stage-0 caller routes it through the same single
    /// fallback counter + legacy tail as `CapacityMiss`; tagged retry
    /// matches treat it defensively as a final stop/rollback, never a
    /// rescue.
    PreparedCommitMiss,
}

#[cfg(feature = "carve-first")]
impl AllocCore {
    /// Stage 0 (task #388): one carve-first MAG refill attempt against the
    /// CURRENT small segment's bump cursor, classified into
    /// [`CarveFirstOutcome`]. Called only by the HeapCore refill-miss path
    /// when the process-level `carve_first` bool is true and the refill is a
    /// MAG refill (`issue_state == StateByte::MAG`); the batch-API LIVE arm
    /// and every scalar path never reach here.
    ///
    /// The carve itself is the production `try_carve_batch` (same batched
    /// bump-carve, same MAG/LIVE publication contract, same page-map marking
    /// and lazy-commit recommission) — byte-identical state transitions for
    /// the blocks it serves. Only the CLASSIFICATION around it is new, and
    /// only under `carve-first`.
    ///
    /// # Safety
    ///
    /// The caller is responsible for the LIVE/MAG publication contract that
    /// a safe signature cannot enforce:
    ///
    /// - `issue_state` must be exactly `StateByte::LIVE` or `StateByte::MAG`
    ///   (LIVE: caller hands every filled slot straight to users; MAG: caller
    ///   parks filled slots in its own magazine and flips the issued block
    ///   MAG → LIVE before any user access — `finish_magazine_refill` does).
    /// - `class_idx` is a valid class index (bounds-checked by
    ///   `SizeClasses::block_size`).
    /// - `out` is a fresh `&mut [*mut u8]` buffer; only `out[0..n]` is
    ///   initialised on `Served(n)`.
    ///
    /// Under `virgin-zero-skip`, `virgin_out` (when `Some`) is cleared and,
    /// on `Served(n)`, gets one bit per served block iff the current
    /// segment's `payload_virgin` bit read true before the carve AND
    /// `cfg!(not(miri))` — the identical predicate
    /// `refill_class_bump_impl` uses; on any other outcome the mask stays 0
    /// (cleared before the attempt, per R2-15). When `virgin_out` is `Some`,
    /// `out.len()` beyond the `u16` mask capacity is fatal — the identical
    /// guard `refill_class_bump_virgin_state_internal` enforces.
    #[allow(unsafe_code)] // #388: `unsafe fn` boundary (LIVE/MAG publication contract — see `# Safety` above).
    #[doc(hidden)]
    pub unsafe fn carve_first_magazine_attempt(
        &mut self,
        class_idx: usize,
        out: &mut [*mut u8],
        issue_state: u8,
        #[cfg(feature = "virgin-zero-skip")] mut virgin_out: Option<&mut u16>,
    ) -> CarveFirstOutcome {
        // The `u16` virgin mask can only represent `u16::BITS` served slots;
        // like `refill_class_bump_virgin_state_internal`, a longer request is
        // fatal, not UB, per the guard below (no shift-overflow risk).
        #[cfg(feature = "virgin-zero-skip")]
        {
            const VIRGIN_MASK_BITS: usize = u16::BITS as usize;
            if virgin_out.is_some() && out.len() > VIRGIN_MASK_BITS {
                fatal(b"carve_first_magazine_attempt: out.len() exceeds the u16 virgin mask capacity (16 bits)\n");
            }
        }
        // R2-15: clear reused output bits before any early return; only
        // virgin slots below a Served prefix may be set afterward.
        #[cfg(feature = "virgin-zero-skip")]
        if let Some(mask) = virgin_out.as_deref_mut() {
            *mask = 0;
        }
        if out.is_empty() {
            // Degenerate probe: nothing to serve and nothing mutated; the
            // caller's loop shape never produces an empty `out`, but the
            // capacity-miss classification is the safe, retry-friendly one.
            return CarveFirstOutcome::CapacityMiss;
        }
        let block_size = SizeClasses::block_size(class_idx);
        debug_assert!(block_size >= crate::alloc_core::node::NODE_SIZE);
        // SAFETY: `base` is the canonical registered segment root resolved
        // under the allocator's table/route ownership protocol; the header
        // stays mapped and live for this read (`SegmentHeader::kind_at`
        // # Safety) — the identical read `try_carve_batch` performs itself.
        #[allow(unsafe_code)] // P2.2: scoped to the SegmentMeta head read.
        let bump = unsafe { SegmentMeta::new(self.small_cur) }.bump_of();
        let aligned_start = align_up(bump, block_size);
        if aligned_start + block_size > SEGMENT {
            // Not room for even one block: the exact capacity-miss predicate
            // `try_carve_batch`'s head uses. Nothing was mutated.
            return CarveFirstOutcome::CapacityMiss;
        }
        // Room exists: from here the only results are Served(n),
        // PreparedCommitMiss or a resource failure — exactly the Stage-0
        // contract.
        //
        // SAFETY: `try_carve_batch` is a safe owner-root primitive: `self` is
        // the owning core, `small_cur` is table-registered and owned, and
        // `out[0..room]` is fresh writable scratch (`&mut [*mut u8]`); the
        // caller's LIVE/MAG publication contract on `issue_state` was
        // validated above and is forwarded unchanged.
        let carved = self.try_carve_batch(class_idx, block_size, out, issue_state);
        match carved {
            // Room was guaranteed and `out` was non-empty, so `Ok(0)` can
            // only be a recommit / grow-commit (commit-charge) failure.
            // Task #406: this is a DISTINCT `PreparedCommitMiss` — nothing
            // was carved, issued or mutated (the carve run's prepared
            // sidecar leaves are retained, accepted state) and it carries
            // no partial-prepare hazard, so it is NOT the
            // `ResourceFailure` rollback class. CAVEAT: under
            // `small-segment-lazy-commit` the conservative `decommitted`
            // flag may have been cleared (`true → false`) before the
            // failing `commit_pages` — the caller's ordinary-refill
            // fallback stays safe without rollback.
            Ok(0) => CarveFirstOutcome::PreparedCommitMiss,
            // `prepare_range` refused: possibly a partial prepare, so the
            // "complete relevant chain" is NOT proven and a retry must be
            // prevented (resource failure).
            Err(()) => CarveFirstOutcome::ResourceFailure,
            Ok(n) => {
                #[cfg(feature = "virgin-zero-skip")]
                if let Some(mask) = virgin_out.as_mut() {
                    // The whole carve run shares ONE virgin signal
                    // (bump-monotonic within a lifetime): read the CURRENT
                    // segment's `payload_virgin` bit AFTER the carve — the
                    // same observation `refill_class_bump_impl` relies on
                    // ("carve never mutates it"; reading immediately before
                    // or after a successful carve on the SAME segment
                    // observes the same value).
                    // SAFETY: header read as above.
                    #[allow(unsafe_code)] // P2.2: scoped to the SegmentMeta virgin read.
                    let virgin = unsafe { SegmentMeta::new(self.small_cur) }.payload_virgin_of();
                    if virgin && cfg!(not(miri)) {
                        let run_bits: u16 = ((1u32 << n) - 1) as u16;
                        **mask |= run_bits;
                    }
                }
                CarveFirstOutcome::Served(n)
            }
        }
    }
}

#[cfg(feature = "carve-first")]
impl AllocCore {
    /// Task #388 (P336): room probe used ONLY by the tagged refill's
    /// `Ok(0)`-carve classification in
    /// `alloc_core_small_refill_impl.rs`. Replicates `try_carve_batch`'s own
    /// head check — "is there room for at least one `class_idx` block at the
    /// current bump cursor?" — WITHOUT mutating anything, so a zero carve can
    /// be classified as a clean capacity miss (no room) versus a
    /// prepared-commit miss (task #406: room existed but the recommit /
    /// commit-charge step returned `Ok(0)`).
    ///
    /// Pure read; safe (the `SegmentMeta` read carries the same
    /// owner-root/header-liveness contract as `try_carve_batch`'s own head).
    pub(in crate::alloc_core) fn carve_first_room_probe(&self, class_idx: usize) -> bool {
        let block_size = crate::alloc_core::size_classes::SizeClasses::block_size(class_idx);
        // SAFETY: `base` is the canonical registered segment root resolved
        // under the allocator's table/route ownership protocol; the header
        // stays mapped and live for this read (`SegmentHeader::kind_at`
        // # Safety) — the identical read `try_carve_batch` performs itself.
        #[allow(unsafe_code)]
        let bump = unsafe { crate::alloc_core::segment_header::SegmentMeta::new(self.small_cur) }
            .bump_of();
        let aligned_start = crate::alloc_core::segment_header::align_up(bump, block_size);
        aligned_start + block_size <= crate::alloc_core::os::SEGMENT
    }
}
