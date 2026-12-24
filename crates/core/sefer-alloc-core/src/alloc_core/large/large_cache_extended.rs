//! R13-7 (task #277, EXPERIMENTAL `large-cache-extended`):
//! [`LargeCacheExtension`](crate::alloc_core::large::large_cache_extended::LargeCacheExtension) — a lazily-materialised sidecar that widens
//! `AllocCore`'s large-segment free-cache from the fixed 8 base slots
//! (`LARGE_CACHE_SLOTS`, `alloc_core.rs`) to `8 + LARGE_CACHE_EXTENDED_SLOTS`
//! (8 + 32 = 40 total).
//!
//! ## Why this exists
//!
//! `docs/perf/R13_6_EXACT_SPAN_RESERVED_CAPACITY_PRODUCTION_GATE.md` §4
//! measured that under `exact-span-large` (R12-3), distinct Large request
//! sizes stop aliasing onto the same rounded-to-`SEGMENT` `usable` value —
//! each distinct size now occupies its OWN cache slot instead of sharing one.
//! A working set of 16+ distinct Large sizes can exhaust the fixed 8 slots,
//! forcing every eviction-then-refill cycle back onto the OS round-trip
//! (µs-level) that the cache exists to avoid. This sidecar gives such
//! workloads headroom to keep more DISTINCT sizes resident, while the
//! byte-budget (`large_cache_budget_bytes`) remains the PRIMARY control on
//! total cached RSS — the extension only relaxes the SLOT-COUNT ceiling, not
//! the byte ceiling: a small budget still bounds the cache tightly regardless
//! of how many slots exist.
//!
//! ## Design choice: lazy sidecar, not size-bucketed
//!
//! Two designs were on the table (see task brief): (a) a lazily-materialised
//! flat extension array, (b) a size-bucketed cache (distinct slot ranges per
//! size band). (a) was chosen because:
//!
//! - It reuses the EXACT matching/eviction algorithms already proven correct
//!   for the base 8 slots (best-fit scan by `usable_size` within
//!   `LARGE_CACHE_SIZE_FACTOR`, FIFO-oldest-`seq` eviction) — a size-bucketed
//!   design would need bucket-boundary policy (how many buckets, what
//!   ranges, what happens at a boundary-straddling best-fit query) that adds
//!   real design surface for a benefit ((b)'s only edge over (a) is avoiding
//!   an O(slots) linear scan) that does not matter here: every touch site is
//!   already the COLD large-alloc/dealloc slow path, never the hot small-object
//!   path, so O(40) vs O(a-few-buckets) is noise (see `LARGE_CACHE_SLOTS`'s
//!   own doc: the existing O(LARGE_CACHE_SLOTS) scan is "cheap" at 8 and stays
//!   cheap at 40 for the same reason).
//! - It uses the owner-only lazy sidecar pattern shared with
//!   `SegmentDirectory`: reserve only when needed, construct a typed value,
//!   and retain an `AccountedSidecar` token for release with the owner.
//!
//! ## Owner-only — plain `*mut`, NOT `OncePtrCell`
//!
//! Like `SegmentDirectory`, the large-cache extension is owner-only.
//! Foreign-free ingress uses independent pinned route storage. The cache is
//! touched ONLY by this `AllocCore`'s owning thread (`alloc_large`/`dealloc`/
//! `reclaim_large_segment` all run on the single owning thread). `AllocCore`
//! is deliberately NEITHER `Send` NOR `Sync` (see the "NOTE: `AllocCore` is
//! intentionally NOT `Send` (nor `Sync`)" comment above its `Drop` impl in
//! `alloc_core.rs`) — the safety of a plain, non-atomic `*mut
//! LargeCacheExtension` here does not come from a `Send`/`Sync` marker at
//! all, it comes from the stronger owner-only single-thread discipline:
//! at any given instant an `AllocCore` value has AT MOST ONE live owning
//! thread accessing it (oxx R2-07 — corrected from an earlier, stronger
//! "never crosses a thread boundary" claim: in `production` an `AllocCore`
//! embedded in a registry `HeapSlot`'s `HeapCore` DOES change owning thread
//! across lease handoffs. What rules out a concurrent producer
//! is the ordered hand-off between those owners, not an absence of movement:
//! `HeapLease::drop`'s LIVE→FREE CAS is Release (publishing every write the outgoing
//! owner made), `HeapRegistry::claim_lease`'s FREE→LIVE CAS is AcqRel (observing that publish
//! before the new owner touches anything), and the process-lifetime fallback
//! heap is instead guarded by `fallback::with_heap`'s spinlock
//! (`LockGuard::acquire`) — either way exactly one thread at a time may
//! dereference this pointer. A plain `*mut LargeCacheExtension`,
//! materialised lazily and dereferenced through the shared owner-only
//! `alloc_core::sidecar` primitive (R14-9, task #294; originally established
//! by `os::deref_directory_sidecar[_mut]`, generalised into `sidecar::deref[_mut]`
//! and reused by both), is the correct-weight primitive here — no atomics, no
//! CAS, no loom coverage needed for the publish step (there is no concurrent
//! publisher to race).
//!
//! ## Sizing
//!
//! `LARGE_CACHE_EXTENDED_SLOTS = 32` gives 8 (base, always resident) + 32
//! (lazy) = 40 total slots — inside the "32-64 entries" range the task brief
//! names, chosen at the low end: storage is
//! `LARGE_CACHE_EXTENDED_SLOTS * size_of::<Option<CachedLarge>>()` bytes,
//! rounded to whole pages and owned by `AccountedSidecar`. It is reserved
//! only once a workload's
//! working set of DISTINCT Large sizes genuinely exceeds 8 — a rare
//! configuration outside the exact-span-large-plus-wide-working-set scenario
//! this task targets. 32 extra slots comfortably covers the "16-32 distinct
//! Large sizes" judge workload from the task brief (up to 40 total) without
//! reserving for a much larger N speculatively; a future task can raise this
//! constant if a wider working set is demonstrated to need it (the same
//! "measure first" posture `LARGE_CACHE_SLOTS` itself documents: it grew
//! from 2 to 8 only after task D1 demonstrated the need).
//!
//! `large-cache-extended` is EXPERIMENTAL: opt-in, additive over
//! `alloc-decommit`, NOT part of `production`. With the feature OFF, this
//! module does not exist in the binary, `AllocCore`'s field list, `Drop`, and
//! every large-cache algorithm are BYTE-FOR-BYTE IDENTICAL to before this
//! task (behavioural counterpart verified in
//! `tests/large_cache_extended_off_no_overflow_capacity.rs`).

// Named `unsafe` seam: the SOLE documented reason to hold `unsafe` here is
// dereferencing a materialised sidecar pointer as `&'a
// LargeCacheExtension` / `&'a mut LargeCacheExtension` in
// `deref_large_cache_extension[_mut]` — sound because the pointer is only
// ever produced by `reserve_large_cache_extension` in this same module (via
// `sidecar::reserve_zeroed_with`, which typed-initialises it — see that function's own
// safety contract) and the owner-only single-writer discipline (`AllocCore`
// is neither `Send` nor `Sync`; see its own doc comment) rules out any
// concurrent aliasing writer/reader; the owner-tied lifetime bounds the
// reference by the owner that holds the `AccountedSidecar` token (R2-12: the
// span is released when that token drops, so a `'static` reference would be
// unsound). (R14-9, task #294: the typed-init
// `ptr::write` step itself now lives in `alloc_core::sidecar::reserve_zeroed_with`,
// shared with `os.rs`'s directory-sidecar reservation — this module no
// longer duplicates it.)
#![allow(unsafe_code)]

use crate::alloc_core::alloc_core::CachedLarge;

/// Number of additional slots held in the lazily-materialised extension
/// sidecar, on top of the `LARGE_CACHE_SLOTS` (8) base array. See the module
/// doc's "Sizing" section for the rationale.
///
/// J14: 248 under `large-cache-adaptive` (256 slots in total), whose policy
/// grows the cache to the program's own reuse working set.
pub(crate) const LARGE_CACHE_EXTENDED_SLOTS: usize = if cfg!(feature = "large-cache-adaptive") {
    248
} else {
    32
};

/// The lazily-materialised large-cache extension sidecar. See the module doc
/// for the full design. Owner-only, non-atomic storage.
pub(crate) struct LargeCacheExtension {
    /// `large-region`: the reservation that owns this sidecar; the token's
    /// place in the core holds the region handle.
    #[cfg(feature = "large-region")]
    token: Option<aligned_vmem::Reservation>,
    pub(in crate::alloc_core) slots: [Option<CachedLarge>; LARGE_CACHE_EXTENDED_SLOTS],
    /// J14: occupancy words 1.. of the combined bitmask (slots 64..); word 0
    /// stays in `AllocCore::large_cache_occupied`.
    pub(in crate::alloc_core) occ_hi: [u64; OCC_HI_WORDS],
    /// J14: extension slots currently addressable (`0..active`); 32 without
    /// `large-cache-adaptive`, 0 under it until the learned target opens
    /// more, at most `LARGE_CACHE_EXTENDED_SLOTS`.
    pub(in crate::alloc_core) active: usize,
    /// J14: the learned reuse habit of this heap.
    #[cfg(feature = "large-cache-adaptive")]
    pub(in crate::alloc_core) adapt: super::large_cache_adaptive::AdaptiveState,
}

/// J14: the pre-J14 extension size: addressable right after materialisation
/// without `large-cache-adaptive`, and always while the policy is switched off.
pub(crate) const EXTENDED_SLOTS_INITIAL: usize = 32;

/// J14: words of the combined occupancy bitmask held by the sidecar.
pub(crate) const OCC_HI_WORDS: usize = crate::alloc_core::alloc_core::LARGE_CACHE_OCC_WORDS - 1;

/// Reserve and construct a [`LargeCacheExtension`] sidecar via direct OS VM
/// reservation without allocating through the installed global allocator.
/// Returns
/// `Some((ptr, sidecar))` on success — `ptr` is valid until the caller drops
/// `sidecar`, the [`AccountedSidecar`](crate::alloc_core::sidecar::AccountedSidecar)
/// token that OWNS the span, which the caller (the owning `AllocCore`, via its
/// `large_cache_extension_vm` field) must store alongside the pointer so the
/// span is released with the core (R2-12; the span is NO longer "valid for the
/// process lifetime"). `ptr` is EXPLICITLY typed-initialised via
/// [`crate::alloc_core::sidecar::reserve_zeroed_with`] — the OS-zeroed reservation bytes
/// are never trusted as-is to already encode
/// an all-`None` `[Option<CachedLarge>; _]`; whether `Option`'s all-zero
/// bytes form a valid niche encoding for a given payload type is an
/// UNSPECIFIED, rustc-version- and layout-dependent detail of `repr(Rust)`,
/// not a language guarantee — see `CachedLarge`'s own layout in
/// `alloc_core.rs`, a bag of bare `*mut u8`/`usize`/`u64` fields with no
/// reserved niche the compiler is obligated to place there. `sidecar::reserve_zeroed_with`
/// writes a real, compiler-constructed `[None; LARGE_CACHE_EXTENDED_SLOTS]`
/// value into the reserved page(s) before the pointer is returned/published,
/// so every `deref_large_cache_extension[_mut]` call thereafter reads a value
/// the compiler itself produced as `None`, not a reinterpreted zero pattern),
/// or `None` on OOM (sidecar OOM is NOT allocator OOM — the extension
/// mechanism simply stays off for this heap and the cache is capped at the 8
/// base slots, exactly as if this feature did not exist).
///
/// Built in place, field by field: 248 slots and the learned habit take about
/// 16 KiB, too much for the stack of a thread that frees its ninth cached span.
#[must_use]
pub(crate) fn reserve_large_cache_extension() -> Option<(
    *mut LargeCacheExtension,
    crate::alloc_core::sidecar::AccountedSidecar,
)> {
    // SAFETY: `init_in_place` writes every field through raw pointers.
    unsafe {
        crate::alloc_core::sidecar::reserve_zeroed_with(
            crate::alloc_core::sidecar::SidecarKind::LargeCacheExtension,
            |e| init_in_place(e),
        )
    }
}

/// Write every field of the extension at `e`.
///
/// # Safety
///
/// `e` is aligned, exclusively owned and writable for one `LargeCacheExtension`.
unsafe fn init_in_place(e: *mut LargeCacheExtension) {
    use core::ptr::addr_of_mut;
    // A new field fails to compile here until it is written below.
    #[allow(dead_code)]
    fn every_field(e: LargeCacheExtension) {
        let LargeCacheExtension {
            #[cfg(feature = "large-region")]
                token: _,
            slots: _,
            occ_hi: _,
            active: _,
            #[cfg(feature = "large-cache-adaptive")]
                adapt: _,
        } = e;
    }
    // SAFETY: caller contract; each field is written once, none is read.
    unsafe {
        #[cfg(feature = "large-region")]
        addr_of_mut!((*e).token).write(None);
        let slots = addr_of_mut!((*e).slots).cast::<Option<CachedLarge>>();
        for i in 0..LARGE_CACHE_EXTENDED_SLOTS {
            slots.add(i).write(None);
        }
        addr_of_mut!((*e).occ_hi).write([0; OCC_HI_WORDS]);
        addr_of_mut!((*e).active).write(if cfg!(feature = "large-cache-adaptive") {
            0
        } else {
            EXTENDED_SLOTS_INITIAL
        });
        #[cfg(feature = "large-cache-adaptive")]
        addr_of_mut!((*e).adapt).write_bytes(0, 1);
    }
}

/// Dereference a materialised extension sidecar pointer as
/// `&LargeCacheExtension`, with the lifetime of the `owner`
/// reference (R2-12: OWNER-TIED — the span is released when the owner's
/// `AccountedSidecar` token drops, so a `'static` reference would be
/// unsound). Thin forwarder to [`crate::alloc_core::sidecar::deref`]
/// (R14-9, task #294) — kept as a named, `LargeCacheExtension`-typed function
/// so call sites read the same as before the sidecar primitive was
/// extracted.
///
/// `unsafe fn` for the same reason [`crate::alloc_core::sidecar::deref`] itself is: two
/// safe-looking calls to this (or [`deref_large_cache_extension_mut`]) back
/// to back would otherwise materialise aliasing `&`/`&mut` references with no
/// `unsafe` token at either call site — real UB under Stacked/Tree Borrows
/// that the type system could not catch.
///
/// # Safety
///
/// - `p` must be non-null and was returned by [`reserve_large_cache_extension`]
///   (so it points at a value [`crate::alloc_core::sidecar::reserve_zeroed_with`]
///   typed-initialised), and the owning `AccountedSidecar` returned alongside
///   it must not have been dropped (for this crate's caller: the owning
///   `AllocCore` must still be alive — the `owner` reference passed here
///   enforces exactly that bound).
/// - The calling thread is the sole owner (`AllocCore` is neither `Send` nor
///   `Sync`; see its doc comment in `alloc_core.rs`), so no concurrent
///   writer can race this read.
/// - The `&LargeCacheExtension` returned must not be held live across any
///   call that may produce a `&mut LargeCacheExtension` to the SAME sidecar
///   (i.e. [`deref_large_cache_extension_mut`]) — callers must not let the
///   two borrows overlap.
#[inline]
pub(crate) unsafe fn deref_large_cache_extension<O>(
    p: *const LargeCacheExtension,
    _owner: &O,
) -> &LargeCacheExtension {
    // SAFETY: forwarded verbatim from this function's own caller contract
    // above, which is `crate::alloc_core::sidecar::deref`'s contract specialised to
    // `LargeCacheExtension`.
    unsafe { crate::alloc_core::sidecar::deref(p, _owner) }
}

/// Dereference a materialised extension sidecar pointer as
/// `&mut LargeCacheExtension`, with the lifetime of the `owner`
/// reference (R2-12: OWNER-TIED — the span is released when the owner's
/// `AccountedSidecar` token drops, so a `'static mut` reference would be
/// unsound). Thin forwarder to
/// [`crate::alloc_core::sidecar::deref_mut`] — see [`deref_large_cache_extension`]'s doc
/// for why this stays a named wrapper.
///
/// `unsafe fn` for the same reason as [`deref_large_cache_extension`].
///
/// # Safety
///
/// - `p` must be non-null and was returned by [`reserve_large_cache_extension`]
///   (so it points at a value [`crate::alloc_core::sidecar::reserve_zeroed_with`]
///   typed-initialised), and the owning `AccountedSidecar` returned alongside
///   it must not have been dropped (the `owner` reference bounds this).
/// - The calling thread is the sole owner (`AllocCore` is neither `Send` nor
///   `Sync`), so no concurrent reader or writer can race this access.
/// - No other reference (shared or mutable) to this sidecar may be live for
///   the duration of the returned `&mut`'s use.
#[inline]
// `clippy::mut_from_ref` is a false positive here: the returned `&mut
// LargeCacheExtension` does NOT derive its mutability from the shared
// `_owner` reference (whose pointee is the owning struct, not this
// sidecar's span) — it derives from the caller-attested-exclusive raw
// pointer `p`, whose exclusivity this `unsafe fn`'s `# Safety` contract
// above governs. `_owner` is a pure LIFETIME BINDER (R2-12: the returned
// reference must not outlive the owner that holds the sidecar's
// `AccountedSidecar` reservation token) and is never dereferenced.
#[allow(clippy::mut_from_ref)]
pub(crate) unsafe fn deref_large_cache_extension_mut<O>(
    p: *mut LargeCacheExtension,
    _owner: &O,
) -> &mut LargeCacheExtension {
    // SAFETY: forwarded verbatim from this function's own caller contract
    // above, which is `crate::alloc_core::sidecar::deref_mut`'s contract specialised to
    // `LargeCacheExtension`.
    unsafe { crate::alloc_core::sidecar::deref_mut(p, _owner) }
}

/// `large-region`: the token inside must not cost a fifth page.
#[cfg(all(feature = "large-region", target_pointer_width = "64"))]
const _: () = {
    let with = core::mem::size_of::<LargeCacheExtension>();
    let without = with - core::mem::size_of::<Option<aligned_vmem::Reservation>>();
    assert!(with.div_ceil(4096) == without.div_ceil(4096));
};

impl crate::alloc_core::alloc_core::AllocCore {
    /// Publish a fresh sidecar with the token that owns it.
    #[cfg(not(feature = "large-region"))]
    pub(in crate::alloc_core) fn keep_extension_token(
        &mut self,
        ptr: *mut LargeCacheExtension,
        token: crate::alloc_core::sidecar::AccountedSidecar,
    ) {
        self.large_cache_extension = ptr;
        self.large_cache_extension_vm = Some(token);
    }

    /// Publish a fresh sidecar with the token that owns it.
    #[cfg(feature = "large-region")]
    pub(in crate::alloc_core) fn keep_extension_token(
        &mut self,
        ptr: *mut LargeCacheExtension,
        token: crate::alloc_core::sidecar::AccountedSidecar,
    ) {
        // SAFETY: `ptr` is the fresh sidecar, not yet shared.
        unsafe { (*ptr).token = Some(token.into_reservation()) };
        self.large_cache_extension = ptr;
    }

    /// Teardown: unmap the sidecar through the token inside it.
    #[cfg(feature = "large-region")]
    pub(in crate::alloc_core) fn release_extension_token(&mut self) {
        let ptr = core::mem::replace(&mut self.large_cache_extension, core::ptr::null_mut());
        if ptr.is_null() {
            return;
        }
        use crate::alloc_core::sidecar::{AccountedSidecar, SidecarKind};
        // SAFETY: the live sidecar of this core, unpublished above; the token
        // is moved out before its drop unmaps the sidecar.
        let token = unsafe { (*ptr).token.take() };
        drop(
            token
                .map(|vm| AccountedSidecar::from_reservation(SidecarKind::LargeCacheExtension, vm)),
        );
    }
}
