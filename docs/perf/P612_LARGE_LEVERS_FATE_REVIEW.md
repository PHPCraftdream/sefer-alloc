# P612 — Analytical review: the fate of `prefer_used_large_prefix` and the duplicated Large-cache best-fit

Task #505. Analysis-only: no benchmarks, no code changes, no dispatch. Runtime
and defaults are unchanged. All facts are read from this repository at
`origin/main`-based branch `p718-large-fate-20261219`; every claim carries a
`file:line` citation or an explicit "no measurement" statement.

## 1. Code facts

### 1.1 Where things live

- The Handle B flag cell: `crates/core/sefer-alloc-core/src/alloc_core/large_dense_flags.rs:52-54`
  (three-state first-config-wins cell), publication
  `publish_prefer_used_large_prefix` `:206`, default-chain settle
  `publish_prefer_used_large_prefix_if_unset` `:259`, readback
  `prefer_used_large_prefix_enabled()` `:279` (one Acquire load).
- The OFF selector: `large_cache_best_fit`,
  `crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache.rs:103`,
  `#[cfg(all(feature = "alloc-decommit", not(feature = "large-dense-levers")))]`
  `:101`, marked `#[inline]` to keep the feature-off production loop inlined at
  its single call site.
- The ON-capable selector: `large_cache_dense_best_fit`,
  `alloc_core_large_cache.rs:179`, `#[cfg(feature = "large-dense-levers")]`
  `:178`. NOT `#[inline]`.
- The dispatch point: `alloc_large` cache arm,
  `crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs:344-347`
  — under `large-dense-levers` the dense twin is called, otherwise the OFF
  twin. `align < SEGMENT` gate at `alloc_core_large.rs:333`; the scan moved
  here from `alloc_core_large.rs` as a structure-limit split (comment
  `alloc_core_large.rs:340-343`).
- The payload-prefix history field: `CachedLarge::payload_prefix`
  (`alloc_core/alloc_core/alloc_core_impl.rs:274`, feature-gated), written at
  deposit time from the request that ends residency
  (`alloc_core_large.rs:980` — `payload_prefix: hdr.large_size as u64`) and at
  the mem-route deposit (`mem_impl.rs:660`); resets when the cache reservation
  is released (doc `README.md:737`).
- Process-level publication sites (first-config-wins, after a successful cold
  TLS bind or fallback materialisation):
  `crates/core/sefer-registry/src/fallback.rs:402,410,602,661`,
  `fallback/fallback_carve.rs:109`, `fallback/fallback_dense.rs:54`.
- The public config face: `SeferDenseConfig` /
  `SeferAlloc::with_dense_config` (task #427, P481; CHANGELOG.md:95). Per
  design no field was added to the public `LargeCacheConfig` or `SeferConfig`
  (CHANGELOG.md:95, "Per P395 §6").

### 1.2 Who calls what, under which features

- `large-dense-levers` is a root feature (Cargo.toml:558) implying
  `alloc-global + alloc-decommit` and forwarding weakly to the leaf crates. It
  is NOT in `production` (Cargo.toml:561) and not in `default` (Cargo.toml:161
  root `default = ["std"]` for the leaf; root crate default unchanged). README
  documents it as "off; experimental, NOT in `production`; `--all-features`
  pulls it" (README.md:2069).
- Without the feature, both the flag module, the dense twin, the tie-break
  helper and the config type are cfg-excluded (README.md:2069; confirmed by
  the `#[cfg]` gates above).
- With the feature ON and the handle OFF (the default chain settles both cells
  to `false`, CHANGELOG.md:95), the dense twin runs but its equal-prefix arm
  never fires and the result is exactly the historical first-slot tie-break
  (`alloc_core_large_cache.rs:155-158`); cost is one Acquire flag load per
  large allocation (README.md:2069).
- The four P481 test targets require `large-dense-levers + internals +
  bench-internals` (Cargo.toml:3117-3132; classification row
  `docs/perf/TEST_TARGET_CLASSIFICATION_20261115.md:1642`).

### 1.3 Algorithmic differences and literal duplication

Both selectors share, literally:
- Eligibility: `slot.usable_size >= usable && slot.usable_size <=
  usable.saturating_mul(LARGE_CACHE_SIZE_FACTOR)` — the size-ratio bound
  ("big enough, not wastefully large", comment `alloc_core_large.rs:327-331`).
- Smallest-`usable_size` best-fit minimisation and lowest-index-first
  traversal of occupied slots (bitmask walk without `large-cache-extended`
  `alloc_core_large_cache.rs:113-127/220-228`; `large_cache_occupied_slots()`
  iteration with the extension `:128-145/229-250`).

They differ in:
- Tie-break: OFF keeps the historical first slot (strict `<` update,
  `alloc_core_large_cache.rs:120`); the dense twin adds, only while the ON
  selector is active, an equal-`usable_size` arm taking the GREATEST
  `payload_prefix`, equal histories keeping the first slot
  (`alloc_core_large_cache.rs:207-215`).
- Adaptive early exit: OFF breaks on exact fit under `large-cache-adaptive`
  (`alloc_core_large_cache.rs:139-142`); the dense twin suppresses that break
  while the selector is ON so every equal candidate is considered, and keeps
  it byte-exactly while OFF (`:240-246`, NOTE `:168-177`).
- Return shape and accounting: the dense twin returns
  `(Option<usize>, Option<bool>)` — the second element is the per-hit
  deviation signal feeding `P481_PREFIX_TIE_DEVIATIONS` via
  `note_prefix_hit` (`alloc_core_large_cache.rs:160-166`); the OFF twin
  returns `Option<usize>`.
- THP/prefault: neither selector runs THP advice — on a cache hit
  `span_usable` is carried forward from the cached slot, not recomputed, and
  no advice re-runs (`alloc_core_large.rs:386-392`, Bug #134 comment;
  P609 diagnosis `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md:31`).
  The Handle A prefault call site is on the fresh path, independent of the
  selector. `large_cache_dense_best_fit` performs no OS work.
- The adaptive eviction helper is NOT a third implementation: it consumes the
  same eligibility/accounting for an evicted span
  (`docs/perf/P452_EXPERIMENTAL_DIAGNOSTICS_AUDIT.md:82`).

Prior independent audit verdict: P452 recommends keeping both implementations
until a standalone differential test exists, then extracting a common core
only in a separate PR behind an exact base/head `ghost_zero_cost_probe.rs`
`production` proof (P452:84). The OFF twin is already the verbatim historical
scan moved at the 1000-line cap (`alloc_core_large_cache.rs:92-94`).

### 1.4 Test coverage

- `tests/p481_prefer_used_large_prefix.rs` (134 lines): one deterministic
  test of the ON choice among two equal best-fit candidates (greater prefix
  wins, deviation counter == 1) and the equal-history first-slot tie
  (deviation == 0); `#![cfg]` header `:1-9` excludes `carve-first`,
  `numa-aware`, `exact-span-large`, `miri`.
- `tests/p481_dense_defaults_off.rs` (151 lines): pins the OFF invariance
  (zero counters) in a fresh process; `tests/p481_dense_config_first_wins.rs`
  (123 lines): publication semantics; `tests/p481_prefault_fresh_large.rs`
  (137 lines): Handle A.
- P452 audit (P452:80): "not a differential proof of both selectors" — there
  is NO test that runs the same deterministic fixture with feature absent,
  feature ON/handle OFF, and feature ON/handle ON and compares the chosen
  slot/miss/deviation effects across inclusive bounds, holes, base+extension,
  adaptive states, and exact-fit early-break cases. Counterfactual
  (feature-off vs feature-on/OFF) equivalence is therefore pinned only by
  construction/`#[inline]` intent, not by a test.
- No test exercises the dense twin under `large-cache-adaptive` ON-selector
  suppression combined with `large-cache-extended` in one fixture (per the
  cfg matrix above; no such file exists under `tests/`).

### 1.5 Documentation

- README.md:737 (Handle B settings row), README.md:2069 (`large-dense-levers`
  feature-table row, "no performance or RSS benefit is claimed"),
  CHANGELOG.md:95-98, Cargo.toml:544-558 comments. `docs/USER_FLAGS_AUDIT.md`
  contains NO row for `prefer_used_large_prefix` / `prefault_fresh_large` /
  `large-dense-levers` (checked by grep — the audit file has no matching
  line); the flag is documented in README instead. P429 design
  `docs/perf/P429_LARGE_DENSE_LEVERS_DESIGN.md:50,202`; P455 research
  `docs/perf/P455_LARGE_DENSE_REMAINING_LEVERS_RESEARCH.md:31`.

### 1.6 Production membership

None of it is in `production` (Cargo.toml:561 lists the bundle without
`large-dense-levers`; README.md:2069 states it explicitly; P452:82 "it does
not include `large-dense-levers`").

## 2. Value data (repository numbers only)

### 2.1 Where the lever was measured

- P600 (task #480, CI run `49799437616`, one host per scenario; arm C
  `sefer_stack_c` = stack B + `prefer_used_large_prefix(true)`,
  `docs/perf/p600/p600_shell_emul.py:35`): dense `large_dense` win-vs-`sefer`
  uppers A 0.894388 / B 0.844761 / C 0.836428, none at `mi` parity (uppers
  1.497550 / 1.407350 / 1.394350); additivity contrast spans 0 on `phase`;
  `docs/perf/OPEN_ITEMS_ARCHIVE.md:911`.
- P601 (task #481, CI run `49927553310`, one host per scenario; arm
  `sefer_thp2_cache2g_prefix` = `sefer_thp2_cache2g` + ONLY the prefix handle,
  `docs/perf/P601_DENSE_NO_PREFAULT_DESIGN.md:24` item 6 and
  `P605_LARGE_ADVICE_COVERAGE_CODE_READING.md:43`): on `large_dense`
  `sefer_thp2_cache2g` ratio 0.749627 [0.739706, 0.759682] vs
  `sefer_thp2_cache2g_prefix` 0.744857 [0.732481, 0.757443] — the intervals
  OVERLAP, so the prefix delta is not significant at this power
  (`docs/perf/P601_DENSE_NO_PREFAULT_RESULTS_summary.csv` rows 5-6). Memory
  delta on `large_dense`: prefix arm 135659520 B vs plain 149383168 B — the
  prefix arm is not worse on memory in this cell (same CSV). On sparse
  `large` the prefix arm pays a slightly higher guard price than the plain
  stack (1.131950 [1.103475, 1.161159] vs 1.105780 [1.075399, 1.137018],
  both "price, remains flag"; same CSV rows 13-14). Activation oracle: prefix
  hits > 0 where diagnostics active; `docs/perf/OPEN_ITEMS_ARCHIVE.md:913`.
- P602 attribution (task, one host; `docs/perf/P602_DENSE_RESIDUAL_GAP_
  ATTRIBUTION.md:199-203`): the prefix arm has the LOWEST faults/mi ratio of
  the five lever arms (86.749 first run, 86.641 replicate = medians
  138018/1591 and 138019/1593), i.e. it reduced fault pressure relative to
  the other arms, but the report explicitly states the data CANNOT
  distinguish which lever-configuration change would reduce faults further
  (`P602...md:37`).
- P606: the used-prefix lever is deliberately EXCLUDED from the coverage
  stack (`CONFIG_C` only) and the P606 deltas are recorded as clean of it
  (`docs/perf/P606_COVERAGE_LEVER_ARMS_DESIGN.md:182`).
- P607 design: new arms are one-or-two-setter deltas on `P606::CONFIG_U256K`
  via the same `SeferDenseConfig` publication
  (`docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_DESIGN.md:134`) — the lever
  stays part of the planned experiment surface.
- Mechanism evidence P600 (archive:911 and
  `docs/perf/P600_STACKED_DENSE_LEVERS_RESULTS.md:33`): stack C's independent
  P381 delta equals its P481 prefix hits (19090 on `large`), deviations
  (13199) ≤ hits — the selector really deviates tie-breaks in the field, and
  P481 deltas are nonnegative everywhere.

### 2.2 Summary of what the data show

- The handle is never the deciding factor for parity: every stack containing
  it still loses to mimalloc on `large_dense` by ~1.4-2.9x (P600/P601 uppers;
  card 162 stays OPEN, `docs/perf/OPEN_ITEMS.md:324-338`).
- Its isolated effect is small and NOT statistically separated in the one
  experiment that isolated it (P601 prefix vs no-prefix: overlapping
  intervals), direction favourable on `large_dense` time and neutral-to-
  favourable on dense memory, slightly unfavourable on sparse `large` guard
  time. Caveats: one host per scenario, hosts not comparable, `phase`
  controls UNKNOWN, prefault-bearing stacks pay guard prices
  (archive:911/913).
- Direct comparison of the two best-fit IMPLEMENTATIONS (OFF twin vs dense
  twin byte/behaviour equivalence, or an Ir/codegen comparison): NO
  MEASUREMENT. Nothing in `docs/perf` compares `large_cache_best_fit` vs
  `large_cache_dense_best_fit` as implementations; P452 explicitly notes the
  existing tests do not establish equivalence and demands the
  `ghost_zero_cost_probe.rs` normalized-`.text` + Callgrind Ir check before
  any extraction (P452:84).

## 3. Decision matrix

Options for (a) the flag and (b) the twin. Change sizes are code-reading
estimates, not measurements.

| Option | Code change (estimate) | Risk | What turns red without runs | What is lost | API/semver | Needs a separate slot? |
|---|---|---|---|---|---|---|
| Keep as is (opt-in) | none | none | nothing | nothing | none — feature off, not in `production` | no |
| Delete the flag (and Handle A with it, or alone) | remove `SeferDenseConfig` field+constructor arm, `large_dense_flags` cell(s), dense twin arm/whole twin, 4 `tests/p481_*` files + 4 `[[test]]` sections, README rows (`README.md:737,2069`), CHANGELOG stays untouched, publication sites in `fallback.rs`/`fallback_carve.rs`/`fallback_dense.rs`; moderate-large, multi-crate | medium: wide cfg surface, easy to strand a cfg path; removal of a documented opt-in users may already use | `tests/p481_prefer_used_large_prefix.rs`, `p481_dense_defaults_off.rs`, `p481_dense_config_first_wins.rs` (and classification CSV rows + `TEST_TARGET_CLASSIFICATION`), check-matrix feature rows, README inventory gate | the measured (small, insignificant) dense time/memory direction of P601/P602; the planned P607 prefix arm; a judge counter pair users can self-measure with | breaking for any downstream `--features large-dense-levers` user of `SeferDenseConfig::prefer_used_large_prefix` (0.x semver, but still a public API removal; CHANGELOG precedent P395 §6 kept the surface additive) | if ever re-proposed, a P608/P609-format slot isolating the flag alone with the P601 counterfactual arm pair (`thp2_cache2g` vs `+prefix`), more reps to separate the overlapping intervals |
| Merge the twins into one implementation | single scan with the tie-break compiled out under `not(large-dense-levers)` (one `#[cfg]`-split helper or const-generic flag); net LOC down ~60; MUST land with the P452 differential test first (P452:84) and the exact base/head `ghost_zero_cost_probe.rs` `production` proof (normalized `.text` + Callgrind Ir `--require-ir`) | highest of the cheap options: the feature-off production build's codegen must be proven byte-identical; the `#[inline]` intent (`alloc_core_large_cache.rs:95-96`) may be lost in a merged `#[inline]`-less body | the P481 tests stay green; `tests/src_file_size_cap.rs` unaffected (file shrinks); the probe gate is a CI job, not a local run | nothing user-visible IF the probe proof passes; without the proof, silent codegen drift risk on the default path | none (both fns are `pub(in crate::alloc_core)`) | yes: the P452-mandated differential test plus the `production` probe run — exactly the P608/P609 slot format (frozen rules, CI run, archived raw output) |
| Default-promotion (flag ON by default, or feature into `production`) | would need `production` feature-list edit + default-chain change | high: the only isolated measurement (P601) is insignificant, and stacks containing the flag still lose the dense parity race (card 162 OPEN); P602 shows the residual gap is kernel/fault-class, not selection-class; owner rule "no default change" recorded at archive:913 | the "RESULT UNDER FLAG, no default change" line of card 162 and the P601 report; the owner guard matrix would need a full re-run | nothing (gain unproven); risks sparse-`large` guard price (+0.026 ratio P601 CSV row 14) | none until done | yes, mandatory: a parity slot per card-162 rules; not recommended by this data |
| Do nothing beyond documentation | add a `USER_FLAGS_AUDIT`-style note only if the owner wants the audit complete | none | doc inventory gates if a new row is added | audit completeness only | none | no |

### Recommendation (RECOMMENDATION ONLY — the decision is the owner's)

1. `prefer_used_large_prefix`: KEEP as an opt-in lever. It is cfg-excluded
   from `production`, costs one Acquire load when the feature is on and the
   handle is off, has a deterministic scope test, is wired into the planned
   P607/P601 experiment family, and its isolated measured effect is
   positive-but-insignificant — too weak to justify either deletion (it
   would orphan the P607 prefix arm and the P481 judge counters) or
   promotion (no parity evidence, sparse guard price, card 162 OPEN).
   Optionally add the missing row to `docs/USER_FLAGS_AUDIT.md` in a separate
   docs task (P612 does not touch it).
2. The best-fit twins: DO NOT merge yet. P452:84 already prescribes the
   correct order and this review confirms it: (i) write the standalone
   differential test (fixture run with feature absent / ON+OFF / ON+ON
   across bounds, holes, base+extension, adaptive states, exact-fit
   early-break); (ii) only then a separate PR with the common-core
   extraction, gated by the exact base/head `production`
   `ghost_zero_cost_probe.rs` proof (normalized `.text` + equal Callgrind
   Ir, `--require-ir`). The duplication is real but it is deliberate,
   structure-limit-split-era, small (~60 LOC), and the protective machinery
   (probe proof) is what makes a merge safe — not the merge itself.

## 4. Not touched, not checked

- No change to `docs/perf/OPEN_ITEMS.md`, `CHANGELOG.md`, any code, tests,
  `Cargo.toml`, `.github`, defaults.
- Not verified (no runs allowed): that the feature-off build compiles today,
  that the P481 tests currently pass, that the twins are codegen-equivalent
  — all require builds/tests and are exactly what the P452-mandated
  differential test + probe slot would establish.
- The P592/P607/P609 cross-references were read, not re-derived.
