//! Compatibility re-export for the canonical reservation-state implementation.
#[doc(hidden)]
pub use sefer_segment::support::reservation_state_impl::LargeReservationState;
//
// P2.1 structure-limits split: this compat module also hosts the R6-CR-3/9
// Large debug-injection hooks and their statics, moved verbatim out of
// `alloc_core_large.rs` (the `large/` directory was at its 7-entry limit, so
// no new sibling file was possible). Pure code movement, no behavior change;
// the statics stay `pub(crate)` so `alloc_core_large.rs` can load them.

#[cfg(feature = "internals")]
use core::sync::atomic::{AtomicBool, AtomicU32, Ordering};

use crate::alloc_core::alloc_core::AllocCore;
#[cfg(not(any(feature = "numa-aware", feature = "large-reserved-capacity")))]
use crate::alloc_core::os::Segment;
use crate::alloc_core::segment_header::SegmentKind;

/// The span of one Large mapping, rounded to segments unless already exact;
/// `wide`: with 64 KiB pages.
#[cfg(not(any(feature = "numa-aware", feature = "large-reserved-capacity")))]
#[inline]
pub(crate) fn reserve_large_span(
    usable: usize,
    #[cfg(all(
        windows,
        target_pointer_width = "64",
        feature = "windows-large-64k-pages"
    ))]
    wide: bool,
) -> Option<Segment> {
    #[cfg(all(
        windows,
        target_pointer_width = "64",
        feature = "windows-large-64k-pages"
    ))]
    if wide {
        return Segment::reserve_64k_pages(usable);
    }
    #[cfg(not(any(
        feature = "exact-span-large",
        all(windows, feature = "windows-large-spans")
    )))]
    let segment = Segment::reserve(usable);
    #[cfg(any(
        feature = "exact-span-large",
        all(windows, feature = "windows-large-spans")
    ))]
    let segment = Segment::reserve_exact(usable);
    segment
}

// R6-CR-3 test hook: forces `alloc_large` to fail (null) without touching
// allocator metadata, so a test can drive the realloc move-leg OOM path.
#[cfg(feature = "internals")]
pub(crate) static DBG_INJECT_LARGE_ALLOC_OOM: AtomicBool = AtomicBool::new(false);
// R6-CR-9 test hook: forces the FIRST non-NUMA biased Large reserve attempt
// to fail; the post-drain retry stays real.
#[cfg(feature = "internals")]
pub(crate) static DBG_INJECT_BIASED_RESERVE_FAIL: AtomicBool = AtomicBool::new(false);

// Task #609 test hook: the next N ordinary reservations (Large below SEGMENT
// alignment, Small segment, region) report an OS refusal. Not NUMA.
#[cfg(feature = "internals")]
static DBG_REFUSE_RESERVES: AtomicU32 = AtomicU32::new(0);

/// Consume one injected refusal.
#[cfg(feature = "internals")]
#[cfg_attr(feature = "numa-aware", allow(dead_code))]
pub(crate) fn take_reserve_refusal() -> bool {
    let n = DBG_REFUSE_RESERVES.load(Ordering::Relaxed);
    n != 0
        && DBG_REFUSE_RESERVES
            .compare_exchange(n, n - 1, Ordering::Relaxed, Ordering::Relaxed)
            .is_ok()
}

// Forces the fresh-path `register_payload` failure branch (advice already reserved).
#[cfg(feature = "internals")]
pub(crate) static DBG_INJECT_LARGE_REGISTER_FAIL: AtomicBool = AtomicBool::new(false);

// #701 one-shot hook: arm the injected-refusal counter EXACTLY once, AFTER
// the next successful growth-room reservation and BEFORE the ordinary-reserve
// hook in `alloc_large_slow`. A test then observes whether the pending
// refusal survives the roomy reservation (the ordinary hook must decline it)
// and is spent only by the next ordinary reserve.
#[cfg(all(
    feature = "internals",
    target_os = "linux",
    feature = "large-realloc-growth-room",
    feature = "alloc-decommit",
    not(feature = "numa-aware"),
    not(feature = "large-reserved-capacity")
))]
pub(crate) static DBG_REFUSE_AFTER_GROWTH_ROOM: AtomicBool = AtomicBool::new(false);

/// One-shot #701 arm: if armed, arm the injected-refusal counter ONCE
/// (same effect as `AllocCore::dbg_refuse_next_reserves(1)`) and disarm.
#[cfg(all(
    feature = "internals",
    target_os = "linux",
    feature = "large-realloc-growth-room",
    feature = "alloc-decommit",
    not(feature = "numa-aware"),
    not(feature = "large-reserved-capacity")
))]
pub(crate) fn arm_refusal_after_growth_room_once() {
    if DBG_REFUSE_AFTER_GROWTH_ROOM.swap(false, Ordering::Relaxed) {
        DBG_REFUSE_RESERVES.store(1, Ordering::Relaxed);
    }
}

// P619 test hook: forces a cache-hit payload recommit to report refusal.
#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
pub(crate) static DBG_INJECT_LARGE_RECOMMIT_FAIL: AtomicBool = AtomicBool::new(false);

impl AllocCore {
    /// Whether giving memory back can ever serve `size` at `align`. The sound
    /// bound: no supported 64-bit target has more than `2^48` bytes of user
    /// address space (on 32-bit: no valid `Layout` passes `isize::MAX`). Past
    /// it a request is refused without releasing or reserving anything.
    #[doc(hidden)]
    #[inline]
    #[must_use]
    pub fn release_can_help(size: usize, align: usize) -> bool {
        const BOUND: u64 = if usize::BITS == 64 { 1 << 48 } else { 1 << 31 };
        size.checked_add(align).is_some_and(|n| n as u64 <= BOUND)
    }

    /// Register a fresh reservation. A full table first gives back the empty
    /// segments of the small pool, which hold slots, and tries once more.
    ///
    /// # Safety
    ///
    /// As `SegmentTable::register_payload`: `base` is an exclusively owned, live
    /// reservation of `len` bytes that contains `payload`, not yet registered.
    #[allow(unsafe_code)]
    pub(in crate::alloc_core) unsafe fn register_reserved(
        &mut self,
        base: *mut u8,
        len: usize,
        kind: SegmentKind,
        payload: *mut u8,
    ) -> Option<u32> {
        #[cfg(feature = "internals")]
        if matches!(kind, SegmentKind::Large)
            && DBG_INJECT_LARGE_REGISTER_FAIL.load(Ordering::Relaxed)
        {
            return None;
        }
        // SAFETY: forwarded caller contract.
        let id = unsafe { self.table.register_payload(base, len, kind, payload) };
        #[cfg(feature = "alloc-decommit")]
        if id.is_none() && self.pooled_count > 0 {
            self.drain_small_pool();
            // SAFETY: as above; a refused registration changed nothing.
            return unsafe { self.table.register_payload(base, len, kind, payload) };
        }
        id
    }

    /// `#[doc(hidden)]` test hook (R6-CR-3) — not public API. Forces
    /// `alloc_large` to return null while set. A test MUST clear it (Drop guard).
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    pub fn dbg_set_inject_large_alloc_oom(on: bool) {
        DBG_INJECT_LARGE_ALLOC_OOM.store(on, Ordering::Relaxed);
    }

    /// `#[doc(hidden)]` test hook (R6-CR-9) — not public API. Forces the first
    /// non-NUMA biased Large reserve attempt to return None while set.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    pub fn dbg_set_inject_biased_reserve_fail(on: bool) {
        DBG_INJECT_BIASED_RESERVE_FAIL.store(on, Ordering::Relaxed);
    }

    /// `#[doc(hidden)]` test hook (task #609) — not public API. The next `n`
    /// ordinary reservations of the process report an OS refusal.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    pub fn dbg_refuse_next_reserves(n: u32) {
        DBG_REFUSE_RESERVES.store(n, Ordering::Relaxed);
    }

    /// `#[doc(hidden)]` test hook — not public API. Forces the fresh-path
    /// Large registration to fail while set, after any advice was reserved.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    pub fn dbg_set_inject_large_register_fail(on: bool) {
        DBG_INJECT_LARGE_REGISTER_FAIL.store(on, Ordering::Relaxed);
    }

    /// `#[doc(hidden)]` test hook (#701) — not public API. Arms the injected
    /// refusal counter once after the next SUCCESSFUL growth-room reservation
    /// (never after a refused one). MUST be cleared by the test.
    #[cfg(all(
        feature = "internals",
        target_os = "linux",
        feature = "large-realloc-growth-room",
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
        not(feature = "large-reserved-capacity")
    ))]
    #[doc(hidden)]
    pub fn dbg_refuse_after_next_growth_room(on: bool) {
        DBG_REFUSE_AFTER_GROWTH_ROOM.store(on, Ordering::Relaxed);
    }

    /// `#[doc(hidden)]` test getter — not public API. Injected refusals still
    /// pending.
    #[cfg(all(feature = "internals", feature = "large-realloc-growth-room"))]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_reserve_refusals_pending() -> u32 {
        DBG_REFUSE_RESERVES.load(Ordering::Relaxed)
    }

    /// `#[doc(hidden)]` test hook (P619) — not public API. Forces a cache-hit
    /// payload recommit to report refusal while set, so the refused-recommit
    /// fallback arm is executable in a test.
    #[cfg(all(feature = "internals", feature = "alloc-decommit"))]
    #[doc(hidden)]
    pub fn dbg_set_inject_large_recommit_fail(on: bool) {
        DBG_INJECT_LARGE_RECOMMIT_FAIL.store(on, Ordering::Relaxed);
    }

    /// `#[doc(hidden)]` test forwarder (R6-CR-4) — not public API. Reaches
    /// the unsafe `alloc_large` directly with a raw size a `Layout` cannot
    /// express (`from_size_align` rejects sizes above `isize::MAX`). Same
    /// caller contract as `alloc_large` itself — no wrapper guard.
    ///
    /// # Safety
    ///
    /// - `align` MUST be a non-zero power of two (the same `alloc_large`
    ///   caller contract).
    /// - `size` may be ANY `usize`, including overflow-inducing values:
    ///   `alloc_large`'s checked arithmetic surfaces them as a null return,
    ///   not UB.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[allow(unsafe_code)] // P2.5: item-scoped; same caller contract as `alloc_large` (# Safety above).
    pub unsafe fn dbg_alloc_large_for_test(&mut self, size: usize, align: usize) -> *mut u8 {
        // SAFETY (`alloc_large` # Safety): upheld by THIS function's caller —
        // `align` is a non-zero power of two; `size` may be any `usize` and
        // `alloc_large`'s header-offset `checked_add` plus every downstream
        // rounding/reservation step are checked, so an inexpressible size
        // yields a null return rather than wrapped arithmetic.
        unsafe {
            self.alloc_large(
                size,
                align,
                crate::alloc_core::policy::large_thp_runtime::ReservationOrigin::Alloc,
                #[cfg(feature = "large-realloc-growth-room")]
                false,
            )
        }
        .0
    }
}
