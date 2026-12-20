//! B4 diagnostic counters, mechanically split out of [`counters`](super::super::counters)
//! (pure code movement, no behavior changed) to keep `counters.rs` within the
//! `verify-structure-limits` line budget. Re-exported at the pre-split path.

/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): calls of the small
/// free-segment discovery entry (`find_segment_with_free`).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_FIND_SEGMENT_CALLS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): sidecar scan passes
/// (`drain_segment_sidecar` reaching the routed scan).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_SCAN_CALLS: core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);

/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): total bitmap words
/// scanned by sidecar scans (scan-width cost proxy).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_SCAN_WORDS: core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);

/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): foreign frees that
/// successfully published through the pinned terminal route.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_FOREIGN_PUBLISH_OK: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// B4 U31 trigger observer (owner-drain skip, OPEN_ITEMS item 90): routed
/// Small sidecar scans that reached a live route slot (`scan_small_from`
/// past base/sidecar validation). Denominator of the "holders == base"
/// fraction.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use sefer_segment::support::counters_impl::B4_U31_SCAN_SEGMENTS;

/// B4 U31 trigger observer: SECONDARY slice of [`B4_U31_SCAN_SEGMENTS`] —
/// scans whose route `Entry.refs` equaled the base value 1 (owner reference
/// only) at the moment of the scan. This is a snapshot of CURRENT holders
/// (base), NOT evidence that no pins were published since the previous
/// scan: `RoutePin::publish_small` publishes and immediately releases its
/// pin, so `refs` returns to base even with nonempty pending bits. For the
/// U31 upper bound of skippable scans see
/// [`B4_U31_SCAN_NO_PENDING`] / [`B4_U31_DISCOVERY_SCANS`].
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use sefer_segment::support::counters_impl::B4_U31_SCAN_HOLDERS_BASE;

/// B4 U31 trigger observer: of [`B4_U31_SCAN_SEGMENTS`], discovery scans
/// (`drain_segment_sidecar`) whose ENTIRE routed segment scan found no
/// nonzero pending word (every visited bitmap word was zero; a zero-word
/// scan range counts vacuously). Upper bound of the U31 skip benefit: such
/// a scan could not have reclaimed anything even without the scan. Fired
/// from `U31NoPendingObserver`, NOT from the `changed_classes == 0`
/// branch: a nonzero word whose records are all already FREE/MAG in the
/// state byte yields zero changed classes while pending bits existed
/// (`alloc_core_small_reclaim.rs:52-58`).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_U31_SCAN_NO_PENDING: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// B4 U31 trigger observer: discovery scans (`drain_segment_sidecar`), the
/// exact same set of scans over which [`B4_U31_SCAN_NO_PENDING`] is
/// counted — denominator of the U31 upper bound
/// `B4_U31_SCAN_NO_PENDING / B4_U31_DISCOVERY_SCANS` ("how many of the
/// discovery scans were empty"). Segments scanned by NON-discovery paths
/// (strict trim, bounded step — they have their own observers) are NOT in
/// this set: that is the DEFINITION of this limit. The broader all-sites
/// denominator ([`B4_U31_SCAN_SEGMENTS`], with the `holders == base`
/// numerator [`B4_U31_SCAN_HOLDERS_BASE`]) is a different measurement.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_U31_DISCOVERY_SCANS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// U31 activation oracle: routed linear scans that skipped their sidecar
/// drains because the owner's deferral window was open (`scan_backoff.rs`).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_U31_DEFERRED_SCANS: core::sync::atomic::AtomicU64 =
    core::sync::atomic::AtomicU64::new(0);

/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): route-directory
/// lookups (`RouteDirectory::lookup`).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use sefer_segment::support::counters_impl::B4_DIRECTORY_LOOKUPS;

/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): shard-lock
/// acquisitions that lost the first CAS (contended acquisitions).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use sefer_segment::support::counters_impl::B4_SHARD_LOCK_SPINS;

/// B4 collapse diagnosis (task B4_MT_COLLAPSE_DIAGNOSIS): shard-lock
/// `yield_now` rounds taken while waiting on a held lock.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub use sefer_segment::support::counters_impl::B4_SHARD_LOCK_YIELDS;

/// B4 §11 residual-discovery-storm fix: per-class discovery-cursor probes that
/// SERVED at least one block (scalar pop or magazine batch drain) from the
/// remembered segment's bin, replacing a full discovery scan.
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_CURSOR_HITS: core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);

/// B4 §11: per-class discovery-cursor probes that did NOT serve a block (stale
/// cursor invalidated, or a validated segment whose bin read empty — never a
/// trusted negative; the caller falls through to the ordinary discovery scan).
#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub static B4_CURSOR_MISSES: core::sync::atomic::AtomicU64 = core::sync::atomic::AtomicU64::new(0);
