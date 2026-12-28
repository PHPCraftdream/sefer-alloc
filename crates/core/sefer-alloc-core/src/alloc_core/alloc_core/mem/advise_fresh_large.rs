//! `advise_fresh_large` — range-limited huge-page advice for a fresh Large
//! mapping, with strict budget accounting. Safe code only, no allocation.

use crate::alloc_core::config::policy::large_thp::{LargeThpMode, LargeThpRequestGroup};
#[cfg(feature = "dense-large-huge")]
use crate::alloc_core::dense_large_gate::DenseLargeGate;
use crate::alloc_core::os::Segment;
#[cfg(not(feature = "exact-span-large"))]
use crate::alloc_core::os::SEGMENT;
#[cfg(feature = "dense-large-huge")]
use crate::alloc_core::policy::large_thp_runtime::ThpTuple;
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
#[cfg(not(feature = "large-realloc-growth-room"))]
fn disable_thp_best_effort(segment: &Segment) {
    let _ = segment.try_disable_transparent_huge_pages();
}

/// Best effort. An ORDINARY reservation gets the whole-span form (HEAD
/// behavior, including the legacy `large-reserved-capacity` whole negative);
/// an ENLARGED (Linux growth-room, #701) reservation pins ONLY its ordinary
/// usable prefix `[0, usable_span)` via the range-limited form — never the
/// enlarged tail. Refusal does not fail allocation or alter THP accounting.
#[cfg(feature = "large-realloc-growth-room")]
fn disable_thp_best_effort(segment: &Segment, enlarged: bool, usable_span: usize) {
    if enlarged {
        let _ = segment.try_disable_transparent_huge_pages_range(0, usable_span);
    } else {
        let _ = segment.try_disable_transparent_huge_pages();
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
/// per fresh reservation — #701: by the CALLER (`alloc_large_slow`) BEFORE
/// any eligible roomy (growth-room) reservation decision, and handed to this
/// function as the `policy` snapshot so the reservation shape and the advice
/// can never observe two different tuples (no reload, no race). Skip ⇒
/// this function returns `(0, 0)` BEFORE ALL side effects (no VMA advice, no `MADV_NOHUGEPAGE` pin, no ledger charge, no
/// telemetry). A policy change affects new fresh Large reservations only:
/// existing advice and ledger charges are never revisited and the ledger is
/// never reset; the budget a reservation spends comes from ITS OWN snapshot.
///
/// Premise ordering (fresh-premise proof): the mapping comes straight from
/// the OS reservation and has never been faulted, and
/// the no-THP pin runs BEFORE the header write, any
/// terminal-word initialization, and any payload access. No huge backing can
/// therefore exist at the moment the policy is applied, and no payload or
/// header page faults before it. A failed operation consequently yields an
/// UNKNOWN token, which is never sampled.
#[cfg_attr(
    feature = "large-realloc-growth-room",
    allow(clippy::too_many_arguments) // #701: the resolved policy rides the shape.
)]
pub(crate) fn advise_fresh_large(
    segment: &Segment,
    request_size: usize,
    usable_span: usize,
    payload_end: usize,
    reserved_capacity: usize,
    origin: ReservationOrigin,
    // #701: the ONE policy snapshot the caller resolved BEFORE deciding the
    // reservation shape (consuming it verbatim — no reload, no race between
    // the roomy-reservation check and the advice):
    // - `Some(Runtime(t, v))`: an explicit publication (or a nondefault
    //   unpublished tuple, resolved by the caller to `Runtime(t, 0)`);
    // - `Some(Unpublished)`: the caller CONFIRMED the unpublished default —
    //   the constant `ThpTuple::DEFAULT` is used WITHOUT a reload;
    // - `Some(Skip)`: the caller's contended load rides through unchanged;
    // - `None`: the ordinary path — the byte-identical HEAD single load.
    #[cfg(feature = "large-realloc-growth-room")] policy: Option<HugePagePolicyLoad>,
    #[cfg(feature = "dense-large-huge")] gate: &mut DenseLargeGate,
) -> (usize, u64) {
    // Unsupported platforms exit FIRST, before any `ThpRuntime::current()`
    // read or origin filter: non-Linux/non-Android never touch the policy
    // atomics at all and do nothing.
    if !cfg!(any(target_os = "linux", target_os = "android")) {
        return (0, 0);
    }
    // Task #343 Stage B v1: exactly ONE policy load per fresh reservation
    // (see the fn doc for the three outcomes and the side-effect contract).
    #[cfg(not(feature = "large-realloc-growth-room"))]
    let (tuple, policy_version) = match ThpPolicyRuntime::fresh_load() {
        HugePagePolicyLoad::Runtime(tuple, version) => (tuple, version),
        HugePagePolicyLoad::Unpublished => (ThpRuntime::current(), 0),
        HugePagePolicyLoad::Skip => return (0, 0),
    };
    #[cfg(feature = "large-realloc-growth-room")]
    let (tuple, policy_version) = match policy {
        Some(HugePagePolicyLoad::Runtime(tuple, version)) => (tuple, version),
        // Caller-confirmed unpublished default: the constant, no reload.
        Some(HugePagePolicyLoad::Unpublished) => {
            use crate::alloc_core::policy::large_thp_runtime::ThpTuple;
            (ThpTuple::DEFAULT, 0)
        }
        Some(HugePagePolicyLoad::Skip) => return (0, 0),
        // Ordinary path: the HEAD single bounded load.
        None => match ThpPolicyRuntime::fresh_load() {
            HugePagePolicyLoad::Runtime(tuple, version) => (tuple, version),
            HugePagePolicyLoad::Unpublished => (ThpRuntime::current(), 0),
            HugePagePolicyLoad::Skip => return (0, 0),
        },
    };
    // #701: an ENLARGED reservation (Linux growth-room: extra VA beyond the
    // usable span, only without `large-reserved-capacity`) takes the
    // range-limited ordinary-prefix negative pins; every ordinary mapping —
    // including legacy `large-reserved-capacity` — keeps the HEAD whole-span
    // method. Inferred, never threaded.
    #[cfg(feature = "large-realloc-growth-room")]
    let enlarged =
        cfg!(not(feature = "large-reserved-capacity")) && reserved_capacity > usable_span;
    // #701: an ENLARGED reservation is measured against its ORDINARY usable
    // capacity everywhere `reserved_capacity` feeds eligibility; ordinary
    // mappings (including legacy `large-reserved-capacity`) are untouched.
    #[cfg(feature = "large-realloc-growth-room")]
    let reserved_capacity = if enlarged {
        usable_span
    } else {
        reserved_capacity
    };
    // `dense-large-huge`: the gate enters the loaded tuple and nothing else.
    // Over the untouched default policy (no runtime publication, no published
    // tuple) an open gate lowers the minimum to any Large size and takes the
    // usable span; budget, ledger and tokens stay the default ones.
    #[cfg(feature = "dense-large-huge")]
    let (tuple, gated) = {
        let default_policy = policy_version == 0 && tuple == ThpTuple::DEFAULT;
        let judgeable = request_size < ThpTuple::DEFAULT_MIN_BYTES;
        let gated = gate.fresh_mapping(default_policy, judgeable);
        if !gated && default_policy && judgeable {
            // Stays on base pages: its residency shows what the program wrote.
            let payload = segment.as_ptr().addr() + (payload_end - request_size);
            gate.watch(payload, request_size);
        }
        let mut tuple = tuple;
        if gated {
            tuple.min_bytes = 0;
            tuple.extent = ThpExtent::UsablePrefix;
        }
        (tuple, gated)
    };
    // Task #332 stage A: the origin is EXPLICITLY threaded by the caller —
    // never inferred from size or pointer. Filter it (via the resolved
    // tuple's origins) BEFORE any branch that would touch the mapping (the
    // Off/min NOHUGEPAGE pins below) or issue a positive hint: a disallowed
    // origin attempts neither advice call and returns without any accounting
    // effect (no ledger mutation, no pin, no diagnostic record).
    let origin_allowed = match tuple.origins {
        ThpOrigins::AllocOnly => origin == ReservationOrigin::Alloc,
        ThpOrigins::ReallocMoveOnly => origin == ReservationOrigin::ReallocMove,
        // `Both`.
        _ => true,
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
        // `Auto`.
        _ => 2,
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
        #[cfg(not(feature = "large-realloc-growth-room"))]
        disable_thp_best_effort(segment);
        #[cfg(feature = "large-realloc-growth-room")]
        {
            // #701: an ENLARGED reservation pins only its ordinary usable prefix
            // (never the growth tail); an ordinary mapping keeps the HEAD
            // whole-span pin — byte-identical advice either way.
            disable_thp_best_effort(segment, enlarged, usable_span);
        }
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
        #[cfg(not(feature = "large-realloc-growth-room"))]
        disable_thp_best_effort(segment);
        #[cfg(feature = "large-realloc-growth-room")]
        {
            // #701: the range-limited pin covers only the ordinary prefix of an
            // ENLARGED mapping; ordinary mappings keep the HEAD whole-span pin.
            disable_thp_best_effort(segment, enlarged, usable_span);
        }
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
        ThpExtent::UsablePrefix => usable_span,
        // `PayloadPrefix`.
        _ => payload_end.min(usable_span),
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
            #[cfg(feature = "dense-large-huge")]
            if gated {
                gate.note_advised(n);
            }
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
