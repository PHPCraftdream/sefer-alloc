# User-facing flags audit (task #355, 2026-12-09)

Docs-only audit of every user-facing configuration surface: what it is,
where it is defined in code, how well `README.md` and rustdoc cover it, what
gap remains, and what was done here or proposed next. **No executable code
was changed; source comments in the touched files were edited.** Manifest,
tests and scripts were not touched. Evidence tags: `[Code-derived]` (read
from the source tree), `(Measured)` (a linked perf report/board value),
`[Not measured]`.

Where this file refers to code locations it names the file and symbol
without numeric line offsets: those shift as the source evolves.

Legend for the last column: "docs unchanged" means existing coverage is
already adequate and was deliberately not rewritten.

## 1. Config types and fields

`LargeCacheConfig` is defined in
`crates/core/sefer-policy/src/large_cache_config.rs` (`pub struct`).
`SmallSegmentPoolConfig` is in
`crates/core/sefer-policy/src/small_segment_pool_config.rs`.
`Profile` is in `crates/core/sefer-policy/src/policy/profile.rs`.
The THP runtime types (`ThpTuple`, `HugePagePolicy`,
`HugePagePolicySnapshot`, `LargeThpGradient`) live under
`crates/core/sefer-policy/src/policy/large_thp_runtime/` and
`.../policy/large_thp/`. All of these are `#![forbid(unsafe_code)]` policy
types re-exported from the crate root under the allocator features.
[Code-derived]

Most `LargeCacheConfig` and `SmallSegmentPoolConfig` fields already carry
rustdoc on the field itself (definition site) and a README table row
(Configuration "Settings at a glance", "Parameters", "Where each setting's
memory sits", the per-feature tuning sections, and the two huge-page
sections). Those non-THP fields are recorded as "docs unchanged" — they
were NOT rewritten here. The THP surfaces below (the `huge_page_after_segments`
field, the six Large-THP tuple knobs and their public types, `Profile`, and
the Stage B runtime setter/getter and policy types) WERE touched by this
task: their rustdoc and the README (including the new `### Huge pages:
settings and when to enable them` summary subsection inside the existing
Large-block THP section) were updated, so their rows are marked "updated"
rather than "docs unchanged".

| setting | defined at | README / rustdoc coverage | gap | done here / next step |
|---|---|---|---|---|
| `LargeCacheConfig` (type) | `crates/core/sefer-policy/src/large_cache_config.rs` | README Configuration examples + Parameters table; rustdoc on every field | Note (from task #332 stage A): field-complete struct literals of this type are a source break when new public fields are added — documented in README Large-block THP section and CHANGELOG | docs unchanged; no action |
| `LargeCacheConfig::large_dense(choice)` (preset constructor, opt-in) | `crates/core/sefer-policy/src/large_cache_config/large_dense.rs` (child module of `large_cache_config.rs`, same inherent impl) | rustdoc covers composition/values, judge-layer scope, measured trade-off with cited figures, when-to-use / when-NOT, first-config-wins + both conflict counters, `Profile` orthogonality; README Settings row + Parameters row + dense-recipes when-to-use / when-NOT paragraph; CHANGELOG | none — default behavior unchanged (opt-in only, not in `production`; `Cargo.toml` untouched); exact reproduction scoped to the measured build shape (`small-pool-adaptive` with `WJ_SMALL_POOL_ADAPTIVE_OFF` unset); does not close card 162 memory goal; the signature takes the mandatory `CachedPayloadDecommit` choice since task #544 (P623) | **implemented task #537**: public `const fn` preset reproducing `p606_u256k`; three counterfactual tests `tests/p620_large_dense_preset_values.rs`, `tests/p620_default_unchanged.rs`, `tests/p620_preset_first_wins_conflicts.rs` (not run locally, CI); evidence-registry `evidence-src-stale` rows wait the single end-of-series EV-1 re-verification (owner 2026-12-20); signature updated to `large_dense(choice: CachedPayloadDecommit)` in task #544 (P623) |
| `decommit_cached_payload` (task #536, P619; mandatory choice since task #544, P623) | `crates/core/sefer-policy/src/large_cache_config/cached_payload_decommit.rs` (the `CachedPayloadDecommit { Keep, Release }` enum, mounted at the crate root) + `large_cache_config/decommit.rs` setter/`resolved_decommit_cached_payload()` + `dbg_resolved_decommit_cached_payload()`; `LargeCacheConfig` field `decommit_cached_payload: CachedPayloadDecommit`; no `DEFAULT_DECOMMIT_CACHED_PAYLOAD`; constructors require the choice (`LargeCacheConfig::new(choice)`, `large_dense(choice)`, `for_profile(profile, choice)`, `Profile::to_config(choice)`, `SeferAlloc::new(choice)`, `with_profile(profile, choice)`, `SeferConfig::new(choice)`, `SeferDenseConfig::new(choice)`, `AllocCore::new(choice)`/`new_with_owner(owner, choice)`); `.decommit_cached_payload(bool)` stays as an explicit override | README Settings-at-a-glance / Parameters / memory-sits rows + dedicated platform-semantics subsection; full rustdoc (mechanism, type, mandatory explicit choice `Keep`/`Release`, when to choose Release/Keep, P613 upper-bound figures, interactions, platform semantics, first-config-wins + `config_conflicts_total()`) | none — no default by owner decision 2026-12-21 | **updated task #544 (P623)**: mandatory explicit `CachedPayloadDecommit { Keep, Release }` choice with no default anywhere; README rows/subsection, CHANGELOG API entry + MIGRATION block, `docs/INTEGRATION.md`, appended P619 design update, card 168 update; tests `tests/p623_mandatory_decommit_choice.rs` + rewritten `tests/p619_decommit_flag_default_readback.rs`, `tests/p619_decommit_flag_no_range_no_clamp.rs` and `tests/p620_default_unchanged.rs`; evidence-registry `evidence-src-stale` rows wait the single end-of-series EV-1 re-verification (owner 2026-12-20 decision). Implementation landing (task #536): six `tests/p619_*` counterfactual tests, README rows + subsection, CHANGELOG Addition, card 168 update |
| `budget_bytes` | same file, field `Option<usize>` | README Parameters row + "Where each setting's memory sits" row + tuning-the-large-segment-cache row; rustdoc present | none material (unbounded vs adaptive-resolution difference is documented in both README tables) | docs unchanged |
| `headroom_bytes` | same file | README Parameters + memory-sits rows; rustdoc present ("anti-thrashing decay trigger/target, not a hard floor") | none | docs unchanged |
| `decay_interval_ms` | same file | README Parameters row incl. bounded catch-up; rustdoc present | none | docs unchanged |
| `decay_rate_percent` | same file | README Parameters row incl. `[1,100]` clamp and quiet-interval 75 % rule; rustdoc present | none | docs unchanged |
| `mode` (`LargeCacheMode`) | same file + `crates/core/sefer-policy` `LargeCacheMode` | README Parameters row; `#[non_exhaustive]` note in two README sections; rustdoc present | none | docs unchanged |
| `pool` (`SmallSegmentPoolConfig`) | same file, field + separate struct | README small-pool tuning section, settings table, memory-sits row | none | docs unchanged (see per-field rows below) |
| `depot_budget_bytes` | same file | README Parameters row + dedicated "Depot overflow budget" section; rustdoc present | none | docs unchanged |
| `route_pin_cache_slots` | same file | README Parameters row + dedicated "Foreign-free route pin cache" section | none | docs unchanged |
| `huge_page_after_segments` | same file | README "Transparent huge pages (Linux)" section + Parameters row + new summary subsection; rustdoc present | Evidence split now stated in the README: the CF3 threshold sweep (`docs/perf/CF3_HUGE_PAGE_THRESHOLD.md`) ran while the default was **16** and is evidence for the swept thresholds (0/1/4/16/64), not for the later move to `1`; the measured evidence FOR the default `1` is the P281 RP2 A/B (`docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md` §4.2–4.3). The RSS-sensitive alternative `0` and the former values (4 until 2026-12-03, 16 before) are stated | **updated this task**: field rustdoc refreshed; README gains the new `### Huge pages: settings and when to enable them` summary subsection carrying the evidence split (Parameters row and THP section unchanged) |
| `huge_page_mode` (`LargeThpMode`) | same file; type in `crates/core/sefer-policy/src/policy/large_thp/large_thp_mode.rs` | README "Large-block THP advice" section + Parameters row + new summary subsection; rustdoc present | none | **updated this task**: field and `LargeThpMode` rustdoc refreshed; README new summary subsection covers the mode semantics (existing advice section unchanged) |
| `huge_page_block_min_bytes` | same file | README Parameters row + THP bullet + new summary subsection; rustdoc present ("requested size", `0` = all eligible) | none | **updated this task**: field rustdoc refreshed; README new summary subsection restates the requested-size minimum (Parameters row and THP bullet unchanged) |
| `huge_page_realloc_min_bytes` | same file | README Parameters row + THP "Realloc chains" when-to-use row + summary subsection; rustdoc present (`Option<usize>`, `None` inherits the global minimum, `Some(0)` valid) | none — P410 measured only 1 MiB in a synthetic direct-call G1 judge; P609 installed-`#[global_allocator]` `realloc_x2_warm` (one host per job, installed global allocator layer; the cause of the residual gap is not established) measured `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173], `sefer/mi` 2.8516, `sefer_hpbmin1/mi` 1.4602 (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`), and its `sefer_rmmin1/sefer` 0.5246 [0.5200; 0.5291] (line 116); default remains `None` | **updated task #530**: field/setter/`HugePagePolicy`/`ThpTuple` rustdoc and README rows name the THP-tuple conflict counter (`ThpRuntime::conflicts()` / `dbg_thp_tuple_conflicts` / `AllocStats::thp_tuple_conflicts`) and its separation from `config_conflicts_total()`, add P609 measured figures with caveats and when-to-enable guidance; `tests/j13b_thp_publish_first_wins.rs` covers a differing `huge_page_realloc_min_bytes` second publication (one conflict, winner tuple kept) plus `config_conflicts_total()` unchanged and the identical-republication counterfactual |
| `huge_page_budget_bytes` | same file | README Parameters row + THP bullet; rustdoc present | none — the "advised-byte ledger, not RSS" distinction is now also stated in the new README summary subsection | **updated this task**: field rustdoc refreshed; README new summary subsection carries the ledger-not-RSS distinction (Parameters row and THP bullet unchanged) |
| `huge_page_gradient` (`LargeThpGradient`) | same file + `crates/core/sefer-policy/src/policy/large_thp/large_thp_gradient.rs` (and `.../large_thp/large_thp_curve.rs`, `LargeThpCurve`) | README THP "Gradient" bullet + Parameters row + new summary subsection; rustdoc present | none material (preset rates CAUTIOUS/EAGER/STEADY documented) | **updated this task**: field, `LargeThpGradient` and `LargeThpCurve` rustdoc refreshed; README new summary subsection names the gradient (existing Gradient bullet unchanged) |
| `huge_page_extent` (`ThpExtent`, task #332 stage A) | same file + `crates/core/sefer-policy/src/policy/large_thp_runtime/` | README THP extent bullet + Parameters row + new summary subsection; rustdoc present; source-break note present | none | **updated this task**: field and `ThpExtent` (`crates/core/sefer-policy/src/policy/large_thp_runtime/state/origin_config/thp_extent.rs`) rustdoc refreshed; README new summary subsection restates the extent semantics |
| `huge_page_origins` (`ThpOrigins`, task #332 stage A) | same file | README THP origins bullet + Parameters row + new summary subsection; rustdoc present; filter-precedes-advice documented in both | none | **updated this task**: field and `ThpOrigins` (`crates/core/sefer-policy/src/policy/large_thp_runtime/state/origin_config/thp_origins.rs`) rustdoc refreshed; README new summary subsection restates the origins filter |
| `SmallSegmentPoolConfig::pool_segments` | `crates/core/sefer-policy/src/small_segment_pool_config.rs` | README small-pool tuning + settings rows; rustdoc on field | none | docs unchanged |
| `SmallSegmentPoolConfig::pool_byte_cap` | same file | same | none | docs unchanged |
| `SmallSegmentPoolConfig::adaptive_pool_segments` (feature `small-pool-adaptive`) | same file, cfg-gated field | README small-pool tuning + settings rows state the 64-segment default and that baseline knobs do not bound it; rustdoc on field | none | docs unchanged |
| `SmallSegmentPoolConfig::adaptive_pool_byte_cap` (same feature) | same file | same, 256 MiB default documented | none | docs unchanged |
| `Profile` builder (`Profile::new().small_pool(..).large_cache(..)`) | `crates/core/sefer-policy/src/policy/profile.rs` | README "Named profiles" section with both axis tables | none — no THP measurements apply to `Profile` (the audit evidence for THP knobs is per-config, not per-profile), which the `Profile` rustdoc now states explicitly | **updated this task**: `Profile` (`crates/core/sefer-policy/src/policy/profile.rs`) rustdoc refreshed with that statement; the README named-profiles section is existing coverage and was deliberately not changed |
| `SmallPoolPolicy` axis | same file (via Profile) | README named-profiles table (Default 4/16, Throughput 8/32 with full measured-cost disclosure) | none | docs unchanged |
| `LargeCachePolicy` axis | same file (via Profile) | README named-profiles table (LowHeadroom / Trimmed64MiB / Default / DiverseTurnover with per-row measured costs) | none | docs unchanged |
| First-config-wins semantics | large-cache/pool per-heap "first claim wins"; THP tuple write-once; route-cache process-wide | README memory-sits paragraph + THP "Process-wide, first config wins as a whole" bullet | none | docs unchanged |
| Runtime THP policy setter `SeferAlloc::set_huge_page_policy` / `huge_page_policy()` (task #343 stage B) | `crates/core/sefer-policy/src/policy/large_thp_runtime/` (`HugePagePolicy`, `HugePagePolicySnapshot`) | README Large-block THP section (Stage B paragraph) + new summary subsection | cost/performance effect of the runtime setter and the Auto learner is unmeasured — recorded in README, and the README now explicitly separates "no dense Auto time GAIN" (measured) from "Auto/setter overhead" (unmeasured), plus the P358 short-lived-program caveat: the learner's valid evidence path is the owner-free release of pinned controls, so shorter-lived programs may not learn enough | **updated this task**: rustdoc of the runtime policy type `HugePagePolicy` (`crates/core/sefer-policy/src/policy/large_thp_runtime/`) refreshed to explicitly mark the setter/versioned-publication cost NOT measured (#367); the `HugePagePolicySnapshot` and `HugePagePolicyError` rustdoc is unchanged by this task; README says the same. The wrapper methods `SeferAlloc::set_huge_page_policy` / `SeferAlloc::huge_page_policy()` in `src/global/sefer_alloc/core.rs` remain unchanged, that file being protected under task #404 scope (task #403 excludes it); any direct wrapper-doc update needs that separate task. README Stage B paragraph + new summary subsection carry the unmeasured-overhead and short-lived-program caveats. Next step stays measurement (owner decision, OPEN_ITEMS item 163) |
| `HugePagePolicy` / `HugePagePolicySnapshot` / `HugePagePolicyError` (public runtime policy types, task #343 stage B) | `crates/core/sefer-policy/src/policy/large_thp_runtime/` (`thp_runtime.rs`, `mod.rs`; error type alongside), re-exported from the crate root | README Stage B paragraph + new summary subsection name the types and the versioned-snapshot semantics; type-level rustdoc present | none | **updated this task**: `HugePagePolicy` rustdoc refreshed (`HugePagePolicySnapshot` and `HugePagePolicyError` unchanged); README unchanged beyond the Stage B paragraph and new summary subsection already covering them |
| `ThpTuple` (write-once first-config tuple) | `crates/core/sefer-policy/src/policy/large_thp_runtime/thp_tuple.rs` | README THP "Process-wide, first config wins as a whole" bullet + new summary subsection; type rustdoc present incl. the task #332 stage-A source-break note | none | **updated this task**: `ThpTuple` rustdoc refreshed; README coverage existing and adequate |
| `ThpExtent` / `ThpOrigins` (task #332 stage A) | `crates/core/sefer-policy/src/policy/large_thp_runtime/state/origin_config/thp_extent.rs` and `.../origin_config/thp_origins.rs`, re-exported from the crate root | README extent/origins bullets + Parameters rows + new summary subsection; enum rustdoc present | none | **updated this task**: both enums' rustdoc refreshed; README new summary subsection restates their semantics |
| `LargeThpMode` | `crates/core/sefer-policy/src/policy/large_thp/large_thp_mode.rs`, re-exported from the crate root | README "Large-block THP advice" section + new summary subsection; enum rustdoc present | none | **updated this task**: rustdoc refreshed; README cross-referenced via the advice section |
| `LargeThpGradient` / `LargeThpCurve` | `crates/core/sefer-policy/src/policy/large_thp/large_thp_gradient.rs` and `.../large_thp/large_thp_curve.rs`, re-exported from the crate root | README THP "Gradient" bullet + new summary subsection; rustdoc present (presets and the closed-form curve shape) | none | **updated this task**: rustdoc of both types refreshed; README cross-referenced via the Gradient bullet |

## 2. Runtime API surface (not builder fields)

| setting | defined at | README / rustdoc coverage | gap | done here / next step |
|---|---|---|---|---|
| `SeferAlloc::new(choice)` / `with_config()` / `with_profile(profile, choice)` | `src/global/sefer_alloc/` | README Install, Basic usage, Configuration (mandatory `CachedPayloadDecommit` choice: `Keep` preserves previous default behavior, `Release` enables payload decommit) | none | docs updated in task #544 (P623): `SeferAlloc::new(choice)` / `with_profile(profile, choice)` take the mandatory `CachedPayloadDecommit` choice (no default) |
| `start_maintenance()` (fallible, process-lifetime worker) | `src/global/sefer_alloc/` | README Memory policy + Honest limitations | none | docs unchanged |
| `trim_current_thread()` | same | README Memory policy with measured RSS win citation | none | docs unchanged |
| `stats()` hit counters (`alloc-stats`) | registry slot storage | README Features matrix `alloc-stats` row | none | docs unchanged |
| `dbg_*` read-backs (`bench-internals`/`internals`) | crate internals | README "Reading the settings back" + THP read-back bullet | none (explicitly internal, not user config) | docs unchanged |
| Environment variables | none | README Configuration states the allocator is env-agnostic ("Want to set values from env / CLI / a config file? Read them in your own code …") | **confirmed: no allocator env vars remain in the public allocator source.** The five historic `SEFER_LARGE_CACHE_*` variables were removed when the const-builder config shipped; that removal is recorded in `CHANGELOG.md` ("Changed — const-builder config API replaces env vars (alloc-decommit)" and the "Env vars removed entirely" entry). The scan scope for this confirmation was the public allocator source (`src/` and `crates/core/`), not the whole repository; the remaining `SEFER_*`-style names in that scope (`SEFER_STRESS_*`, `RACE_REPRO_DEADLINE_SECS`) are test-harness knobs, not allocator configuration, and the list of remaining names is illustrative, not an exhaustive inventory claim. | confirmed, docs unchanged |

## 3. Cargo features audit

Source of truth: root `Cargo.toml` `[features]` (read for this audit; the
manifest was not modified). `[Code-derived]` throughout this section. There
are **exactly 33 root feature keys, including `default`** (as counted at
the time of this audit; **now 36** — see §3.3 below).

### 3.1 Feature inventory table (33 keys at audit time; 36 now — see §3.3)

README status vocabulary: **row** = dedicated row in the README Features
matrix; **note** = named in the README Feature-inventory note;
**prose only** = appears in README prose / the `production` row's
"pulls in" column but has no dedicated row and no inventory-note mention;
**alias** = manifest alias key with no feature of its own.

| feature key | in root `[features]` | README status | remaining gap / action |
|---|---|---|---|
| `default` | yes (`= ["std"]`) | row (dedicated row explaining the alias) | none: alias documented |
| `free-route-bank-first` | yes | row (opt-in experimental own-free lane probe order; NO-GO on instrumented builds; not application API) | none |
| `free-lane-own-bank` | yes | row (opt-in one-lookup own-free lane with the compact bank; not in `production`, no measurement of the code in the tree; prototype builds: P630) | none |
| `production-fast` | yes | row (opt-in combinator: `production` + `small-lane-batch` + `peak-retention` + `dense-large-huge` + `windows-64k-pages` + `class-run-records`, every speedup that costs memory behind one switch; owner decision 2026-12-22) | none |
| `small-lane-batch` | yes | row (opt-in bundle: 64-slot magazine, grouped free-list links, issue prefetch; implies `free-lane-own-bank`; not in `production`, no measurement of the code in the tree; prototype builds: P630) | none |
| `deep-magazine` | yes | row (opt-in: 128-slot magazine for 16..144 B, exchange stays 64; implies `small-lane-batch`; in no bundle, not measured; memory cost stated) | none |
| `windows-64k-pages` | yes | row (opt-in 64 KiB pages for ordinary small segments on 64-bit Windows, from the 33rd segment of the process, set by `windows_64k_pages_after_segments`; memory cost stated; part of `production-fast`, not of `production`) | none |
| `windows-large-spans` | yes | row (opt-in smaller Large spans on Windows; in neither `production` nor `production-fast`; `docs/perf/P652_WINDOWS_LARGE_SPANS_RESULTS.md`) | none |
| `windows-large-64k-pages` | yes | row (task #595: opt-in 64 KiB pages for Large mappings of densely written heaps on 64-bit Windows, behind the density gate; memory cost stated; in no bundle) | none |
| `peak-retention` | yes | row (opt-in bounded retention up to the heap's recent peak, process budget 768 MiB unless `LargeCacheConfig::peak_retention_bytes` sets it; part of `production-fast`, not of `production`; not measured) | none |
| `class-run-records` | yes | row (opt-in class record per carved run below 1 KiB; part of `production-fast`, not of `production`) | none |
| `dense-large-huge` | yes | row (opt-in per-heap density gate for Large huge-page advice, task #592; Linux with THP `madvise`; part of `production-fast`, not of `production`) | none |
| `large-region` | yes | row (task #589: Large blocks in shared regions on 64-bit Linux, mode `Auto` (default, behind the density gate), `Always` or `Off`; not measured; implies `dense-large-huge` and `peak-retention`; in neither `production` nor `production-fast`) | none |
| `compact-segment-prefix` | yes | row (in `production` since task #473; effective-layout gate: misuse-checks/hardened/debug/Miri/Kani keep the full StateByte fallback; actual compact layout release-only; measured by P504 and the same-job slots of task #473) | none |
| `std` | yes | row | none |
| `experimental` | yes | row | none |
| `pinning` | yes | row | none |
| `alloc-core` | yes | row | none |
| `alloc-xthread` | yes | row | none |
| `alloc-global` | yes | row | none |
| `exact-object-proto` | yes | row (opt-in prototype, not production; not application API) | none |
| `batch-api` | yes | row | none |
| `page-map-diag` | yes | row (diagnostic-only PageMap write gating; test oracle, not application API) | none |
| `alloc-decommit` | yes | row | none |
| `exact-span-large` | yes | row (experimental Large-span sizing; item 28 CONDITIONAL-GO not promoted; cost not measured in README) | none |
| `large-reserved-capacity` | yes | row (same experimental pair as above; Windows-gated effect, overridden by `numa-aware`) | none |
| `large-cache-extended` | yes | row (consumer-relevant: production member via `large-cache-adaptive`; bundle inclusion caveated in the row) | none |
| `large-cache-adaptive` | yes | row | none |
| `large-cache-idle-release` | yes | row (opt-in owner-idle Large-cache release; NOT production; P422 measurement, no GO) | none |
| `carve-first` | yes | row (opt-in experimental prototype; NOT production; P419 memory warning carried) | none |
| `small-pool-adaptive` | yes | row | none |
| `fastbin` | yes | row | none |
| `misuse-checks` | yes | row | none |
| `production` | yes | row (exact eight-feature list stated in the note) | none |
| `internals` | yes | row | none |
| `alloc-stats` | yes | row | none |
| `bench-internals` | yes | row | none |
| `medium-classes` | yes | row (experimental exact medium size classes) | none |
| `medium-classes-wide` | yes | row (same experimental pair) | none |
| `alloc-segment-directory` | yes | row (consumer-relevant: production member since R8-3; bundle inclusion caveated in the row) | none |
| `hardened` | yes | row | none |
| `numa-aware` | yes | row | none |
| `numa-aware-mock` | yes | row (test-only marker; not application API) | none |
| `alloc-lazy-commit` | yes | row (pure alias for `primordial-lazy-commit` + `small-segment-lazy-commit`) | none |
| `primordial-lazy-commit` | yes | row (in `production` since R12-9; bundle inclusion stated in the row) | none |
| `small-segment-lazy-commit` | yes | row (opt-in only, R8-10 NO-GO as default; measured 50–75x syscall cost stated) | none |
| `lazy-commit-fault-injection` | yes | row (test fixture; not application API) | none |
| `virgin-zero-skip` | yes | row (experimental; miri-withheld; requires `alloc-decommit`) | none |

Counting: the matrix had **33 dedicated rows, one per manifest key,
including `default`** — **0 row-less keys** at the time of this audit
(**now 36 rows against 36 keys**, still 0 row-less; see §3.3). The 15 rows added by this
docs-only update (18 pre-existing rows kept unchanged) are `default`,
`exact-object-proto`, `page-map-diag`, `exact-span-large`,
`large-reserved-capacity`, `large-cache-extended`, `medium-classes`,
`medium-classes-wide`, `alloc-segment-directory`, `numa-aware-mock`,
`alloc-lazy-commit`, `primordial-lazy-commit`,
`small-segment-lazy-commit`, `lazy-commit-fault-injection` and
`virgin-zero-skip`. [Code-derived]

The exact `production` list is
`alloc-global + alloc-xthread + alloc-decommit + fastbin +
alloc-segment-directory + primordial-lazy-commit + large-cache-adaptive +
small-pool-adaptive` (eight features; diagnostics `alloc-stats`,
`internals`, `bench-internals` are deliberately excluded).
[Code-derived]

### 3.2 Categories

- **Default:** `std` (via `default`). Everything else is opt-in.
  [Code-derived]
- **Production (all eight, none default):** as listed above.
  [Code-derived]
  Note on classification vocabulary: `production` itself is a **bundle**
  (an eight-member feature aggregation with its own matrix row) and is not
  itself classified as a consumer-relevant opt-in member — its eight
  members are, each in their own row. `default` is a manifest **alias**
  (`default = ["std"]`) with no feature of its own, documented as such in
  its dedicated row; `std` is the only real default-enabled feature.
- **Consumer-relevant opt-in, with a dedicated README matrix row:**
  `alloc-core`, `alloc-xthread`, `alloc-global`, `alloc-decommit`,
  `alloc-segment-directory`, `fastbin`, `primordial-lazy-commit`,
  `small-segment-lazy-commit`, `alloc-lazy-commit` (alias),
  `large-cache-extended`, `large-cache-adaptive`, `small-pool-adaptive`,
  `exact-span-large`, `large-reserved-capacity`, `medium-classes`,
  `medium-classes-wide`, `virgin-zero-skip`, `numa-aware`, `hardened`,
  `misuse-checks`, `alloc-stats`, `experimental`, `pinning`, `batch-api`
  (plus the `production` row and the `std` / `default` rows).
- **Internal/diagnostic, with a row** (`internals`, `bench-internals`,
  `page-map-diag`) and **test-only, with a row** (`numa-aware-mock`,
  `lazy-commit-fault-injection`): each row explicitly marks the feature
  as internal / test-only and not application API. [Code-derived]

**Inventory status (was a discrepancy, now resolved):** the README
"Features matrix" had **33 rows against 33 manifest keys** (`default`
included) — **0 row-less keys** at the time of this audit (**now 36
rows against 36 keys**; see §3.3). The former "Feature-inventory note"
now states the exact counts — **33 keys / 33 rows incl. the `default`
alias / 0 row-less keys** at audit time (historical figure; the current
README note reads **36 keys / 36 rows / 0 row-less** after tasks
#388/#391/#444 added keys — see §3.3) — and categorises the keys (default alias,
production bundle, consumer-relevant opt-in, internal/diagnostic,
test-only) instead of listing row-less gaps. The full per-key table is
in §3.1 above. The script/manifest was deliberately not changed.
[Code-derived]

### 3.3 Mirror features in subcrates (added by task #403, docs-only)

Note on the §3.1 counts: the "exactly 33 root feature keys" figure and the
§3.1 table predate tasks #388 and #391 — the root manifest now has **36
keys** (`carve-first`, `large-cache-idle-release` and
`compact-segment-prefix` were added later) and the README matrix has since
been extended to match: **36 rows against 36 keys, 0 row-less** (verified
2026-12-14; the `production` bundle row is
bold-formatted rather than backticked). [Code-derived]

The root features `carve-first`, `large-cache-idle-release`,
`compact-segment-prefix` and `large-cache-adaptive` are mirrored 1:1 into the subcrate manifests
that actually need them (a cfg gate in moved sources or a forwarding
target) — **mirror rows exist only where needed, not in every
subcrate** (e.g. `sefer-policy` has no `carve-first` feature; see the
table below). Each listed mirror keeps every
`#[cfg(feature = ...)]` inside the moved sources evaluating identically to
when they lived in the root crate. None of these mirrors is on by default;
`large-cache-idle-release` and `carve-first` are never part of
`production`; `compact-segment-prefix` is part of `production` since task #473, and its
actual compact layout is release-only (incompatible profiles fall back to the
full StateByte layout); `large-cache-adaptive` is a `production` member only
via the root bundle. [Code-derived]

| subcrate feature | mirrors | purpose |
|---|---|---|
| `sefer-policy/large-cache-idle-release` | root `large-cache-idle-release` | gates `LargeCacheMode::IdleRelease` and `LargeCacheConfig::release_after_idle()` inside sefer-policy exactly as the root feature gates them there (tasks #391/#422, P416/P422); deliberately not selectable under `large-cache-adaptive` or `numa-aware` (unreviewed state interaction / distinct reservation path) |
| `sefer-policy/large-cache-adaptive` | root `large-cache-adaptive` (weak forward) | no code gate of its own in sefer-policy; exists so the idle-release cfg predicate `all(feature = "large-cache-idle-release", not(feature = "large-cache-adaptive"), not(feature = "numa-aware"))` is decidable there |
| `sefer-registry/carve-first` | root `carve-first` (weak forward `sefer-registry?/carve-first`) | task #388 leaf feature: gates the registry-side carve-first flag plumbing; requires `alloc-decommit` + `fastbin` |
| `sefer-registry/large-cache-idle-release` | root `large-cache-idle-release` | same idle-release gate for the registry sources; requires `alloc-decommit` |
| `sefer-registry/large-cache-adaptive` | root `large-cache-adaptive` | feature-mesh mirror of the adaptive gate (implies the registry `large-cache-extended` mirror) |
| `sefer-alloc-core/carve-first`, `sefer-alloc-core/large-cache-idle-release`, `sefer-alloc-core/large-cache-adaptive`, `sefer-segment/large-cache-adaptive` | root, forwarded 1:1 | same gates in the moved core/segment sources; the core idle-release mirror also forwards `aligned-vmem?/large-cache-idle-release` |
| `sefer-segment/compact-segment-prefix`, `sefer-alloc-core/compact-segment-prefix`, `sefer-registry/compact-segment-prefix` | root `compact-segment-prefix` (weak forwards) | task #444 effective-layout gate in the moved segment/core/registry sources; requires `alloc-core`; the actual compact layout is release-only, while `misuse-checks`/`hardened`/debug assertions/Miri/Kani are accepted and select the original full StateByte fallback |
| `sefer-segment/free-lane-own-bank`, `sefer-alloc-core/free-lane-own-bank`, `sefer-registry/free-lane-own-bank` | root `free-lane-own-bank` (weak forwards; alloc-core also enables the segment one) | compact own-segment bank layout (segment), its primordial slot (alloc-core) and the one-lookup own-free lane (registry) |
| `aligned-vmem/windows-64k-pages`, `sefer-platform/windows-64k-pages`, `sefer-alloc-core/windows-64k-pages`, `sefer-policy/windows-64k-pages` | root `windows-64k-pages` | `VirtualAlloc2(MEM_64K_PAGES)` backend (aligned-vmem), the small-segment constructor (sefer-platform), its call site (alloc-core) and the threshold setting (sefer-policy) |
| `sefer-platform/windows-large-spans`, `sefer-alloc-core/windows-large-spans` | root `windows-large-spans` | the non-rounding Large span constructor (sefer-platform) and the rounding rule (alloc-core) |
| `sefer-alloc-core/windows-large-64k-pages` | root `windows-large-64k-pages` (weak forward) | the gate on Windows and the Large reservation that follows it |
| `sefer-alloc-core/small-lane-batch`, `sefer-registry/small-lane-batch` | root `small-lane-batch` (weak forwards; the registry one also forwards to alloc-core) | u64 virgin mask, grouped free-list links and the prefetch primitive (alloc-core); 64-slot magazine, depot shape and issue prefetch (registry); both inert under `hardened` |
| `sefer-registry/deep-magazine` | root `deep-magazine` (weak forward) | 128-slot magazine for 16..144 B, 64-pointer depot exchange; inert under `hardened` |
| `sefer-policy/peak-retention`, `sefer-alloc-core/peak-retention`, `sefer-registry/peak-retention` | root `peak-retention` (weak forwards; the alloc-core one also enables the policy one) | config resolution and the process budget (policy), pool and Large-cache shares (alloc-core), feature mirror for the diagnostic forwarder (registry) |
| `sefer-segment/class-run-records` | root `class-run-records` (weak forward) | run words in the small sidecar and the run-level prepare/issue paths |
| `sefer-alloc-core/dense-large-huge`, `sefer-registry/dense-large-huge` | root `dense-large-huge` (weak forwards) | the gate, its field and the advice hook (alloc-core); gate reset at thread exit and the diagnostic forwarder (registry) |
| `sefer-policy/large-region`, `sefer-segment/large-region`, `sefer-alloc-core/large-region`, `sefer-registry/large-region` | root `large-region` (weak forwards) | config types and resolution (policy), the regions (alloc-core), run registration and run route keys (segment), heap size pin and diagnostic forwarder (registry) |
| `sefer-policy/carve-first` — **absent, not required** | none — root `carve-first` does not forward it (root forwards only `sefer-alloc-core?/carve-first` and `sefer-registry?/carve-first`) | no `carve-first` cfg source exists anywhere in sefer-policy sources, so no mirror is needed; deliberately not added |
| `aligned-vmem/large-cache-idle-release` (diagnostic) | root (direct weak forward `aligned-vmem?/large-cache-idle-release`) and via sefer-alloc-core | task #391 stage 2 diagnostic mirror: it carries no allocator logic, only a `#[cfg(feature = "large-cache-idle-release")]` switch in the bench event stream (`crates/platform/aligned-vmem/src/bench_internals/advice/stream/event.rs`) that selects release-cause attribution (`AdviceReleaseCause`, pending-tag thread-local, version-2 tagged RELEASED encoding, `ENCODING_VERSION == 2`) on exactly when the owner's idle-release feature is enabled; off = legacy untagged `ENCODING_VERSION == 1` path |

2026-12-22 (task #578): `peak-retention` added; it has a README row.

2026-12-23 (task #579): `class-run-records` added; it has a README row.
2026-12-23 (task #592): `dense-large-huge` added; it has a README row.
2026-12-23 (task #589): `large-region` added; it has a README row.
2026-12-23 (task #595): `windows-large-64k-pages` added; it has a README row.

2026-12-22 (task #568): the manifest has 39 root keys and the README matrix
39 rows. [Code-derived]

2026-12-22 (task #572): the manifest has 41 root keys and the README matrix
41 rows. [Code-derived]

## 4. Remaining gaps and proposed next steps

1. **Dense Large vs mimalloc (OPEN_ITEMS item 162, task #354):** no measured
   Sefer configuration brings `large_dense` within 1.1 of mimalloc. The
   exact board facts: P353's base `b`/mi spans 1.7937–3.0820 across its six
   runs, but the P353 board contains a lower best-ARM point
   (`thp2`/mi 1.6512, run 2); P358's best point on any arm is `thp2`/mi
   1.6752, and every P358 arm remained > 1.1. The README states these
   numbers. Item 162's next trigger is RESEARCH into a medium-Large
   pool/arena evaluated under the owner RSS guard — it remains OPEN and is
   not a simple owner choice among already-measured recommendations.
2. **P350/P337 realloc-move advice (item 161):** P350 observed zero advice
   attempts in all 504 RM telemetry RECORDS (not "launches") and does not
   establish actual moved-realloc counts or sizes; P337's x2 result is
   narrow — `sefer-realloc-move`/`sefer` 0.554–0.580 cold / 0.503–0.532
   warm in the measured P313 cells, with NO G1 workload and NO RSS guard —
   and the README now says exactly this. **Next step:** owner decision on
   the explicit/manual knob only; no measurement ask per item 161's
   trigger.
3. **P358 Auto/UsablePrefix (item 163):** P353's controls passed the RSS
   guard in every measured cell and P358's Auto arms passed every measured
   guard cell (`wild` auto2 ratio 1.4386–1.4388 stays within the rule only
   via the delta arm: +52.25..+52.28 MiB); UsablePrefix/2 MiB-minimum arms
   violate the guard on sparse `large` RSS; dense has no Auto time gain;
   defaults unchanged. The README also separates "no dense Auto gain"
   (measured) from "Auto/setter overhead" (unmeasured) and states the
   short-lived-program caveat: the learner's valid evidence is the
   owner-free release of pinned controls, so shorter-lived programs may
   not learn enough. **Next step:** owner decisions on the documentation
   stance (now taken here) and the RSS guard.
4. **Feature matrix completeness (CLOSED here):** the matrix now covers
   all 33 manifest keys exactly once at the time of this audit (33 rows
   incl. `default`; 0 row-less keys; since grown to **36 rows against 36
   keys**, see §3.3), and the README inventory note states the exact counts and
   categories. A future mechanical cross-check (script asserting README
   row keys == `Cargo.toml` `[features]` keys, out of scope for this
   docs-only task) could keep the matrix in sync with the manifest going
   forward.
5. **Unmeasured surfaces, unchanged:** Android THP support (code-supported,
   unmeasured), the runtime setter and Auto learner cost. On workload
   shape: `wild` and `phase` (genuine mixed small+large G1 shapes) ARE
   measured in P353/P358; what is unmeasured is any application-specific
   mix beyond those shapes — the README now says "application-specific mix
   unmeasured", not "no mixed-shape measurement". Each remaining surface is
   tagged `[Not measured]` in the README where it is claimed.
