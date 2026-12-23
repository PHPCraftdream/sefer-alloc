//! [`HeapCore`] — the thin heap value that lives inside a registry slot.
//!
//! This is the type the raw-pointer TLS binding caches as `*mut HeapCore`.
//! Its segment substrate (`AllocCore`) owns segments and performs per-segment
//! `BinTable` operations; foreign frees publish to route sidecars.
//!
//! Foreign frees resolve through the process route directory and pinned
//! sidecars. `HeapLease::drop` releases the registry slot for reuse.
//!
//! ## M5-clean bootstrap invariant
//!
//! Construction reserves metadata through OS seams, never `std::alloc`.
//! Descriptor and Small sidecar capacity are established before issue, so
//! terminal publication never allocates metadata on the free path.
//!
//! ## `HeapCore` — the sole allocator face
//!
//! `HeapCore` is the slot-resident value the registry stores and the raw-
//! pointer TLS caches. The malloc face (`SeferAlloc`) routes through `HeapCore`
//! via the registry. (An earlier `Heap`/`with_heap` public face existed in
//! 0.3.0–0.3.x as a thin `AllocCore` wrapper without the magazine; it was
//! removed in 0.3.x — never used by the production fast path, ~9–12x slower
//! than mimalloc per `docs/HEAP_BENCH.md`. `HeapCore` is the magazine-backed
//! successor that supersedes it entirely.)

use crate::alloc_core::AllocCore;
#[cfg(all(
    feature = "alloc-xthread",
    feature = "alloc-decommit",
    not(all(feature = "small-lane-batch", not(feature = "hardened")))
))]
use sefer_segment::segment_route::route_pin_cache::publish_configured_slots;

// TEST-ONLY (0.3.0, task C1 → 0.4.x task #133): magazine (tcache) HIT
// counter. Originally a single process-wide `static AtomicU64`, bumped by
// EVERY thread's alloc fast path — a contended `lock xadd` on an otherwise
// fully per-thread hot path (the "churn hot path": pop from the magazine).
// Under MT this counter's cache line ping-pongs across cores on every
// magazine hit, adding cross-core traffic to a path that is architecturally
// per-thread (each `HeapCore` lives on one thread's registry slot — see the
// module doc). Perf regression #133.
//
// Fix: the counter is now a PER-HEAP field (`HeapCore::tcache_hits`, see
// below), incremented by its own owning thread only. Two threads' counters
// never share a cache line (each lives inside its own slot in the
// `'static` registry array), so the increment is a plain (uncontended)
// atomic RMW on ST and has NO cross-core traffic on MT — the contention is
// eliminated, not just made cheaper.
//
// It stays an `AtomicU64` (not a plain `u64`) because the process-global
// VIEW (`tcache_hits()` below, and `SeferAlloc::stats().tcache_hits`) reads
// EVERY live heap's counter from whatever thread calls `stats()` — a
// different thread than the owner in general. A plain `u64` written by one
// thread and read by another without synchronisation is a data race (UB,
// caught by TSan); `Relaxed` on both sides keeps this sound (no ordering
// requirement on a diagnostic counter — see the crate's existing
// `DBG_LARGE_XTHREAD_RECLAIMED` for the same relaxed-diagnostic pattern)
// while remaining `#![forbid(unsafe_code)]`-clean (no seam module needed —
// `AtomicU64` is safe-Rust top to bottom).
//
// TASK W3 (0.3.0) — the counter STORAGE moved out of `HeapCore` and into the
// owning `HeapSlot` (`HeapSlot::tcache_hits`), closing a formal aliasing gap.
// The old design put the `AtomicU64` INSIDE `HeapCore`; the process-wide
// aggregator (`tcache_hits_total`) then materialised a shared `&HeapCore`
// (`(*heap_ptr).tcache_hits()`) over a struct the OWNING thread concurrently
// holds a protected `&mut` into (the `alloc(&mut self, …)` protector) — a
// foreign-read of a protected `Unique`, UB under Stacked Borrows. Storing the
// counter in the `HeapSlot` (which is `Sync`, designed to be shared, and
// already read by the aggregator via `&HeapSlot` for `initialised`) lets the
// aggregator read it WITHOUT any `&HeapCore`. The owner reaches its slot's
// counter through the stable `*const AtomicU64` in the field below, planted by
// `HeapRegistry::claim_lease` right after the slot is bound. See
// `HeapSlot::tcache_hits`.
#[cfg(all(feature = "alloc-global", feature = "fastbin"))]
#[doc(hidden)]
pub(crate) type TcacheHitCounter = ::core::sync::atomic::AtomicU64;

/// The thin, slot-resident heap value.
///
/// Lives inside a `HeapSlot`'s `UnsafeCell` and
/// is handed out to a thread via
/// `HeapRegistry::claim_lease` as a
/// `HeapLease`. Single-writer invariant (the owning thread is the only
/// mutator of its heap's bins) makes the `UnsafeCell` sound.
///
/// ## Field-addition checklist (R6-T52 / R6-MS-5)
///
/// `HeapSlot: Sync` (`heap_registry/heap_slot.rs`) hands `&mut HeapCore` across threads
/// (`HeapLease`, `MaintenanceLease`); that proof rests on `HeapCore` being
/// semantically `Send`. The compile-time audit there destructures `&HeapCore`
/// with no `..`, so adding a field fails E0027 until this checklist is
/// followed:
/// 1. a non-raw-pointer field: add it to the audit's destructuring pattern
///    (under the field's exact `#[cfg]`) and an `assert_send(<binding>);`
///    line;
/// 2. a raw-pointer / `!Send`-typed field: bind it to `_` in the pattern
///    and add it to the audit's exclusion list with the reason it carries
///    no thread-affine resource (today: `core: AllocCore`,
///    `tcache: Tcache`, `depot: Option<&'static mut Depot>`);
/// 3. re-check the stack-pressure pin below.
pub struct HeapCore {
    /// The owning slot's index in the registry. Used by `HeapLease`'s `Drop` implementation to release the
    /// slot back to the registry (12.3 stamps this into segment
    /// headers as the ownership key).
    /// Registry claims set the slot id before exposing the `HeapCore`.
    /// `u32::MAX` is the pre-bind sentinel; the process-global fallback uses
    /// `OWNER_ID_FALLBACK` (0x7FFF_FFFE, `alloc_core::segment_header`).
    ///
    /// Invariant: registry slot ids fit the 31-bit owner-id field. The
    /// pre-bind sentinel is replaced before any heap is exposed and must never
    /// be passed to `pack_owner`.
    pub(crate) id: u32,
    /// The segment substrate this heap owns. Owns the primordial + any
    /// additionally-reserved small/large segments. Phase 12.1: free-list
    /// state lives in each segment's `BinTable`, so this is the heap's entire
    /// small-allocation engine.
    pub(crate) core: AllocCore,
    /// Owner-only numeric background position; never retains a route or root.
    #[cfg(all(feature = "alloc-global", feature = "alloc-xthread"))]
    pub(crate) background_cursor: (usize, usize),
    /// Owner-only next active Large slot for bounded Small refill ingress.
    #[cfg(all(
        feature = "alloc-global",
        feature = "alloc-xthread",
        feature = "fastbin"
    ))]
    pub(crate) large_hot_cursor: usize,

    /// Per-thread, per-class magazine cache (Phase P2 — fastbin).
    /// Gated on `alloc-global + fastbin`. Owner-private (single-writer):
    /// only the owning thread touches it. See `registry::heap_core::state::tcache`.
    ///
    /// ## D1 invariant (Phase 5/P5)
    ///
    /// A magazine-resident block COUNTS AS LIVE for the purposes of
    /// `live_count` / decommit. The invariant chain:
    ///   - refill_class pulls via alloc_small → inc_live per block.
    ///   - magazine push/pop do NOT touch live_count.
    ///   - magazine flush calls dealloc_small → dec_live → maybe_decommit.
    ///
    /// So `live_count` = blocks carved AND not on a BinTable free list
    /// = (blocks handed out to user) + (blocks in our magazine). Decommit
    /// fires only when a segment's blocks are ALL on the BinTable free
    /// list (none handed out, none in magazine).
    #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
    pub(crate) tcache: crate::registry::heap_core::state::tcache::Tcache,
    /// Bound slot-lifetime cold depot; `None` for standalone heaps.
    #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
    pub(crate) depot: Option<&'static mut crate::registry::heap_core::state::depot::Depot>,
    /// G1-K7: resolved depot-overflow budget in bytes (parked blocks above the
    /// depot floor), fixed at heap creation; `0` = no overflow.
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        feature = "alloc-decommit"
    ))]
    pub(crate) depot_budget: u32,

    /// TEST/DIAGNOSTIC-ONLY (task C1 → #133 → W3): stable handle to THIS
    /// heap's magazine HIT counter, which now lives in the owning slot's
    /// remote counters
    /// (`HeapSlotRemote::tcache_hits`,
    /// a `Sync`, process-`'static` slot region) rather than inline in this `HeapCore`.
    /// See the module-level comment above `TcacheHitCounter` for the full
    /// aliasing-gap rationale (task W3: an aggregator materialising a shared
    /// `&HeapCore` over a struct another thread holds a protected `&mut` into
    /// is UB under Stacked Borrows).
    ///
    /// Planted by `HeapRegistry::claim_lease`
    /// immediately after the slot is bound (`bind_counters`): it points at the
    /// slot's `AtomicU64`. Because the slot lives in the `'static` registry
    /// array, this pointer is sound for the slot's (process) lifetime and is
    /// never re-pointed. `null` only in the transient window before the first
    /// bind (never observed on any alloc path — `alloc` runs only after
    /// `claim_lease` planted it); the increment/read helpers treat `null` as "no
    /// counter" defensively.
    ///
    /// The increment (owner-only, single writer) and the cross-thread
    /// aggregate read both go through the SAME slot `AtomicU64` (Relaxed),
    /// so `HeapCore::tcache_hits()` and `tcache_hits_total()` agree.
    ///
    /// Stored as a SAFE `Option<&'static _>` (not a raw pointer): this module
    /// is `#![deny(unsafe_code)]` with no local `allow`, so a raw-pointer
    /// deref would be a hard error. The `&'static` is minted by
    /// `HeapRegistry::claim_lease` (which lives in the unsafe-permitted registry
    /// seam) from the slot's counter and planted here — a shared reference to
    /// a process-`'static` atomic, entirely sound to hold and read/write from
    /// the owning thread. `None` only in the transient pre-bind window (never
    /// observed on an alloc path).
    #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
    pub(crate) tcache_hits: Option<&'static TcacheHitCounter>,
}

// R34-18 (task #537, F-6 [low]) — compile-time stack-pressure budget pin.
//
// `HeapCore` is constructed BY VALUE on the stack of the frame that triggers a
// thread's FIRST allocation: `HeapRegistry::claim_lease` does
// `HeapCore::new(idx) → heap_ptr.cast::<HeapCore>().write(hc)`
// (`heap_registry/claim.rs`, all claim routes), and the
// process-global fallback constructs it the same way inside a
// `MaybeUninit<HeapCore>` (`crates/core/sefer-registry/src/fallback.rs`).
// Rust does NOT guarantee
// return-value/move elision: on a debug build, or any toolchain/backend that
// materialises the temporary, `HeapCore::new(..)` can place one multi-KiB copy
// on that first-allocation frame — frequently very early in a thread's life,
// or inside another thread-local's initialiser. Threads with small stacks
// (embedded-class 16–64 KiB, or a constrained thread pool) are a realistic
// deployment, so a single such temporary must not approach the stack limit.
//
// **Budget = 9472 (9.25 KiB; 9216 until #229, see the note below), unconditional across EVERY feature composition.**
//
// Correction (task #572/H2's own follow-up wave — an independent readonly
// review, `docs/reviews/2026-08-05-wave3-h1h8-remediation-readonly-review.md`
// finding F1, caught this): the ORIGINAL R34-18/#537 pin used a fixed 8192 B
// budget plus a `#[cfg(not(any(experimental, pinning, bench-internals,
// batch-api)))]` exclusion (added by #571/H1) to dodge `--all-features`'s
// 8840 B size. That exclusion's premise — "8192 covers every SHIPPING
// composition" — was false: `medium-classes` is a genuine shipping opt-in
// (four dedicated CI rows, not experimental/test-only) and reaches 8408 B
// under plain `production medium-classes`, still over the 8192 budget and
// NOT covered by the exclusion list, so two live `ci.yml` commands were
// silently red. Enumerating "which features are experimental" by name is
// inherently fragile — the fix missed exactly one shipping feature and broke
// CI. Fixed structurally instead: raised the budget to cover the measured
// maximum of every composition this crate can currently build
// (`--all-features`, the union of every feature this crate has, 8840 B,
// confirmed the largest of every composition tried: plain `production`=7576
// B, `production medium-classes`=8408 B, `production medium-classes
// numa-aware`=8416 B, `production medium-classes-wide numa-aware`=8832 B,
// `--all-features`=8840 B) plus real headroom, and REMOVED the exclusion
// `#[cfg]` entirely — the assert below is now unconditional. Precision note
// (F6 of `docs/reviews/2026-08-05-hs-new-waves-release-readonly-review.md`):
// "`--all-features` is the largest possible `HeapCore`" holds for the
// CURRENT `HeapCore` field layout, whose per-feature fields are all added
// via purely ADDITIVE `#[cfg(feature = "...")]` (never `cfg(not(...))`,
// never a mutually-exclusive representation) — see the field list above —
// measured on the current target/toolchain; it is not a standing theorem
// about every possible future field layout, target, or toolchain. The
// UNCONDITIONAL assert below is what actually enforces the budget across
// ANY future change: if a future field addition (additive or not) or a
// different target/ABI ever pushes any composition past 9216 B, the build
// fails honestly rather than silently exceeding an un-checked assumption.
// The runtime test in `tests/r34_18_heap_core_stack_pressure_pin.rs` mirrors
// this: its own upper-bound assertion is likewise unconditional now.
//
// 9216 → 8840 (the measured `--all-features` maximum) leaves 376 B headroom
// (~4%): enough for minor field growth without immediately retripping the
// build, tight enough that material bloat (a new array/sub-struct, or
// `Tcache` growing another magazine class) still fails the build and forces
// a deliberate budget-bump decision recording the new stack-pressure
// implication. 9 KiB is still a bit over half of a 16 KiB embedded stack —
// the "one HeapCore temporary is tolerable, two back-to-back are not"
// boundary this pin exists to guard, now honestly measured against the
// crate's real maximum size rather than an enumerated subset of it.
//
// #229 (2026-11-30): budget raised 9216 -> 9472 B (+256 B) for the free path's
// tier-1 `own_cache`, 16 -> 32 entries (`docs/perf/P239_G1_OWNCACHE_SIZE_LINUX.md`).
// `--all-features` is then 9464 B (8 B of headroom, as before), plain `production`
// 7832 B. The registry claim builds the heap in place (task #239), so its
// whole-struct copy and the stack temporary it read from are gone in a release
// build (`docs/perf/P250_HEAPCORE_IN_PLACE.md`); a by-value temporary remains
// where the compiler does not elide it (debug builds, the process-global
// fallback).
//
// This is the ONLY unbounded-growth stack-pressure surface in the tree (F-6
// audit): there is no unbounded/data-dependent recursion, no recursive drop
// glue, and no other stack buffer larger than `emptied_bases: [*mut u8; 64]`
// (512 B, cold path) — so this single pin guards the entire category. (R1-04:
// this claim was briefly false — `AllocCore::drop`'s segment-release walk
// used a `[(*mut u8, usize); MAX_SEGMENTS]` stack array, 65 536 B, which
// overflowed a 64 KiB-stack thread on a plain `AllocCore::new()` + `drop`.
// Fixed by freeing each non-primordial segment inline during the walk instead
// of buffering reservations first — see `Drop for AllocCore` in
// `src/alloc_core/alloc_core/lifecycle.rs`.)
// `dense-large-huge`: plus the gate's inline state.
const DENSE_GATE_BYTES: usize = if cfg!(feature = "dense-large-huge") {
    64
} else {
    0
};
#[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
const _: () = assert!(size_of::<HeapCore>() <= 9472 + DENSE_GATE_BYTES);
// `small-lane-batch`: the budget above plus exactly the magazine's growth over
// its 16-slot form (136 B per class): 26952 B under `production`, 32672 B with
// every feature but `hardened`. Never build one on the stack here: see
// `init_in_place`.
#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
const _: () = assert!(
    size_of::<HeapCore>()
        <= 9472
            + DENSE_GATE_BYTES
            + crate::alloc_core::size_classes::SMALL_CLASS_COUNT
                * (size_of::<crate::registry::heap_core::state::tcache::PerClass>() - 136)
);

/// Field offsets, then the size, for `tests/large_region_layout_pin.rs`.
#[cfg(all(
    feature = "internals",
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "alloc-decommit",
    feature = "fastbin"
))]
impl HeapCore {
    #[doc(hidden)]
    pub const DBG_LAYOUT: [usize; 9] = [
        core::mem::offset_of!(HeapCore, core),
        core::mem::offset_of!(HeapCore, background_cursor),
        core::mem::offset_of!(HeapCore, large_hot_cursor),
        core::mem::offset_of!(HeapCore, tcache),
        core::mem::offset_of!(HeapCore, depot),
        core::mem::offset_of!(HeapCore, depot_budget),
        core::mem::offset_of!(HeapCore, tcache_hits),
        core::mem::offset_of!(HeapCore, id),
        size_of::<HeapCore>(),
    ];
}

impl HeapCore {
    /// Construct a fresh heap value bound to slot `id`. Bootstraps the
    /// segment substrate via `AllocCore::new_with_owner(id, choice)` (which
    /// goes through the OS aperture — `mmap`/`VirtualAlloc` — and never
    /// `std::alloc`, upholding M5). `choice` is the mandatory cached-payload
    /// decommit policy passed through to the substrate. Returns `None` only
    /// on primordial OOM (the OS refused the reservation).
    ///
    /// Construction uses the OS aperture only. Terminal route and sidecar
    /// storage are established before any allocation is issued.
    ///
    /// Called lazily by `HeapRegistry::claim_lease`
    /// when it transitions a slot `FREE → LIVE` and needs to materialise the
    /// heap value in the slot's `UnsafeCell`.
    #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
    #[must_use]
    #[allow(unsafe_code)] // P2.2: scoped to this method; restricted constructor's caller-lease contract below.
    pub(crate) fn new(id: u32, choice: crate::alloc_core::CachedPayloadDecommit) -> Option<Self> {
        // SAFETY: `id` names a lease-held registry slot (won exclusively via
        // the FREE→LIVE CAS in `HeapRegistry::claim_impl`) or the non-slot
        // `OWNER_ID_FALLBACK` sentinel; the core is installed in that same
        // slot/static before any allocation is issued, per
        // `AllocCore::new_with_owner`'s contract.
        let core = unsafe { AllocCore::new_with_owner(id, choice) }?;
        Some(Self {
            id,
            core,
            #[cfg(all(feature = "alloc-global", feature = "alloc-xthread"))]
            background_cursor: (0, 0),
            #[cfg(all(
                feature = "alloc-global",
                feature = "alloc-xthread",
                feature = "fastbin"
            ))]
            large_hot_cursor: 0,
            #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
            tcache: crate::registry::heap_core::state::tcache::Tcache::new(),
            #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
            depot: None,
            #[cfg(all(
                feature = "alloc-global",
                feature = "fastbin",
                feature = "alloc-decommit"
            ))]
            depot_budget: crate::alloc_core::LargeCacheConfig::new(
                crate::alloc_core::CachedPayloadDecommit::Keep,
            )
            .resolved_depot_budget_bytes() as u32,
            // W3: the counter now lives in the owning HeapSlot; this handle
            // is planted by `HeapRegistry::claim_lease` (via `bind_tcache_hits`)
            // right after the slot binds. `None` until then (never observed on
            // any alloc path — alloc runs only after claim_lease planted it).
            #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
            tcache_hits: None,
        })
    }

    /// In-place twin of [`new`](Self::new): writes the heap into `dst` instead of returning it by
    /// value, so `HeapRegistry::claim_impl` does not move the whole multi-KiB `HeapCore` into the
    /// registry slot (one `memcpy` per first claim whose cost swings with the struct's size and
    /// alignment). Returns `false`, with nothing written, on primordial OOM. The struct literal is
    /// exhaustive like `new`'s, so a field added to one and not the other does not compile.
    #[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
    #[must_use]
    #[allow(unsafe_code)] // P2.2: scoped to this method; same caller-lease contract as `new`.
    pub(crate) fn init_in(
        id: u32,
        dst: &mut core::mem::MaybeUninit<Self>,
        choice: crate::alloc_core::CachedPayloadDecommit,
    ) -> bool {
        // SAFETY: same owner-id protocol as [`new`](Self::new): `id` names a lease-held registry
        // slot (won exclusively via the FREE→LIVE CAS in `HeapRegistry::claim_impl`) or the
        // non-slot `OWNER_ID_FALLBACK` sentinel; the core is installed in that same slot before
        // any allocation is issued, per `AllocCore::new_with_owner`'s contract; `choice` is
        // passed through to the substrate.
        let Some(core) = (unsafe { AllocCore::new_with_owner(id, choice) }) else {
            return false;
        };
        dst.write(Self {
            id,
            core,
            #[cfg(all(feature = "alloc-global", feature = "alloc-xthread"))]
            background_cursor: (0, 0),
            #[cfg(all(
                feature = "alloc-global",
                feature = "alloc-xthread",
                feature = "fastbin"
            ))]
            large_hot_cursor: 0,
            #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
            tcache: crate::registry::heap_core::state::tcache::Tcache::new(),
            #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
            depot: None,
            #[cfg(all(
                feature = "alloc-global",
                feature = "fastbin",
                feature = "alloc-decommit"
            ))]
            depot_budget: crate::alloc_core::LargeCacheConfig::new(
                crate::alloc_core::CachedPayloadDecommit::Keep,
            )
            .resolved_depot_budget_bytes() as u32,
            // W3: the counter now lives in the owning HeapSlot; this handle
            // is planted by `HeapRegistry::claim_lease` (via `bind_tcache_hits`)
            // right after the slot binds. `None` until then (never observed on
            // any alloc path — alloc runs only after claim_lease planted it).
            #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
            tcache_hits: None,
        });
        true
    }

    /// Construct a fresh heap value bound to slot `id`, using `config` to
    /// tune the large-segment free-cache. Only present under `alloc-decommit`.
    ///
    /// Identical to [`new`](Self::new) except it calls
    /// `AllocCore::new_with_config` so per-thread large-cache behaviour
    /// matches the compile-time `SeferAlloc::with_config(...)` choice.
    #[cfg(all(
        feature = "alloc-decommit",
        not(all(feature = "small-lane-batch", not(feature = "hardened")))
    ))]
    #[must_use]
    pub(crate) fn new_with_config(
        id: u32,
        config: crate::alloc_core::LargeCacheConfig,
    ) -> Option<Self> {
        // The route pin cache is per thread and its producer threads often
        // never bind a heap (foreign frees do not), so its slot count is a
        // process-wide setting: the first config materialised wins and a
        // different later value is ignored.
        #[cfg(feature = "alloc-xthread")]
        let _ = publish_configured_slots(config.resolved_route_pin_cache_slots());
        // SAFETY: same owner-id protocol as [`Self::new`]: `id` names a
        // lease-held slot (exclusive CAS in `claim_lease_with_config` →
        // `claim_impl`) or the non-slot `OWNER_ID_FALLBACK` sentinel; the
        // core is installed in that same slot/static before any allocation
        // is issued, per `new_with_config_for_owner`'s `# Safety` contract.
        #[allow(unsafe_code)] // P2.2: scoped to this unsafe block; contract above.
        let core = unsafe { AllocCore::new_with_config_for_owner(config, id) }?;
        Some(Self {
            id,
            core,
            #[cfg(all(feature = "alloc-global", feature = "alloc-xthread"))]
            background_cursor: (0, 0),
            #[cfg(all(
                feature = "alloc-global",
                feature = "alloc-xthread",
                feature = "fastbin"
            ))]
            large_hot_cursor: 0,
            #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
            tcache: crate::registry::heap_core::state::tcache::Tcache::new(),
            #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
            depot: None,
            #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
            depot_budget: config.resolved_depot_budget_bytes() as u32,
            // W3: the counter now lives in the owning HeapSlot; this handle
            // is planted by `HeapRegistry::claim_lease` (via `bind_tcache_hits`)
            // right after the slot binds. `None` until then (never observed on
            // any alloc path — alloc runs only after claim_lease planted it).
            #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
            tcache_hits: None,
        })
    }

    /// In-place twin of [`new_with_config`](Self::new_with_config); see [`init_in`](Self::init_in).
    #[cfg(all(
        feature = "alloc-decommit",
        not(all(feature = "small-lane-batch", not(feature = "hardened")))
    ))]
    #[must_use]
    pub(crate) fn init_in_with_config(
        id: u32,
        dst: &mut core::mem::MaybeUninit<Self>,
        config: crate::alloc_core::LargeCacheConfig,
    ) -> bool {
        // The route pin cache is per thread and its producer threads often
        // never bind a heap (foreign frees do not), so its slot count is a
        // process-wide setting: the first config materialised wins and a
        // different later value is ignored.
        #[cfg(feature = "alloc-xthread")]
        let _ = publish_configured_slots(config.resolved_route_pin_cache_slots());
        // SAFETY: same owner-id protocol as [`new_with_config`](Self::new_with_config).
        #[allow(unsafe_code)] // P2.2: scoped to this unsafe block; contract above.
        let Some(core) = (unsafe { AllocCore::new_with_config_for_owner(config, id) }) else {
            return false;
        };
        dst.write(Self {
            id,
            core,
            #[cfg(all(feature = "alloc-global", feature = "alloc-xthread"))]
            background_cursor: (0, 0),
            #[cfg(all(
                feature = "alloc-global",
                feature = "alloc-xthread",
                feature = "fastbin"
            ))]
            large_hot_cursor: 0,
            #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
            tcache: crate::registry::heap_core::state::tcache::Tcache::new(),
            #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
            depot: None,
            #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
            depot_budget: config.resolved_depot_budget_bytes() as u32,
            // W3: the counter now lives in the owning HeapSlot; this handle
            // is planted by `HeapRegistry::claim_lease` (via `bind_tcache_hits`)
            // right after the slot binds. `None` until then (never observed on
            // any alloc path — alloc runs only after claim_lease planted it).
            #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
            tcache_hits: None,
        });
        true
    }

    /// The slot index this heap is bound to. The current lease-release caller
    /// reads it before releasing the slot.
    #[cfg(feature = "internals")]
    #[must_use]
    pub const fn id(&self) -> u32 {
        self.id
    }

    /// Iterate over the segment bases this heap owns (read-only). Delegates to
    /// the substrate's segment-table iterator.
    ///
    /// R6-T38: `internals`-gated. Without `internals`, `AllocCore::segment_bases`
    /// is `pub(crate)` there, so external probes fail with E0624 (privacy)
    /// when naming `AllocCore`'s method, not E0599 (no method).
    ///
    /// R2-01 (task #2003): `+ '_` threads the same lifetime bind through
    /// this re-export — see `AllocCore::segment_bases`'s doc comment for the
    /// full UAF rationale this closes.
    // R6-T16: its readers are the bench-internals/internals diag paths only.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    pub fn segment_bases(&self) -> impl Iterator<Item = *mut u8> + '_ {
        self.core.segment_bases()
    }

    /// Compare this heap's live (resolved) cache/pool policy against a
    /// requested config. Forwards to `AllocCore::live_config_matches`.
    /// Used by `HeapRegistry::claim_lease_with_config` (N2) to detect a config
    /// mismatch on a recycled, already-materialised slot.
    #[cfg(feature = "alloc-decommit")]
    pub(crate) fn live_config_matches(
        &self,
        requested: &crate::alloc_core::LargeCacheConfig,
    ) -> bool {
        #[cfg(all(feature = "alloc-global", feature = "fastbin"))]
        if self.depot_budget as usize != requested.resolved_depot_budget_bytes() {
            return false;
        }
        self.core.live_config_matches(requested)
    }

    /// R11-5: invalidate the cached `current_node()` value on this heap's
    /// `AllocCore`. Called by `HeapRegistry::claim_lease` /
    /// `claim_lease_with_config` immediately before handing the freshly-claimed
    /// `HeapLease` to the caller, so a recycled slot's next
    /// `current_node_cached()` call re-queries the OS instead of returning
    /// the previous owner's stale value. See `docs/PHASE_NUMA_DESIGN.md`
    /// §4.1 for the design note and the slot-recycle soundness argument.
    ///
    /// Gate: only present under `numa-aware` (no cache exists without it).
    #[cfg(feature = "numa-aware")]
    pub(crate) fn invalidate_numa_node_cache(&mut self) {
        self.core.invalidate_numa_node_cache();
    }

    /// B4 §11: clear every per-class discovery cursor of this heap. Called by
    /// the registry claim path so a (re-)claimed slot never hands the
    /// previous owner's cursor hints to the new owner — same sole-writer
    /// shape as `invalidate_numa_node_cache`, but required in every feature
    /// set (the cursor exists unconditionally).
    pub(crate) fn invalidate_class_cursors(&mut self) {
        self.core.invalidate_all_class_cursors();
    }

    /// R11-5 test-only: read this heap's cached NUMA-node value without
    /// populating it. Delegates to
    /// `AllocCore::dbg_cached_numa_node`.
    /// The `tests/numa_cache_invalidation.rs` slot-recycle regression uses
    /// this to assert the newly-claimed slot's cached value reflects the
    /// NEW mock node, not the stale one from before recycling — the exact
    /// bug `invalidate_numa_node_cache` exists to prevent.
    ///
    /// `#[doc(hidden)] pub` per the established test-only-export pattern
    /// (CLAUDE.md "File and module structure" sanctioned exception 1).
    ///
    /// H2 (task #572): additionally gated `internals` — the delegated
    /// `AllocCore::dbg_cached_numa_node` moved behind `internals`
    /// (`alloc_core.rs`'s module doc).
    #[cfg(all(feature = "numa-aware", feature = "internals"))]
    #[doc(hidden)]
    pub fn dbg_cached_numa_node(&self) -> Option<u32> {
        self.core.dbg_cached_numa_node()
    }

    /// B4 §11 test-only: read this heap's discovery-cursor slot for
    /// `class_idx` (`None` = none recorded). Delegates to
    /// `AllocCore::dbg_class_cursor_slot`.
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    #[doc(hidden)]
    pub fn dbg_class_cursor_slot(&self, class_idx: usize) -> Option<usize> {
        self.core.dbg_class_cursor_slot(class_idx)
    }

    /// R11-5 test-only: deterministically populate the cache by directly
    /// invoking `AllocCore::current_node_cached`. The
    /// `tests/numa_cache_invalidation.rs` slot-recycle regression uses
    /// this so its assertions do NOT depend on incidental free-list state
    /// left on a recycled slot by an earlier test (a leftover free block
    /// for the requested class makes `pop_free` succeed, skipping
    /// `find_segment_with_free` — and thus skipping the cache populate —
    /// making the test flaky across test-orderings). The hook lets the
    /// test exercise the cached accessor's populate path directly while
    /// ALSO doing real allocs (see the test) for end-to-end coverage.
    ///
    /// `#[doc(hidden)] pub` per the established test-only-export pattern.
    #[cfg(all(feature = "numa-aware", feature = "internals"))]
    #[doc(hidden)]
    pub fn dbg_populate_numa_cache_for_test(&mut self) {
        let _ = self.core.current_node_cached();
    }
}
