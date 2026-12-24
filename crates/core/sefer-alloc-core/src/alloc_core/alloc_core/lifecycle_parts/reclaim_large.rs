//! The owner's side of a Large block that another thread freed.

use crate::alloc_core::alloc_core::AllocCore;
#[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
use crate::alloc_core::config::policy::large_thp_runtime::ThpRuntime;
use crate::alloc_core::fatal::fatal;
use crate::alloc_core::large::reservation_state::LargeReservationState;
use crate::alloc_core::segment_header::{SegmentHeader, SegmentMeta};

impl AllocCore {
    /// Reclaim a Large/huge segment that was freed by a REMOTE thread (0.3.0,
    /// task A1). `base` MUST be a currently-registered `Large`-kind segment
    /// base owned by this `AllocCore` — its header's `magic`/`kind` are still
    /// intact (a cross-thread free never zeroes them; only the OWNER's
    /// own-thread `dealloc` does that, on the path this function replaces for
    /// the remote case).
    ///
    /// Unregisters `base` and gives the span to `cache_or_release_large`, like
    /// the owner's own free.
    ///
    /// Called by the `HeapCore` terminal large-sidecar-ingress drain
    /// (`drain_large_sidecar_ingress`) on the owner's
    /// `alloc_large` slow-path, once per queued base.
    #[cfg(feature = "alloc-xthread")]
    // Sole caller (`retire_large_route`, alloc_core/sidecar_drain.rs), live only
    // under all(feature = "alloc-global", feature = "alloc-xthread").
    #[cfg_attr(
        not(all(feature = "alloc-global", feature = "alloc-xthread")),
        allow(dead_code)
    )]
    #[allow(unsafe_code)] // R25-1: item-scoped; owner-reclaim unsafe blocks below.
    pub(crate) fn reclaim_large_segment(&mut self, base: *mut u8) {
        // `dense-large-huge`: judge the watched block before any mapping leaves.
        #[cfg(feature = "dense-large-huge")]
        self.dense_gate.settle();
        // SAFETY: forwarded owner-exclusive live-segment/table contract (P2.1 facade).
        let terminal_meta = unsafe { SegmentMeta::new(base) };
        let state = LargeReservationState::new(terminal_meta.large_state_atomic());
        // The sidecar has transferred one consume obligation. This physical
        // owner-only lifecycle credit is claimed once, never producer-mutated.
        let Some(generation) = state.claim_live() else {
            fatal(b"large: live claim credit missing\n");
        };
        #[cfg(feature = "large-region")]
        if let Some(at) = self.region_run_at(base) {
            self.region_release_run(base, at, &state, generation);
            return;
        }
        // SAFETY: `base` is the live registered large segment being reclaimed
        // under this owner's exclusive lifecycle step; header read only.
        let hdr = unsafe { SegmentHeader::read_at(base) };
        // A foreign realloc may have copied this mapping's payload without
        // updating its owner-only token. Consume remote controls conservatively;
        // only the owner-free path may sample a live token.
        #[cfg(all(feature = "alloc-decommit", not(feature = "numa-aware")))]
        {
            // SAFETY (both blocks): live Large segment reclaimed under exclusive owner lifecycle.
            let token = unsafe { SegmentHeader::thp_observation_at(base) };
            if token != 0 {
                let () = unsafe { SegmentHeader::set_thp_observation_at(base, 0) };
                // Stage B #343: stale-policy decode + accounting in one place.
                ThpRuntime::note_remote_reclaim_token(token, hdr.large_size);
            }
        }
        // SAFETY: forwarded owner-exclusive live-segment/table contract (P2.1 facade).
        unsafe { self.table.unregister(base) };
        self.cache_or_release_large(base, &hdr, &state, generation);
    }
}
