//! [`LargeCacheConfig::large_dense`] — the public, opt-in dense Large preset
//! reproducing the measured `p606_u256k` configuration (P620 design).
//!
//! Split out of `large_cache_config.rs` (same inherent `impl`, public path
//! unchanged) to keep that file under the repository 1000-line code-file
//! guard without moving existing items.

use super::LargeCacheConfig;
use crate::cached_payload_decommit::CachedPayloadDecommit;
use crate::policy::large_thp::LargeThpMode;
use crate::policy::large_thp_runtime::ThpExtent;
use crate::small_segment_pool_config::SmallSegmentPoolConfig;

impl LargeCacheConfig {
    /// Public opt-in preset for dense Large workloads: exactly the measured
    /// `p606_u256k` configuration (P606/P607/P615), exposed as one `const`
    /// constructor over the existing public setters.
    ///
    /// # What it sets
    ///
    /// The returned value is fixed apart from the mandatory explicit
    /// [`CachedPayloadDecommit`] `choice` passed through to
    /// `decommit_cached_payload` (units are the same
    /// bytes/milliseconds/percent units as the corresponding setters):
    ///
    /// - `budget_bytes(2 GiB)` and `headroom_bytes(2 GiB)` (`2 << 30` each);
    /// - `huge_page_mode(LargeThpMode::Always)`,
    ///   `huge_page_block_min_bytes(256 KiB)` (`256 << 10`) and
    ///   `huge_page_extent(ThpExtent::UsablePrefix)` — maximal THP coverage
    ///   for ordinary fresh Large reservations (the final minimum is
    ///   256 KiB; the measured arm sets 2 MiB first and 256 KiB last);
    /// - the measured judge pool pin: `pool_segments(4)` / `pool_byte_cap`
    ///   16 MiB (`4 << 22`) baseline, plus, under the `small-pool-adaptive`
    ///   feature, `adaptive_pool_segments(32)` / `adaptive_pool_byte_cap`
    ///   128 MiB (`32 << 22`);
    /// - every other knob at its default (`decay_interval_ms`,
    ///   `decay_rate_percent`, `mode`, `depot_budget_bytes`,
    ///   `route_pin_cache_slots`, `huge_page_after_segments`,
    ///   `huge_page_budget_bytes`, `huge_page_gradient`,
    ///   `huge_page_origins`, `huge_page_realloc_min_bytes`,
    ///   `peak_retention_bytes`).
    ///
    /// There is no accepted range and no clamp of its own: the preset is a
    /// fixed value, and each knob validation/clamp semantics are those of
    /// the existing setter/field docs. Both dense handles are `false` in the
    /// measured arm (`SeferDenseConfig::new()` defaults; bench feature
    /// `large-dense-levers`, not needed here): use plain
    /// `SeferAlloc::with_config`, not `with_dense_config`.
    ///
    /// # Default behavior is unchanged
    ///
    /// **This preset adds no runtime code path and no Cargo feature; it is
    /// compile-time sugar over existing public setters.** `large_dense(choice)`
    /// takes the mandatory [`CachedPayloadDecommit`] `choice` and applies it
    /// to `decommit_cached_payload`; explicit setters chained after it still
    /// win, including `.decommit_cached_payload(bool)`. The unchanged baseline
    /// behavior is obtained by passing `CachedPayloadDecommit::Keep` (which is
    /// what all existing callers now pass explicitly). `Profile` is
    /// orthogonal: it sets only headroom and the small-pool axes and never
    /// yields this preset.
    ///
    /// # When to use
    ///
    /// For dense Large workloads whose measured traffic repeats many fresh
    /// Large allocations per heap — the G1 `large_dense` scenario on which
    /// the measured `p606_u256k` arm won against the uncached `sefer` base
    /// (P606 slot 1: 0.693418 [0.682507, 0.704503],
    /// `P606_SLOT1_COVERAGE_ARMS_RESULTS.md:52`; P607: 0.394992
    /// [0.387541, 0.402587], `P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md:71`).
    ///
    /// Evidence scope (P614/P615 wording): Direct `GlobalAlloc` calls on
    /// static `SeferAlloc` instances at the G1 judge layer (`examples/g1_wild_judge`;
    /// the P606 arm statics are built via `SeferAlloc::with_dense_config`) —
    /// NOT the installed `#[global_allocator]` chain; `mi` is direct
    /// mimalloc. Every verdict prices this layer only; behavior of a real
    /// application installing this config as its own `#[global_allocator]`
    /// is NOT measured and NOT claimed (the installed chain can differ; P454
    /// measured a different configuration chain gap, `docs/perf/OPEN_ITEMS.md:355`).
    /// `large_dense` evidence is one host class per run (P615: Intel Xeon
    /// Platinum 8573C in all three runs,
    /// `P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md:27,31,35`), THP `madvise`
    /// on every P615 host (`...:518`); Windows/macOS, THP `always` hosts and
    /// other host classes are unmeasured.
    ///
    /// # Honest state: it does NOT close the time parity bar or the memory goal
    ///
    /// - **Time parity vs `mimalloc` (upper of the paired 95% arm/`mi`
    ///   interval <= 1.10) was never met:** P606 slot 1 upper
    ///   1.1427556064440232 (`P606_SLOT1_COVERAGE_ARMS_RESULTS.md:169`);
    ///   P607 upper 1.1209018374333202
    ///   (`P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md:212`); P615 runs 1-3
    ///   CIs [1.075490, 1.102110] / [1.073444, 1.100306] /
    ///   [1.075435, 1.101944]
    ///   (`P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md:123,151,179`); letter
    ///   D fired in 3/3 P615 runs against the P607 upper (`...:502`).
    /// - **The memory dual-rule breach vs `mimalloc` remains — this preset
    ///   does NOT close card 162 memory goal:** P607 ratio 1.116334, median
    ///   peak 2,175,219,712 bytes vs `mi` 1,948,538,880 bytes, delta
    ///   +226,680,832 bytes (216.179688 MiB)
    ///   (`P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md:165`); P615 run 1
    ///   ratio 1.116319, +226,654,208 bytes (216.154297 MiB), run 2
    ///   1.116327 / +226,668,544 bytes (216.167969 MiB), run 3 1.116345 /
    ///   +226,705,408 bytes (216.203125 MiB)
    ///   (`P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md:214,242,270`). P614
    ///   diagnostics (n=5, NOT timing evidence) put the arm peak median at
    ///   2022.102 MiB vs `sefer` 1942.445 MiB and `mi` 1810.383 MiB
    ///   (`P614_LARGE_DENSE_RESIDUAL_GAP_READOUT.md:109-112`; peak delta
    ///   +211.719 MiB, ratio 1.116947, `:130`). The residual is kernel-side
    ///   in those diagnostics (kernel_ms median delta 10 ms of an 11.820 ms
    ///   wall residual = 84.6%, faults median delta 848; `...:126-129`), and
    ///   both dense handles A/B were closed as non-levers on `large_dense`
    ///   (outcome C in 3/3 P615 runs, `...:502`).
    ///
    /// # When NOT to use (measured prices)
    ///
    /// - **Sparse/guard scenarios pay a price:** P607 time vs `sefer`:
    ///   `large` 1.637771 [1.588436, 1.688639], `wild` 1.215554
    ///   [1.200627, 1.230667], `phase` 1.162642 [1.146403, 1.179111] — all
    ///   print `price, remains flag`
    ///   (`P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md:81,91,101`). Memory vs
    ///   `mi`: `wild` ratio 2.621576, delta +720,680,960 bytes (687.294922
    ///   MiB) BREACH; `phase` ratio 1.816258, delta +468,039,680 bytes
    ///   (446.357422 MiB) BREACH; `large` ratio 1.015250, delta +20,424,704
    ///   bytes (19.478516 MiB) no breach (`:175,185,195`). On the P615 host
    ///   class `wild` time is UNKNOWN (control anchor outside [0.98, 1.02]
    ///   in 3/3 runs; `...:313,502,514`).
    /// - **Do not use in memory-sensitive deployments** that cannot accept
    ///   the per-heap 2 GiB budget/headroom ceiling and the pool pin: up to
    ///   2 GiB cached Large bytes per heap plus the pinned small-pool
    ///   retention; see the guard memory breaches above.
    /// - **It is not a cost-free tuning knob:** shrinking the budget is a
    ///   measured time loss on `large_dense` — parity uppers rise from
    ///   1.1209018374333202 (2 GiB) to 1.1426456693207383 (1 GiB),
    ///   1.3059529569230048 (512 MiB), 1.869266359401489 (256 MiB);
    ///   headroom 512 MiB is 1.1864867353073842; the THP advised-bytes cap
    ///   arms are 3.0191624705192632 / 3.2583699644518616
    ///   (`P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md:265,288-290`).
    ///
    /// # Exact-reproduction scope (the judge pool pin)
    ///
    /// The exact reproduction of the measured arm holds only for a build
    /// that carries `small-pool-adaptive` with the judge escape hatch
    /// `WJ_SMALL_POOL_ADAPTIVE_OFF` unset (the recorded build shape:
    /// `examples/g1_wild_judge/thp.rs:202-217`). The library adaptive
    /// ceiling default is 64 segments / 256 MiB
    /// (`small_segment_pool_config.rs:72-75`), so the preset pins the
    /// measured 32 / 128 MiB. Under the judge env escape
    /// `WJ_SMALL_POOL_ADAPTIVE_OFF` set at compile time the judge pins its
    /// adaptive knobs to 4 segments / 16 MiB instead (`thp.rs:202-209`), so
    /// the preset differs there; in a build without `small-pool-adaptive`
    /// the adaptive fields are absent and the preset resolves the baseline
    /// 4 / 16 MiB only. All three cases are inert-or-absent outside the
    /// measured build shape; the measured evidence covers only it.
    ///
    /// # Interactions, first-config-wins and conflict counters
    ///
    /// The constructor returns `Self`, so explicit setters chained after it
    /// win (each setter overwrites its field):
    /// `large_dense(CachedPayloadDecommit::Keep).budget_bytes(x)`
    /// resolves `x`, and a later `.pool(...)` replaces the pool pin.
    /// Publication semantics are the existing ones: the first materialised
    /// config with an explicit large-THP knob publishes the whole tuple
    /// process-wide (write-once); a later differing tuple is ignored and
    /// counted once in the THP-tuple conflict counter
    /// (`AllocCore::dbg_thp_tuple_conflicts()`, `AllocStats::thp_tuple_conflicts`,
    /// `ThpRuntime::conflicts()`); identical re-publication adds none.
    /// Per-heap knobs (budget, headroom/decay config, mode, pool baseline/
    /// adaptive ceiling, depot budget) are first-claim-wins per registry
    /// slot: a differing re-claim of an already-materialised/recycled slot is
    /// absorbed and counted by `config_conflicts_total()`; an equal-value
    /// re-claim adds none. The counters are separate: a THP-only difference
    /// increments the tuple counter and NOT `config_conflicts_total()`
    /// (per-heap comparison covers large-cache/pool policy only); runtime
    /// THP policy setters are versioned updates, not tuple conflicts. The
    /// dense handles are `false` and remain closed on `large_dense` (outcome
    /// C, P615); enabling them is not promised to improve this preset.
    ///
    /// Design and evidence: `docs/perf/P620_LARGE_DENSE_PUBLIC_PARAMETER_DESIGN.md`.
    #[must_use]
    #[inline]
    pub const fn large_dense(choice: CachedPayloadDecommit) -> Self {
        let pool = SmallSegmentPoolConfig::new()
            .pool_segments(4)
            .pool_byte_cap(4 << 22);
        #[cfg(feature = "small-pool-adaptive")]
        let pool = pool
            .adaptive_pool_segments(32)
            .adaptive_pool_byte_cap(32 << 22);
        Self::new(choice)
            .budget_bytes(2 << 30)
            .headroom_bytes(2 << 30)
            .huge_page_mode(LargeThpMode::Always)
            .huge_page_block_min_bytes(256 << 10)
            .huge_page_extent(ThpExtent::UsablePrefix)
            .pool(pool)
    }
}
