//! Phase 12.3 -- the alloc face: [`SeferAlloc`], an `unsafe impl GlobalAlloc`
//! over the global heap registry (Phase 12.2) via raw-pointer TLS (Phase 12.3).
//!
//! This is the **drop-in face** -- the campaign's victory deliverable, over
//! the segment-backed, self-hosted, registry-resident heap allocator. Note:
//! the `Handle` face (`Region<T>`/`Handle<T>`, typed, generational,
//! relocatable) is a SEPARATE, independent API over third-party `slotmap` --
//! it shares no backing memory with this segment substrate (corrected
//! 2026-08-09 per the static release audit's F5; the original "one
//! substrate, two faces" design intent is preserved as history in
//! `docs/ALLOC_PLAN.md`, but is not what shipped).
//!
//! ## Phase 12.3 rewiring
//!
//! Previously (Phase 11) this face routed through a now-removed
//! `RefCell<Option<Heap>>` TLS binding. That binding ABORTED under
//! libtest's reentrant harness: `RefCell::try_borrow_mut` returns `Err` on
//! a reentrant borrow → the alloc face returned null → std aborted.
//!
//! Phase 12.3 replaces that with
//! [`tls_heap::current_for_alloc`](super::tls_heap::current_for_alloc): a raw
//! `Cell<*mut HeapCore>` TLS cache (no borrow state to fail) over the
//! global [`HeapRegistry`](crate::registry::HeapRegistry). The heap lives in
//! a registry slot (not in TLS); thread exit recycles the slot (whole-slot
//! reuse — the `HeapCore` stays whole, not dropped). The alloc face is therefore **reentrancy-safe**
//! (M5) and **never-null** (M10): [`current_for_alloc`] resolves to a
//! non-null pointer in every case (cached slot, fresh claim, or the
//! process-global fallback heap).
//!
//! ## M5 (reentrancy-freedom) -- how it is upheld
//!
//! The whole point (§4 M5, §8 of `ALLOC_PLAN.md`): when WE are the global
//! allocator, ANY use of `Vec`/`Box`/`HashSet`/`std::alloc`/`format!` on the
//! alloc path would recurse infinitely. This module contains NONE of those, with one deliberate exception: while
//! Windows loader shutdown is detected and the fallback heap is unavailable, the
//! fallback branch serves the request from `std::alloc::System` and leaks it
//! (the selected global allocator is never re-entered).
//! `current_for_alloc()` is a plain thread-local load + null check.
//! `bind_slow_tagged` claims a registry slot. M5's rule is narrow and
//! precise: NO allocator path may recurse into the SELECTED global
//! allocator (a `Box`/`Vec`/`format!` there would re-enter
//! `SeferAlloc::alloc` → `bind_slow_tagged` → …; see
//! `registry::heap_core`). It is NOT a zero-allocation rule: the first
//! routed construction of a heap materialises its terminal-route
//! bookkeeping BEFORE any issue — the slot's `RouteSlots` handle array,
//! each route entry, and its Small sidecar or Large descriptor word — via
//! explicit `System` allocations (`segment_table/route_slots.rs`,
//! `alloc_core::segment_route/directory/`) and OS-backed reservations, which bypass
//! the installed allocator by construction and therefore cannot recurse.
//! There is no per-thread handle left to install at claim time (the
//! former cross-thread free-stack plant is gone); the claim-time bind
//! (`bind_slot_counters`, called from `HeapRegistry::claim_lease`/
//! `claim_lease_with_config`) plants only the slot's diagnostic
//! hit-counter handles. TERMINAL publication is the allocation-free half
//! of the protocol: a foreign free resolves the block's route and
//! performs one RMW/CAS into the already-materialised independent
//! sidecar or descriptor word — lookup, removal, and pin release never
//! allocate (`alloc_core::segment_route/mod.rs`). The `HeapCore` alloc/dealloc paths
//! use no `std` collections on top of these seams; nothing reachable
//! from them touches the selected global allocator.
//!
//! ## No-panic discipline -- how it is upheld
//!
//! **Ordinary service failures do not panic.** `alloc`/`realloc` return null
//! on OOM or a layout they cannot serve. A missing foreign route or rejected
//! sidecar publication drops the free rather than mutating another heap;
//! this defensive behavior does not make an invalid `dealloc` pointer or
//! `Layout` a valid `GlobalAlloc` call. `alloc_zeroed` delegates to
//! `HeapCore::alloc_zeroed` (an explicit zero-fill for a reused/non-virgin
//! block; under the opt-in `virgin-zero-skip` feature, a genuinely virgin
//! bump-carved block skips the fill entirely — see that method's own doc):
//! - `alloc`: `current_for_alloc()` → `&mut HeapCore` → `HeapCore::alloc`
//!   (returns null on OOM). If `current_for_alloc()` itself yields the
//!   fallback (TLS teardown), the fallback's `with_heap` returns `None` only
//!   on true OOM → null.
//! - `dealloc`: resolves via the DEALLOC-ONLY
//!   [`tls_heap::current_for_dealloc`](super::tls_heap::current_for_dealloc)
//!   (not `current_for_alloc`), which never claims a registry slot just to
//!   free a pointer. `CurrentHeapForDealloc::Own` routes to that heap's
//!   `HeapCore::dealloc` (own-thread or cross-thread via `dealloc_routing` —
//!   `alloc-global` unconditionally implies `alloc-xthread`, R5-01);
//!   `ForeignNoBind` (TLS never bound, or torn down) calls the heap-instance-
//!   independent `HeapCore::publish_foreign`, without constructing a
//!   `*mut HeapCore`. It looks up the address in the route directory and
//!   publishes through an independently pinned sidecar; an idle fallback can
//!   reclaim synchronously. A missing route or rejected publication drops the
//!   free and increments `foreign_or_unroutable_frees`. The caller's live-
//!   allocation/`Layout` contract remains required; this is not a promise
//!   that invalid or unmapped pointers are safe to pass.
//! - `realloc`: an in-place fast path for same-class / compatible growth (C2:
//!   own-thread reallocs delegate to `AllocCore::realloc`, which short-circuits
//!   when the block can stay put), falling back to `alloc` + copy + `dealloc`
//!   otherwise — all null-returning.
//! - `alloc_zeroed`: `HeapCore::alloc_zeroed` — explicit zero-fill on a
//!   reused/non-virgin block, or (opt-in `virgin-zero-skip`) a skipped fill
//!   on a genuinely virgin bump-carved block.
//!
//! **Reviewed release panic sites, not an exhaustive abort inventory.**
//! Every reviewed release panic site has been converted to the crate's
//! diagnostic `fatal` termination: the large-cache slot take/set checks,
//! `pack_large_state`'s generation bound, the virgin-mask refill bound, the
//! numa non-sentinel `NodeId` check, and the exact-shard descriptor layout
//! check. The inventory of panic-capable sites on these paths is now empty:
//!
//! - Four large-cache checks in `alloc_core/large/alloc_core_large_cache.rs`:
//!   two occupied-slot checks in `large_cache_slot_take` and the
//!   extension-disabled range arms in that function and
//!   `large_cache_slot_set`. All require `alloc-decommit`; the extension
//!   check additionally requires `large-cache-extended`, while the range
//!   arms require its absence. Owner-only scans consult the slot array before
//!   taking an occupied entry; free-slot selection bounds insertion indices.
//! - `segment_header/terminal_words.rs::pack_large_state` checks the packed
//!   generation bound. Fresh initialization uses 0/1; lifecycle transitions
//!   decode bounded generations and reuse uses fallible checked advancement.
//! - `alloc_core_small_magazine.rs::refill_class_bump_virgin_internal` checks
//!   that output fits a `u16` mask (`alloc-xthread` + `fastbin` +
//!   `virgin-zero-skip`, the last not in `production`). Global allocation
//!   supplies a refill bounded by `TCACHE_CAP`, which is compile-time bounded
//!   by 16. Arbitrary oversized direct substrate calls are a different surface.
//! - `platform/numa.rs::reserve_aligned_on_node` checks `NodeId::new(node)`
//!   only in the non-sentinel branch (`numa-aware`, opt-in).
//! - `global/exact_object/exact_shard.rs::array_layout` checks the descriptor
//!   layout (`exact-object-proto`, opt-in). Initial capacity is 64 and rehash
//!   grows dynamically; the exact-object-proto capacity growth now terminates
//!   via `fatal` instead of panicking. No behavior is changed here.
//!
//! Each of these now calls `platform::fatal::fatal` with a static one-line
//! message rather than panicking. The lexical regression guard still reviews
//! feature-gated branches as well as the production bundle. Direct substrate
//! calls outside `GlobalAlloc` shapes remain the caller's responsibility.
//! A former ownership assertion in `realloc_inplace_fast_path_known_base` was
//! first demoted to `debug_assert!`, then replaced by fallible
//! `canonical_base_of(key)?` using a payload-derived key. Missing or inconsistent
//! roots return `None`; Large resizing checks the exact `payload_offset`.
//! The guard pins that mechanism separately from the panic-site inventory.
//!
//! **`GlobalAlloc` methods must not unwind — upheld at the source, NOT
//! delegated to the std shims (R2-08).** `GlobalAlloc`'s safety contract
//! forbids unwinding out of `alloc` / `dealloc` / `realloc` / `alloc_zeroed`,
//! unconditionally. This crate does not rely on the std `__rust_alloc` /
//! `__rust_dealloc` / `__rust_realloc` / `__rust_alloc_zeroed` shims being
//! `#[rustc_nounwind]` to make an escaping panic harmless:
//!
//! - a DIRECT trait call (`GlobalAlloc::alloc(&instance, layout)`, generic
//!   `A: GlobalAlloc` or `&dyn GlobalAlloc` code) never passes through those
//!   shims at all;
//! - even on the `#[global_allocator]` path the marking is not an
//!   abort-on-unwind guarantee to lean on: on rustc 1.97.0
//!   (x86_64-pc-windows-msvc, debug) the pre-R2-08 config-conflict panic
//!   unwound straight through `__rust_alloc` and `alloc::alloc::Global` to
//!   the thread boundary instead of aborting
//!   (`tests/regression_r2_08_global_allocator_path_no_unwind.rs` records
//!   the scenario);
//! - either way the panic runtime first runs the panic hook (the default hook
//!   can allocate; a user hook may do anything) and, when unwinding, boxes
//!   the panic payload through the global allocator — re-entering this
//!   allocator mid-operation — before any abort could happen.
//!
//! Expected allocation failures use return-null paths, and failed in-place
//! resolution uses `None`. Registry claim uses `slot_or_none`: after chunk
//! OOM it first tries to recover an already-materialised FREE heap. If that
//! recovery fails, TLS binding selects fallback rather than invoking the
//! infallible registry abort. Config collisions are first-wins plus the
//! always-compiled [`AllocStats::config_conflicts`] counter, not an intentional
//! panic.
//!
//! **Explicit registry OOM abort.** `Registry::slot` / `ensure_chunk`
//! terminate chunk-materialisation OOM through `platform::fatal::fatal` with
//! a one-line diagnostic, for infallible access, including diagnostic
//! accessors. This is not the normal fallible claim path and is not the only
//! category of explicit abort.
//!
//! **Invariant aborts (representative, not a census).** Allocator-path
//! examples include route-slot issue/registration and route-directory
//! pin/reference-count consistency; Small sidecar/reclaim class/kind/offset
//! geometry and pointer reconstruction; Large terminal-state transitions;
//! live-count and registry lease ownership checks. The opt-in
//! `exact-object-proto` path aborts on duplicate live descriptors. Already-free
//! or magazine-resident Small records return `false` without reclaiming them.
//! These are not ordinary allocation OOM. Invariant violations terminate via
//! `fatal(b"...")` with a module-prefixed static diagnostic — no unwinding,
//! no panic hook, no allocation; panic-capable checks are a separate category.
//!
//! **Failure policy.** Three categories. A detected invalid input rejected
//! before any metadata mutation is a no-op or null return, counted where a
//! counter exists. Detected corruption of allocator-owned state aborts: a null
//! would be indistinguishable from OOM and leave the class permanently
//! degraded. Under `hardened`, Small free-list head/continuation validation
//! and cycle detection abort after a one-line stderr diagnostic; production
//! does not validate free-list links. A repeatable resource shortage (OOM)
//! returns null. All abort sites now share the single `platform::fatal`
//! helper and carry a static one-line diagnostic; the helper itself is no
//! longer `hardened`-gated.
//!
//! **Caller boundary.** Missing routes or rejected foreign publication can
//! drop a free (no-op), but this does not make arbitrary pointers safe.
//! Invalid layouts, stale/interior/unmapped pointers, wrong layouts and
//! double frees are unsupported caller misuse, not guaranteed no-op paths.
//! The feature `misuse-checks` gates the checks that reject such calls (the
//! per-block state byte, the payload-start and bump bounds, the flush and reclaim
//! guards, the realloc and Large-free address checks); it is needed only for code
//! that can pass a bad pointer (unsafe code), because safe code cannot produce one.
//! It is in `hardened` and off in `production`: a release build without it runs
//! none of these checks, and a misuse that one of them would have rejected is then
//! undefined behaviour, as the `GlobalAlloc` contract allows (a debug build keeps
//! the checks and aborts on a hit).
//! Debug assertions and indexing remain the documented residual panic-capable
//! risk; this documentation and lexical guard are still not a total
//! no-panic proof, especially for opt-in prototype capacity growth.
//! If a panic fires, its outcome depends on the panic runtime and call
//! surface — NOT a guaranteed abort. The normative no-unwind obligation
//! remains; neither panic hooks nor std shims repair a violation.
//!
//! [`AllocStats::config_conflicts`]: crate::AllocStats::config_conflicts
//!
//! [`current_for_alloc`]: super::tls_heap::current_for_alloc

#[cfg(feature = "batch-api")]
mod batch;
mod core;
// Task #388 (P336): the additive public `SeferConfig` wrapper. Whole-module
// `cfg` gate — absent from every pre-#388 feature set. (Content inlined
// verbatim from the former `config.rs` to keep this directory within the
// 7-entries-per-src-directory structural limit; the module path
// `global::sefer_alloc::config` is unchanged, so codegen is unchanged.)
#[cfg(feature = "carve-first")]
mod config {
    //! Task #388 (P336) — the additive public `SeferConfig` type and the
    //! `SeferAlloc::with_sefer_config` constructor. Compiled ONLY under
    //! `feature = "carve-first"` (default OFF and not in `production`), so a
    //! build without the feature has an identical public API surface to
    //! pre-#388.

    /// Additive, opt-in configuration for [`SeferAlloc::with_sefer_config`]
    /// (task #388). The smallest additive wrapper: the existing
    /// [`LargeCacheConfig`] plus one new bool, `carve_first`, default `false`.
    ///
    /// The `carve_first` bool is a **process-level, first-config-wins** switch
    /// for the carve-first small-segment refill prototype (P336): whichever
    /// `SeferConfig` publishes first on the cold initialization chain fixes the
    /// process-wide value; later instances with a different value are absorbed
    /// (and, under `bench-internals`, counted) without reconfiguring anything.
    /// It is never stored in, nor read by, `HeapCore`/`AllocCore`/`PerClass`/
    /// `Tcache` — the readback lives in the registry crate
    /// (`sefer_registry::registry::carve_first_flag`), outside every heap
    /// struct, so `HeapCore`'s pinned size (9464/9472) does not grow.
    ///
    /// Default (`SeferConfig::default()`) is byte-identical allocator behavior
    /// to `SeferAlloc::new()` / `SeferAlloc::with_config(LargeCacheConfig::DEFAULT)`.
    ///
    /// ```text
    /// use sefer_alloc::{SeferAlloc, SeferConfig};
    ///
    /// #[global_allocator]
    /// static GLOBAL: SeferAlloc = SeferAlloc::with_sefer_config(
    ///     SeferConfig::new(), // carve_first defaults to false
    /// );
    /// ```
    #[cfg(feature = "carve-first")]
    #[derive(Debug, Clone, Copy)]
    pub struct SeferConfig {
        /// The existing large-cache configuration, threaded through the same
        /// cold TLS/fallback chain `SeferAlloc::with_config` already uses.
        pub large_cache: crate::alloc_core::LargeCacheConfig,
        /// The opt-in carve-first prototype switch (P336). `false` (the default)
        /// retains the current refill/retry behavior and count exactly.
        pub carve_first: bool,
    }

    #[cfg(feature = "carve-first")]
    impl SeferConfig {
        /// Defaults: `large_cache == LargeCacheConfig::DEFAULT`,
        /// `carve_first == false`. `const` so a config can be built in a
        /// `#[global_allocator]` static initialiser.
        #[must_use]
        pub const fn new() -> Self {
            Self {
                large_cache: crate::alloc_core::LargeCacheConfig::DEFAULT,
                carve_first: false,
            }
        }

        /// Override the large-cache portion (builder style, `const fn`).
        #[must_use]
        pub const fn large_cache(
            mut self,
            large_cache: crate::alloc_core::LargeCacheConfig,
        ) -> Self {
            self.large_cache = large_cache;
            self
        }

        /// Override the carve-first switch (builder style, `const fn`).
        #[must_use]
        pub const fn carve_first(mut self, carve_first: bool) -> Self {
            self.carve_first = carve_first;
            self
        }
    }

    #[cfg(feature = "carve-first")]
    impl Default for SeferConfig {
        fn default() -> Self {
            Self::new()
        }
    }
}
mod diag;
mod global_alloc;
mod maintenance;
mod realloc_diag;

#[cfg(feature = "carve-first")]
pub use config::SeferConfig;
pub use core::SeferAlloc;
