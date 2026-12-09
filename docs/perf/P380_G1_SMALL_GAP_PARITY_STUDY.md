# P380 — G1 small-size gap parity study (task #362)

Status: **unmeasured study** — no CI performance run, benchmark, or timing
measurement was executed for this task; every number below is quoted from the
committed reports listed in section 10 or read from source in this checkout, and
is never a new measurement. This worktree DOES carry code and checks: the
bench-internals diagnostic build/feature (`bench-internals`), the task-#362
lookup/bank/refill/discovery counters, and the judge's diagnostic JSON emit
(examples/g1_wild_judge/enabled.rs) — these are described here from source
inspection (**OBSERVED**), and the slot in section 8 is how they would be
measured. Companion slot draft (throwaway, do not edit `.github/`):
`docs/perf/p380/p380_profile_slot.yml`.

Evidence labels used throughout:

- **OBSERVED** — a number or behavior directly reported in a cited committed document, or
  directly visible in source in this checkout (repo-relative paths cited).
- **INFERRED** — a derived quantity computed from observed data (Ir ceilings, arithmetic
  sums). Still an estimate; never converted to time.
- **HYPOTHESIS** — a proposed mechanism not yet demonstrated by paired measurement.

Standing rules carried forward from P372 (`docs/perf/P372_G1_SMALL_GAP_LEVER_RANKING.md`):

- **Ir ≠ time.** Instruction counts are never translated to nanoseconds or percentages of
  time. Scenario time percent is **UNKNOWN** wherever no paired timer measurement exists.
- **No pooling across campaigns or hosts.** Host dependence is strong (P322, P324B, P353);
  per-host rows only.
- Huge-page levers are out of scope; `large_dense` appears in the slot as a scenario and a
  no-regression reference, not as a lever target (per the P372 owner scope, while this
  study's slot still profiles it for context because it is a shipped judge scenario).

---

## 0. Allocator layer under test (OBSERVED)

The judge invokes SeferAlloc through direct GlobalAlloc calls on a static allocator object using non-inlined shims in `examples/g1_wild_judge`; it does NOT install SeferAlloc as `#[global_allocator]`, so the process global allocator remains `System`. All timing evidence and conclusions in this study are limited to that judge harness entrypoint and do not establish installed-global or Box-drop behavior (`docs/perf/P345_NEGATIVE_DISCOVERY_CACHE.md`, section 0a).

## 1. Problem statement and measured baselines (OBSERVED)

The G1 small-size gap is Sefer's time deficit vs mimalloc on the five small judge
scenarios, measured with paired rotations of `examples/g1_wild_judge` (direct
`GlobalAlloc` calls through non-inlined shims; `#[global_allocator]` is **not** installed
in the judge harness — `docs/perf/P345_NEGATIVE_DISCOVERY_CACHE.md` section 0a — so all
claims are limited to that judge entrypoint).

Timed sefer/mi ratios (sampler-corrected paired ensembles, 95% interval;
**OBSERVED**, `docs/perf/P324B_G1_JUDGE_INTEL_AND_REPEATS.md`):

| scenario | AMD hosts (scale 1) | Intel hosts (scale 1) |
|---|---|---|
| grow64 | — (not rerun; P322/P350 level ≈ 1.18–1.31) | 1.283 [1.275; 1.290] |
| growmix | — (≈ 1.14–1.18) | 1.138 [1.131; 1.145] |
| regrow | — | 1.073 [1.068; 1.079] |
| wild | 1.237–1.295 | 1.047–1.058 |
| phase | 1.131–1.148 | 1.043–1.048 |

Instruction counts (Callgrind Ir/op, Sefer as % of mi; **OBSERVED**,
`docs/perf/P320_G1_GAP_PROFILES.md`): grow64 140.7%, growmix 116.8%, wild 106.7%,
regrow 99.9%, phase 101.3%, grow1k 91.2%. The fast paths are within ~1.14 Ir/op in
`grow64`; the Ir gap lives in three slow paths — `find_segment_with_free_impl`,
`flush_class_internal`, `try_carve_batch`. **Crucially, Ir parity does not imply time
parity**: `regrow`, `phase` and `wild` are at (or near) instruction parity yet lose 4–30%
in time, and the P335/P336 prototypes show instruction-side wins that lose or do not move
time (section 4).

RSS / fault regime (**OBSERVED**, P320): median minor faults sefer/mi — `regrow`
8566/6152, `phase` 7028/803.5, `wild` 9082/738. P358 shows the mimalloc RSS advantage on
large scenarios (mi peak RSS with ~99.8% anon-huge share vs 63–73% for Sefer arms;
`docs/perf/p358/p358_board.md`) — RSS parity must be part of any parity claim, hence the
guard in section 7.

## 2. Per-scenario analysis (all five scenarios individually)

### 2.1 grow64 — instruction-limited growth churn

- **OBSERVED** (P320): 144.30 vs 102.56 Ir/op (140.7%). Slow-path attribution:
  `find_segment_with_free_impl` 12.20 Ir/op (390 Ir/call, 74.8% in a ~38-instruction scan
  loop of ~7.7 segments/call), `flush_class_internal` 11.93 Ir/op, `try_carve_batch`
  10.48 Ir/op (248 straight-line instructions/call, 74.0%). Together 34.61 Ir/op — 83% of
  the +41.74 Ir/op gap (**INFERRED** sum of whole-function ceilings; see P372 section 4
  for why this does not prove coverage of the gap).
- **OBSERVED** (P324B): timed grow64 1.283 [1.275; 1.290] on Intel 6975P-C; P350/P353
  baselines 1.18–1.31 across hosts. Strongest instruction-correlated scenario.
- **Reading**: this is the one scenario where removing instructions plausibly moves time,
  but the cheap accelerators are all measured negatives (prefetch P325/P327, negative
  cache P345, carve-first P336 — section 4). The remaining candidates are exact codegen
  items (MaybeUninit prefix, ~0.56 Ir/op — far below the gap) and structural redesign
  (section 5).

### 2.2 growmix — flush-dominated growth churn

- **OBSERVED** (P320): 263.90 vs 226.01 Ir/op (116.8%). One function,
  `flush_class_internal`, costs 47.22 Ir/op (761 Ir/call at 0.0621 calls/op) — more than
  the whole +37.89 Ir/op gap. Its loop structure: 50.3% of its Ir in a 48-instruction
  loop of 8.0 iterations/call; 13.8% in a 7-instruction loop of 15.0/call. Bookkeeping
  context (253D, older tree — do not merge baselines): growmix 7.97 segment groups/call,
  8.06 blocks/call, 1.011 blocks/group (`docs/research/253D_flush_run_bookkeeping.md`).
- **OBSERVED** (P327, single Tiger Lake/WSL2 host, non-causal): growmix shows +148.4
  cycles/op and +61.0 active-dTLB-walk cycles/op (descriptive ratio, explicitly not a
  causal share after the P327 correction); source-line attribution puts walk activity in
  the judge's own `Run::free` block read (+27.3), `flush_class_internal` (+23.45) and
  `find_segment_with_free_impl` (+7.32).
- **Reading**: flush is the dominant slow path and the deferred-link-write reading
  (P327 finding 7: Sefer links freed blocks only at flush time, after their translation
  left the TLB, vs mimalloc linking immediately) is the leading **HYPOTHESIS** for the
  walk excess. It is unconfirmed; a structural test would need link-at-free-time
  behavior, which touches the P1-box aliasing defect and the P335 NO-GO surface
  (section 5.1).

### 2.3 regrow — instruction parity, fault- and layout-dominated

- **OBSERVED** (P320): 201.72 vs 201.93 Ir/op (99.9%) yet timed 1.136 raw
  [1.120; 1.152] and 1.073 [1.068; 1.079] sampler-corrected on Intel; minor faults 8566
  vs 6152. Slow-path functions cost ~35.7 Ir/op combined but the total Ir equals
  mimalloc's — Sefer merely spends its instructions differently (its allocator portion is
  *lower* than mi's; the shim +27 Ir/op offset flips the total to parity).
- **Reading**: not instruction-limited. Time is lost in the page-fault / memory-layout
  regime (P313–P319 line of work). Removing flush/scan/carve instructions cannot recover
  it; only placement/retention structure (section 5) could.

### 2.4 wild — instruction parity, cold-block and host-dependent

- **OBSERVED** (P320/P324B): 106.7% Ir/op; timed 1.237–1.295 on AMD, 1.047–1.058 on
  Intel, and a *win* (0.583–0.887) at scale 0.25 on every measured host. Minor faults
  9082 vs 738. `lane_second_chance` 12.93 Ir/op dominates the Sefer allocator portion
  (21.20 Ir/op total vs mi 33.05 — Sefer's allocator Ir is *below* mi's here).
- **OBSERVED** (P327): +0.19 branch mispredicts/op (2.9x), +1.7 walk cycles/op — small,
  single host, non-causal.
- **Reading**: wild is a magazine/lane cold-working-set problem, not an Ir problem. The
  P335 direct-free prototype regressed wild by 1.281–1.285 precisely because touching the
  block body on free is expensive on cold working sets (P335 section 0 item 3). The lane
  simplification candidate of P372 (candidate 3) is **NO-GO for behavior** until a
  lane-activation diagnostic has run; P335's NO-GO stays preserved.

### 2.5 phase — instruction parity, fault regime

- **OBSERVED** (P320): 101.3% Ir/op; timed 1.166 raw, 1.131–1.148 AMD, 1.043–1.048
  Intel; minor faults 7028 vs 803.5 — the largest relative fault excess of all five. The
  Sefer allocator Ir/op is 5.49 vs mi 33.18 (Sefer *cheaper* in Ir). `lane_second_chance`
  is 0.22 Ir/op — negligible.
- **Reading**: phase is purely a fault/placement scenario. No instruction-side lever can
  help; the parity path runs through placement/retention and fault behavior (sections 5
  and 6). P326 further shows the AMD phase gap is mostly user time, not fault time, with
  the cause unconfirmed — so even the fault reading is incomplete and must stay labeled
  **OBSERVED numbers / HYPOTHESIS mechanism**.

### 2.6 large_dense (slot reference, not a lever target)

- **OBSERVED** (P358 board, external report branch): best `large_dense` sefer/mi point
  across all Sefer arms and runs 1.6752 — far from parity; mi peak RSS ~1.9 GiB with
  ~99.8% anon-huge share. Large-scenario parity is a different campaign (huge-page/THP
  levers), excluded here per the P372 owner scope; this study's slot keeps the scenario
  for no-regression context only.

### 2.7 Diagnostic fields: requested vs actually emitted (source evidence: OBSERVED)

Diagnostics are chosen to separate the two live mechanism families (lane behavior
vs fault/placement). **Requested diagnostics and actually emitted metrics must be
kept distinct.** What the judge's `bench-internals` build actually emits, read
from the JSON record after the timer stops (source: the emit block in
`examples/g1_wild_judge/enabled.rs`; counters in
`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/
table_diag.rs` and `crates/core/sefer-segment/src/support/facade/counters.rs`):

1. **Existing lane/tier aggregates** (WILD-2 oracle, original feature gate kept):
   `lane_second_chance`, `tier1_hits`, `tier1_misses`. These cannot partition
   memo vs own_cache tiers (P372 section 3.3).
2. **Task #362 lookup-mechanism diagnostics** (per-thread snapshot taken after
   the timer stops; appended keys, previous JSON shape unchanged):
   `canonical_calls`, `canonical_memo_misses`, `canonical_own_cache_misses`,
   `hash_find_fallback`, `hash_find_bank_probe`, `bank_find_calls`,
   `bank_find_hits`, and the new `bank_chance` bump (segment-table hash lookup
   bank-chance path, `bump_bank_chance` in
   `crates/core/sefer-segment/src/support/facade/counters.rs`). Activation
   counts, not Ir, are the diagnostic (Ir is never time). **Scope: these are
   mechanism-wide for the owning thread** — they aggregate every
   `canonical_base_of` / `bank_find` caller on the thread, not only flush
   traffic.
3. **Task #362 flush-specific per-thread lookup diagnostics** (new; OBSERVED
   in `examples/g1_wild_judge/enabled.rs` and
   `crates/core/sefer-segment/src/support/facade/flush_lookup_diag.rs`):
   `flush_canonical_calls`, `flush_memo_misses`, `flush_own_cache_misses`,
   `flush_bank_probe_calls`, `flush_bank_probe_hits`,
   `flush_hash_find_bank_probe`, `flush_hash_find_fallback`. Same window
   protocol as item 2 — the judge calls `dbg_flush_lookup_reset()` BEFORE its
   timer (together with `dbg_lookup_diag_reset()`, enabled.rs line 501) and
   `dbg_flush_lookup_take()` strictly AFTER the timer stops (enabled.rs line
   570) — but the window is opened only around the flush candidate lookup:
   the flush site in `flush_class_internal` enters a `with_flush_lookup`
   scope and, while the window is open AND the mechanism diagnostic is
   enabled on the thread, mirror `record_*` bumps at the SAME instrumentation
   sites accumulate the flush-scoped counts (`FlushLookupDiagSnapshot`,
   `flush_lookup_diag.rs` doc comment). They cover only the single
   `self.table.canonical_base_of(candidate)` call of the magazine flush —
   exactly the population the P372 `bank_find` break-even question (h) is
   about. What they measure: the flush-scoped **bank probe hit rate**
   `h_flush = flush_bank_probe_hits / flush_bank_probe_calls` (OBSERVED
   counts; the ratio itself is INFERRED once a run exists), the
   memo/own_cache miss funnel above it, and how many of the flush calls'
   tier-2 `hash_find` probes were DISPLACED bank hits versus ordinary non-hit
   fallbacks: the DISPLACED count is `flush_hash_find_bank_probe` (the probe
   HIT the bank), while `flush_hash_find_fallback` counts ORDINARY NON-HIT
   fallback probes and is NOT a displaced-call count. The judge also emits explicit scope labels
   `"canonical_bank_diag_scope":"per_thread_per_run_window"` and
   `"refill_discovery_scope":"process_wide_since_process_start"` so consumers
   do not mix per-thread windows with process-wide atomics.
4. **Atomic-site detail (OBSERVED)**: no new atomic increment or
   ordered-protocol site was added, but one new diagnostic
   `AtomicU64::load(Ordering::Relaxed)` read observes the PRE-EXISTING
   `B4_U31_DISCOVERY_SCANS` counter in
   `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/
   table_diag.rs` (`dbg_b4_u31_discovery_scans`). The counter atomic and its
   increment site predate this task; the new accessor is a read-only observer.
   The `dbg_*` accessor is covered by the existing `hook/test-fns` scope in
   `docs/verification/ghost-rules.json` (around line 1357), so no new catalog
   scope is needed.
5. **Existing process-wide activation counters**: `refill_events`
   (`AllocCore::dbg_s1_refill_events`) and `discovery_scans`
   (`AllocCore::dbg_b4_u31_discovery_scans`). Scope stated explicitly: these
   are **process-wide atomics accumulated since process start** (the judge
   runs exactly one scenario per process, so the values coincide with this
   run's, but the scope differs in principle from items 2–3), and
   `discovery_scans` is the **B4_U31 discovery-sidecar scan count only** — it is
   NOT a count of all `find_segment_with_free` invocations and must never be
   read as one; P320's per-call loop structure (~7.7 segments/call) therefore
   cannot be recomputed from it.
6. **Already unconditional post-timer judge fields** (present in every build,
   not bench-internals-gated, not new): `user_ms`, `kernel_ms`, `faults`, plus
   the base record keys `ns_per_op`, `ns_per_op_raw`, `peak_rss`, `end_rss`,
   `checksum`, `smaps_errors`, `sampling_ns`.

**Counter ownership by slot (task #362)**: ALL section 2.7 diagnostic
counters — the item 2 mechanism-wide keys, the item 3 `flush_*` keys, both
scope labels, and the item 4 process-wide counters as read through
`dbg_b4_u31_discovery_scans` — are owned and emitted ONLY by the PAIRED slot's
diagnostic pass (`docs/perf/p380/p380_paired_slot.yml`, bench-internals
build). The PROFILER-ONLY slot (`docs/perf/p380/p380_profile_slot.yml`) owns
no counters of any kind: it runs no bench-internals build, no timed campaign
and no paired reducer, and emits only profile/count/disassembly artifacts.

**No within-phase hypothesis is tested.** Stated explicitly so it cannot be
read into the design: this measurement plan does NOT test any phase-by-phase
(within-scenario-phase) hypothesis. The `phase` scenario's per-phase fault
behavior is observed only as ONE FINAL PROCESS-LEVEL observation — P320-style
`faults`/`user_ms`/`kernel_ms` counters read once after the timer stops — and
the phase workload's 100k-operation phases get NO per-phase instrumentation:
the only intra-run signal is the judge's `/proc/self/smaps` sampling (counted
in `smaps_errors`, outside the timer), which samples the RSS trajectory, not
faults or diagnostics per phase. No phase-by-phase faults or diagnostic
counter breakdown exists in either slot, and none is claimed.

Fields that do **not** exist and are **not** added by this task:

- **No blocks-flushed counter, and no `flush_class_internal` call-count
  counter in the plain (Callgrind/timed) builds.** What *does* now exist
  (item 3) is the flush-window lookup counter set, emitted only by the
  bench-internals build: `flush_canonical_calls` counts the flush
  candidate-lookup `canonical_base_of` entries (one per flush candidate
  lookup, not per block), so it approximates the flush call population of the
  window, but it is NOT a `flush_class_internal` call counter and NOT a
  blocks-flushed counter. P320's `flush_class_internal` calls/op 0.0621–0.0624
  remains a **Callgrind** observation.
- **No `free_magazine_park` / `free_magazine_full` counters.** P320's whole-
  function Ir/op for those names (1.90 / 1.55 wild) is the only evidence about
  them; no runtime counters are emitted or added.
- **No carve-call counter and no total-discovery counter** (see item 4 for the
  narrow scope of `discovery_scans`; no runtime total of all
  `find_segment_with_free` invocations exists or is claimed).

**Cost of the displaced `hash_find` — what counts and what Callgrind can and
cannot show (OBSERVED capabilities / INFERRED limits)**: the flush-window
counters split the flush calls' tier-2 `hash_find` probes into the DISPLACED
bank hits (`flush_hash_find_bank_probe` — the probe HIT the bank) and the
ORDINARY NON-HIT fallbacks (`flush_hash_find_fallback` — NOT displaced), so the diagnostic pass answers *how often* the
displaced `hash_find` executes on the flush candidate population — the
activation side of the P372 lever. What the counts cannot show is the *cost*
of that `hash_find` in instructions or time: activation counts are not Ir and
Ir is never time. Callgrind (plain build, PROFILER-ONLY slot item 2, section 8)
*can* attribute
self-Ir to the `hash_find` / fallback functions and annotate them
per-instruction, but (a) the plain build never opens a flush window, so
Callgrind cannot split its `hash_find` Ir between flush-candidate calls and
other callers — the flush-specific attribution exists only in the
bench-internals build's counts; (b) Callgrind runs at scale 0.125 on the plain
codegen and still says nothing about time. A diagnostic-build Callgrind run
is NOT measured in either slot; the flush_lookup helper and the
inline-never shim would allow one to attribute per-call Ir on the hit-path
keys, and its protocol is a separate, explicitly labelled pass owned by a
separate run. **Concrete next-step protocol (unexecuted; no cost conclusion
is drawn until a report exists)**: (1) build the diagnostic binary
(features exactly `"production internals bench-internals"`) and run it
under Callgrind (`valgrind --tool=callgrind --dump-instr=yes
--dump-line=yes`) on the SAME scenario and scale as the diagnostic pass
(growmix, scale 1 for the flush window); (2) extract self-Ir and call
counts for `hash_find_after_bank_probe_hit` and the fallback `hash_find`
with the existing cg extractor
(`python3 -I docs/perf/p320/p320_cg_extract.py CGOUT OUTDIR PREFIX`);
(3) compute per-call self Ir = helper self Ir / helper call count on the
identical hit keys the window recorded; (4) acknowledge explicitly that the
instrumentation build's overhead and codegen differ from the plain build's
(window branches, inline-never shim, no LTO-identical layout) — keep the
result SEPARATE from the plain-build Callgrind cells and from timed
numbers, and make NO Ir→time inference (Ir is never time). Its report
result is not available yet and no cost conclusion is drawn. If ever included,
the window's extra branches would
then appear in the instruction stream and its runtime differs from the plain
build's — the profiler-only slot's Callgrind cells are plain-build
only.
- **PMU events** (`cpu-cycles`, `instructions`, `branch-misses`,
  `dtlb_load_misses.walk_completed/walk_active`, `cycle_activity.stalls_*`,
  P327 set) are used **only where a host exposes a PMU**, as descriptive,
  single-host, non-causal observations; they are not part of the judge's emitted
  JSON and not guaranteed on CI runners.

**Observed vs hypothesis separation for these fields**: the emitted counters and
the P320/P345 Ir/op and call/op tables are OBSERVED; that lane activations *cause*
the wild gap, or that walks *cost* the growmix gap, is HYPOTHESIS (P326: "the time
gap at instruction parity has no confirmed cause"; P327 correction section 1a
explicitly retracts the causal share reading).

**Instrumentation bias rule**: all diagnostics come from the separate bench-internals
build/pass (`docs/perf/p380/p380_paired_slot.yml` step "Diagnostic pass"), never from
the timed rotation; JSON diagnostic keys are read from the emitted record, i.e. **outside
the judge's timed region**. The precedent for why: the judge once sampled
`/proc/self/smaps` inside its own timed region, costing up to ~15% of `wild` on AMD and
~5% on Intel (P324B sampler tables), which inverted conclusions until corrected.

## 3. The P372 lever-rank insight (inherited, condensed)

**OBSERVED** from `docs/perf/P372_G1_SMALL_GAP_LEVER_RANKING.md`: of eight ranked
function-level levers, only two are prototyping-worthy — (1) flush-only read-only
`bank_find` after own-cache miss (ceiling +3.56..4.74 Ir/op growmix, data-gated
on an unmeasured hit rate h with an old estimated break-even band of 36–52%,
requiring
h > 52% if that band is trusted — **note the slot's flush-specific window
(section 2.7 item 3) now makes h directly measurable per scenario as
`flush_bank_probe_hits / flush_bank_probe_calls`: the data gate for lever (1)
is this MEASURED flush h. The old 36–52% break-even band itself remains ONLY
ESTIMATED — not validated by any measurement — and a measured h does not
remove the need for the break-even figure: h replaces the unknown activation
side, while the break-even stays an estimate until the displaced-`hash_find`
cost is measured (section 2.7 cost note; section 8 Callgrind-diagnostic
protocol)**) and (2) `MaybeUninit` for the `recycled_bases` prefix
(exact 9 Ir/call ⇒ ~0.56 Ir/op). Everything else is NO-GO or REJECTED with measured
evidence. The decisive arithmetic: the grow64 whole-function triad (34.61 Ir/op) does
not even cover the +41.74 Ir/op gap, so **function-level levers cannot be shown to close
the gap**; and instruction savings have repeatedly failed to convert to time (section 4).
This is why this study treats structural redesign (section 5) as the parity path rather
than more micro-levers.

## 4. Prior negatives that constrain any new proposal (all OBSERVED)

1. **P335 — magazine-free direct own-thread free: NO-GO.** grow64/growmix time −2…−3%,
   but `wild` 1.281–1.285 and `phase` 1.193–1.219 (+RSS 1.7–2.5% there); it writes the
   free-list link into the freed block — the open P1-box aliasing defect
   (`docs/correctness-open-items/TRACKED_correctness_residuals.md`). The off-body variant
   (PH3C B3') cost up to +3.6% hot-path Ir and failed its gate. Proves: instruction wins
   can lose time where blocks are cold.
2. **P336 — carve-first refill: NO-GO.** Growth scenarios faster (grow64 0.892–0.934)
   but `wild` time 1.030–1.082 and **`wild` peak RSS ~1.7x base in all three runs**;
   discovery bypasses positive reuse; the prototype merged `Ok(0)` with failure (review
   blocker). Proves: refill-order changes trade time against RSS on cold scenarios.
3. **P345 — negative-discovery cache: NO-GO.** Activation proven (CALL counts fall
   2871→260 growmix), no visible RSS delta, but time gain small and host-dependent
   (interval contains 1 in 16 of 21 cells), disabled once the segment directory
   materializes (~32 segments) so it does not extrapolate to larger workloads, and the
   invalidation protocol has no Loom/Miri proof.
4. **P325 / P327 prefetch (headers, flush blocks): NO-GO.** No time effect anywhere;
   grow64 +1.8%..+2.4% on three of four hosts, Callgrind Ir +2.1%.
5. **P327 THP `always`: no change** in walk ratios on the local host — missing huge
   pages are not the walk cause.
6. **X5/T10 scan-hints, grouping, inline-boundary tuning**: rejected (model estimates
   negative or unmeasurable; `docs/perf/OPEN_ITEMS.md` and P372 section 2).

Constraint set any new mechanism must respect (**OBSERVED**, from
`docs/verification/ghost-rules.json` and P372 section 1.2): P5–P12 and P23 ghost
protocols (route pin, route-pin cache, sidecar bitmap, leaf classes, active-kind, depot,
owner-drain credits, ingress), R1-01 (no direct push while a dealloc frame is live), the
scan-integrity early `kind_at` check (`docs/research/328_scan_integrity_options.md` —
"no change" recommendation), and the atomic-site catalog duties of
`docs/GHOST_CHECKS_PLAN.md` (R1–R10) for any new counter.

## 5. Feasible structural redesigns (all HYPOTHESIS; exact cost/risk stated)

These are the only directions with a plausible path to parity because the five-scenario
analysis (section 2) shows two of the five gaps are not instruction-limited at all, and
the instruction-limited ones exceed their whole-function budgets.

### 5.1 Non-batch (immediate) flush / link-at-free-time

**Idea.** Link freed blocks into their segment/page free list at free time (mimalloc
style) instead of parking them in the per-class magazine and batch-flushing via
`flush_class_internal`.

- **Targeted gap**: growmix (flush 47.22 Ir/op + the deferred-link TLB hypothesis, P327
  finding 7) and partially grow64 (flush 11.93 Ir/op).
- **Cost/risk**: HIGH. The naive variant *is* P335's direct free — measured NO-GO (wild
  +28%, phase +19%, P1-box aliasing). A viable variant must keep the no-body-write
  property of the magazine (the `tcache.rs` comment states the magazine free path never
  reads or writes the block body) while still making the block discoverable at allocation
  time — that is an off-body structure (5.2), not a body write. **RSS**: P336 shows the
  direction of risk — anything that skips positive reuse on cold scenarios raises RSS;
  any prototype must carry the per-cell RSS guard. **Unsafe**: the off-body variant
  needs no body access but introduces its own pointer-metadata structure; P345 shows even
  a one-`u64`-per-owner structure demands an invalidation proof. **Ghost protocols**: P10
  owner-drain credits (`owner-drain/credit-*`), P23 ingress (remote publication/take/
  arm/drain), P5/P6 route-pin rules, and the depot rule `depot/flush-reloads-parked` all
  constrain the flush path; moving publication earlier almost certainly re-orders
  ordered sites, requiring the R1/R2/R3 catalog+fixture updates of
  `docs/GHOST_CHECKS_PLAN.md` before merge. **Tests**: `tests/regression_batch_flush.rs`
  (L-4), `tests/r11_ph3a_magazine_refill_partial.rs` (partial-prepare oracle),
  `tests/loom_g1_ingress_exact.rs`, `tests/loom_terminal_owner_drain.rs`, plus new
  LIFO-order / double-free / partial-prepare suites.
- **Probability of parity contribution**: MODERATE for growmix *Ir* reduction (the flush
  budget is the largest single block), **LOW-MODERATE for time** — P335 measured that
  removing the magazine path entirely saved only 2–3% where frees dominate, so the
  structural win must come from TLB/placement behavior, which is unproven. Conditions:
  measured walk-attribution on a PMU host reproducing the P327 flush attribution on a
  CI-class machine, plus a paired x/b CI < 1 on growmix without wild/phase regression.

### 5.2 Mimalloc-like per-page (segment-local) free lists with off-body pending links

**Idea.** Give each small segment a segment-local free list plus a small off-body
"pending link" table (like mimalloc's page-local free list with a thread-delayed queue)
so that local frees are O(1) without touching the block, and remote frees enter the
existing ingress.

- **Targeted gap**: grow64/growmix Ir ceilings (find 12.20+11.31, flush 47.22, carve
  16.59 Ir/op in the worst cells) and the cold-block wild/phase behavior (no body write,
  P335's failure mode avoided by construction).
- **Cost/risk**: HIGH. **RSS**: the pending-link table is per-segment metadata — the P327
  "compact side table" idea; at one pointer per block this is measurable and must be
  budgeted against the +10%/+64 MiB guard; P36-style metadata consolidation
  (`docs/perf/P327_G1_HARDWARE_COUNTERS_LOCAL.md` section 3 item 2) is the RSS-friendly
  variant (one page per heap instead of one per segment). **Complexity**: replaces the
  magazine/flush lifecycle — the single most invariant-dense region of the allocator
  (`alloc_core_small_magazine.rs` flush path, P10 credits, L-4 `recycled_bases`
  semantics). **Unsafe**: intrusive list heads inside segment metadata (not block
  bodies) keep the P1-box defect out of scope, but the init-prefix and publish-order
  proofs are new. **Ghost protocols**: same set as 5.1, plus P7 sidecar-bitmap and P8
  leaf-classes if discovery reads the new structure. **Tests**: full Loom/Miri coverage
  of the new list protocol plus the existing batch-flush and refill oracles.
- **Probability of parity contribution**: MODERATE overall — it is the only proposal
  that plausibly addresses *both* the instruction-limited and the placement-limited
  scenarios simultaneously, and it is how mimalloc itself achieves the reference
  numbers. Conditions: the diagnostics of section 2.7 must first show that (a) flush
  group/block counts confirm the magazine is the dominant work source on growmix at
  scale 1 (the 253D numbers are an older tree), and (b) wild lane activations are
  concentrated where an off-body list would remove them.

### 5.3 Refill / discovery redesign (discovery on allocation-demand with positive-reuse preservation)

**Idea.** Re-order or split the refill path so that the discovery pass
(`find_segment_with_free_impl`) runs *incrementally* (bounded work per refill miss,
cursor-resumable) instead of as an all-at-once ~8-segment scan, and so that discovery
also performs the positive-reuse role that carve-first removed (P336's RSS failure).

- **Targeted gap**: grow64/growmix/regrow Ir (12.20 / 11.31 / 12.25 Ir/op), regrow time
  indirectly (fewer discovery passes → fewer segment touches → different fault pattern —
  HYPOTHESIS only).
- **Cost/risk**: MEDIUM. **RSS**: the P336 lesson applies — any scheme that avoids
  discovery must not skip positive reuse; a resumable cursor keeps discovery happening,
  only spread out, so RSS risk is lower than P336's. Note a per-class cursor **already
  ships** (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/class_cursor.rs`),
  and the negative cache is NO-GO — so the new content is *incremental bounding*, not
  caching. **Unsafe**: none inherently. **Ghost protocols**: the scan-integrity early
  `kind_at` check must be preserved on every partial visit (`328_scan_integrity_options.md`);
  P23 ingress poll ordering must stay. **Tests**: `tests/regression_t10_find_segment_multiseg_recovery.rs`,
  `tests/segment_directory_a5*.rs` (verified names: `a5.rs`, `a5_miri.rs`,
  `a5_proptest.rs`), `tests/b4_class_cursor_invalidation.rs`, plus a new
  bounded-work-per-miss oracle.
- **Probability of parity contribution**: LOW-MODERATE for Ir, LOW for time (regrow is
  not instruction-limited). This is the cheapest structural candidate and a reasonable
  first prototype if 5.2 is judged too heavy, but it cannot alone close growmix.

### 5.4 Probability summary and parity conditions

Overall judgment (**HYPOTHESIS**, explicit): on current evidence the probability that
function-level levers alone reach the GO threshold (section 7) on grow64 is LOW and on
growmix MODERATE-LOW; structural redesign (5.1/5.2) is the only direction with a
credible path, with a realistic overall chance of full five-scenario parity within a few
prototypes of roughly MODERATE, conditioned on: (a) the section 2.7 diagnostics confirming where work and
faults concentrate at scale 1 on AMD and Intel — in particular the
flush-specific window (section 2.7 item 3) supplying the measured flush
bank-probe hit rate `h_flush = flush_bank_probe_hits / flush_bank_probe_calls`,
which converts the section-3 flush lever from its old estimated break-even band
into a **data gate only**: the gate decides GO/NO-GO on activation and does
**not** measure the displaced `hash_find` cost in Ir or time (section 2.7's
cost note: counts are not Ir and Ir is never time); (b) any
behavioral arm keeping wild/phase within control noise; (c) RSS guard satisfied per cell;
(d) ghost/unsafe proofs completed. Negative conditions that would abort: PMU attribution
showing the time is kernel-fault time (user-side levers cannot recover it), or the wild
gap persisting at scale 0.25 where Sefer already wins (making "parity" host/scale-
specific rather than general).

## 6. Opt-in configuration plan per candidate (default behavior unchanged)

Every candidate ships behind its own opt-in switch; the shipped default (`SeferAlloc::new()`
behavior) is byte-identical until an owner decision promotes it. Two mechanisms exist,
matching the P372 protocol: a measurement-only cfg per prototype
(`--cfg p380_<candidate>` with `--check-cfg`, disabled by default, as P335/P336/P345 did)
for the measurement phase; and, on promotion, a config axis rather than a cfg.

- **5.1 non-batch flush** → config axis `small_free_publication: {MagazineBatch (default),
  Immediate}` — a new axis in the new independent `SmallPathConfig` (section 6.1),
  default Current.
- **5.2 page free lists** → config axis `small_page_freelist: {Off (default), SegmentLocal}`
  in the same `SmallPathConfig`, plus a metadata-budget knob alongside it (not in
  `SmallSegmentPoolConfig`, whose fields are public and would take a literal break).
- **5.3 incremental discovery** → config axis `discovery_mode: {FullScan (default),
  Incremental}` in the same `SmallPathConfig`.

### 6.1 API inspection — can a user change one handle while retaining others defaulted?

**OBSERVED** (source in this checkout): yes for the two existing axes, no for anything
new. `crates/core/sefer-policy/src/policy/profile.rs` defines `Profile::new()` (both axes
`Default`, documented byte-identical to `SeferAlloc::new()` — the R31-9 fix recorded in
`CHANGELOG.md` made `Profile::DEFAULT` genuinely byte-identical, verified by
`tests/profile.rs`) with independent `const fn` chaining: `Profile::new().small_pool(...)`
leaves `large_cache` at `Default`, and vice versa — so **a user can already change one
existing handle and keep the other defaulted**, in a `const` `#[global_allocator]` static
via `SeferAlloc::with_profile(...)`, or with full manual control via the low-level
builders `LargeCacheConfig::new()` / `SmallSegmentPoolConfig::new()` and
`SeferAlloc::with_config(CONFIG)` (both documented in `crates/core/sefer-policy/src/
large_cache_config.rs` and `small_segment_pool_config.rs`; `with_config` bakes the
`LargeCacheConfig` into a static at compile time, per `CHANGELOG.md` R30-6).

**Gap**: none of the existing axes expresses flush/refill/discovery or free-list
structure, and the plumbing makes a setter-only fix insufficient (**OBSERVED**):
`Profile` carries only `small_pool: SmallPoolPolicy` and `large_cache:
LargeCachePolicy` (both private fields), and produces the runtime config solely
via `Profile::to_config(self) -> LargeCacheConfig`, which maps the two policies
onto fixed `LargeCacheConfig` field values and defaults everything else. New
axes added only as `Profile` setters would therefore be (a) silently discarded
by `to_config` — which would have to name the new defaults explicitly to build
a `LargeCacheConfig` — and (b) unreachable through `SeferAlloc::with_config(
LargeCacheConfig)`, the low-level path that bakes the config into a `const`
static. `with_config` and its `LargeCacheConfig` builder fields currently cover
large cache + pool/depot/route/THP knobs only; flush publication, page-local
freelist and discovery mode are absent from that chain entirely.

**Minimum viable design (no code in this task)**: a new independent
`SmallPathConfig` (with `SmallPathPolicy`-style enums inside), **nested as one
field of the top-level runtime config** and carried through the whole
construction chain, not bolted onto `Profile` alone:

1. **Struct**: `pub struct SmallPathConfig { small_free_publication:
   Option<SmallFreePublication>, small_page_freelist: Option<SmallPageFreelist>,
   discovery_mode: Option<DiscoveryMode> }` — every field `Option<enum>`, `None`
   (= `Current`, the shipped behavior) as the default, each axis independently
   opt-in, with a `SmallPathConfig::new()`/`DEFAULT` plus `const fn` setters in
   the existing `LargeCacheConfig`/`SmallSegmentPoolConfig` builder style.
2. **Carriage**: `LargeCacheConfig` gains one `pub small_path: SmallPathConfig`
   field (or the top-level config struct gains it, whichever the promotion
   commit selects — the requirement is that it is carried by the same object
   `SeferAlloc::with_config` and `with_profile` both consume, so
   `AllocCore`/heap construction resolves it alongside the existing knobs,
   mirroring how `pool: SmallSegmentPoolConfig` is already threaded through the
   identical construction-time plumbing).
3. **Profile delegation**: `Profile` gains one private field `small_path:
   SmallPathConfig` plus convenience `const fn` setters
   (`small_free_publication`, `small_page_freelist`, `discovery_mode`) that
   delegate to it; `Profile::to_config` sets `small_path` on the config it
   returns instead of dropping it. `Profile::new()`/`DEFAULT` keep all-`Current`,
   staying byte-identical to `SeferAlloc::new()` (R31-9 invariant), and each new
   axis remains independently settable.
4. **`const fn` static-init** of `with_profile` and `with_config` is preserved
   (all setters stay `const fn`, matching the existing pattern).
5. **Tests**: `tests/profile.rs` gains the same "one axis alone does not
   perturb the other" cases it already has for the existing axes, plus a
   `with_config`-path case asserting the nested defaults resolve to the current
   behavior.

**Source-compatibility consequence (OBSERVED from the struct, stated
explicitly)**: `LargeCacheConfig` is a plain `pub` struct with **all fields
public and no `#[non_exhaustive]`** (`crates/core/sefer-policy/src/
large_cache_config.rs`), so exhaustive struct literals (`LargeCacheConfig {
budget_bytes: ..., .. }` naming every field) compile today and **would break
when the `small_path` field is added** — the same source break the struct-level
compatibility note there already records for `huge_page_extent`/`huge_page_origins`,
and the private/`#[non_exhaustive]` alternatives are a strictly larger break
(they block exhaustive literals from outside the crate entirely). This is
accepted for the promotion commit and recorded in the changelog, on the
precedent that zero exhaustive literals of this type exist in this repository
and setter-based/`DEFAULT` construction is unaffected. By contrast, adding the
private `small_path` field to `Profile` is **source-compatible**: its fields
are already private and it exposes only constructors/setters, and builder
(`Profile::new().axis(...)`) callers are unaffected — no required fields are
added to any public struct literal, and the new `SmallPathConfig` itself ships
with `new()`/`DEFAULT` and `Option` fields, so even its own literals are
optional.

## 7. GO thresholds and decision protocol

Adopted from P358 and P372 section 6.2:

- **GO threshold (parity)**: for each target scenario/host cell, the sefer/mi paired
  time ratio with the candidate enabled has a **95% upper bound ≤ 1.1** (point ≤ 1.1
  required as well; strictly < 1.1 preferred), with `ctl/b` control interval containing 1.
- **RSS guard (per cell, against base `b`)**: median peak-RSS ratio ≤ +10% **OR** median
  delta ≤ +64 MiB.
- Candidate-specific preregistrations inherit P372's: the 5.3 candidate requires measured
  activation (CALL-count or diagnostic-counter) evidence before a behavioral arm; any
  candidate touching the flush path requires the L-4 and partial-prepare oracles green.
- Improvement arms additionally require x/b 95% CI entirely < 1; no-regression controls
  (`large`, `vecgrow`) must stay within control noise.
- All rows reported per host, never pooled.

## 8. Measurement plan: the two slots, reps, estimates and disassembly

The measurement plan is split into TWO documentation slots (task #362), each
with its own `timeout-minutes: 60` and neither committed to
`.github/workflows/`:

- PROFILER-ONLY slot — `docs/perf/p380/p380_profile_slot.yml`: fp sampling,
  Callgrind, flamegraphs and address-based disassembly ONLY. It runs NO timed
  campaign and NO judge diagnostics (the earlier draft's 144-launch paired
  timed campaign and its raw reducer were removed from this slot; it owns no
  raw/ evidence directory and reports no clean times).
- PAIRED/DIAGNOSTIC slot — `docs/perf/p380/p380_paired_slot.yml`: the paired
  timed campaign and the bench-internals diagnostic pass.

**PROFILER-ONLY slot** (`p380_profile_slot.yml`):

1. **Profiling frame-pointer build** — `fp` build, `-C force-frame-pointers=yes`
   + line tables, `strip=none`, features exactly `"production internals"`;
   2 launches per (scenario, arm) cell at scale 1 = 6 scenarios x 2 arms x 2 =
   24 launches, one `perf.data` per launch (distinctness asserted),
   `perf record -F 1999 -e cpu-clock --call-graph fp`; `perf script` dumps
   (leaf-first, reversed at collapse; symbols with spaces preserved — the P320
   defects 1–2), folded stacks summed per cell (reps 1..2), `inferno-flamegraph`
   SVGs and per-scenario sefer-vs-mi diff SVGs uploaded as **artifacts only**.
2. **Callgrind** — plain build, features exactly `"production internals"`
   (NO bench-internals; no diagnostic build exists in this slot),
   `--dump-instr=yes --dump-line=yes` (per-instruction and per-line counts),
   one run per cell at scale 0.125; raw `.out` kept gzipped as authoritative
   evidence. Extraction **reuses the existing P320 tool**
   `docs/perf/p320/p320_cg_extract.py` (CLI
   `python3 -I docs/perf/p320/p320_cg_extract.py CGOUT OUTDIR PREFIX`): it
   parses the raw callgrind format directly (compressed `fn=(id)` names,
   relative `+N`/`-N`/`*` positions, explicit `calls=` block consumption) and
   writes the top-8 functions by self Ir with per-instruction annotations.
   Its output annotations carry `fn` NAMES ONLY — they are a per-instruction
   COST source and are explicitly NOT an address source. The
   `callgrind_annotate` table is kept only as a bounded cross-check (P320
   defect 5). **Callgrind limitation stated explicitly**: the plain build
   never opens the flush-lookup window, so Callgrind can give self-Ir for the
   `hash_find` / fallback code but cannot split it into flush-candidate vs
   other callers; that split exists only as bench-internals activation counts
   (section 2.7). The flush_lookup helper
   (`crates/core/sefer-segment/src/support/facade/flush_lookup_diag.rs`) and
   the extra bench-internals-only inline-never shim
   `SegmentTable::hash_find_after_bank_probe_hit`
   (`crates/core/sefer-segment/src/segment/segment_table/impl_group/
   segment_table_impl.rs` — routes the bank-hit `hash_find` through a distinct
   non-inlined function) WOULD allow a bench-internals Callgrind pass to
   attribute per-call self Ir on the hit-path keys, but **no Callgrind
   diagnostic pass is measured** in either slot; the protocol for one is a
   separate, explicitly labelled diagnostic-build pass owned by a separate
   run, and its report result is **not available yet — no cost conclusion is
   drawn and the current cost of the hit-set is UNKNOWN**; the concrete
   next-step protocol (diagnostic binary under Callgrind on the same
   scenario/scale, cg extractor for self-Ir/call count, per-call self Ir,
   separate from plain-build cells, no Ir→time inference) is stated in
   section 2.7.
3. **Disassembly by address, never by name — the address source is SOLELY
   `perf report -D`** — per run the slot saves
   `perf report -i <data> --stdio --no-children -D` as
   `*.report-symaddr.txt`. Its `PERF_RECORD_MMAP(2)` events give the fp
   binary's runtime load mapping and its `PERF_RECORD_SAMPLE(IP, ...)` events
   give runtime instruction addresses with sampled period; each runtime IP is
   converted to a file offset via the MMAP mapping, then to a link-time
   virtual address via the binary's ELF LOAD program headers (`readelf -lW`),
   and resolved to the CONTAINING `nm --demangle` T/t/W/w text-symbol range;
   the top-8 symbols per run by sampled period are cut with
   `objdump -d --start-address --stop-address`. The disassembled binary is the
   fp build (the sampled code); the plain-build Callgrind annotations stay the
   per-instruction cost source for the plain codegen. NO name-based address
   resolution remains (the earlier draft's nm-matching of Callgrind `fn` names
   was removed). This bakes in the P320 defect finding (stated explicitly, as
   required): P320's first runs called `perf annotate`/`objdump` with
   `symbol+0xOFF` and by demangled name, and both came back empty because perf
   and objdump demangle Rust `impl` methods differently
   (`docs/perf/P320_G1_GAP_PROFILES.md` section 3 item 3).
   **Fail-closed hard gates**: SAMPLING=no is a hard failure (no -D evidence
   exists); every `perf report` run must exit zero and produce a non-empty
   report, and every -D dump must be non-empty and contain `PERF_RECORD_`
   events or the step fails; a dump whose `PERF_RECORD_MMAP`/`SAMPLE` lines
   do not match the parsed shapes is a FORMAT-MISMATCH hard failure (parser
   mismatch fails — no fake success); EACH of the six scenarios must have at
   least one run with resolved hot-function listings or the step fails; every
   `objdump` run must exit zero and produce a non-empty listing or the step
   fails. Unresolved hot addresses go to `<tag>.unmatched.txt`, runs with no
   resolvable fp-binary samples to `<tag>.not-resolved.txt` — never a silent
   drop.
3b. **Fold/reduce reuse** — `perf script` dumps are collapsed with the existing
   P320 tool `docs/perf/p320/p320_reducer.py --collapse-script OUT INPUT`
   (it retains symbols containing spaces and keeps the DSO column, fixing the
   P320 space-in-symbol regex defect), and per-cell folded files are summed
   with `docs/perf/p320/p320_reducer.py --sum-folded OUT INPUT...`.
4. All steps `continue-on-error` + recorded outcomes + a final gate that never
   masks a failure; artifacts uploaded with `if: always()`;
   `workflow_dispatch` only; `permissions: contents: read`; actions
   `actions/checkout@v5`, `dtolnay/rust-toolchain@stable`,
   `actions/upload-artifact@v6` — the exact known pattern of the
   P320/P335/P358 slots.

**PAIRED/DIAGNOSTIC slot** (`p380_paired_slot.yml`):

5. **Timed paired campaign** — `plain` build, shipped release profile, no
   RUSTFLAGS, features exactly `"production internals"`; six scenarios
   (grow64, growmix, regrow, wild, phase, large_dense), arms `sefer` + `mi`
   only, **8 paired repetitions** per scenario in an ABBA/BAAB rotation,
   seed 1, scale 1. The in-slot reducer pairs rows by (scenario, rep),
   validates exactly 8 paired sefer/mi rows per scenario cell with equal
   `checksum` values, and computes the paired log-ratio geometric mean with a
   95% interval (Student-t, **df = 7, tcrit = 2.365** — stated explicitly in
   the report). No experimental arms; candidate arms get their own dedicated
   slots on measurement branches (P372 section 6.1 protocol).
6. **Diagnostic pass** — separate bench-internals build, features exactly
   `"production internals bench-internals"`, its own binary and rotation
   (4 reps x 6 scenarios = 24 launches), never merged with timed numbers; the
   section 2.7 diagnostic keys — including the flush-specific `flush_*`
   fields and the explicit scope keys (`canonical_bank_diag_scope`,
   `refill_discovery_scope`) — are asserted per record and read from the
   emitted record, i.e. **outside the judge's timed region**. Scope/labels
   clarification: a lookup that falls back (does not match a bank entry) is an
   ORDINARY NON-HIT and is counted by `flush_hash_find_fallback`; the
   DISPLACED calls are the `flush_hash_find_bank_probe` HIT count. As above,
   the flush_lookup helper and the bench-internals-only inline-never shim
   `hash_find_after_bank_probe_hit` (bank-hit `hash_find` routed through a
   distinct non-inlined function) would allow bench-internals Callgrind
   per-call self Ir on the hit-path keys, but no Callgrind diag pass is
   measured; if an owner ever runs one it is a separate, explicitly labelled
   pass whose report result is not available yet — no cost conclusion, and
   the current hit-set cost is UNKNOWN (the concrete protocol is the one in
   section 2.7).

**Budget note (all figures are ESTIMATES; no run of either slot has happened;
each slot's `timeout-minutes: 60` is an honest kill switch — the joint adverse
tail of either schedule could breach 60 min, so a worst-case run may time out;
no promise is made that any run finishes within 60 minutes)**:

- PROFILER-ONLY slot: fp sampling 6 x 2 x 2 = 24 launches under `perf record`
  with an assumed ~1.5x sampling overhead ~= 1–12 min; Callgrind 12 cells at
  scale 0.125, assuming a ~50x slowdown on an eighth-size workload (~6.25x a
  scale-1 run) ~= 2–25 min; builds + smoke + collapse/flames/objdump/reduce
  ~= 9–15 min. Point estimate ~= 12–52 min, TYPICAL schedule shape ~= 20–30
  min.
- PAIRED/DIAGNOSTIC slot: timed pass 6 x 8 x 2 = 96 judge launches at scale 1;
  with an assumed 2–20 s per launch that is ~= 3–32 min (typical ~7 min);
  diagnostic pass 24 launches ~= 1–8 min; builds + reduce ~= 2–6 min. Point
  estimate ~= 6–46 min, typical ~15 min.

Feasibility anchors (OBSERVED schedule shapes): the P358 slot ran 12 reps x
5 scenarios x 6 labels = 360 timed launches inside a 170-minute timeout on
hosted runners (`docs/perf/p358/p358_slot_auto.yml`), and the P320 slot ran
16 reps x 6 scenarios x 2 arms (192 timed records) plus its sampled launches
plus 12 Callgrind cells inside 240 minutes. Callgrind is the unconditional
fallback profiler if the cpu-clock probe fails, exactly as in P320.

## 9. What this study does NOT claim

- No new performance numbers; every figure is quoted from the committed reports of
  section 10 or read from source. This worktree's bench-internals counters are
  described, not measured.
- No claim of counter coverage beyond the emitted JSON keys of section 2.7: no
  flush-call, free-magazine park/full, or total-discovery counters exist or are
  added here.
- No Ir→time conversion anywhere; scenario time percentages for unmeasured candidates
  are UNKNOWN.
- No causal attribution for the wild/phase/regrow gaps (P326: unconfirmed; P327
  correction: descriptive ratios only).
- The judge-harness scope limitation of P372/P345 applies: nothing here establishes
  installed-`#[global_allocator]` / `Box`-drop behavior.

## 10. Sources (all repo-relative)

- `docs/perf/P320_G1_GAP_PROFILES.md` — profiles, Ir/op tables, loop structures, tooling
  defects (leaf-first collapse, space-in-symbol regex, annotate/objdump-by-name failure,
  heredoc, Callgrind extractor), candidate-edit ceilings.
- `docs/perf/P324B_G1_JUDGE_INTEL_AND_REPEATS.md` — sampler-cost correction, corrected
  paired ratios, host dependence.
- `docs/perf/P326_G1_MEMORY_BOUND_SLOW_PATHS.md` — memory-bound slow-path simulations,
  "no confirmed cause" statement, prefetch/K/O consequences.
- `docs/perf/P327_G1_HARDWARE_COUNTERS_LOCAL.md` — hardware counters (single host,
  non-causal), walk attribution, deferred-link hypothesis, THP-always and
  flush-prefetch negatives, compact-side-table idea.
- `docs/perf/P335_DIRECT_FREE_NO_GO.md` — direct free NO-GO, cold-block cost, aliasing.
- `docs/perf/P336_CARVE_FIRST_PROTOTYPE.md` — carve-first NO-GO, wild RSS 1.7x,
  `Ok(0)` blocker.
- `docs/perf/P345_NEGATIVE_DISCOVERY_CACHE.md` — negative cache NO-GO, CALL-count
  activation evidence, invalidation-proof gap, harness scope note.
- `docs/perf/P358_G1_AUTO_USABLE_PREFIX.md`, `docs/perf/p358/p358_slot_auto.yml`,
  `docs/perf/p358/p358_board.md` — slot shape, RSS guard rule, large_dense baselines.
- `docs/perf/P372_G1_SMALL_GAP_LEVER_RANKING.md` — lever ranking, gap-coverage
  arithmetic, ghost/catalog constraints, measurement protocol, owner questions.
- `docs/perf/p320/p320_cg_extract.py`, `docs/perf/p320/p320_reducer.py` (reused
  here for raw-callgrind extraction and fold/sum), plus the slot template
  `.github/workflows/p320-slot.yml.txt` and driver `docs/perf/p320/p320_driver.py`
  — profiling slot design, defect fixes, artifact policy.
- Counter source sites (OBSERVED): `examples/g1_wild_judge/enabled.rs` (diagnostic
  JSON emit block), `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/
  alloc_core_core_diag/table_diag.rs` (`dbg_lane_second_chance_hits`,
  `dbg_s1_refill_events`, `dbg_b4_u31_discovery_scans`, `dbg_lookup_diag_take`),
  `crates/core/sefer-segment/src/support/facade/counters.rs` (lookup_diag:
  `bank_find_calls/hits`, `bank_chance`, canonical/memo/own-cache misses,
  `hash_find_fallback`, `hash_find_bank_probe`).
- `docs/research/320_profiling_plan.md`, `docs/research/253D_flush_run_bookkeeping.md`,
  `docs/research/253C_flush_segment_lookup.md`, `docs/research/328_scan_integrity_options.md`,
  `docs/GHOST_CHECKS_PLAN.md`, `docs/verification/ghost-rules.json`,
  `docs/correctness-open-items/TRACKED_correctness_residuals.md` — bookkeeping, scan
  integrity, ghost protocols, P1-box.
- Source sites (OBSERVED): `crates/core/sefer-alloc-core/src/alloc_core/small/
  alloc_core_small_magazine.rs`, `crates/core/sefer-alloc-core/src/alloc_core/small/
  alloc_core_small/find_segment/scan.rs`, `.../find_segment/class_cursor.rs`,
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/
  alloc_core_small_impl.rs`, `crates/core/sefer-registry/src/registry/heap_core/free/
  dealloc_fast.rs`, `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs`,
  `crates/core/sefer-segment/src/segment/segment_table/impl_group/hash.rs`,
  `crates/core/sefer-policy/src/policy/profile.rs`,
  `crates/core/sefer-policy/src/large_cache_config.rs`,
  `crates/core/sefer-policy/src/small_segment_pool_config.rs`,
  `examples/g1_wild_judge/`.
