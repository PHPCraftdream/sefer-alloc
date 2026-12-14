# P453 — Conditional carve-first magazine refill: research / design only; no runtime code and no default changed

Research / design only; no runtime code and no default changed. This document proposes a conditional,
reuse-aware carve-first diagnostic behind a future opt-in; it implements nothing, changes no default,
and restates no measured numeric result. The generated results block in
`docs/perf/P419_CARVE_FIRST_RECHECK_RESULTS.md` (and its companion
`docs/perf/P419_CARVE_FIRST_RECHECK_RESULTS_generated.md`) is the sole numeric measurement source for
the P419 recheck. The P419 recheck uses an instrumented direct-call G1 judge, not a
`#[global_allocator]`, and does not pool across jobs or hosts. The P428 symmetric-window diagnostic
(`docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md`,
`docs/perf/P428_SYMMETRIC_WINDOW_DIAGNOSTIC_DESIGN.md`) remains a separate measurement-only result;
nothing here pools or reinterprets it. The overall small-scenario gap and the owner decision on
carve-first remain open (`docs/perf/OPEN_ITEMS.md` item 164).

## 1. Findings and hypothesis

### 1.1 Recheck status (qualitative only)

**Allocator layer under test:** the instrumented direct-call G1 judge dispatcher's `a_alloc` / `a_dealloc`
(and `a_realloc`) entry points in `examples/g1_wild_judge/dispatch.rs` directly dispatch to `GlobalAlloc`
methods (`alloc` / `dealloc` / `realloc`, implemented in `src/global/sefer_alloc/global_alloc.rs`) on
`SeferAlloc` instances (`SEFER`, `SEFER_CARVE0`, `SEFER_CARVE1` as arms permit); the judge does not
install a `#[global_allocator]`. `AllocCore` and `HeapCore` are internal layers underneath those methods,
not judge entry points. This is not a real `#[global_allocator]` result and the design does not
generalize it to one without a separate gate.

- `grow64`: the candidate has a supported time benefit against both the feature-off baseline and the
  same-build feature-on off arm. The generated P419 recheck tables are authoritative.
- `wild`: the candidate is slower than the feature-off baseline, but the same-build unconditional
  versus same-build off interval includes 1, so a time cost attributable specifically to the
  carve-first ordering is weak and unproven.
- `wild`: this is the only small scenario that trips the established small-scenario dual RSS rule.
  The pre-registered memory-breach rule is strictly `ratio > 1.10 AND delta > 64 MiB`, evaluated on
  unrounded values. For candidate versus feature-off baseline, the ratio numerator is the candidate's
  exact median peak RSS in bytes and the denominator is the feature-off baseline's exact median peak
  RSS in bytes; delta is candidate median peak RSS minus feature-off baseline median peak RSS in MiB.
  No measured value, percentage or result is repeated in this design.

### 1.2 Mechanism verified in code

- Selection happens only on a cold MAG refill, after the depot reload attempt and before the bounded
  Large drain and Small discovery. See `HeapCore::refill_magazine_slow` and the virgin sibling in
  `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs`; the selected helpers live in
  `crates/core/sefer-registry/src/registry/heap_core/alloc/carve_first.rs`. Ordinary magazine hits,
  scalar paths and batch-LIVE refills are not dispatched.
- The ordinary refill order is current small freelist, then class cursor, then discovery/sidecar
  ingress, then bump carve, with a fresh-segment reserve and retry when the current segment has no
  room. If that fresh-segment reserve fails, the `None` arm may run one conditional forced O(S)
  rescue search, `find_segment_with_free_forced`, only when `alloc-segment-directory` is enabled,
  `numa-aware` is off, and `!directory_sidecar.is_null() || ingress_armed()`; a hit drains that
  segment's freelist and the loop continues, while no hit breaks. All of this is in
  `AllocCore::refill_class_bump_impl` in
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/alloc_core_small_refill_impl.rs`.
- Stage 0 tries only the current `small_cur`; it does not reserve a new segment, and any nonzero prefix
  returns before discovery. See `AllocCore::carve_first_magazine_attempt` in
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_carve_first.rs`
  and the `HeapCore` wrappers `refill_magazine_slow_carve_first` /
  `refill_magazine_slow_carve_first_virgin` in
  `crates/core/sefer-registry/src/registry/heap_core/alloc/carve_first.rs`.
- A fresh carve prepares sidecar leaves, may recommit or commit pages, and advances bump and live
  count only after commit success: `AllocCore::try_carve_batch` in
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs`.
  Magazine-resident blocks count as live for decommit (`HeapCore` D1 invariant in
  `crates/core/sefer-registry/src/registry/heap_core/core.rs` and `finish_magazine_refill` in
  `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs`). An empty current segment is not
  automatically released; a pooled segment retains committed pages and free lists:
  `AllocCore::dec_live_and_maybe_decommit` and `AllocCore::release_or_pool_empty_segment` in
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs`.
  User-free, reusable and released-to-OS are therefore three different states and must not be
  equated.
- Reservations are process-cumulative and huge-page advice is only advice: `reserve_small_segment`
  and `reserve_small_segment_impl` in
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs` increment
  `SMALL_SEGMENTS_RESERVED` and may call `advise_huge_pages`; an advice is not proof of huge-page
  residency. Deferred remote ingress is a protocol risk when discovery is bypassed, not an
  established cause of the judge result.

### 1.3 Scenario shapes and memory hypothesis

- `grow64` fills a fixed-size working set and then frees it: `grow_fixed` in
  `examples/g1_wild_judge/scenarios.rs`.
- `wild` is mixed reuse: repeated occupied-slot replacements, frees, reallocations, and short
  allocate-then-reverse-LIFO-free bursts over mixed sizes: `wild` and `burst` in
  `examples/g1_wild_judge/scenarios.rs`; `phase` reuses the same body with phased size distributions
  (`phase_size`). `growmix` uses `grow_mix`; `regrow` runs `grow_mix`, frees every second block, then
  fills again (scenario dispatch in `examples/g1_wild_judge/enabled.rs`).
- Hypothesis: skipping discovery/reuse in a mixed-reuse workload can allocate and touch fresh
  addresses while reusable same-class blocks already exist, leaving older pages resident and old
  free blocks unused. Other plausible time costs include first-touch cost, subsequent reservation,
  locality changes, and instrumentation overhead. It is not established how many extra segments
  exist, what share of memory comes from THP residency, or what share of time each mechanism
  contributes.

## 2. Phase-detection candidates and costs/risks

Preferred detector candidate: a per-class streak of ordinary MAG refills in which every reusable
source was checked (current segment freelist, class cursor, discovery/sidecar) and no reuse
succeeded, and the entire output came from bump carve. A mixed prefix containing any reused block does
not count. Count only on already-cold refill results; do not add an extra search, clock read,
per-free write, or magazine-hit write. Risks: a short reuse-poor burst can produce a false positive;
sparse growth of a class can produce a false negative. This signal means "no reuse for this class in
these refills", not "nobody freed".

Other candidates and their costs:

- Free-event tracking: marking ordinary fast frees, including LIVE to MAG transitions, is expensive
  per free, and remote frees become observable to the owner only later. Marking only flush/depot/drain
  events could be a cheap negative signal, but it is not an exact free count and must not add a
  per-free atomic or TLS write.
- Segment-count change: useful only as cold-event corroboration and lagging. `SegmentTable::count()` is
  a high-water mark that includes recycled null holes, and `SMALL_SEGMENTS_RESERVED` is a
  process-cumulative reservation count; neither shows a heap's current working set. A full census is
  diagnostic, not a per-refill operation.
- Reuse/carve ratio: biased if measured on the conditional path itself, because Stage 0 suppresses
  observed reuse and thereby confirms its own forecast. Process-wide `CARVE_FIRST_*` diagnostics also
  lack a per-heap denominator.

Proposal: reuse-first with a finite permission window. The chosen Stage 0 attempt never renews its own
permission. Observed reuse, depot reload, flush, or owner change clears the predictor; the allocator
then returns to ordinary refill and must re-earn permission. The scenario name, judge `run.live`, and
process RSS must never be allocator inputs.

## 3. Segment budget and outcome contract

Budget proposal for the first prototype: count whole segments, not allocated blocks or bytes. Before
the first speculative attempt on the current segment, reserve one full-segment credit, and avoid
double-charging the same segment while its relevant lifetime persists. If the budget is exhausted, do
not enter Stage 0; continue the ordinary free-before-bump refill and normal demand reservation, and
do not manufacture a `CapacityMiss` or OOM. Separate predictor reset from credit return. Return a
credit only on confirmed release of the exact charged segment; freeing a single block, ending a
streak, transferring a segment to the pool, or transferring ownership are not releases. Track charged
segment identity and generation across `small_cur` changes and reused table slots, with no stale
pointers. A conservative prototype that never returns ambiguous credits is safe with respect to the
limit but may lose acceleration. Per-heap caps without a bounded sum are not a process cap; use
bounded aggregate credits or cold-boundary allocation from a shared budget. The budget caps accounted
speculative segments, not a guaranteed counterfactual RSS delta; retained old segments, sidecar
leaves and THP effects still require measurement. Relevant code sites include `reserve_small_segment`,
`release_or_pool_empty_segment`, `release_empty_segment_now`, `dec_live_and_maybe_decommit`, and
`HeapCore::trim_for_recycle` (`crates/core/sefer-registry/src/registry/heap_core/state/ownership.rs`).

Outcome contract to preserve and extend explicitly:

- `Served`: preserve the exact nonzero prefix (even a short one), retain the rest in the magazine,
  preserve the virgin mask, and do not run rescue on the served path.
- `CapacityMiss`: at Stage 0 this is the no-room space check before prepare, so nothing is mutated.
  In the tagged legacy tail it is not universally mutation-free: a no-room carve miss is clean, but
  the failed-reservation route (`None` from `reserve_small_segment` in
  `AllocCore::refill_class_bump_impl`) is also tagged `CapacityMiss`, and `reserve_small_segment_impl`
  in `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs` (non-`numa-aware`
  arm around lines 263–287, and the `numa-aware` arm) calls `drain_small_pool()` before retrying the
  reservation, so a failed reservation may already have mutated/recycled pooled segments.
  At Stage 0 a `CapacityMiss` enters the tagged legacy tail (it does not itself trigger rescue). Only a
  first refill in the tagged legacy tail whose outcome is a clean `CapacityMiss`, with zero prefix and
  actual rescue drain progress (`> 0`), admits the one rescue-retry; a reject at this point must not
  repeat a carve.
- `PreparedCommitMiss`: room existed and prepare completed, but recommit/commit failed. No blocks are
  issued, but prepared sidecar leaves may persist and under lazy commit the decommitted flag may
  differ from its prior state. At Stage 0 it enters the same tagged legacy tail as `CapacityMiss`; it
  is not an immediate rescue and is excluded from the retry predicate (if it ever surfaced from the
  tagged legacy refill, it is treated defensively as a final stop/rollback, never a rescue).
- `ResourceFailure`: may follow a partial sidecar prepare. With an empty prefix it is a terminal null
  result (virgin output `(null, false)`), with no off-path fallback, no fall-through to the legacy tail,
  and no retry; a nonempty legacy prefix already obtained remains `Served`.

Do not return a credit merely on `n == 0`, and do not treat the four outcomes as interchangeable. See
`CarveFirstOutcome` in
`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_carve_first.rs`,
`carve_first_magazine_attempt`, `HeapCore::carve_first_outcome_tail`, and
`refill_magazine_slow_legacy_tail` in
`crates/core/sefer-registry/src/registry/heap_core/alloc/carve_first.rs`. The old unselected path in
`HeapCore::refill_with_large_rescue` retries after any zero without checking rescue progress; a
detector rejection before Stage 0 can leave that existing path unchanged, but after a selected attempt
the code must not return through the old unconditional retry helper.

## 4. Preregistered experiment

### 4.1 Arms and configuration semantics

Arms: feature-off baseline `sefer[feature_off]`; one feature-on build with `off` (`sefer_carve0`),
`unconditional` (`sefer_carve1`), and a new `conditional` arm; `mi` as the mimalloc context. Use a
separate process for each arm and repetition because the configuration is process-wide
first-config-wins. Read back requested/resolved **MODE**, not a shared boolean: add a truthful mode
readback (for example Off / Unconditional / Conditional) alongside the existing boolean compatibility
surface, keep old `carve_first(true)` meaning unconditional, keep the default off, and preserve
default-if-unset and conflict semantics. Relevant current sites are `SeferConfig` and
`with_sefer_config` in `src/global/sefer_alloc/sefer_config.rs` and
`src/global/sefer_alloc/core.rs`, `publish_carve_first`, `publish_carve_first_if_unset`,
`carve_first_enabled` and `carve_first_readback` in
`crates/core/sefer-registry/src/registry/carve_first_flag.rs`, and the judge readback/oracle in
`examples/g1_wild_judge/arm.rs` and `examples/g1_wild_judge/carve_first_diag.rs`. The judge must fail
closed if requested and resolved modes differ.

### 4.2 Scenarios, rotation and fixed inputs

Use P419 scenarios `grow64`, `growmix`, `regrow`, `wild`, `phase`; `large` and `vecgrow` are
descriptive controls only. Use the established 12 paired repetitions with arm rotation within each
scenario and host, one host per job, and no pooling across jobs or hosts. Fix the commit, seeds,
scale, operation count and checksum within each pair.

### 4.3 Metrics and RSS rule

Measure full-round time including frees. Primary time is `ns_per_op` with sampler time subtracted;
show raw `ns_per_op_raw` alongside. `ratio_ci` in `docs/perf/p419/p419_slot_reducer.py` forms
per-repetition paired ratios, logs those ratios, takes the arithmetic mean of the log-ratios, computes
a two-sided Student-t interval on that log scale (confidence level 95/100, not an outcome percentage;
n = 12, df = 11), and then exponentiates the point estimate and both bounds. The reported point
estimate is therefore the geometric mean of the paired ratios, with its two-sided 95% interval. For RSS, use
exact raw-byte medians of peak RSS; apply the breach rule strictly as `ratio > 1.10 AND delta >
64 MiB` on unrounded values before rounding. Name numerator and denominator for every ratio: for the
candidate-versus-feature-off-baseline RSS ratio, numerator is candidate median peak RSS bytes and
denominator is feature-off baseline median peak RSS bytes; for the RSS delta, delta is candidate
median peak RSS minus feature-off baseline median peak RSS in MiB. For candidate time versus
mimalloc context, numerator is candidate `ns_per_op` and denominator is mimalloc `ns_per_op`.

### 4.4 Decision criteria fixed before data

Retain the `grow64` gain against both the feature-off baseline and same-build off (for both
comparisons the candidate-over-denominator time interval upper confidence bound must be below 1), have
no small-scenario memory breach under the strict rule above, and have conditional `wild` median peak
RSS lower than unconditional `wild` median peak RSS. Any established slowdown in a protected scenario
blocks advancement. An interval spanning 1 is inconclusive, not equivalence. For the future owner
gate, require the candidate to be faster than the baseline via upper confidence bound below 1 AND
candidate time / mimalloc time <= 1.10 (numerator candidate `ns_per_op`, denominator mimalloc
`ns_per_op`); do not substitute the old `time_primary_ok` control-inclusion check. Freeze the
detector streak, permission window and segment budget after a separate diagnosis and before the
confirmation slot, never from the confirmation repeats.

### 4.5 Path-activation oracle and validator obligations

Preserve the unconditional oracle: matching requested/resolved mode readback and a positive
`carve_first_blocks_before_first_discovery` delta in every small-scenario repetition. Conditional
needs a distinct validator proving, per repetition and phase: eligible MAG refill misses; detector
accepted and rejected misses; budget accepted and rejected misses; the actual selected Stage 0
attempt; served blocks before discovery; a forced reuse-first opportunity where a same-class reusable
block exists; and concurrent/peak charged credits. Require real conditional service during growth
fill windows. For `regrow`, validate the first fill separately from the post-partial-free phase. In
mixed `wild`/`phase` windows, zero conditional service is acceptable only if the validator proves that
eligible misses were examined and rejected by detector or budget. Measure the conditional speculative
serve / eligible-miss ratio (numerator conditional speculative serves, denominator eligible misses
examined) and require it to be lower than the unconditional speculative serve / eligible-miss ratio
(numerator unconditional speculative serves, denominator eligible misses examined); do not use total
allocation count as the ratio denominator. For the off arm, require zero Stage-0 service, no
uncredited attempt, no credit overrun, and monotonic counters and readbacks. Missing telemetry or the
wrong mode invalidates the record. Judge labels and phase marks are validator aids only and never
allocator inputs.

## 5. Ghost and EV-1 obligations

Preserve the existing ghost protocols and ordering requirements: `p388/*`
(`P388/carve-first-flag`), `p371/mag-*` (`p371/mag-batch-drain-inventory`,
`p371/mag-refill-diag-inventory`, `p371/mag-refill-completion-inventory`),
`depot/owner-only-access`, `owner-drain/release-after-empty`, and sidecar order. Do not convert
diagnostic `Relaxed` counts (`P371_*`, `CARVE_FIRST_*`) into policy inputs. Every new atomic site
(shared credit, mode readback, detector state) needs one exact ghost inventory scope per site and
negative fixtures. Phase predictor state must be owner-only and outside the pinned `HeapCore` layout
(`size_of::<HeapCore>() <= 9472` in `crates/core/sefer-registry/src/registry/heap_core/core.rs`), with
no per-allocation hit or free counter; if the fallback heap cannot safely own state, choose reuse-first
and do nothing. Check cfg-exclusion (default/off builds) and absence of an added hit-path branch as
separate checks from judge results.

EV-1 potential areas from the source report, to be reconciled against the final diff at its HEAD:
`crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs` reaches `R4c-06`, `R4c-07` and
`R-Ph3b`; Small issue reaches `R-Ph3a-native` and `R0-16`, `R0-17`, `R0-19`, `R0-20`;
reserve/pool/decommit reaches `R4c-08`; trim/recycle, TLS/fallback and shared-credit areas only if
the diff reaches them; include broad `R6a-EX2`, `R6a-EX4` and the full/all-features rows. The exact
eventual implementation set depends on the final diff and must be rechecked at that HEAD; this
documentation-only task makes no code claim.

## 6. Recommendation and unknowns

Recommendation: first run a diagnostic with order OFF and record what the detector *would* choose.
Compare that prediction with the actual source of the following normal refill and the judge phase.
For `wild`, diagnose active and pooled Small segments, reserved and committed bytes, Large state,
actual huge pages and page faults by phase using existing diagnostic reconciliation
(`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/decomp_hooks.rs`) and judge
smaps/phase diagnostics (`examples/g1_wild_judge/smaps.rs`,
`examples/g1_wild_judge/phase_diag.rs`). If the RSS source is not Small, or short LIFO bursts
repeatedly fool the detector, stop and do not build a product switch. Then test the budget boundary,
ownership transfer, plain and virgin paths, and every failure outcome; only then run the frozen paired
slot. The default remains unchanged.

What is not established: the number of extra segments, THP residency contribution, per-mechanism time
share, or the cause of the `wild` RSS movement; THP advice is not resident proof and deferred remote
ingress is a protocol risk rather than an established cause. Conditional mode is not implemented, the
conservative budget could exhaust early in `grow64`, the conditional `wild` peak might not fall, the
mimalloc target is not closed, and the phase-detection hypothesis remains a hypothesis until the
diagnostic and preregistered slot test it.
