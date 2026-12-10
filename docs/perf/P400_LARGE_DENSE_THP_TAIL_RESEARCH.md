# P400 — Dense Large-THP tail research: model vs P381 `large_dense` (task #363 continuation, stage 2, rev F)

Status: measurement-free research note. This document changes no runtime behavior, no
shipped default and no feature; it corrects and extends the stage-1 model, splits the
tail hypotheses, compares the predeclared predictions against the P381 whole-run judge
counters, and — because the measured counter is process-wide and the production cache
policy is not reconstructible — reports the H1/H2/H3 comparisons as DELIMITING ONLY
/ NOT DECIDABLE, stops before any prototype, and specifies the minimal bench-internals
diagnostics and the additional CI measurement. Scope: `docs/perf/` files only (this
report, the script `p400/p400_model.py`, the generated CSV
`P400_LARGE_DENSE_THP_TAIL_RESEARCH_summary.csv`, the generated block
`p400/p400_generated_block.md`, and one `OPEN_ITEMS` card update). Rev D fixes the
Small/Large route split, the NOHUGEPAGE pin of sub-8 MiB Large mappings, the
residency/fault-count defects of rev C, the measured-counter scope, and the mimalloc
version (v3, not v2). Rev E corrects the H2/H3 pole accounting for sub-8 MiB Large
mappings: those mappings are MADV_NOHUGEPAGE-pinned (source-derived) and fault per
touched 4 KiB page under EVERY hypothesis, so `h2_windows_exact` /
`h3_windows_idealized` return `touch_pages_count(size)` below the 8 MiB advice
threshold and H3's ideal geometry applies only to eligible (≥ 8 MiB) mappings.
Rev F corrects the PINNED-HIT residency: a cache hit on a carried NH-pin mapping
has NO huge resident windows, so `_slot_residency` must enumerate EVERY touched
root 4 KiB page `[PAYLOAD_OFFSET//PAGE, +touch_pages_count(size))` — the
previous `touched_ranges` page set alone omitted the pages of fully-touched
windows and under-counted newly faulted pages on reuse (synthetic assertion
(4e): pinned 6 MiB fresh → deposit → 7 MiB hit on the SAME 8 MiB physical span
faults exactly 256 = 1792 − 1536 new 4 KiB pages, pin carried, H1 and H2).

**Allocator layer under test:** the sefer-alloc-core Large/Large-cache/THP paths and
the mimalloc comparison arm, as modeled from source; this is a MODEL-ONLY note and
its bounds are not a verdict about any `#[global_allocator]` chain in production.
Entry point under test: `examples/g1_wild_judge` scenario `large_dense` (seed 1,
scale 1), modeled only — no binary was run in this work.

## 0. Verdict

**NOT DECIDABLE.** The measured `faults` counter (median 203,913 for `b`) is the
WHOLE-PROCESS minor-fault count (`/proc/self/stat` field 10 `minflt`,
`examples/g1_wild_judge/metrics.rs:97-113`), which includes startup, the Small
free-list path and the final frees — none of which the Large-route model covers.
Against that counter the delimiting arithmetic lands H1's idealized ceiling at
182,475 events (ratio 0.895) and H2/H3 at 136,564/136,528 (0.670), but these
ratios are **EXCLUDED from the predeclared ±25% arithmetic entirely** (rev E/F:
ALL comparisons are cache-affected — the cached VMA advice state persists across
reuse, hit behavior is HISTORY-DEPENDENT, and no exact adaptive policy or
full-minflt comparator exists). The delimiting arithmetic is therefore NOT a
pass/fail anywhere: the comparator is incomplete (Small route unmodeled), the
cache policy is idealized, and the model's cache counters do not reproduce the
P381 oracle.
**No prototype is proposed.** Sections 5–6 specify the diagnostics needed to identify
the mechanism.

## 1. Model corrections applied in stage 2

Corrections verified against source before each fix; rev A→B→C→D→E→F corrections marked.

- **[rev D] Small/Large route split.** The workload sizes 64 KiB–32 MiB straddle the
  small-path boundary. `SMALL_MAX = 258752` for the P381 build configuration
  (MIN_BLOCK 16, growth 5/4, GEO_COUNT 40, nine extras up to 16 KiB, no
  `medium-classes`: `size_classes.rs:100-165, 248`; the value is stated in
  `crates/primitives/size-classes/src/lib.rs:157-162` and asserted by the script's
  verbatim table build). `SMALL_ALIGN_MAX = 16` (`size_classes.rs:99`). The judge
  allocates with align 16, so requests ≤ 258752 take the SMALL free-list path — no
  `alloc_large`, no THP advice, no Large cache. The RNG replay classifies every
  request: **1,147 of 5,187 wave+replacement allocations are Small-route and are NOT
  modeled** (their touched bytes, 163,213,312 of 27,802,947,584 total = 163213312 /
  27802947584 = 5.9%, are reported separately). The Large route models 4,040
  allocations. Large-route fault totals are therefore NOT a full-run `minflt` model.
- **[rev D] Sub-8 MiB fresh Large mappings are NOHUGEPAGE-pinned (source-derived).**
  With `large-reserved-capacity` OFF (not in `production`, `Cargo.toml:479`),
  `reserved_capacity == usable` (`alloc_core_large.rs:616-630`, `not(feature)` arm).
  `advise_fresh_large.rs:169-183` pins a mapping (`disable_thp_best_effort`,
  MADV_NOHUGEPAGE) only when `minimum_eligible_span` (12 MiB) fits neither the
  usable span nor the reserved capacity. For every sub-8 MiB request the usable span
  is ≤ 8 MiB < 12 MiB (asserted in the script), so **every sub-8 MiB fresh Large
  mapping is pinned and cannot be kernel-promoted in any THP mode**; the pin
  persists on the VMA across cache reuse. The rev A–C statement "below-minimum
  mappings are left alone" was wrong for this feature set. Under EVERY hypothesis
  these mappings fault per touched 4 KiB page.
- **[rev E] Carried VMA advice state on cache hits.** `advise_fresh_large` runs
  only on a FRESH reservation; a hit reuses the slot's mapping policy (NH pin /
  original advised extent) while the touch set comes from the NEW request. The
  model carries `pinned` + `adv_windows` per slot, applies the SLOT's policy via
  `_slot_residency`, and reports `cache_policy_divergent_hits` /
  `cache_extent_limited_hits` explicitly (H1 ceiling: 707 divergent, 215
  extent-limited of 3,852 hits). Hit behavior is HISTORY-DEPENDENT.
- **[rev F] Pinned-hit residency fix.** A pinned mapping has NO huge resident
  windows, so a full-window entry in `touched_ranges` is NOT a 4 KiB-absorbing
  representation for it: `_slot_residency`'s pinned branch now enumerates EVERY
  touched root page `[PAYLOAD_OFFSET//PAGE,
  +touch_pages_count(size))` (the previous `tp` set omitted pages of
  fully-touched windows). Asserted by (4e): pinned 6 MiB (usable 8 MiB) →
  deposit → 7 MiB hit on the same 8 MiB span = exactly 256 new 4 KiB faults
  (1792 − 1536), pin carried, H1 and H2; the shrinking 6→5 MiB case faults 0.
  This raised the H1 idealized-retention ceiling from 174,043 to 182,475 events
  (reuse faults 86,660 → 95,092) and lowered H3's to 136,528 (reuse 64,547).
- **[rev C] Slot capacity.** Under `large-cache-adaptive` (in `production`),
  `LARGE_CACHE_EXTENDED_SLOTS = 248` (256 total, `large_cache_extended.rs:120-138`);
  the extension's `active` capacity starts at 0 (`:194-200`) and grows/closes
  dynamically from the learned extra and wall-clock decay intervals
  (`large_cache_adaptive.rs:239-260, 277-307`) — **including in the explicit-budget
  arms** (`large_cache_try_grow_slots` is not disabled by an explicit budget). No
  cache variant of the model is the exact production policy.
- **[rev B] Default arm budget.** `large_cache_effective_budget`
  (`large_cache_adaptive.rs:266-274`) returns `None` for adaptive `b` with unset
  budget; the P381 design §1.1 states "a null effective budget means adaptive
  admission, not a 256 MiB hard cap".
- **[rev D] Residency/fault-state fix.** Rev C's `on_alloc` returned the REQUEST's
  fresh residency as the live block's carried state on a cache hit, discarding the
  slot's accumulated residency and invalidating later deposits. Rev D's `_touch`
  returns the UPDATED slot residency, which is what the live block carries and what
  a later deposit stores. `fresh_reservation_faults` and `advised_bytes` now count
  only fresh reservations (rev C summed hit re-faults and per-request advice into
  them — mislabeled).
- **[rev D] Measured-counter scope.** `faults` is the lifetime cumulative
  `/proc/self/stat` field 10 minor-fault count (`metrics.rs:97-113`), not a
  Large-route event count. The comparator below is DELIMITING ONLY.
- **Exact RNG / op-count check.** The verbatim xorshift64* replay reproduces
  N = 187 wave blocks and ops = 2N + 10000 = 10374 (`scenarios.rs:253-275, 44-64`;
  `enabled.rs:225-257, 306`), matching every P381 record.
- **Geometry kept exact** (unchanged where correct): SEGMENT = 4 MiB rounding
  without `exact-span-large`; span root 2 MiB aligned; payload offset 4096; advised
  range = 2 MiB floor of `min(payload_end, usable_span)` from the root (default
  `PayloadPrefix`, min_bytes 8 MiB, mode Always; `thp_tuple.rs:68`,
  `advise_fresh_large.rs:169-213`).

## 2. Predeclared hypotheses and their delimitation

### 2.1 Lossless geometry definitions (rev D)

- `windows` = the 2 MiB windows that cause ONE huge fault under the hypothesis;
  `pages` = touched pages whose window is NOT represented as a huge event (they
  fault as individual 4 KiB pages). A window and its pages are NEVER both counted.
- Only FULLY ALIGNED 2 MiB windows can host one huge fault event; a window that
  partially covers the touched range stays per-page under H1.
- **H1 ("madvise-mode pole"):** advised windows intersecting the touched range
  fault as ONE huge event each; every touched page outside the advised range faults
  as 4 KiB, INCLUDING pages of fully-touched unadvised windows. (Model assumption
  for the advised windows: fault-time THP in a MADV_HUGEPAGE VMA resolves the whole
  2 MiB window; kernel behavior, not derivable from this repository.)
- **H2 ("always-mode pole"):** every touched 2 MiB window fully inside the mapping's
  anon VMA faults as one huge event (kernel fault-time THP maps the whole PMD window
  only when it fits the VMA — model assumption); pinned sub-8 MiB mappings stay
  per-page (source-derived). No partial-window huge events.
- **H3 ("idealized geometry pole"):** the H2 accounting with the payload assumed AT
  the span root — windows = ceil(size / 2 MiB), root-relative ideal window ids
  0..count-1, never mixed with H2's exact root coordinates; the ascending
  first-touch order is NOT varied (the scenario's touch pattern is known and
  ascending in both). H3 − H2 isolates only the root+4096 offset and exact-window
  arithmetic; it is NOT a measured benefit of anything.
- **Residency**: H1/H1U = touched advised windows huge-resident + EVERY touched page
  outside such windows base-page resident; H2/H3 = all intersecting windows
  huge-resident. Cache re-touch faults only previously-not-resident windows/pages;
  a window with no touched page is never faulted and never resident. Sub-8 MiB
  residency is per-page under every hypothesis (NH pin).
- **Cache variants are idealized bounds, not the production policy** (rev C finding
  stands): the `bceiling` variant is a hypothetical retention upper bound, not a
  proven maximum; the explicit-budget arms' admission tests are source-readable but
  their dynamics are not reconstructed.

### 2.2 Predeclared tolerance

±25% relative on the median measured count, predeclared as the agreement test IF an
exact-policy, full-coverage model had been available; since neither holds, the
arithmetic is reported for delimitation only. Rev E/F: because the cached VMA
advice state persists across reuse, EVERY model-vs-measured comparison is
cache-affected and is EXCLUDED from the ±25% arithmetic entirely (reported as
`EXCLUDED (cache-affected)` with `policy_divergent_hits` / `extent_limited_hits`
counts; no causal claim). No model constant was tuned after any comparison.

## 3. Generated results block (verbatim)

The block below is produced byte-for-byte by `p400/p400_model.py`, which now also
asserts byte identity of this block against `p400/p400_generated_block.md` on every
run (see the `BLOCK IDENTITY` line in the run output).

<!-- BEGIN GENERATED P400 BLOCK (script: docs/perf/p400/p400_model.py) -->

| metric | H1_fresh | H1_bceiling | H1_cache1g | H1_cache2g | H1U_fresh | H1U_bceiling | H1U_cache1g | H1U_cache2g | H2_fresh | H2_bceiling | H2_cache1g | H2_cache2g | H3_fresh | H3_bceiling | H3_cache1g | H3_cache2g |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| large_allocations_modeled | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 |
| small_requests_unmodeled | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 |
| small_touched_bytes_unmodeled | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 |
| wave_blocks_N | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 |
| ops | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 |
| fault_events_idealized_large_route | 1931939 | 182475 | 182475 | 182475 | 1643317 | 136564 | 136564 | 136564 | 1643317 | 136564 | 136564 | 136564 | 1643313 | 136528 | 136528 | 136528 |
| fresh_reservation_faults | 1931939 | 87383 | 87383 | 87383 | 1643317 | 71982 | 71982 | 71982 | 1643317 | 71982 | 71982 | 71982 | 1643313 | 71981 | 71981 | 71981 |
| cache_hits | 0 | 3852 | 3852 | 3852 | 0 | 3852 | 3852 | 3852 | 0 | 3852 | 3852 | 3852 | 0 | 3852 | 3852 | 3852 |
| cache_deposits | 0 | 4040 | 4040 | 4040 | 0 | 4040 | 4040 | 4040 | 0 | 4040 | 4040 | 4040 | 0 | 4040 | 4040 | 4040 |
| cache_evictions | 0 | 0 | 87 | 0 | 0 | 0 | 87 | 0 | 0 | 0 | 87 | 0 | 0 | 0 | 87 | 0 |
| cache_budget_refusals | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| cache_used_bytes_final | 0 | 2109734912 | 1069547520 | 2109734912 | 0 | 2109734912 | 1069547520 | 2109734912 | 0 | 2109734912 | 1069547520 | 2109734912 | 0 | 2109734912 | 1069547520 | 2109734912 |
| cache_used_bytes_peak | 0 | 2109734912 | 1073741824 | 2109734912 | 0 | 2109734912 | 1073741824 | 2109734912 | 0 | 2109734912 | 1073741824 | 2109734912 | 0 | 2109734912 | 1073741824 | 2109734912 |
| cache_reuse_faults | 0 | 95092 | 95092 | 95092 | 0 | 64582 | 64582 | 64582 | 0 | 64582 | 64582 | 64582 | 0 | 64547 | 64547 | 64547 |
| cache_policy_divergent_hits | 0 | 707 | 707 | 707 | 0 | 53 | 53 | 53 | 0 | 53 | 53 | 53 | 0 | 220 | 220 | 220 |
| cache_extent_limited_hits | 0 | 215 | 215 | 215 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| advised_bytes_fresh_only | 19769851904 | 1287651328 | 1287651328 | 1287651328 | 19769851904 | 1287651328 | 1287651328 | 1287651328 | 19769851904 | 1287651328 | 1287651328 | 1287651328 | 19769851904 | 1287651328 | 1287651328 | 1287651328 |
| usable_span_bytes_fresh | 37954256896 | 2109734912 | 2109734912 | 2109734912 | 37954256896 | 2109734912 | 2109734912 | 2109734912 | 37954256896 | 2109734912 | 2109734912 | 2109734912 | 37954256896 | 2109734912 | 2109734912 | 2109734912 |
| touched_bytes_all_routes | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 |

Measured (P381 whole-run counters, P381 raw.jsonl judge records; `faults` is the WHOLE-PROCESS minor-fault count, /proc/self/stat field 10 minflt per metrics.rs:97-113 — broader than the Large-route model, which excludes Small-route, startup and final-free faults):
- `sefer`: faults min/median/max = 203909/203913.0/203916, ops = 10374, anon_huge_peak/peak_rss_median = 1291845632/2038609920.0
- `mi`: faults min/median/max = 1127/1130.0/1133, ops = 10374, anon_huge_peak/peak_rss_median = 1893728256/1898166272.0
- `sefer_cache1g`: faults min/median/max = 190083/190086.5/190089, ops = 10374, anon_huge_peak/peak_rss_median = 1287651328/2056798208.0

Fault-count comparison (DELIMITING ONLY; ratios reported, no causal claim; the counter is process-wide minflt and the model covers the Large route only. Rev E: ALL comparisons are cache-affected — the cached VMA advice state persists across reuse and no exact adaptive policy or full-minflt comparator exists — so they are EXCLUDED from the +/-25%% arithmetic entirely):
- H1[bceiling] vs sefer median: model 182475 vs measured median 203913.0 (ratio 0.895) within +/-25% arithmetic: **EXCLUDED** (cache-affected)
- H2[bceiling] vs sefer median: model 136564 vs measured median 203913.0 (ratio 0.670) within +/-25% arithmetic: **EXCLUDED** (cache-affected)
- H3[bceiling] vs sefer median: model 136528 vs measured median 203913.0 (ratio 0.670) within +/-25% arithmetic: **EXCLUDED** (cache-affected)
- H1[cache1g] vs sefer_cache1g median: model 182475 vs measured median 190086.5 (ratio 0.960) within +/-25% arithmetic: **EXCLUDED** (cache-affected)
- H2[cache1g] vs sefer_cache1g median: model 136564 vs measured median 190086.5 (ratio 0.718) within +/-25% arithmetic: **EXCLUDED** (cache-affected)
- H3[cache1g] vs sefer_cache1g median: model 136528 vs measured median 190086.5 (ratio 0.718) within +/-25% arithmetic: **EXCLUDED** (cache-affected)

P381 oracle (arm-level observed fields; model outputs are idealized bounds, no pass/fail claimed):
- oracle `sefer`[bceiling]: hits 3819 (model 3852), releases 165 (model 0), cached_used_post 591396864 (model final 2109734912)
- oracle `sefer_cache1g`[cache1g]: hits 3847 (model 3852), releases 94 (model 87), cached_used_post 1069547520 (model final 1069547520)
- oracle `sefer_cache2g`[cache2g]: hits 3847 (model 3852), releases 5 (model 0), cached_used_post 2097152000 (model final 2109734912)
- the exact adaptive `b` cache policy is NOT reconstructed (null effective budget, wall-clock learner); cached VMA advice state (NH pin / advised extent) persists across cache reuse, so hit behavior is HISTORY-DEPENDENT; fault-event comparisons are CONDITIONAL BOUNDS, not confirmations or refutations
- H3 - H2 (exact vs idealized geometry, fresh-only): -4 events
- lever ceiling UsablePrefix vs PayloadPrefix (H1 fresh): 14.9% fewer idealized events (288622/1931939 events; numerator = H1 fresh 1,931,939 minus H1U fresh 1,643,317, reduction = 1 - H1U/H1, denominator = H1)
- predeclared tolerance +/-25%; verdict: **NOT DECIDABLE from this model - conditional bounds only, diagnostics required**

<!-- END GENERATED P400 BLOCK -->

The machine-readable CSV is `P400_LARGE_DENSE_THP_TAIL_RESEARCH_summary.csv` (written by
the same script; the report block is not hand-edited). Every percentage in this report
states its numerator and denominator explicitly. Oracle field provenance (aggregate,
not a per-release mapping): `p381_large_cache_hits_delta` = successfully registered
Large-cache hits (`diag.rs:29-31, 377-385`); `run_seg_released_delta` = process-run
OS segment releases total (`diag.rs:11, 344-347`), NOT a per-Large-cache-release
list; `thp_advised_bytes_delta` = `AllocCore::dbg_thp_advised_bytes_total()`
(`totals.rs:406`) = bytes for which large-THP advice was recorded (advice-submitted
bytes, NOT resident bytes). `diagnosis`: the observed `cache1g`
`cached_used_bytes_post` 1,069,547,520 equals the model's budget-bound final value
exactly, and hits differ by 5 (3852 model vs 3847 oracle) — an aggregate agreement
noted WITHOUT claiming exact trajectory reproduction; the `b` arm's used_post
591,396,864 vs model 2,109,734,912 is the unreconstructed adaptive decay gap.

## 4. Interpretation (what the failures establish)

1. **H2/H3 fail as bounds at the predeclared tolerance.** With sub-8 MiB Large
   mappings NH-pinned (source-derived) and faulting per touched 4 KiB page under
   EVERY hypothesis — including H2/H3 (rev E fix: those poles no longer treat
   sub-threshold Large mappings as huge-backed; their "always-like" accounting
   applies only to advice-eligible mappings) — the always-mode pole predicts a
   136,564-event idealized-retention ceiling (ratio 0.670 of the measured median;
   measured/model = 203913/136564 = 1.493) and a 1,643,317-event fresh pole
   (203913/1643317 = 1.241). The always-mode pole cannot describe the observed
   behavior within the predeclared ±25% arithmetic.
2. **H1's ceiling lands at 0.895×/0.960× of the measured counter, but the ratio is
   EXCLUDED from the predeclared ±25% arithmetic (rev E/F) — NOT a confirmation**
   because (a) every comparison is cache-affected: the cached VMA advice state
   (NH pin / advised extent) persists across reuse and hit behavior is
   HISTORY-DEPENDENT (707 policy-divergent hits, 215 extent-limited hits of
   3,852 under the H1 ceiling), so no predeclared fresh-vs-measured identity
   exists; (b) the counter includes unmodeled contributions (Small route,
   startup, final frees); (c) the cache policy is idealized (hits 3852 vs
   oracle 3819; releases 0 vs 165 for `b`); (d) no exact-policy trajectory was
   reconstructed. The delimiting statement: the madvise-mode pole with
   idealized retention is the closest pole (0.895×/0.960×), H2/H3 are further
   out (0.670×), and the mechanism remains unidentifiable without D1–D6.
3. **H3 − H2 = −4 events** (1,643,313 vs 1,643,317 fresh): the root+4096 offset and
   exact-window arithmetic are immaterial at whole-run scale
   (4 / 1643317 ≈ 0.0002%).
   Not a measured benefit of any lever.
4. **Small route is quantified and excluded:** 1,147 requests, 163,213,312 touched
   bytes (163213312/27802947584 = 5.9% of touched bytes) run outside the Large
   model; any full-run `minflt` identity needs the Small path, startup and
   final-free faults, which D3 (phase split) makes measurable.

## 5. No prototype; minimal diagnostics required

Because the hypotheses are not decidable from the model, **no prototype is
recommended.** The minimal bench-internals diagnostic set (text only; no code
changed here; all counters readbacks only, behind `bench-internals`):

- **D1 mapping census** at the existing `sample_smaps` points (`scenarios.rs:263-267`,
  every 1000 replacements): per-sample count of anon mappings by size class, and
  whether each carries `MADV_HUGEPAGE` or `MADV_NOHUGEPAGE` (advice/NH-pin state is
  observable in `/proc/self/smaps` `VmFlags`: `hg`/`nh`).
- **D2 advice ledger counters** per fresh reservation: advised bytes submitted,
  budget-charge accepted/refused, `MADV_HUGEPAGE`/`MADV_NOHUGEPAGE` results
  (`dbg_thp_advised_bytes_total`, `totals.rs:406`).
- **D3 fault-counter phase split:** minflt deltas across wave / each 1000
  replacements / final release (`metrics.rs:97-113` re-read per sample), so the
  Large-route contribution becomes measurable inside the process-wide counter.
- **D4 cache counters** (`diag.rs:96-215`): `p381_large_cache_hits_delta`,
  `cached_used_bytes`, releases/refusals, and the adaptive readbacks
  `slots.active_extension` / `slots.total` / `resolved_reuse_factor` /
  `resolved_headroom_bytes` / `effective_budget_bytes`.
- **D5 residency:** `AnonHugePages`/RSS from `smaps_rollup` at the same sample points.
- **D6 host THP state:** `/sys/kernel/mm/transparent_hugepage/enabled` (mode),
  `defrag`, and `khugepaged/pages_collapsed`, `khugepaged/full_scans`,
  `khugepaged/collapse_failed` at job start and end.

**Additional CI measurement (one slot, fail-closed prereg):** the existing judge on
`large_dense` only (labels `b`, `cache1g`, `cache2g`, `mi`), scale 1, seed 1, with
D1/D3/D5/D6 sampling. Predeclared decision: the mechanism is identified only if the
per-phase minflt split plus mapping census reproduces the whole-run count within ±25%
under exactly one hypothesis with an exact-policy cache trajectory (oracle-matched
hits/releases); otherwise counter semantics must be pinned first (D3).

## 6. Lever ceilings (numeric where a valid model exists; otherwise not bounded)

Guard rule (item 162): a cell violates the per-cell RSS owner rule only when **both**
median ratio > 1.10 **and** median delta > 64 MiB. Every ratio/delta below states its
numerator and denominator.

| Lever | Mechanism | Ceiling / bound | Peak-RSS price |
|---|---|---|---|
| (a) Lower THP advice threshold (2/4 MiB) + UsablePrefix extent | advise sub-threshold Large; advise the whole usable span | (a) threshold: measured `thp2`/`thp4` recover 8–11% / 5–7% dense time (P353, `docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md`, generated `p353/p353_board.md`/`.csv`) but violate BOTH guard alternatives on sparse `large` (guard denominator is baseline `b`, not mimalloc: median peak-RSS `thp2/b` 1.2896–1.2898 = +28.96–28.98%, `thp4/b` 1.1874–1.1876 = +18.74–18.76%; measured deltas ≈ +152.93 / +98.96 MiB) — item 162 closes it. UsablePrefix: model −14.9% idealized events (numerator 1,931,939 − 1,643,317 = 288,622 fewer H1 fresh events, denominator 1,931,939). Measured P358 (`docs/perf/P358_G1_AUTO_USABLE_PREFIX.md`, generated `p358/p358_board.md`/`.csv`): the AUTOMATIC arms `auto2`/`auto4` have no dense time gain, but the FIXED arms `usable8` and `thp2` DID improve dense time (reduction = 1 − treatment/`b` geometric time ratio, denominator baseline `b`: `usable8/b` 0.8515 / 0.9048 / 0.9410 = 14.85% / 9.52% / 5.90% reductions across runs 1–3; `thp2/b` 0.8604 / 0.8916 / 0.9329 = 13.96% / 10.84% / 6.71%); this dense timing gain is DISTINCT from the sparse-`large` guard, which both arms violate in EVERY run (P358 board confirms the guard failure on sparse `large` each run: `usable8/b` median ratio 1.3776, deltas ≈ +199.3 MiB; `thp2/b` 1.2897–1.2898, deltas ≈ +152.93–152.95 MiB) | measured (P353/P358), as cited |
| (b) Round fresh Large reservations up to the 2 MiB alignment boundary | removes the root+4096 window-0 partial overlap so every advised window is uniformly huge-backed | NOT BOUNDED by a valid model: the H1/H2 fresh-pole delta attributable to the root+4096 offset alone is the H3−H2 magnitude class (≤ 4/1643317 ≈ 0.0002% of fresh events), but the reuse/eviction interaction is not modeled; peak RSS unknown (rounding adds ≤ 2 MiB VA per reservation; RSS effect unquantified) | unquantified — requires measurement with the item-162 guard |
| (c) Aligned medium arena for 1–8 MiB blocks | serve mid-size blocks from 2 MiB-aligned shared arenas instead of SEGMENT-rounded spans | NOT BOUNDED: changes placement geometry the cache and advice assume; no valid model; peak RSS unknown | unquantified — requires measurement |
| (d) MADV_POPULATE_WRITE on fresh Large reservations | pre-fault the advised range synchronously | NOT BOUNDED: fault EVENTS are unchanged (same pages touched) — at best moves work off the touch path; no valid model of time benefit; peak RSS unchanged by construction (same pages) | ≈ none on RSS; time unquantified |
| (e) MADV_COLLAPSE / khugepaged-assisted collapse of advised ranges | collapse backing of already-faulted advised ranges to 2 MiB pages | NOT BOUNDED: collapse changes the fault COUNTER semantics (already-faulted 4 KiB pages are re-mapped, no new minflt for the collapse itself), so no model ceiling exists; peak RSS could RISE (full 2 MiB backing of partially-touched windows) | unknown; requires measurement with the guard |
| (f) Other levers (medium pool, small-path changes) | out of scope for the Large-route model | NOT BOUNDED here | unquantified |
| exact-span-large (hazard, not a lever) | page-exact spans instead of SEGMENT rounding | 0% fault-event change in the model (advised range and touched pages unchanged); raw-VA benefit NOT computable here: `reservation_len`/reserved VA is not modeled — the −34.9% figure quoted in rev C applied usable-span arithmetic to VA and is WITHDRAWN | unquantified |
| Payload-offset/first-touch alignment change | n/a — H3−H2 = −4 events (4/1643317 ≈ 0.0002%) is a model-geometry statement, not a lever | below materiality | n/a |

Every candidate change must ship as exactly ONE opt-in knob (single flag, default
path byte-identical when off); because no hypothesis is confirmed, **no flag/knob is
recommended** — the section exists to bound future proposals. Risks that apply to
any future lever: HeapCore budget `size_of::<HeapCore>() <= 9472` asserted with
9464 B current worst case — 8 B headroom
(`crates/core/sefer-registry/src/registry/heap_core/core.rs:252-271`) — no new
field fits; `exact-span-large` and `numa-aware` both change the geometry the model
and the cache assume and must be measured individually, never combined.

## 7. CI-slot plan (text only, no workflow changes)

Default gates — (a) **0 Ir per `npm run iai` cell** for every diagnostics counter
when its feature is off (compiled-out proof, not a claim); (b) **ghost-zero-cost**:
any new counter rides the existing ghost-counter infrastructure and must show the
established ghost zero-cost property on the stability-probe cells; (c) an
**opt-in, separate, fail-closed code diff**: any runtime change lands in its own PR
showing exactly one new opt-in flag and no edits under any default/always-on path,
failing closed on unexpected diff content. The P400 measurement slot itself is
dispatch-only, preregistered, and not linked from CI matrices until its prereg
document exists.

## 8. Source references

- `examples/g1_wild_judge/scenarios.rs:20-42, 44-64, 253-275` — scenario, RNG, touches.
- `examples/g1_wild_judge/enabled.rs:225-257, 306` — judge op counting, seed.
- `examples/g1_wild_judge/metrics.rs:33-37, 97-113` — `faults` = `/proc/self/stat`
  field 10 minflt, whole-process lifetime cumulative (Linux).
- `examples/g1_wild_judge/diag.rs:11, 29-31, 96-215, 344-347, 377-385, 234` — judge
  diagnostics fields and their sources; `fixed_reuse_factor = 2`.
- `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_impl.rs:138` —
  `LARGE_CACHE_SIZE_FACTOR = 2`.
- `crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs:340-470,
  616-630, 840-975` — cache scan/hit (hit carries slot `usable_size`, 421-427),
  reserved_capacity feature-off arm (reserved == usable), deposit/evict, release.
- `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/mem_impl.rs:507` —
  deposit reads `hdr.span_usable`.
- `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs:16-28,
  118-183, 201-213` — eligibility, below-minimum NOHUGEPAGE pin, advised range.
- `crates/core/sefer-alloc-core/src/alloc_core/large/large_cache_extended.rs:120-138,
  194-200` — 248 extension slots under `large-cache-adaptive` (256 total); `active`
  starts 0 under the adaptive policy.
- `crates/core/sefer-alloc-core/src/alloc_core/large/large_cache_adaptive.rs:190-290` —
  learned extra, `large_cache_try_grow_slots` (239-260), `large_cache_effective_budget`
  None for adaptive+unconfigured (266-274), adaptive interval (277-307).
- `crates/core/sefer-segment/src/support/size_classes.rs:92-99, 100-165, 248` —
  `SMALL_ALIGN_MAX = 16`, class table build, `SMALL_MAX`.
- `crates/primitives/size-classes/src/lib.rs:157-162` — max_class 258752 for this
  configuration (doc).
- `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/totals.rs:406` —
  `dbg_thp_advised_bytes_total` (advice-submitted bytes).
- mimalloc v3 (libmimalloc-sys 0.1.49 `build.rs:8-12` selects v3; mimalloc 0.1.52):
  `v3/include/mimalloc/types.h:159-198, 423-428` (64 KiB slices, 64/512 KiB/4 MiB
  page classes), `v3/src/os.c:80-84, 88-97` (`_mi_os_canuse_large_page`,
  `_mi_os_good_alloc_size`), `v3/src/options.c:177` (`allow_thp` default 1),
  `v3/src/prim/unix/prim.c:414-425` (`MADV_HUGEPAGE` at mmap, gated by allow_thp &&
  canuse_large_page).
- `docs/perf/P381_DENSE_LARGE_PARITY_DESIGN.md` §1.1 — `b` effective budget null.
- `crates/core/sefer-registry/src/registry/heap_core/core.rs:206, 252-271` — HeapCore
  9472 B budget, 9464 B current, assert.
- `docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md`, `docs/perf/P358_G1_AUTO_USABLE_PREFIX.md` —
  threshold/extent lever measurements, RSS guard standings.
- `docs/perf/p381/p381_slot.yml` — measured run provenance, build features.
