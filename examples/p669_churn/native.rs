//! #693 native-pass measurement helpers for `p669_churn.rs` (opt-in
//! `p693 <stream> native`): thread-local fault snapshots via
//! `getrusage(RUSAGE_THREAD)` and, on a diagnostic Sefer build, one read-only
//! primordial-path snapshot over the worker's held blocks.
//!
//! Fault snapshots are EXISTING OS counters, not new allocator counters: the
//! glibc ABI pattern mirrors `examples/p318_first_touch_probe/ffi.rs` (direct
//! `extern "C"` declarations, no libc crate). Off-Linux every function
//! returns a stub; the example dies before any use.
//!
//! The primordial-path snapshot (`PATHS_AVAILABLE`, diagnostic Sefer only:
//! `internals` + `bench-internals` + `alloc-global` + `fastbin`, not
//! `hardened`, no mimalloc) resolves the calling worker's own heap through
//! `tls_heap::current_for_trim()` and reads, per held block, the decoded
//! segment kind (`HeapCore::dbg_kind_at_tag`: `0` = Primordial) and the
//! route-outcome probe's third lane (`SeferAlloc::dbg_p496_route_observe(addr).2`
//! — the exact bank slot hit). The column is a BANK MEMBERSHIP / PROBE HIT
//! count, NOT a fast-lane completion count. PURE OBSERVER: no allocation, no
//! binding, no write; the `current_for_trim` pointer is used transiently and
//! never stored.
//!
//! The bump-refill counter read here is `AllocCore::dbg_s1_refill_events` —
//! a documented bump REFILL EVENT count, not a count of all tier-1 misses.

/// Linux `RUSAGE_THREAD` (per-calling-thread rusage).
#[cfg(target_os = "linux")]
const RUSAGE_THREAD: i32 = 1;

/// One per-thread fault-count snapshot: (minflt, majflt).
#[derive(Clone, Copy)]
pub struct FaultSnap {
    pub minflt: u64,
    pub majflt: u64,
}

#[cfg(target_os = "linux")]
mod imp {
    use std::os::raw::{c_int, c_long};

    use super::FaultSnap;

    /// Linux `struct rusage` (glibc layout, x86_64 GNU): two timevals (four
    /// `c_long`s) then 14 more `c_long`s — 18 `c_long`s total. `.0[8]` is
    /// `ru_minflt`, `.0[9]` is `ru_majflt`.
    #[repr(C)]
    struct RUsage([c_long; 18]);

    extern "C" {
        #[link_name = "getrusage"]
        fn c_getrusage(who: c_int, usage: *mut RUsage) -> c_int;
    }

    /// Per-calling-thread (minflt, majflt) via `getrusage(RUSAGE_THREAD)`.
    /// Does not allocate: the snapshot lives in a stack struct.
    pub fn snapshot() -> FaultSnap {
        // SAFETY: all-`c_long` POD (no references, no niches); glibc
        // overwrites every field.
        let mut u: RUsage = unsafe { core::mem::zeroed() };
        // SAFETY: `&mut u` is valid, writable, correctly laid out for glibc.
        let rc = unsafe { c_getrusage(super::RUSAGE_THREAD, &mut u) };
        assert_eq!(rc, 0, "getrusage failed");
        FaultSnap {
            minflt: u64::try_from(u.0[8].max(0)).expect("ru_minflt nonnegative"),
            majflt: u64::try_from(u.0[9].max(0)).expect("ru_majflt nonnegative"),
        }
    }
}

#[cfg(not(target_os = "linux"))]
mod imp {
    use super::FaultSnap;
    pub fn snapshot() -> FaultSnap {
        FaultSnap {
            minflt: 0,
            majflt: 0,
        }
    }
}

pub use imp::snapshot;

impl FaultSnap {
    /// Checked delta to a later snapshot; a DECREASE of a monotonic kernel
    /// counter is a genuine anomaly and panics rather than wrapping into a
    /// plausible value.
    pub fn delta(&self, post: FaultSnap) -> (u64, u64) {
        (
            post.minflt
                .checked_sub(self.minflt)
                .expect("getrusage minflt decreased"),
            post.majflt
                .checked_sub(self.majflt)
                .expect("getrusage majflt decreased"),
        )
    }
}

/// Compile-time availability of the diagnostic primordial-path snapshot.
/// The worker-only callers gate on this before touching any `dbg_*` API, so
/// a clean production/mi build folds the whole path out.
pub const PATHS_AVAILABLE: bool = cfg!(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-global",
    feature = "fastbin",
    not(feature = "hardened"),
    not(rp2_mimalloc)
));

/// One read-only primordial-path snapshot over the caller's held blocks:
/// `(primordial_blocks, primordial_bank_hits)`. A block counts as primordial
/// when its segment decodes to kind `0`; the bank figure counts those blocks
/// whose route probe reports a bank-slot hit — bank membership / probe hit,
/// NOT fast-lane completion. Does not allocate and does not bind a heap.
///
/// # Panics
/// Without a bound own heap (the worker took 1024 blocks, so its heap is
/// bound) or for a block whose segment is not owned by this heap — both are
/// genuine anomalies.
#[cfg(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-global",
    feature = "fastbin",
    not(feature = "hardened"),
    not(rp2_mimalloc)
))]
pub fn primordial_of(blocks: &[super::Block]) -> (u64, u64) {
    let heap = sefer_alloc::global::tls_heap::current_for_trim()
        .expect("worker heap must be bound while it still holds blocks");
    let mut primordial = 0u64;
    let mut bank_hits = 0u64;
    for b in blocks {
        let ptr = core::ptr::with_exposed_provenance_mut::<u8>(b.0);
        // SAFETY: `current_for_trim` returns only this thread's live owned
        // HeapCore; `dbg_kind_at_tag` is a read-only `&self` decode of the
        // segment header the block's address belongs to (owned by this heap),
        // and the pointer is used transiently for this one call — never
        // stored or handed out.
        #[allow(unsafe_code)]
        let kind = unsafe { (*heap).dbg_kind_at_tag(ptr) };
        if kind != 0 {
            continue;
        }
        primordial += 1;
        // Safe public read-only observer; resolves the same owning heap on
        // this thread and never writes.
        if sefer_alloc::SeferAlloc::dbg_p496_route_observe(b.0).is_some_and(|r| r.2) {
            bank_hits += 1;
        }
    }
    (primordial, bank_hits)
}

#[cfg(not(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-global",
    feature = "fastbin",
    not(feature = "hardened"),
    not(rp2_mimalloc)
)))]
pub fn primordial_of(_blocks: &[super::Block]) -> (u64, u64) {
    unreachable!("gated by PATHS_AVAILABLE")
}

/// Process-wide slow-path counters for the paths row:
/// `(refill_events, ingress_keep_passes, large_slot_inspections)`. The last
/// counts slots probed by the bounded Large drain that runs before a segment
/// refill (`AllocCore::dbg_large_sidecar_slot_inspections`). The refill figure is
/// `AllocCore::dbg_s1_refill_events` — a documented bump REFILL EVENT count,
/// not a count of all tier-1 misses; the keep figure is this heap's
/// `ingress_keep` pass count. Callers take the delta across the alloc+free
/// window only (first read after the `vec` phase, last read after the `free`
/// phase — as late as possible while still inside the worker).
#[cfg(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-global",
    feature = "fastbin",
    not(feature = "hardened"),
    not(rp2_mimalloc)
))]
pub fn counters() -> (u64, u64, u64) {
    let refills = sefer_alloc::AllocCore::dbg_s1_refill_events();
    let keeps = super::GLOBAL
        .dbg_current_ingress_keep_passes()
        .expect("bound owner heap");
    let inspections = sefer_alloc::AllocCore::dbg_large_sidecar_slot_inspections();
    (refills, keeps, inspections)
}

#[cfg(not(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-global",
    feature = "fastbin",
    not(feature = "hardened"),
    not(rp2_mimalloc)
)))]
pub fn counters() -> (u64, u64, u64) {
    unreachable!("gated by PATHS_AVAILABLE")
}
