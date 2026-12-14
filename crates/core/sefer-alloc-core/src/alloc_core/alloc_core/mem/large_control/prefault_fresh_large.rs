//! Task #427 (P481, Handle A `prefault_fresh_large`) — the opt-in fresh-
//! Large prefault seam, moved OUT of `advise_fresh_large.rs` (correction:
//! that file is byte-for-byte `origin/main` again) into its own module.
//! Contract unchanged: see `prefault_fresh_large`'s doc below.
//!
//! (Correction-driven move: the seam now lives beside the other Large
//! mapping-control seams and is re-exported through `mem`; the caller
//! invokes it AFTER `advise_fresh_large(...)` returns, while the `Segment`
//! is still alive.)

use crate::alloc_core::os::Segment;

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
