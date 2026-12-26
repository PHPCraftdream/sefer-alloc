//! Bounded, owner-only residency observation for fresh THP controls.

use aligned_vmem::ResidencyRegion;

use super::sample_owned_large_residency::sample_owned_large_residency;
use crate::alloc_core::config::policy::large_thp::LargeThpRequestGroup;
use crate::alloc_core::config::policy::large_thp_observation::large_thp_residency_plan::LargeThpResidencyPlan;
use crate::alloc_core::config::policy::large_thp_observation::large_thp_span_geometry::LargeThpSpanGeometry;
use crate::alloc_core::config::policy::large_thp_runtime::{ThpPolicyRuntime, ThpRuntime};
use crate::alloc_core::segment_header::SegmentHeader;

const MAX_WINDOWS: usize = 16;
const OBSERVATION_SEED: u64 = 0x8a5c_1d37_e249_b60f;

/// Consume and, for a valid clean-control token, sample its owned Large
/// mapping. The caller must have consumed the owner's lifetime credit and
/// retain exclusive ownership before cache deposit or unmapping; this must
/// never be called for a foreign live mapping.
#[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
pub(crate) fn observe_large_control(base: *mut u8) {
    #[allow(unsafe_code)] // R25-1: scoped unsafe block, owner-observation contract.
    // SAFETY: `base` is a live Large segment under this owner's exclusive
    // access; the observation field is plain and owner-only.
    let token = unsafe { SegmentHeader::thp_observation_at(base) };
    if token == 0 {
        return;
    }
    // Consume before any validation or possible sampling failure: errors are
    // terminal for this first-life observation, never retried.
    #[allow(unsafe_code)] // R25-1: scoped unsafe block, owner-observation contract.
    // SAFETY: `base` is a live Large segment under this owner's exclusive
    // access; the observation field is plain and owner-written only.
    let () = unsafe { SegmentHeader::set_thp_observation_at(base, 0) };

    // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the mapping stays live through this read (`SegmentHeader::read_at` # Safety).
    let header = unsafe { crate::alloc_core::segment_header::SegmentHeader::read_at(base) };
    let request_size = header.large_size;
    let Ok(request_bytes) = u64::try_from(request_size) else {
        ThpRuntime::note_observation_error(request_size);
        return;
    };
    let group: u64 = LargeThpRequestGroup::of_bytes(request_bytes).index() as u64;
    // Task #343 Stage B training rule: the token carries the policy version
    // the observation was taken under in its high bits (version 0 keeps the
    // pre-Stage-B raw encoding). The owner consumed and cleared the token
    // before this version check. A mismatch declines training and increments
    // the stale diagnostic; the learner and budget ledger are not reset.
    let (version, token) = ThpPolicyRuntime::decode_observation_token(token);
    // Resolve the saved token's gradient with one Relaxed current-version
    // probe and, for published versions, one coherent snapshot.
    let Some(gradient) = ThpPolicyRuntime::observation_gradient(version) else {
        ThpRuntime::note_stale_policy_observation();
        return;
    };
    if token == group + 9 {
        ThpRuntime::note_premise_failure(request_size);
        return;
    }
    if token != group + 1 {
        ThpRuntime::note_observation_error(request_size);
        return;
    }

    let bad_geometry = || ThpRuntime::note_observation_error(request_size);
    // Ordinary roots only; alignment slack below the base is valid.
    if header.large_align >= crate::alloc_core::os::SEGMENT {
        bad_geometry();
        return;
    }
    let page = aligned_vmem::page_size();
    if !super::super::large_header_geometry_ok(base, &header) {
        bad_geometry();
        return;
    }

    // The trusted header records the actual payload offset computed by the
    // allocation path; use it rather than reconstructing the alignment math.
    let base_address = base.addr();
    let Some(payload_address) = base_address.checked_add(header.payload_offset) else {
        bad_geometry();
        return;
    };
    let Some(payload_end) = payload_address.checked_add(request_size) else {
        bad_geometry();
        return;
    };
    let Some(payload_end_offset) = header.payload_offset.checked_add(request_size) else {
        bad_geometry();
        return;
    };
    // Bounded by the geometry check above.
    let reservation_end = header.reservation.addr() + header.reservation_len;
    if payload_end_offset > header.span_usable {
        bad_geometry();
        return;
    }

    // Only complete base pages within the requested payload are sampleable;
    // exclude both the leading and trailing partial pages.
    let Some(payload_ceil_input) = payload_address.checked_add(page - 1) else {
        bad_geometry();
        return;
    };
    let sample_start = payload_ceil_input & !(page - 1);
    let sample_end = payload_end - payload_end % page;
    if sample_start >= sample_end {
        bad_geometry();
        return;
    }
    let sample_bytes = sample_end - sample_start;
    let Ok(sample_start_u64) = u64::try_from(sample_start) else {
        bad_geometry();
        return;
    };
    let Ok(sample_bytes_u64) = u64::try_from(sample_bytes) else {
        bad_geometry();
        return;
    };
    let Ok(page_u64) = u64::try_from(page) else {
        bad_geometry();
        return;
    };
    let geometry = match LargeThpSpanGeometry::new(sample_start_u64, sample_bytes_u64, page_u64) {
        Ok(geometry) => geometry,
        Err(_) => {
            bad_geometry();
            return;
        }
    };
    if geometry.full_page_count() == 0 {
        bad_geometry();
        return;
    }

    let Ok(max_window_bytes) = usize::try_from(LargeThpResidencyPlan::MAX_WINDOW_BYTES) else {
        bad_geometry();
        return;
    };
    let window_bytes = sample_bytes.min(max_window_bytes);
    let window_bytes = window_bytes - window_bytes % page;
    let Ok(window_bytes_u64) = u64::try_from(window_bytes) else {
        bad_geometry();
        return;
    };
    if window_bytes == 0 {
        bad_geometry();
        return;
    }
    let plan = match LargeThpResidencyPlan::plan(
        &geometry,
        MAX_WINDOWS as u8,
        window_bytes_u64,
        token ^ OBSERVATION_SEED,
    ) {
        Ok(plan) if plan.placed() != 0 => plan,
        _ => {
            bad_geometry();
            return;
        }
    };

    let mut regions = [ResidencyRegion::new(0, 0); MAX_WINDOWS];
    let placed = usize::from(plan.placed());
    for (region, window) in regions.iter_mut().zip(plan.windows()) {
        let Ok(window_offset) = usize::try_from(window.byte_offset) else {
            bad_geometry();
            return;
        };
        let Some(window_address) = sample_start.checked_add(window_offset) else {
            bad_geometry();
            return;
        };
        let Ok(window_pages) = usize::try_from(window.page_count) else {
            bad_geometry();
            return;
        };
        let Some(window_len) = window_pages.checked_mul(page) else {
            bad_geometry();
            return;
        };
        let Some(window_end) = window_address.checked_add(window_len) else {
            bad_geometry();
            return;
        };
        // Region offsets are usable-base-relative: the sampler reconstructs
        // the reservation contract-faithfully from the usable start/span, so
        // offsets must be measured from the SEGMENT-aligned usable base.
        let Some(region_offset) = window_address.checked_sub(base_address) else {
            bad_geometry();
            return;
        };
        if window_end > sample_end || window_end > reservation_end {
            bad_geometry();
            return;
        }
        *region = ResidencyRegion::new(region_offset, window_len);
    }

    // Pass the untouched root pair plus the SEGMENT-aligned usable start/span;
    // the sampler reconstructs the reservation contract-faithfully, and the
    // region offsets above are usable-base-relative.
    let sample = match sample_owned_large_residency(
        header.reservation,
        header.reservation_len,
        base,
        header.span_usable,
        &regions[..placed],
    ) {
        Ok(sample) => sample,
        Err(_) => {
            bad_geometry();
            return;
        }
    };
    if sample.sampled_pages == 0 || sample.resident_pages > sample.sampled_pages {
        bad_geometry();
        return;
    }
    let Ok(resident_pages) = u64::try_from(sample.resident_pages) else {
        bad_geometry();
        return;
    };
    let Ok(sampled_pages) = u64::try_from(sample.sampled_pages) else {
        bad_geometry();
        return;
    };
    ThpRuntime::note_valid_observation_with_gradient(
        request_size,
        resident_pages,
        sampled_pages,
        &gradient,
    );
}
