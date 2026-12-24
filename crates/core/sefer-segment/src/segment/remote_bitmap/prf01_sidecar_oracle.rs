//! Compile-time-only discovery observations; never consulted by allocator policy.
use core::sync::atomic::{AtomicU64, Ordering};

#[cfg(feature = "bench-internals")]
static STRICT_WORDS_VISITED: AtomicU64 = AtomicU64::new(0);
#[cfg(feature = "bench-internals")]
static STRICT_RECORDS_CONSUMED: AtomicU64 = AtomicU64::new(0);

/// Bounded oracle processes take deltas, never reset shared counters.
/// One aggregate update per completed discovery scan, not TLS on each word.
/// P2.1 boundary: widened from pub(crate) to doc-hidden pub for the root allocator callers (sefer-alloc sidecar_drain/queries/scan); atomics and semantics unchanged. Logged in .rush/p21-widening-p21.csv.
#[doc(hidden)]
pub struct Prf01SidecarOracle;

impl Prf01SidecarOracle {
    #[cfg(feature = "bench-internals")]
    #[doc(hidden)]
    pub fn strict_visited(visited: u64, records: u64) {
        STRICT_WORDS_VISITED.fetch_add(visited, Ordering::Relaxed);
        STRICT_RECORDS_CONSUMED.fetch_add(records, Ordering::Relaxed);
    }

    #[cfg(feature = "bench-internals")]
    #[doc(hidden)]
    pub fn strict_snapshot() -> (u64, u64) {
        (
            STRICT_WORDS_VISITED.load(Ordering::Relaxed),
            STRICT_RECORDS_CONSUMED.load(Ordering::Relaxed),
        )
    }
}
