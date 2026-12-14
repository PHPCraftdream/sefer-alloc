//! `advise_fresh_large` — range-limited huge-page advice for a fresh Large
//! mapping, with strict budget accounting. Safe code only, no allocation.

use crate::alloc_core::config::policy::large_thp::{LargeThpMode, LargeThpRequestGroup};
use crate::alloc_core::os::Segment;
#[cfg(not(feature = "exact-span-large"))]
use crate::alloc_core::os::SEGMENT;
use crate::alloc_core::policy::large_thp_runtime::{
    HugePagePolicyLoad, ReservationOrigin, ThpAdvice, ThpAdviceOutcome, ThpExtent, ThpOrigins,
    ThpPolicyRuntime, ThpRuntime,
};

/// Round the minimum eligible request to the same usable-span geometry as
/// `alloc_large`. An unrepresentable span cannot be allocated, so callers may
/// treat it as unavailable to future cache reuse or in-place growth.
fn minimum_eligible_span(min_payload_offset: usize, min_bytes: usize) -> Option<usize> {
    let needed = min_payload_offset.checked_add(min_bytes)?;
    #[cfg(feature = "exact-span-large")]
    {
        let page = aligned_vmem::page_size();
        needed.div_ceil(page).checked_mul(page)
    }
    #[cfg(not(feature = "exact-span-large"))]
    {
        needed.div_ceil(SEGMENT).checked_mul(SEGMENT)
    }
}

/// A cache hit may lower alignment compared with the request that created this
/// span. Use the minimum Large payload offset (header rounded to the runtime
/// page) when deciding whether a future minimum-eligible cache request fits.
fn minimum_large_payload_offset() -> Option<usize> {
    let page = aligned_vmem::page_size();
    core::mem::size_of::<crate::alloc_core::segment_header::SegmentHeader>()
        .div_ceil(page)
        .checked_mul(page)
}

/// Best effort: refusal does not fail allocation or alter THP accounting.
fn disable_thp_best_effort(segment: &Segment) {
    let _ = segment.try_disable_transparent_huge_pages();
}

/// Task #427 (P481, Handle A `prefault_fresh_large`): opt-in
/// `MADV_POPULATE_WRITE` prefault of EXACTLY the full base pages inside a
/// fresh ordinary Large reservation's REQUESTED PAYLOAD — no header prefix,
/// no partial tail page.
///
/// Contract (mirrors `advise_fresh_large`'s caller discipline): must run
/// while the caller still owns the live `Segment`, once per fresh
/// reservation, AFTER the normal THP advice, NEVER for a cache hit or an
/// in-place growth, and ONLY for `ReservationOrigin::Alloc` (the caller
/// filters the origin; a `ReallocMove` destination is deliberately outside
/// this handle's scope — the P472/P471 research justifies no extension to
/// move destinations and this implementation verifies against the source
/// that the fresh-`Alloc` path is the only supported reservation seam).
/// Supported Linux (measured scope; the aligned-vmem backend compiles
/// `MADV_POPULATE_WRITE` ONLY for `target_os = "linux"` — Android, like
/// every other non-Linux target, is unsupported and returns the
/// unsupported-backend refusal, which is counted and swallowed).
///
/// The advised range starts at the segment-relative PAYLOAD start
/// `hdr_aligned = payload_end_offset - request_size` and spans exactly
/// `floor(request_size / page) * page` bytes: only the FULL base pages
/// inside the requested payload. The header prefix before `hdr_aligned` is
/// NOT prefaulted and a partial tail page (a request whose size is not a
/// page multiple) is NOT widened into a prefaulted page. A request smaller
/// than one base page yields an EMPTY eligible range: the call SKIPS without
/// any OS call and WITHOUT counting an attempt — the activation/refusal
/// oracle counts only ELIGIBLE NON-EMPTY calls. `hdr_aligned` is
/// page-aligned by construction (`large_payload_offset` rounds the header
/// to the runtime page) and the segment base is SEGMENT-aligned, so the
/// absolute start address satisfies the wrapper's page-alignment
/// validation.
///
/// BEST-EFFORT, silent fallback: ANY error — the unsupported-backend
/// sentinel (non-Linux, miri, mock), a kernel `madvise` error including
/// `EINVAL` on pre-5.14 kernels that do not know advice 23, or a range
/// validation failure — is counted in
/// `P481_PREFAULT_REFUSALS` (bench-internals) and swallowed. A refusal
/// never fails the allocation, never alters the allocation contract, the
/// THP policy/VMA state, the Large cache, or the free path; the mapping
/// simply stays on normal lazy touching. Under `bench-internals` every
/// eligible non-empty call counts one `P481_PREFAULT_ATTEMPTS`; a
/// kernel-accepted call also counts `P481_PREFAULT_ACTIVATIONS`, a refused
/// call `P481_PREFAULT_REFUSALS` (the P429 oracle wants successful ==
/// eligible and refusals == 0 on a supported Linux kernel).
///
/// Off-path note: the caller gates this call behind
/// `prefault_fresh_large_enabled()` (false until an explicit config
/// publishes), and the whole call site is `large-dense-levers`-gated, so
/// the default/production builds issue no OS call and no counter work.
#[cfg(all(feature = "alloc-decommit", feature = "large-dense-levers"))]
pub(crate) fn prefault_fresh_large(
    segment: &Segment,
    request_size: usize,
    payload_end_offset: usize,
) {
    let page = aligned_vmem::page_size(); // always a power of two >= PAGE; never 0
                                          // Exact payload range: `[start, start + len)` with
                                          // `start = hdr_aligned` (segment-relative) and
                                          // `len = floor(request_size / page) * page`. Both checked arithmetic
                                          // arms treat an overflow as a malformed request → a counted refusal,
                                          // matching the silent-fallback contract.
    let Some(start) = payload_end_offset.checked_sub(request_size) else {
        #[cfg(feature = "bench-internals")]
        crate::alloc_core::large_dense_flags::note_prefault_attempt(false);
        return;
    };
    let len = (request_size / page) * page;
    if len == 0 {
        // Empty eligible range: the request is smaller than one base page.
        // Skip without any OS call and WITHOUT counting an attempt — the
        // oracle counts only eligible non-empty calls.
        return;
    }
    // The wrapper re-validates `start + len` against the usable span and
    // the absolute page alignment; every `Err` (including `EINVAL` on
    // pre-5.14 kernels and the unsupported-backend sentinel) is a refusal.
    match segment.try_populate_write(start, len) {
        Ok(_) => {
            #[cfg(feature = "bench-internals")]
            crate::alloc_core::large_dense_flags::note_prefault_attempt(true);
        }
        Err(_) => {
            // Silent fallback: the kernel (or the platform seam) refused the
            // populate; lazy touching resumes exactly as if the handle were
            // off. Only the bench-internals refusal counter observes this.
            #[cfg(feature = "bench-internals")]
            crate::alloc_core::large_dense_flags::note_prefault_attempt(false);
        }
    }
}

/// Advise a prefix of the freshly reserved `segment` and return the budget
/// charge the caller must RECORD in the mapping's header (0 = nothing held),
/// together with a control-observation token (0 = not a control observation).
///
/// Must run while the caller still owns the live `Segment`, once per fresh
/// reservation, never for a cache hit or an in-place growth. The tuple is read
/// once. The advised range always starts at the usable root (offset 0) and
/// spans `given <= payload_end <= usable_span` bytes, so it never widens past
/// the span; the vmem wrapper additionally rejects any range beyond the mapping.
///
/// `payload_end` is the segment-relative end of the requested block (payload
/// offset + requested size). The root is SEGMENT-aligned, so offsets from it
/// are 2 MiB-aligned in absolute terms and the advised length is the 2 MiB
/// floor of `payload_end`: a block whose end sits exactly on a 2 MiB multiple
/// is not followed by one extra advised region that the span rounding adds.
///
/// Budget 0 advises without touching the ledger and returns a zero charge.
/// Otherwise the charge is reserved BEFORE the advice and:
/// - accepted: the full reservation stays charged and is returned;
/// - nothing touched (validation, injected or unsupported failure): the
///   reservation is given back at once and a zero charge is returned;
/// - an OS error with a code (partial effect unknown): the full reservation is
///   held and returned for the terminal release; it is not counted as advised.
///
/// Control tokens encode request groups by index in the low bits: `1..=6`
/// means a successful no-THP control for groups `0..=5`; `9..=14` means the
/// corresponding control attempt failed. Zero means no control observation.
/// Task #343 Stage B training rule: when a runtime policy snapshot is in
/// force, the snapshot's policy version rides in the token's high bits
/// ([`ThpPolicyRuntime::encode_observation_token`]); the owner-free
/// observation consumes and clears the token before checking the saved
/// version (the owner's own moving realloc instead accounts the captured token before
/// clearing it). A version mismatch
/// declines training and increments the stale diagnostic; it does not reset
/// the learner or budget ledger.
/// With no runtime setter publication (version 0) the raw pre-Stage-B
/// encoding is preserved exactly.
///
/// Task #343 Stage B: the runtime huge-page policy is loaded EXACTLY ONCE
/// here, after the unsupported-platform early exit (non-Linux/non-Android
/// targets never touch the policy atomics) and before every other decision on this path —
/// origin filter, Off/min pins, eligibility, control selection, share,
/// extent and budget all read the ONE selected snapshot. Three outcomes:
/// a coherent runtime snapshot is used; no runtime publication (descriptor
/// 0) keeps the byte-identical pre-Stage-B `ThpRuntime::current()`
/// behavior; a contended reader retries to exhaustion and yields
/// conservative SkipAdvice — this function returns `(0, 0)` BEFORE ALL side
/// effects (no VMA advice, no `MADV_NOHUGEPAGE` pin, no ledger charge, no
/// telemetry). A policy change affects new fresh Large reservations only:
/// existing advice and ledger charges are never revisited and the ledger is
/// never reset; the budget a reservation spends comes from ITS OWN snapshot.
///
/// Premise ordering (fresh-premise proof): the mapping comes straight from
/// the OS reservation and has never been faulted, and
/// `try_disable_transparent_huge_pages` runs BEFORE the header write, any
/// terminal-word initialization, and any payload access. No huge backing can
/// therefore exist at the moment the policy is applied, and no payload or
/// header page faults before it. A failed operation consequently yields an
/// UNKNOWN token, which is never sampled.
pub(crate) fn advise_fresh_large(
    segment: &Segment,
    request_size: usize,
    usable_span: usize,
    payload_end: usize,
    reserved_capacity: usize,
    origin: ReservationOrigin,
) -> (usize, u64) {
    let (charge, observation) = advise_fresh_large_inner(
        segment,
        request_size,
        usable_span,
        payload_end,
        reserved_capacity,
        origin,
    );
    // Task #427 (P481, Handle A `prefault_fresh_large`): AFTER the normal
    // THP advice above (whatever it decided), opt-in `MADV_POPULATE_WRITE`
    // prefault of EXACTLY the full base pages inside the requested payload
    // (start `hdr_aligned`, length `floor(size/page)*page`; an empty range
    // skips uncounted; no header prefix, no partial tail) — ONLY for fresh
    // ORDINARY Large reservations (`ReservationOrigin::Alloc`; never a cache
    // hit — this seam only runs on the fresh-reservation path — and never a
    // `ReallocMove` destination, which the P472/P471 research leaves out of
    // scope for this handle). Best effort: any refusal (unsupported
    // platform/backend, kernel `EINVAL` on pre-5.14 kernels, validation) is
    // silently absorbed — see `prefault_fresh_large`'s doc. Compiled only
    // under `large-dense-levers`; the `enabled()` reader is false until an
    // explicit config publishes, so the OFF path adds one Acquire flag load
    // and no OS call. The `Segment` is still live here (the caller forgets
    // it only after this returns).
    #[cfg(feature = "large-dense-levers")]
    if origin == ReservationOrigin::Alloc
        && crate::alloc_core::large_dense_flags::prefault_fresh_large_enabled()
    {
        prefault_fresh_large(segment, request_size, payload_end);
    }
    (charge, observation)
}

/// The pre-P481 THP advice body (renamed verbatim when task #427 added the
/// Handle A prefault wrapper [`advise_fresh_large`]); see that wrapper's doc
/// and the doc below for the full contract.
fn advise_fresh_large_inner(
    segment: &Segment,
    request_size: usize,
    usable_span: usize,
    payload_end: usize,
    reserved_capacity: usize,
    origin: ReservationOrigin,
) -> (usize, u64) {
    // Unsupported platforms exit FIRST, before any `ThpRuntime::current()`
    // read or origin filter: non-Linux/non-Android never touch the policy
    // atomics at all and do nothing.
    if !cfg!(any(target_os = "linux", target_os = "android")) {
        return (0, 0);
    }
    // Task #343 Stage B v1: exactly ONE policy load per fresh reservation
    // (see the fn doc for the three outcomes and the side-effect contract).
    let (tuple, policy_version) = match ThpPolicyRuntime::fresh_load() {
        HugePagePolicyLoad::Runtime(tuple, version) => (tuple, version),
        HugePagePolicyLoad::Unpublished => (ThpRuntime::current(), 0),
        HugePagePolicyLoad::Skip => return (0, 0),
    };
    // Task #332 stage A: the origin is EXPLICITLY threaded by the caller —
    // never inferred from size or pointer. Filter it (via the resolved
    // tuple's origins) BEFORE any branch that would touch the mapping (the
    // Off/min NOHUGEPAGE pins below) or issue a positive hint: a disallowed
    // origin attempts neither advice call and returns without any accounting
    // effect (no ledger mutation, no pin, no diagnostic record).
    let origin_allowed = match tuple.origins {
        ThpOrigins::Both => true,
        ThpOrigins::AllocOnly => origin == ReservationOrigin::Alloc,
        ThpOrigins::ReallocMoveOnly => origin == ReservationOrigin::ReallocMove,
    };
    if !origin_allowed {
        return (0, 0);
    }
    // Unpublished reads use defaults; later AllocCore publication cannot revise this VMA policy.
    #[cfg(feature = "bench-internals")]
    let capture_geometry = (
        segment.reservation().as_ptr().addr(),
        segment.reservation_len(),
        segment.as_ptr().addr(),
    );
    #[cfg(feature = "bench-internals")]
    let capture_mode = match tuple.mode {
        LargeThpMode::Off => 0,
        LargeThpMode::Always => 1,
        LargeThpMode::Auto => 2,
    };
    #[cfg(feature = "bench-internals")]
    let diag_min_bytes = match (origin, tuple.huge_page_realloc_min_bytes) {
        (ReservationOrigin::ReallocMove, Some(huge_page_realloc_min)) => huge_page_realloc_min,
        _ => tuple.min_bytes,
    };
    #[cfg(feature = "bench-internals")]
    aligned_vmem::AdviceCapture::record(aligned_vmem::AdviceEvent::fresh(
        capture_geometry.0,
        capture_geometry.1,
        capture_geometry.2,
        usable_span,
        request_size,
        diag_min_bytes,
        capture_mode,
    ));
    if cfg!(target_os = "linux") && tuple.mode == LargeThpMode::Off {
        // On Linux the default tuple is Always; reaching Off therefore means
        // an explicit write-once tuple has already made positive advice
        // impossible. Android's default is Off while its tuple may be unset,
        // so do not pin a mapping before a later explicit positive publish.
        disable_thp_best_effort(segment);
        return (0, 0);
    }
    // Task #410: a moving realloc may carry a separate minimum. Only a
    // `ReallocMove` origin honors `tuple.huge_page_realloc_min_bytes`; Alloc
    // (and any ReallocMove without the setting) keep `tuple.min_bytes`.
    let effective_min_bytes = match (origin, tuple.huge_page_realloc_min_bytes) {
        (ReservationOrigin::ReallocMove, Some(huge_page_realloc_min)) => huge_page_realloc_min,
        _ => tuple.min_bytes,
    };
    if cfg!(target_os = "linux") && request_size < effective_min_bytes {
        let can_serve_minimum = minimum_large_payload_offset()
            .and_then(|min_offset| minimum_eligible_span(min_offset, effective_min_bytes))
            .is_some_and(|minimum_span| {
                minimum_span <= usable_span || minimum_span <= reserved_capacity
            });
        if can_serve_minimum {
            return (0, 0);
        }
        // A below-minimum map gets `nh` only when neither the smallest
        // eligible cache-compatible span nor the current map's reserved VA
        // can serve the request; cache reuse and in-place growth therefore
        // cannot inherit a permanent no-THP VMA policy.
        disable_thp_best_effort(segment);
        return (0, 0);
    }
    if !ThpAdvice::eligible(tuple.mode, effective_min_bytes, request_size) {
        return (0, 0);
    }
    if tuple.mode == LargeThpMode::Auto {
        let (selected, _ordinal) = ThpRuntime::next_control(request_size);
        if selected {
            let group_index = LargeThpRequestGroup::of_bytes(request_size as u64).index() as u64;
            let success_token = group_index + 1;
            if segment.try_disable_transparent_huge_pages().is_ok() {
                return (
                    0,
                    ThpPolicyRuntime::encode_observation_token(success_token, policy_version),
                );
            }
            return (
                0,
                ThpPolicyRuntime::encode_observation_token(group_index + 9, policy_version),
            );
        }
    }
    let share = if tuple.mode == LargeThpMode::Auto {
        ThpRuntime::learned_share(request_size, &tuple.gradient)
    } else {
        ThpAdvice::share_for(&tuple, request_size)
    };
    // Task #332 stage A: `ThpExtent` selects which prefix is fed into the
    // pure geometry. `PayloadPrefix` (the default) keeps the existing
    // `min(payload_end, usable_span)` clamp; `UsablePrefix` uses exactly the
    // usable span, including the rounding slack of the final huge page.
    // `ThpAdvice::extent` still clamps to the span and the budget remainder,
    // rounds DOWN to the 2 MiB granule, and never extends to
    // `reserved_capacity`.
    let advised_span = match tuple.extent {
        ThpExtent::PayloadPrefix => payload_end.min(usable_span),
        ThpExtent::UsablePrefix => usable_span,
    };
    let want = ThpAdvice::extent(advised_span, share, None, aligned_vmem::page_size());
    if want == 0 {
        return (0, 0);
    }
    let budgeted = tuple.budget_bytes != 0;
    let given = if budgeted {
        let reserved = ThpRuntime::ledger().try_reserve(want, tuple.budget_bytes);
        if reserved == 0 {
            return (0, 0);
        }
        ThpRuntime::note_charged(reserved);
        reserved
    } else {
        want
    };
    // Task #332 stage A: record the positive-advice attempt with the
    // submitted bytes = the exact length requested from the advice wrapper
    // (`given`, after budget reservation), counted at attempt time before the
    // outcome (wrapper-level: not necessarily a kernel entry).
    ThpRuntime::note_fresh_advice_attempt(origin, given);
    match ThpAdvice::classify(segment.try_advise_huge_pages_range(0, given)) {
        ThpAdviceOutcome::Accepted(n) => {
            ThpRuntime::note_advised(n);
            #[cfg(feature = "bench-internals")]
            aligned_vmem::AdviceCapture::record(aligned_vmem::AdviceEvent::accepted(
                capture_geometry.0,
                capture_geometry.1,
                capture_geometry.2,
                usable_span,
                request_size,
                n,
                capture_mode,
            ));
            if budgeted {
                (given, 0)
            } else {
                (0, 0)
            }
        }
        ThpAdviceOutcome::PreSyscall => {
            if budgeted {
                ThpRuntime::note_returned(given);
                ThpRuntime::ledger().give_back(given);
            }
            (0, 0)
        }
        ThpAdviceOutcome::UnknownPartial => {
            #[cfg(feature = "bench-internals")]
            aligned_vmem::AdviceCapture::record(aligned_vmem::AdviceEvent::unknown_advice(
                capture_geometry.0,
                capture_geometry.1,
                capture_geometry.2,
                usable_span,
                request_size,
                given,
                capture_mode,
            ));
            if budgeted {
                (given, 0)
            } else {
                (0, 0)
            }
        }
    }
}
