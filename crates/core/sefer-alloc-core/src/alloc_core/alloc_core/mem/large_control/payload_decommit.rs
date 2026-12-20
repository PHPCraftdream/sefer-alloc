//! P619: decommit the payload of a cached Large block while keeping the slot.

use crate::alloc_core::os;

/// Decommit the reservation-relative payload range of a Large cache deposit.
/// Platform-gated by the same const query that documents the guarantee
/// (`Reservation::decommit_reclaims_and_zeroes`): on Darwin/BSD/interpreter/mock the
/// call is skipped entirely and the committed-pages behaviour stands.
/// This is a wrapper-call count (`LARGE_PAYLOAD_DECOMMITS`), not a confirmed
/// syscall count.
pub(crate) fn decommit_cached_large_payload(
    reservation: *mut u8,
    reservation_back: usize,
    payload_offset: usize,
    usable_size: usize,
) {
    if !aligned_vmem::Reservation::decommit_reclaims_and_zeroes() {
        return;
    }
    os::decommit_pages(
        reservation,
        reservation_back + payload_offset,
        reservation_back + usable_size,
    );
    #[cfg(feature = "bench-internals")]
    crate::alloc_core::alloc_core::counters::LARGE_PAYLOAD_DECOMMITS
        .fetch_add(1, core::sync::atomic::Ordering::Relaxed);
}
