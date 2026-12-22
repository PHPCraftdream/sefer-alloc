//! Stable identities for diagnostic counters originating in segment/route.

#[cfg(feature = "bench-internals")]
use core::sync::atomic::AtomicU64;

#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_DIRECTORY_LOOKUPS: AtomicU64 = AtomicU64::new(0);
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_SHARD_LOCK_SPINS: AtomicU64 = AtomicU64::new(0);
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_SHARD_LOCK_YIELDS: AtomicU64 = AtomicU64::new(0);
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_U31_SCAN_HOLDERS_BASE: AtomicU64 = AtomicU64::new(0);
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_U31_SCAN_SEGMENTS: AtomicU64 = AtomicU64::new(0);
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static CONTAINS_BASE_TIER1_HITS: AtomicU64 = AtomicU64::new(0);
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static CONTAINS_BASE_TIER1_MISSES: AtomicU64 = AtomicU64::new(0);

#[cfg(feature = "bench-internals")]
#[doc(hidden)]
#[inline(always)]
pub fn tier1_bump(counter: &AtomicU64) {
    counter.store(
        counter
            .load(core::sync::atomic::Ordering::Relaxed)
            .wrapping_add(1),
        core::sync::atomic::Ordering::Relaxed,
    );
}

// Task #362: the per-thread canonical/bank lookup diagnostic observers were
// split into their own one-file/one-export module
// (`facade/lookup_diag.rs`, mounted as `support::lookup_diag_impl`). The
// historical public path `counters_impl::lookup_diag` is preserved verbatim
// by the re-export below — pure code movement, no API or behavior change.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use crate::support::lookup_diag_impl as lookup_diag;

// Task #362: the FLUSH-specific per-thread lookup window is likewise
// one-file/one-export (`facade/flush_lookup_diag.rs`, mounted as
// `support::flush_lookup_diag_impl`); the re-export below mirrors the
// `lookup_diag` convention so call sites use
// `counters_impl::flush_lookup_diag`.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use crate::support::flush_lookup_diag_impl as flush_lookup_diag;

// P611 C1: the `flush-mix` overflow-flush diagnostic counters are likewise
// one-file/one-export (`facade/flush_mix_diag.rs`, mounted as
// `support::flush_mix_diag_impl`); the re-export below mirrors the same
// convention so call sites use `counters_impl::flush_mix_diag`.
#[cfg(all(feature = "flush-mix", feature = "bench-internals"))]
#[doc(hidden)]
pub use crate::support::flush_mix_diag_impl as flush_mix_diag;
