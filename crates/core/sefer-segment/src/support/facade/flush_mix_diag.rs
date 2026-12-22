//! P611 C1: per-thread diagnostic counters for the `flush-mix` magazine
//! overflow-flush variant.
//!
//! Partition event = one C1 overflow-flush partition call
//! (`AllocCore::flush_class_mix`). Hash double miss = one slot root
//! resolution that missed both the memo and the exact-base bank and fell
//! back to the hash lookup.
//!
//! Pure `core::cell::Cell` state behind a `thread_local!` — no atomics, no
//! unsafe, no allocation. The consumer resets the counters explicitly
//! BEFORE the measured window and reads (or takes) them AFTER it stops;
//! recording never zeroes anything. One-file/one-export sibling of
//! `facade/flush_lookup_diag.rs`; exposed cross-crate as
//! `support::counters_impl::flush_mix_diag` via the re-export in
//! `counters.rs`.

/// Per-run counts for the `flush-mix` overflow-flush path (snapshot of a
/// thread's diagnostic counters; read only AFTER the measured window is
/// stopped).
#[doc(hidden)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct FlushMixDiagSnapshot {
    /// One C1 overflow-flush partition call (`AllocCore::flush_class_mix`).
    pub partition_events: u64,
    /// One slot root resolution that missed both the memo and the
    /// exact-base bank and fell back to the hash lookup.
    pub hash_double_miss: u64,
}

#[derive(Clone, Copy, Default)]
struct Counts(FlushMixDiagSnapshot);

thread_local! {
    static COUNTS: core::cell::Cell<Counts> =
        const { core::cell::Cell::new(Counts(FlushMixDiagSnapshot {
            partition_events: 0,
            hash_double_miss: 0,
        })) };
}

/// Zero both counters on the current thread.
#[doc(hidden)]
#[inline]
pub fn reset() {
    COUNTS.with(|c| c.set(Counts::default()));
}

/// Read the current thread's counters without clearing them.
#[doc(hidden)]
#[inline]
#[must_use]
pub fn snapshot() -> FlushMixDiagSnapshot {
    COUNTS.with(|c| c.get().0)
}

/// Read-and-clear the current thread's counters.
#[doc(hidden)]
#[inline]
#[must_use]
pub fn take() -> FlushMixDiagSnapshot {
    COUNTS.with(|c| {
        let s = c.get().0;
        c.set(Counts::default());
        s
    })
}

/// Record one C1 overflow-flush partition call.
#[doc(hidden)]
#[inline]
pub fn record_partition_event() {
    COUNTS.with(|c| {
        let mut s = c.get().0;
        s.partition_events = s.partition_events.wrapping_add(1);
        c.set(Counts(s));
    });
}

/// Record one memo-and-bank double miss that fell back to the hash lookup.
#[doc(hidden)]
#[inline]
pub fn record_hash_double_miss() {
    COUNTS.with(|c| {
        let mut s = c.get().0;
        s.hash_double_miss = s.hash_double_miss.wrapping_add(1);
        c.set(Counts(s));
    });
}
