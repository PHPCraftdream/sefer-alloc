#[cfg(not(feature = "alloc-decommit"))]
use crate::global::tls_heap::current_for_alloc;
// Task #388: under `carve-first` the sefer-config sibling replaces this
// import (same cold chain, plus the bool); the dense-levers default chains
// (task #427) still route through this resolver — its cold-bind arm settles
// the `(false, false)` dense default via the if-unset publication, so a
// default constructor never publishes explicit false and never counts.
#[cfg(all(feature = "alloc-decommit", not(feature = "carve-first")))]
use crate::global::tls_heap::current_for_alloc_with_config;
// Task #388: the sefer-config sibling is the carve-first cold chain, plus
// the bool; under `large-dense-levers` it is ALSO the DEFAULT-chain route
// (task #427): its cold-bind arm settles the `(false, false)` dense default
// via the if-unset publication, so a default constructor never publishes
// explicit false and never counts (the explicit dense path uses the
// dense-carve sibling instead).
#[cfg(all(feature = "alloc-decommit", feature = "carve-first"))]
use crate::global::tls_heap::current_for_alloc_with_sefer_config;
// Task #427: under `large-dense-levers` (and `not(carve-first)`) the dense
// sibling replaces the plain import.
#[cfg(all(
    feature = "alloc-decommit",
    not(feature = "carve-first"),
    feature = "large-dense-levers"
))]
use crate::global::tls_heap::current_for_alloc_with_dense_config;
// Task #427: under `carve-first` + `large-dense-levers` the dense-carve
// sibling carries BOTH the carve flag and the dense handles through the
// same cold chain, so the combination is wired, not silently inert.
#[cfg(all(
    feature = "alloc-decommit",
    feature = "carve-first",
    feature = "large-dense-levers"
))]
use crate::global::tls_heap::current_for_alloc_with_sefer_config_dense;
use crate::global::tls_heap::CurrentHeap;
// Task P621 S0: the carve-first mode type (stored parallel to the legacy
// bool; see the struct field and `dbg_carve_first_mode_readback`).
#[cfg(all(feature = "carve-first", feature = "bench-internals"))]
use sefer_registry::registry::carve_first_flag::CarveFirstMode;

/// Process-wide hit totals `(tcache_hits, large_cache_hits)` for
/// [`SeferAlloc::stats`](super::diag::stats_block). Pure move from
/// `diag.rs` (structure-limit headroom); no behavior change.
pub(super) fn cache_hit_totals() -> (u64, u64) {
    #[cfg(all(feature = "alloc-decommit", feature = "fastbin"))]
    {
        sefer_registry::registry::tcache_and_large_cache_hits_total()
    }
    #[cfg(not(all(feature = "alloc-decommit", feature = "fastbin")))]
    {
        #[cfg(feature = "fastbin")]
        let tcache_hits = sefer_registry::registry::tcache_hits_total();
        #[cfg(not(feature = "fastbin"))]
        let tcache_hits = 0;

        #[cfg(feature = "alloc-decommit")]
        let large_cache_hits = sefer_registry::registry::large_cache_hits_total();
        #[cfg(not(feature = "alloc-decommit"))]
        let large_cache_hits = 0;

        (tcache_hits, large_cache_hits)
    }
}

/// The drop-in `GlobalAlloc` face over the `sefer-alloc` segment substrate,
/// routed through the global heap registry (Phase 12.2) via raw-pointer TLS
/// (Phase 12.3).
///
/// Install it as your process's global allocator (simple form — uses all
/// large-cache defaults with an explicit cached-payload decommit choice;
/// requires the `alloc-global` feature; runnable form in
/// `tests/sefer_alloc_examples.rs`):
///
/// ```text
/// use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};
///
/// #[global_allocator]
/// static A: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);
/// ```
///
/// Or configure the large-cache knobs at compile time (requires the
/// `alloc-decommit` feature; runnable end-to-end form in
/// `tests/sefer_alloc_with_config.rs`):
///
/// ```text
/// use sefer_alloc::{
///     CachedPayloadDecommit, LargeCacheConfig, LargeCacheMode, SeferAlloc,
/// };
///
/// const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
///     .budget_bytes(512 * 1024 * 1024)
///     .headroom_bytes(64 * 1024 * 1024)
///     .decay_interval_ms(200)
///     .decay_rate_percent(25)
///     .mode(LargeCacheMode::Lazy);
///
/// #[global_allocator]
/// static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONFIG);
/// ```
///
/// Each thread gets its own heap slot in the global registry (lazily claimed
/// on first allocation via the raw-pointer TLS binding -- no `RefCell`, no
/// reentrant-borrow failure). `alloc`/`dealloc`/`realloc`/`alloc_zeroed`
/// route through the per-thread heap's segment-centric `BinTable` free lists
/// (the Phase 12.1 hot path). `alloc-global` unconditionally implies
/// `alloc-xthread` (R5-01), so a cross-thread `dealloc` is routed by ADDRESS
/// through the process-wide route directory and never borrows another heap:
/// the address lookup pins the block's independently allocated (System-backed)
/// route descriptor; a ready, idle fallback heap reclaims its own block
/// synchronously under its owner lease, and every other case performs ONE
/// terminal publication into that pinned sidecar — an AcqRel pending-bit RMW
/// for Small/Primordial blocks, a LIVE(g) → PENDING(g) CAS on the descriptor's
/// independent Large state word for Large blocks. That publication is the
/// freeing thread's LAST access to the allocation, and exactly one publication
/// is made per freed allocation instance; the owning heap consumes the
/// published records later in a bounded cut/reclaim pass. An address the
/// directory cannot route (or a rejected publication) drops the free and
/// counts `foreign_or_unroutable_frees` — defensive behavior for an invalid
/// pointer, not permission to pass one.
///
/// Thread exit recycles the slot for whole-slot reuse (Phase 12.5): the
/// `HeapCore` and ALL its segments stay
/// whole in the slot, and the next claimer reuses them in full — nothing is
/// abandoned or leaked. A primordial fallback heap (§2.3) serves the
/// pre-TLS / post-teardown windows, so the face is **never-null for a
/// serviceable request** (M10).
///
/// This is `SeferAlloc`'s own segment substrate. The **handle face**
/// (`Region<T>` / `Handle<T>`, in the separate `sefer-region` crate) is an
/// independent typed API over third-party `slotmap` -- it shares no backing
/// memory with this substrate (corrected 2026-08-09 per the static release
/// audit's F5; `docs/ALLOC_PLAN.md` SS3 preserves the original "one substrate,
/// two faces" design intent as history, not current architecture).
///
/// # Multi-thread safety
///
/// `alloc-global` implies `alloc-xthread`, so a plain `--features
/// alloc-global` build routes cross-thread `dealloc` and `realloc` soundly
/// (thread pools, channels and work-stealing queues are fine). Without
/// `alloc-xthread` a cross-thread free leaked its block and a cross-thread
/// `realloc` returned null (R5-01); `lib.rs` now refuses to build that
/// combination.
///
/// The `production` feature bundle
/// (`alloc-global + alloc-xthread + alloc-decommit + fastbin + alloc-segment-directory + primordial-lazy-commit + large-cache-adaptive + small-pool-adaptive + compact-segment-prefix`)
/// is the combination this crate is tested and tuned for. See
/// `docs/INTEGRATION.md` for the full feature matrix.
///
/// # `std`-only
///
/// `SeferAlloc` (and the whole `alloc-global` / `alloc-core` stack) requires
/// `std`: it uses thread-local storage for the per-thread heap binding and
/// `std::time::Instant` in the large-cache decay clock (`alloc-decommit`).
/// It cannot be used in a `no_std` build. The `Region<T>` / `Handle<T>` core
/// (this crate's other face) is `no_std` + `alloc`-only and unaffected by
/// this restriction — see the crate-level docs.
///
/// # Fork safety
///
/// There is no `pthread_atfork` handling in this crate (unlike glibc /
/// jemalloc / mimalloc). Single-threaded `fork()` is fine. `fork()` of a
/// multi-threaded process followed immediately by `exec()` is also fine
/// (the POSIX async-signal-safe-only rule for the child). What is **not**
/// safe: allocating or freeing through `SeferAlloc` in the child of a
/// multi-threaded `fork()` before `exec()` — inherited allocator state
/// another thread was mutating at fork time can wedge the child,
/// including on `dealloc`: frozen locks and init/ownership states (the
/// fallback spinlock, a route-directory shard lock, an in-progress
/// primordial/registry-chunk materialisation) are inherited held by a
/// thread that does not survive the fork, and terminal publications
/// left in route sidecars have no surviving owner to drain them in the
/// child. See README.md's "Fork safety" section for the full contract
/// and the exact code sites; tracked in `docs/CORRECTNESS_OPEN_ITEMS.md`.
///
/// ```text
/// // Safe: fork + exec, no allocator use in the child before exec.
/// std::process::Command::new("some-binary").spawn()?;
///
/// // Unsafe: allocating/freeing through SeferAlloc in the child before exec,
/// // from a multi-threaded parent — do not do this.
/// ```
///
/// # Known defect (P1-box)
///
/// Free-list links live inside freed small blocks. If a block is freed through
/// a by-value `Box` whose receiving frame is still executing when the allocator
/// links it into a free list (owner reclaim of a cross-thread free, or a later
/// magazine flush), Miri's Stacked Borrows and Tree Borrows report undefined
/// behaviour (protector violation). No native crash or miscompilation is known;
/// the aliasing models are experimental, and this is not a guarantee that none
/// exists. Re-issuing those bytes while the freeing frame is live is a separate
/// model limit shared by any allocator on a shared reservation. See
/// `docs/CORRECTNESS_OPEN_ITEMS.md` item 164.
pub struct SeferAlloc {
    /// Large-cache configuration stored at static-init time. Plumbed into
    /// each per-thread `AllocCore` on the first TLS bind for that thread.
    ///
    /// Only present under `alloc-decommit`; without that feature the struct
    /// remains a ZST.
    // P621 S0: `pub(super)` (NOT pub) — the moved config constructors in
    // `sefer_config.rs` build `Self { .. }` literals; visibility stays
    // inside the private `sefer_alloc` module, so external construction is
    // still impossible.
    #[cfg(feature = "alloc-decommit")]
    pub(super) config: crate::alloc_core::LargeCacheConfig,
    /// Task #388 (P336): the opt-in carve-first prototype switch, stored at
    /// static-init time and published process-wide (first-config-wins) on the
    /// cold TLS/fallback initialization chain. NEVER stored in or read by
    /// `HeapCore`/`AllocCore`/`PerClass`/`Tcache` — the readback lives in the
    /// registry crate outside every heap struct, so `HeapCore`'s pinned size
    /// (9464/9472) does not grow. Only present under `carve-first`.
    /// Task P621 S0: the carve-first MODE (P453 §4.1), replacing the old
    /// `carve_first: bool` field one-to-one (same process-level
    /// first-config-wins publication; the public `SeferConfig.carve_first`
    /// bool is unchanged and maps `true` -> `Unconditional`, `false` ->
    /// `Off`; only the new `SeferCarveConfig` constructor can carry
    /// `Conditional`). NEVER stored in or read by any heap struct.
    #[cfg(feature = "carve-first")]
    pub(super) carve_mode: sefer_registry::registry::carve_first_flag::CarveFirstMode,
    /// Task #427 (P481): the two Large-cache dense-placement handle
    /// switches (`prefault_fresh_large`, `prefer_used_large_prefix`), stored
    /// at static-init time and published process-wide (first-config-wins) on
    /// the cold TLS/fallback initialization chain, exactly like
    /// `carve_first`. NEVER stored in or read by `HeapCore`/`AllocCore` —
    /// the cells live in `sefer_alloc_core::alloc_core::large_dense_flags`
    /// outside every heap struct, so no heap struct grows. Only present
    /// under `large-dense-levers`; the cold TLS/fallback resolvers thread
    /// these flags in BOTH combinations (see `current_heap`/`with_fallback_heap`).
    #[cfg(feature = "large-dense-levers")]
    pub(super) prefault_fresh_large: bool,
    #[cfg(feature = "large-dense-levers")]
    pub(super) prefer_used_large_prefix: bool,
    /// Task #427 (first-config-wins fix): `true` ONLY in
    /// `with_dense_config` — marks the two dense bools above as an EXPLICIT
    /// `SeferDenseConfig` choice, which publishes via the conflict-counting
    /// first-config-wins helpers. The default constructors leave this
    /// `false`, so `current_heap`/`with_fallback_heap` route them through
    /// the DEFAULT resolvers (if-unset settle, never counted): a default
    /// allocator settling first can no longer publish an explicit
    /// `(false, false)` that counts conflicts against a later explicit
    /// dense config, and an explicit config settling first can no longer be
    /// re-published as explicit false by a later default constructor.
    #[cfg(feature = "large-dense-levers")]
    pub(super) dense_explicit: bool,
}

impl SeferAlloc {
    /// Construct the allocator with default large-cache settings and the
    /// mandatory explicit cached-payload decommit `choice`. This is a
    /// zero-cost `const` constructor — the per-thread heaps are lazily
    /// claimed on first use (not here), so this can be used in `static`
    /// initialisers without any allocation or OS calls.
    ///
    /// `choice` is the mandatory
    /// [`CachedPayloadDecommit`](crate::alloc_core::CachedPayloadDecommit)
    /// selection:
    ///
    /// - `SeferAlloc::new(CachedPayloadDecommit::Keep)` has the previous
    ///   default large-cache behavior byte-for-byte (and is equivalent to
    ///   `SeferAlloc::with_config(LargeCacheConfig::new(CachedPayloadDecommit::Keep))`).
    /// - `SeferAlloc::new(CachedPayloadDecommit::Release)` selects
    ///   cached-payload decommit.
    ///
    /// With alloc-decommit, equivalent to
    /// `SeferAlloc::with_config(LargeCacheConfig::new(choice))`.
    ///
    /// # Memory policy — read before deploying (alloc-decommit)
    ///
    /// Everything below applies only under `alloc-decommit`; without that
    /// feature no large cache exists.
    ///
    /// With alloc-decommit, the default large-object cache headroom is 256 MiB **per
    /// materialized heap/shard**, not 256 MiB process-wide — a thread-per-
    /// core server with many concurrently active heaps multiplies this
    /// figure by however many of them have touched a large allocation.
    /// Idle time alone does not reclaim any of it: large-cache decay is a
    /// per-heap, inline, event-driven mechanism on the owning thread's own
    /// allocation traffic (separate from the opt-in maintenance worker) — so a quiet thread retains its peak
    /// large-cache usage down to this floor indefinitely, until either more of
    /// its own large-alloc/dealloc traffic drives further decay ticks or the
    /// thread exits (the one unconditional reclamation path,
    /// `HeapCore::trim_for_recycle`). A process that additionally wants
    /// ownerless reclamation must explicitly activate
    /// `SeferAlloc::start_maintenance()`: without that activation no
    /// autonomous worker exists; with it, the only guarantee is that
    /// method's own contract — eventual logical reclamation of correctly
    /// published frees in heaps remaining FREE (owning thread exited) and
    /// the idle fallback, under fair scheduling, with no latency SLA. An
    /// OWNED heap whose owner is merely paused is never taken over: the
    /// worker cannot reclaim its state, so its floor persists until that
    /// owner resumes or exits. No idle-owner RSS return is implied by decay
    /// or by the worker.
    /// Measured in full — including the exact post-drain floor and the
    /// 2-second, zero-byte-reclaimed idle-window result — in
    /// `docs/perf/R29_13_LARGE_CACHE_RETENTION_GATE.md`. If a smaller
    /// per-heap floor fits your deployment better, with alloc-decommit see
    /// `with_profile` with `LargeCachePolicy::Trimmed64MiB` or
    /// `LargeCachePolicy::LowHeadroom` for a shipped, one-line alternative —
    /// note that policy is a decay FLOOR, not an RSS cap; see
    /// `LargeCachePolicy`'s doc — or `with_config` to set an exact
    /// `LargeCacheConfig::headroom_bytes` /
    /// `LargeCacheConfig::budget_bytes` (the actual admission ceiling)
    /// directly.
    #[must_use]
    pub const fn new(choice: crate::alloc_core::CachedPayloadDecommit) -> Self {
        #[cfg(feature = "alloc-decommit")]
        {
            Self {
                config: crate::alloc_core::LargeCacheConfig::new(choice),
                // Task #388: `SeferAlloc::new` keeps the pre-#388 behavior
                // exactly — the carve-first prototype is opt-in via
                // `with_sefer_config` only.
                // P621 S0: the default constructors keep the pre-P621
                // behavior exactly — mode `Off`.
                #[cfg(feature = "carve-first")]
                carve_mode: sefer_registry::registry::carve_first_flag::CarveFirstMode::Off,
                // Task #427: `new` keeps the pre-#427 behavior exactly —
                // both dense handles are opt-in via `with_dense_config` only.
                #[cfg(feature = "large-dense-levers")]
                prefault_fresh_large: false,
                #[cfg(feature = "large-dense-levers")]
                prefer_used_large_prefix: false,
                // Default chain: never publishes explicit false (route
                // below goes through the if-unset default resolvers).
                #[cfg(feature = "large-dense-levers")]
                dense_explicit: false,
            }
        }
        #[cfg(not(feature = "alloc-decommit"))]
        {
            let _ = choice;
            Self {}
        }
    }

    /// Construct the allocator with a user-supplied large-cache configuration.
    ///
    /// This is a `const fn` so it can be used in a `static` initialiser
    /// (runnable end-to-end form in `tests/sefer_alloc_with_config.rs`):
    ///
    /// ```text
    /// use sefer_alloc::{
    ///     CachedPayloadDecommit, LargeCacheConfig, LargeCacheMode, SeferAlloc,
    /// };
    ///
    /// const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    ///     .budget_bytes(512 * 1024 * 1024)
    ///     .headroom_bytes(64 * 1024 * 1024)
    ///     .decay_interval_ms(200)
    ///     .decay_rate_percent(25)
    ///     .mode(LargeCacheMode::Lazy);
    ///
    /// #[global_allocator]
    /// static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONFIG);
    /// ```
    ///
    /// The config is stored in the `SeferAlloc` struct and plumbed into a
    /// per-thread heap when that heap's registry slot is **first
    /// materialised** — which happens on the thread's first allocation (the
    /// cold TLS `bind_slow` path; subsequent allocations hit the cached TLS
    /// pointer and never re-read the config). A fallback allocation instead
    /// materialises the process-global fallback heap with this same policy.
    ///
    /// # Binding semantics — single instance vs. multiple instances
    ///
    /// The binding has two layers, and both are "first to bind wins":
    ///
    /// - **Per slot (registry):** a registry slot is configured exactly once,
    ///   at its first materialisation. Slots are never de-initialised — when a
    ///   thread exits, its slot is recycled *whole* (same `HeapCore`, same
    ///   config) and reused as-is by whichever thread claims it next. So the
    ///   config of a slot is fixed by the first `SeferAlloc` instance to
    ///   materialise it, for the slot's entire process lifetime.
    /// - **Per thread (TLS):** the first allocation on a thread caches the
    ///   heap pointer in TLS; every later allocation reuses that cached
    ///   pointer. The config is consulted only on the cold first-bind branch.
    /// - **Fallback:** the first fallback allocation fixes its process-global
    ///   heap policy. Later incompatible instances cannot reconfigure it;
    ///   each conflicting fallback allocation increments
    ///   [`fallback_config_conflicts`](Self::fallback_config_conflicts).
    ///
    /// For the normal, supported usage — **one** `#[global_allocator]` `static`
    /// `SeferAlloc` per process — this is consistent and correct: every thread
    /// materialises its slot through that single instance, so every thread's
    /// heap carries that one config. (The `static` initialiser also runs
    /// before `main`, before any thread is started, so there is no
    /// "pre-init thread" window.)
    ///
    /// Installing **multiple** `SeferAlloc` instances with *different* configs
    /// in one process is unusual and effectively unsupported: whichever
    /// instance first materialises a given slot / first binds a given thread
    /// wins, and the other instances' configs are silently ignored for that
    /// slot/thread. There is no cross-instance config independence. If you
    /// need distinct large-cache configs, run separate processes — do not
    /// rely on per-instance config under a single global registry.
    ///
    /// **Detecting the conflict (task #95 / N2):** when a later `claim_lease_with_config`
    /// hits a slot that was already materialised with a *different* config, the
    /// mismatch is no longer fully silent: it is counted in
    /// [`config_conflicts`](crate::global::AllocStats::config_conflicts) (visible via
    /// [`stats()`](Self::stats)). That counter is the only signal, in every
    /// build profile: the conflict is detected on the cold bind path behind
    /// every [`GlobalAlloc`](::core::alloc::GlobalAlloc) method, which must
    /// never panic (R2-08 — a former debug-build `debug_assert!` here
    /// unwound out of `GlobalAlloc::alloc`). The slot's existing config still
    /// wins (this is a detect-and-signal fix, not a reconfigure), but a
    /// non-zero `config_conflicts` is the signature that multiple
    /// incompatible instances are competing for the same registry slots.
    /// Fallback conflicts have their own counter above; `stats()` does not
    /// yet include them.
    #[cfg(feature = "alloc-decommit")]
    #[must_use]
    pub const fn with_config(config: crate::alloc_core::LargeCacheConfig) -> Self {
        // Task #388: `with_config` keeps the pre-#388 behavior exactly
        // (carve_first defaults to false under `carve-first`).
        Self {
            config,
            // P621 S0: pre-P621 behavior exactly — mode `Off`.
            #[cfg(feature = "carve-first")]
            carve_mode: sefer_registry::registry::carve_first_flag::CarveFirstMode::Off,
            // Task #427: `with_config` keeps the pre-#427 behavior exactly
            // (both dense handles default to false under
            // `large-dense-levers`).
            #[cfg(feature = "large-dense-levers")]
            prefault_fresh_large: false,
            #[cfg(feature = "large-dense-levers")]
            prefer_used_large_prefix: false,
            // Default chain: never publishes explicit false.
            #[cfg(feature = "large-dense-levers")]
            dense_explicit: false,
        }
    }

    /// Task #388 (P336): construct the allocator with the additive public
    /// [`SeferConfig`](crate::SeferConfig) wrapper — the existing
    /// [`LargeCacheConfig`](crate::alloc_core::LargeCacheConfig) plus the
    /// opt-in `carve_first` bool (default `false`).
    ///
    /// ```text
    /// use sefer_alloc::{CachedPayloadDecommit, SeferAlloc, SeferConfig};
    ///
    /// #[global_allocator]
    /// static GLOBAL: SeferAlloc = SeferAlloc::with_sefer_config(
    ///     SeferConfig::new(CachedPayloadDecommit::Keep).carve_first(true),
    /// );
    /// ```
    ///
    /// # WARNING — exact P419 price (read before enabling `carve_first`)
    ///
    /// `carve_first: true` opts this process into the **carve-first**
    /// magazine-refill mode designed in
    /// `docs/perf/P419_CARVE_FIRST_FLAG_DESIGN.md` (P336, the prototype it
    /// supersedes, is a **NO-GO as a knob or a default**). The implemented
    /// flag's exact measured price (P419 slot, 12 pairs, four arms, one
    /// host per scenario job; P419 §7.1): **`wild` peak RSS ×1.5996 base,
    /// +72.6 MiB** vs the sefer no-flag arm — still failing the project's
    /// usual +10% / +64 MiB memory band. Absolute candidate `wild` peak
    /// RSS 193.7 MiB vs mimalloc 422.9 MiB (context, not a win claim);
    /// parity with mimalloc was not observed in any small scenario.
    /// `grow64` time vs the default build 0.9267 [0.9018; 0.9523], but
    /// against mimalloc 1.1312 [1.1011; 1.1620] (slower) — no performance
    /// win is claimed for any configuration. The mechanism: the carve runs
    /// BEFORE the discovery pass that also re-uses freed blocks, so blocks
    /// a discovery scan would have handed back are left dead and fresh
    /// ones carved.
    /// This implementation applies the knob fixes P336 demanded:
    /// capacity-miss vs resource-failure distinction, no implicit second
    /// refill after a resource failure, and a single progress-gated rescue
    /// retry. No RSS, time or performance acceptance is claimed; this is
    /// an opt-in prototype behind a default-off, non-production feature.
    ///
    /// # Failure / fallback contract (task #406)
    ///
    /// The internal `CarveFirstOutcome` enum (named as
    /// `sefer_alloc_core::alloc_core::CarveFirstOutcome`) has FOUR variants
    /// mapped to THREE outward response buckets:
    /// `Served(filled)` is a success; `CapacityMiss` (no space in the current
    /// segment) and `PreparedCommitMiss` (room existed, the sidecar prepare
    /// succeeded, but the commit charge failed) both share exactly ONE
    /// ordinary free-before-bump legacy refill — the FIRST legacy refill
    /// after the carve miss, not a guaranteed second refill and not a
    /// guaranteed success: the tagged rescue-retry predicate admits only a
    /// first `CapacityMiss` result, and a sticky commit failure (OOM) in the
    /// tagged legacy tail surfaces to the caller as a null return;
    /// `ResourceFailure` (the sidecar `prepare_range` refused, `Err(())`)
    /// returns null to the caller immediately — no fallthrough, no rescue,
    /// no retry. Two non-rollback caveats: a partial prepare may leave the
    /// prepared sidecar leaf published (zero issued blocks) with its backing
    /// memory held until the ordinary sidecar reset/teardown — an accepted
    /// cost, never rolled back; and `PreparedCommitMiss` is not a literal
    /// no-mutation rollback either — the lazy carve path sets
    /// `decommitted = false` BEFORE the failing `commit_pages`, so the
    /// decommitted flag may conservatively clear (asserted unchanged: no
    /// output, no issued block, no bump, no live/head, no page map, no
    /// committed frontier).
    ///
    /// Scope: the flag is default-off (`new(choice)` / `with_config(config)`
    /// keep `carve_first == false`), the `production` feature set excludes it, the
    /// genuine lazy-commit fault tests are Windows-only (CI fault rows run on
    /// a windows-latest runner), and the implementation is not Miri-tested
    /// and does not cover NUMA topologies.
    ///
    /// # Binding semantics
    ///
    /// Same as [`with_config`](Self::with_config)'s (per-slot / per-thread /
    /// fallback "first to materialise wins"): the large-cache portion threads
    /// through the unchanged cold TLS/fallback chain, and the `carve_first`
    /// bool publishes once, process-wide, first-config-wins (later instances
    /// with a different value are absorbed, and counted under
    /// `bench-internals`, without reconfiguring anything). `new(choice)` and
    /// `with_config(config)` keep `carve_first == false` and the pre-#388 behavior
    /// exactly. Only present under `carve-first` (which implies
    /// `alloc-global` + `alloc-decommit` + `fastbin`).
    #[cfg(feature = "carve-first")]
    #[must_use]
    pub const fn with_sefer_config(config: crate::global::sefer_alloc::SeferConfig) -> Self {
        Self {
            config: config.large_cache,
            #[cfg(feature = "carve-first")]
            carve_mode: if config.carve_first {
                sefer_registry::registry::carve_first_flag::CarveFirstMode::Unconditional
            } else {
                sefer_registry::registry::carve_first_flag::CarveFirstMode::Off
            },
            // Task #427: the carve-first wrapper carries no dense handles;
            // both default to false under `large-dense-levers` (an explicit
            // dense config publishes them via `with_dense_config`).
            #[cfg(feature = "large-dense-levers")]
            prefault_fresh_large: false,
            #[cfg(feature = "large-dense-levers")]
            prefer_used_large_prefix: false,
            // Default chain (the carve wrapper carries no dense bools):
            // never publishes explicit false.
            #[cfg(feature = "large-dense-levers")]
            dense_explicit: false,
        }
    }

    /// Construct the allocator with a [`Profile`](crate::alloc_core::Profile)
    /// — a small builder over two independent, named, measured axes
    /// (R30-7, task #456; reworked into two axes R31-9, task #473):
    /// [`SmallPoolPolicy`](crate::alloc_core::SmallPoolPolicy) (small-pool
    /// `pool_segments`/`pool_byte_cap`) and
    /// [`LargeCachePolicy`](crate::alloc_core::LargeCachePolicy) (large-cache
    /// `headroom_bytes`), each settable independently. See
    /// [`Profile`](crate::alloc_core::Profile)'s own docs for exactly what
    /// each axis sets, why, and — importantly for the large-cache axis — why
    /// it is a decay floor, not an RSS bound.
    ///
    /// This is a thin, discoverable wrapper over
    /// [`LargeCacheConfig::for_profile`](crate::alloc_core::LargeCacheConfig::for_profile)
    /// and [`with_config`](Self::with_config); it is `const fn`, so a
    /// profile can be installed directly in a `#[global_allocator]` `static`
    /// initialiser (illustrative, not a doctest per this project's "no
    /// doctests" rule):
    ///
    /// ```text
    /// use sefer_alloc::{SeferAlloc, Profile, SmallPoolPolicy, LargeCachePolicy, CachedPayloadDecommit};
    ///
    /// #[global_allocator]
    /// static GLOBAL: SeferAlloc = SeferAlloc::with_profile(
    ///     Profile::new()
    ///         .small_pool(SmallPoolPolicy::Throughput)
    ///         .large_cache(LargeCachePolicy::Trimmed64MiB),
    ///     CachedPayloadDecommit::Keep,
    /// );
    /// ```
    ///
    /// See [`with_config`](Self::with_config)'s doc for the binding
    /// semantics (per-slot / per-thread "first to materialise wins") — the
    /// same rules apply here, since this is `with_config` under a named
    /// preset. Takes the same mandatory
    /// [`CachedPayloadDecommit`](crate::alloc_core::CachedPayloadDecommit)
    /// choice as [`SeferAlloc::new`] — this is a new, opt-in constructor
    /// alongside it (`Profile::DEFAULT` with `CachedPayloadDecommit::Keep`
    /// resolves to the same effective settings as
    /// `SeferAlloc::new(CachedPayloadDecommit::Keep)` should you want the
    /// same starting point to chain axis overrides from).
    #[cfg(feature = "alloc-decommit")]
    #[must_use]
    pub const fn with_profile(
        profile: crate::alloc_core::Profile,
        choice: crate::alloc_core::CachedPayloadDecommit,
    ) -> Self {
        Self::with_config(crate::alloc_core::LargeCacheConfig::for_profile(
            profile, choice,
        ))
    }
}

// Task #343 Stage B v1: the process-wide runtime huge-page policy setter /
// getter. No user callback exists anywhere in this design: the setter
// publishes a whole versioned policy value, and only FRESH Large
// reservations (the `advise_fresh_large` path) read a coherent snapshot.
// The value types re-export from the crate root; the mechanism is absent
// under `numa-aware` and without `alloc-decommit`.
#[cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
impl SeferAlloc {
    /// Publish `policy` process-wide as the next runtime huge-page policy
    /// and return its version. Versions start at 1, increase by exactly one
    /// per accepted publication and never wrap: exhausting the version range
    /// returns `HugePagePolicyError::VersionExhausted` without publishing.
    ///
    /// A publication affects NEW fresh Large reservations only: existing
    /// mappings, their VMA advice and their ledger charges are never
    /// revisited, and the budget ledger is never reset — a reservation's
    /// budget is taken from ITS OWN snapshot. The first-config write-once
    /// tuple (`LargeCacheConfig` THP knobs) and its
    /// `thp_tuple_conflicts` accounting are untouched and separate: a setter
    /// that wins before the first config keeps its value; the first config
    /// still performs its existing first-config accounting.
    ///
    /// There is NO user callback in this design; the setter never allocates
    /// and never calls into the allocator.
    ///
    /// # Platform
    ///
    /// This setter exists only where the fresh-Large advice mechanism exists:
    /// `alloc-global` + `alloc-decommit` without `numa-aware`. The measured
    /// default tuple is `Always` advice on supported Linux and `Off` elsewhere
    /// (`ThpTuple::DEFAULT`), so on Android (code-supported, default `Off`,
    /// unmeasured) the setter still publishes and advises; on other non-Linux
    /// targets the mechanism is a no-op, and under `numa-aware` the whole
    /// mechanism is excluded — these setter/getter APIs are absent there.
    ///
    /// # Measurement evidence class
    ///
    /// All performance claims about huge-page advice modes, thresholds and
    /// prefixes come from named Linux G1 / direct-harness studies
    /// (`docs/perf/P337_JUDGE_ARMS_REALLOC_COPY.md`,
    /// `docs/perf/P350_G1_REALLOC_MOVE_ARMS.md`,
    /// `docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md`,
    /// `docs/perf/p353/p353_board.md`,
    /// `docs/perf/P358_G1_AUTO_USABLE_PREFIX.md`,
    /// `docs/perf/p358/p358_board.md`); no production measurement
    /// applies, and no behavior of this setter itself was timed.
    pub fn set_huge_page_policy(
        policy: crate::alloc_core::HugePagePolicy,
    ) -> Result<u64, crate::alloc_core::HugePagePolicyError> {
        sefer_alloc_core::alloc_core::policy::large_thp_runtime::runtime_policy::ThpPolicyRuntime::set(
            &policy,
        )
    }

    /// The current coherent policy snapshot. `snapshot.version() == 0`
    /// distinguishes "the runtime setter has never published" (the process
    /// is on its first-config tuple / defaults) from any runtime
    /// publication (`>= 1`). This getter never exposes the internal
    /// SkipAdvice outcome and never touches the allocation path.
    ///
    /// Platform: same availability as
    /// `set_huge_page_policy` — supported Linux is the measured target,
    /// Android is code-supported (default `Off`) but unmeasured, and on
    /// other non-Linux targets the mechanism is a no-op; under `numa-aware` these
    /// getter/setter APIs are absent.
    pub fn huge_page_policy() -> crate::alloc_core::HugePagePolicySnapshot {
        sefer_alloc_core::alloc_core::policy::large_thp_runtime::runtime_policy::ThpPolicyRuntime::snapshot()
    }
}

impl SeferAlloc {
    /// Task #388 (P336): passive readback of the process-level
    /// first-config-wins `carve_first` switch — `Some(settled)` once any
    /// config has published, `None` while no publication has happened yet.
    /// Never allocates and never touches the allocation path; for the
    /// judge/tests only.
    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_carve_first_readback() -> Option<bool> {
        sefer_registry::registry::carve_first_flag::carve_first_readback()
    }

    /// Task P621 S0: passive readback of the settled carve-first MODE —
    /// `Some(settled)` once any config has published (a legacy bool
    /// publication reads as `Off`/`Unconditional`), `None` while unset.
    /// The AUTHORITATIVE identity for the judge (the legacy bool projection
    /// maps `Conditional` to `Some(false)`); never allocates, never touches
    /// the allocation path.
    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_carve_first_mode_readback() -> Option<CarveFirstMode> {
        sefer_registry::registry::carve_first_flag::carve_first_mode_readback()
    }

    /// Task P621 S0: passive snapshot of the conditional carve-first
    /// diagnostic counters: `(eligible_misses, all_carve_refills,
    /// reuse_refills, streak_resets, would_accept, would_reject)`. All
    /// Relaxed wrapping diagnostics; never gating allocator behavior.
    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_carve_cond_counters() -> (u64, u64, u64, u64, u64, u64) {
        sefer_registry::registry::carve_first_flag::dbg_carve_cond_counter_snapshot()
    }

    /// S0 (P621) TEST-ONLY: this thread's bound heap's conditional-carve
    /// predictor streak for `class_idx` (`None` = no heap bound). Plain
    /// Relaxed atomic-cell read on the process-static predictor table — no
    /// raw pointers, no allocator metadata; `bench-internals`-gated per the
    /// CLAUDE.md `dbg_*` rules (point 2), on top of the predictor module's
    /// own `carve-first` gate.
    #[doc(hidden)]
    #[cfg(all(
        feature = "carve-first",
        feature = "bench-internals",
        feature = "internals"
    ))]
    #[must_use]
    pub fn dbg_carve_cond_streak_for_current_thread(class_idx: usize) -> Option<u32> {
        let heap = crate::global::tls_heap::current_for_trim()?;
        // SAFETY: `heap` is non-null and points to a live `HeapCore` in a
        // registry slot owned by THIS thread (the `current_for_trim`
        // contract, same shape as `dbg_class_cursor_slot_for_current_thread`).
        #[allow(unsafe_code)]
        Some(sefer_registry::registry::heap_core::dbg_carve_cond_streak(
            unsafe { (*heap).id() },
            class_idx,
        ))
    }

    /// S0 (P621) TEST-ONLY: seed this thread's bound heap's conditional-carve
    /// predictor streak for `class_idx`. Plain Relaxed atomic-cell write on
    /// the process-static predictor table — no raw pointers, no allocator
    /// metadata; same gating rationale as the read forwarder above. Lets the
    /// owner-change test plant a nonzero streak without a refill sequence.
    #[doc(hidden)]
    #[cfg(all(
        feature = "carve-first",
        feature = "bench-internals",
        feature = "internals"
    ))]
    pub fn dbg_carve_cond_set_streak_for_current_thread(class_idx: usize, streak: u8) -> bool {
        let Some(heap) = crate::global::tls_heap::current_for_trim() else {
            return false;
        };
        // SAFETY: as `dbg_carve_cond_streak_for_current_thread` above.
        #[allow(unsafe_code)]
        sefer_registry::registry::heap_core::dbg_carve_cond_set_streak(
            unsafe { (*heap).id() },
            class_idx,
            streak,
        );
        true
    }

    /// Task #388 (P336): passive snapshot of the bench-internals carve-first
    /// diagnostic counters: `(attempts, issues, blocks_before_first_discovery,
    /// rescue_fallbacks, rollbacks, config_conflicts)`. All Relaxed wrapping
    /// diagnostics; never gating allocator behavior.
    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_carve_first_counters() -> (u64, u64, u64, u64, u64, u64) {
        // The Relaxed loads live inside the registry flag module so every
        // atomic site of the carve-first diagnostics stays claimed by
        // exactly one ghost scope (P388/carve-first-flag).
        sefer_registry::registry::carve_first_flag::dbg_counter_snapshot()
    }

    /// Task #427 (P481): passive RESOLVED readback of the process-level
    /// dense-handle switches — `(prefault_fresh_large,
    /// prefer_used_large_prefix)` as plain bools. After ANY successful
    /// materialization/bind (the default chains settle `(false, false)` via
    /// the if-unset helpers, BEFORE any later explicit config can win) the
    /// unresolved sentinel is impossible for heaps that went through a
    /// materialization, so the resolved values are always readable; the
    /// unset sentinel reads as the `false` default. For the
    /// requested-vs-unpublished distinction use
    /// [`dbg_large_dense_publication`](Self::dbg_large_dense_publication).
    /// Never allocates and never touches the allocation path; for the
    /// judge/tests only.
    #[cfg(all(feature = "large-dense-levers", feature = "alloc-decommit"))]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_large_dense_readback() -> (bool, bool) {
        sefer_alloc_core::alloc_core::large_dense_flags::dense_resolved()
    }

    /// Task #427 (P481): passive PUBLICATION readback — `(prefault,
    /// prefer_prefix)`, each `Some(settled)` once ANY config (explicit or
    /// the if-unset default settle) has published that handle, `None` while
    /// the process is still on the unset sentinel (no heap ever
    /// materialized). Distinguishes requested/unpublished from resolved;
    /// the resolved values are [`dbg_large_dense_readback`](Self::dbg_large_dense_readback).
    /// Never allocates; for the judge/tests only.
    #[cfg(all(feature = "large-dense-levers", feature = "alloc-decommit"))]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_large_dense_publication() -> (Option<bool>, Option<bool>) {
        sefer_alloc_core::alloc_core::large_dense_flags::dense_readback()
    }

    /// Task #427 (P481): passive snapshot of the bench-internals
    /// dense-handle diagnostic counters: `(prefault_attempts,
    /// prefault_activations, prefault_refusals, prefix_cache_hits,
    /// prefix_tie_deviations, dense_config_conflicts)`. All Relaxed
    /// wrapping diagnostics; never gating allocator behavior.
    #[cfg(all(
        feature = "large-dense-levers",
        feature = "alloc-decommit",
        feature = "bench-internals"
    ))]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_large_dense_counters() -> (u64, u64, u64, u64, u64, u64) {
        // The Relaxed loads live inside the flag module so every atomic site
        // of the dense-handle diagnostics stays claimed by exactly one ghost
        // scope (P481/large-dense-flags).
        sefer_alloc_core::alloc_core::large_dense_flags::dbg_dense_counters()
    }
}

impl SeferAlloc {
    /// Resolve the current heap for an allocation, threading the config into
    /// the TLS bind slow path when `alloc-decommit` is active.
    ///
    /// Under `not(alloc-decommit)` this delegates to the config-free
    /// [`current_for_alloc`](crate::global::tls_heap::current_for_alloc); under `alloc-decommit` it passes `&self.config`
    /// (a single pointer load, not a value copy) into
    /// the feature-gated `current_for_alloc_with_config` resolver. The reference avoids
    /// materialising the config on the hot fast path — the dereference
    /// happens only on the cold `bind_slow_tagged_with_config` branch.
    #[inline(always)]
    pub(super) fn current_heap(&self) -> CurrentHeap {
        // Task #388 (P336): under `carve-first` the bool rides the SAME
        // config-reference path; the TLS fast path still performs no flag
        // load and no branch (publication/readback are cold-chain and
        // refill-miss-only, outside `HeapCore`).
        #[cfg(all(
            feature = "alloc-decommit",
            feature = "carve-first",
            not(feature = "large-dense-levers")
        ))]
        {
            current_for_alloc_with_sefer_config(&self.config, self.carve_mode)
        }
        // Task #427 (P481): under `carve-first` + `large-dense-levers` the
        // combined sibling publishes BOTH the carve bool and the two dense
        // handles on the cold bind (the combination is wired, not inert).
        // The dense-carve sibling is used ONLY for an explicit dense config
        // (`with_dense_config`); the DEFAULT constructors route through the
        // sefer-config sibling, whose cold-bind arm settles the dense
        // default via the if-unset publication (never counted) — a default
        // allocator can no longer publish an explicit `(false, false)` that
        // counts conflicts against a later explicit dense config.
        #[cfg(all(
            feature = "alloc-decommit",
            feature = "carve-first",
            feature = "large-dense-levers"
        ))]
        {
            if self.dense_explicit {
                current_for_alloc_with_sefer_config_dense(
                    &self.config,
                    self.carve_mode,
                    self.prefault_fresh_large,
                    self.prefer_used_large_prefix,
                )
            } else {
                current_for_alloc_with_sefer_config(&self.config, self.carve_mode)
            }
        }
        #[cfg(all(
            feature = "alloc-decommit",
            not(feature = "carve-first"),
            not(feature = "large-dense-levers")
        ))]
        {
            current_for_alloc_with_config(&self.config)
        }
        // Task #427 (P481): under `large-dense-levers` and `not(carve-first)`
        // the two dense-handle bools ride the SAME config-reference path
        // (under `carve-first` the dense-carve sibling above threads them);
        // the TLS fast path still performs no flag load and no branch —
        // publication happens only on the cold bind slow path. An EXPLICIT
        // dense config (`with_dense_config`, `dense_explicit == true`) uses
        // the conflict-counting dense resolver; the DEFAULT constructors
        // route through the plain resolver, whose cold-bind arm settles the
        // `(false, false)` default via the if-unset publication (never
        // counted, never an explicit false).
        #[cfg(all(
            feature = "alloc-decommit",
            not(feature = "carve-first"),
            feature = "large-dense-levers"
        ))]
        {
            if self.dense_explicit {
                current_for_alloc_with_dense_config(
                    &self.config,
                    self.prefault_fresh_large,
                    self.prefer_used_large_prefix,
                )
            } else {
                current_for_alloc_with_config(&self.config)
            }
        }
        #[cfg(not(feature = "alloc-decommit"))]
        {
            current_for_alloc()
        }
    }

    /// Run a fallback allocation under the same policy as this instance.
    #[inline]
    pub(super) fn with_fallback_heap<F, R>(&self, f: F) -> Option<R>
    where
        F: FnOnce(&mut sefer_registry::registry::HeapCore) -> R,
    {
        // Task #388 (P336): under `carve-first` the bool publishes on the
        // cold fallback chain via the carve sibling; the fallback heap
        // materialisation and its policy conflict counter are unchanged.
        // With `large-dense-levers` ALSO enabled the dense-carve fallback
        // sibling additionally threads the two dense-handle candidates
        // (task #427: the combination is wired, not silently inert) — used
        // ONLY for an explicit dense config (`with_dense_config`); the
        // DEFAULT constructors route through the carve fallback sibling,
        // which settles the dense default via the if-unset publication
        // (never counted, never an explicit false).
        #[cfg(all(
            feature = "alloc-decommit",
            feature = "carve-first",
            not(feature = "large-dense-levers")
        ))]
        {
            crate::global::fallback::with_heap_config_carve(self.config, self.carve_mode, f)
        }
        #[cfg(all(
            feature = "alloc-decommit",
            feature = "carve-first",
            feature = "large-dense-levers"
        ))]
        {
            if self.dense_explicit {
                crate::global::fallback::with_heap_config_carve_dense(
                    self.config,
                    self.carve_mode,
                    self.prefault_fresh_large,
                    self.prefer_used_large_prefix,
                    f,
                )
            } else {
                crate::global::fallback::with_heap_config_carve(self.config, self.carve_mode, f)
            }
        }
        #[cfg(all(
            feature = "alloc-decommit",
            not(feature = "carve-first"),
            not(feature = "large-dense-levers")
        ))]
        {
            crate::global::fallback::with_heap_config(self.config, f)
        }
        // Task #427 (P481): the dense fallback sibling carries the explicit
        // dense-handle candidates through the fallback chain (see
        // `with_dense_config`'s publication-site note; under `carve-first`
        // the dense-carve sibling above does the same threading) — used
        // ONLY for an explicit dense config (`with_dense_config`); the
        // DEFAULT constructors route through the plain config fallback,
        // which settles the `(false, false)` default via the if-unset
        // publication (never counted, never an explicit false).
        #[cfg(all(
            feature = "alloc-decommit",
            not(feature = "carve-first"),
            feature = "large-dense-levers"
        ))]
        {
            if self.dense_explicit {
                crate::global::fallback::with_heap_config_dense(
                    self.config,
                    self.prefault_fresh_large,
                    self.prefer_used_large_prefix,
                    f,
                )
            } else {
                crate::global::fallback::with_heap_config(self.config, f)
            }
        }
        #[cfg(not(feature = "alloc-decommit"))]
        {
            crate::global::fallback::with_heap(f)
        }
    }

    /// Number of fallback policy conflicts. The first fallback initializer's
    /// policy wins; later incompatible requests are counted without panicking.
    #[cfg(feature = "alloc-decommit")]
    #[must_use]
    pub fn fallback_config_conflicts(&self) -> u64 {
        crate::global::fallback::config_conflicts_total()
    }
}
