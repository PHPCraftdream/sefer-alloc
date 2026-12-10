# P418 — Small-G1 time gap: evidence inventory, mechanism map, and a manual-only diagnostic slot design

Task #386. **Documentation only.** No code change, no new measurement, no run of any
binary or workflow, no judge edit. Everything below is assembled from committed docs and
local campaign records under `docs/perf/`; the slot draft in `docs/perf/p418/p418_slot.yml`
is an explicit `workflow_dispatch`-only preregistration document that is **not** linked
from `.github/workflows` and must not be dispatched without separate authorization
(see §5).

Scope: the five "small" G1 scenarios (`grow64`, `growmix`, `regrow`, `wild`, `phase`) and
the paired Sefer-vs-mimalloc elapsed-time gap. `large_dense` is referenced only as context
(its gap is much larger, ~2.97 in P380, and is covered by the P353/P400/P404/P337 items,
not here).

Conventions used throughout:

- **OBSERVED** = a number or statement that exists verbatim in a committed campaign
  record, with its campaign/host/build/sample labeled.
- **INFERRED** = a reading one step away from OBSERVED data (e.g. "the interval contains 1").
- **HYPOTHESIS** = a mechanism proposed but not established by measurement; each carries an
  explicit refuter.
- Campaigns are **never pooled**. Every ratio names its numerator and denominator exactly.
  Ir (instruction counts) is **never** converted to time.
- Host identity, build commit, rep count, and evidence class are stated per campaign.
- All evidence is from committed docs/local records; no new measurement was made for this
  document.

---

## 0. One-page summary of the current best evidence

1. The paired Sefer/mimalloc time gap in the five small scenarios at P380 (one hosted AMD
   EPYC 9V74 runner, commit `d2ee8f7e`, 8 paired reps, paired 95% Student-t intervals with
   df=7 (`P380_G1_SMALL_GAP_PROFILE_RESULTS.md:46-55`; **not** bootstrap intervals)) is:
   `grow64` **1.2151 [1.1900, 1.2409]**, `growmix` **1.1317 [1.0581, 1.2105]**, `regrow`
   **1.1745 [1.1347, 1.2156]**, `wild` **1.3080 [1.2879, 1.3283]**, `phase` **1.1233
   [1.1095, 1.1373]** (numerator Sefer, denominator mimalloc). **Scope correction:** the timed
   quantity is the judge's `ns_per_op` **timed window** (P380 paired slot:
   `docs/perf/p380/p380_paired_slot.yml:237-258` pairs the per-rep `ns_per_op` fields of the
   sefer and mi records), **not** "whole-process wall time". Since P324, `ns_per_op` excludes
   the judge's own `/proc/self/smaps` sampler time from the timed window (sampler correction:
   `P324_G1_JUDGE_SAMPLER_COST.md:1-17` — the sampler had charged its own `/proc/self/smaps`
   reads to the allocator unevenly; `ns_per_op` is now the allocator workload only, with the
   old value kept as `ns_per_op_raw`). Whole-process profiling is a **separate** activity
   (the P380 profile run / Callgrind), not part of this timing. OBSERVED (P380).
2. Whole-process Callgrind Ir ratios from the same campaign's separate profile run are
   1.442 (`grow64`), 1.139 (`growmix`), 0.963 (`regrow`), 1.031 (`wild`), 0.998 (`phase`).
   **Non-causal comparison of two distinct quantities:** the judge-window time ratio (item 1)
   exceeds the whole-process Ir ratio in `regrow` (1.1745 vs 0.963), `wild` (1.3080 vs 1.031)
   and `phase` (1.1233 vs 0.998), so the judge-window time ratio is the larger one there; in `grow64`
   (1.2151 vs 1.442) and `growmix` (1.1317 vs 1.139) the Ir ratio is the larger one. This is
   a **comparison of ratios, not a causal decomposition**: no mechanism is established by it,
   and Ir is never converted to time. OBSERVED (P380 profile run
   48274767299, one hosted runner); its Ir leg is a separate plain-build Callgrind run with
   one profile per cell at scale 0.125 (the paired timing and the cpu-clock profile use scale 1, `P380_G1_SMALL_GAP_PROFILE_RESULTS.md:19`), and the item-1 time numerator/denominator comes from
   the paired judge `ns_per_op` window (not from T4); the P380 T4 whole-process CPU-clock
   sample profile is separate whole-process context, not the time leg of this comparison. The Ir ratios
   are **not** time shares.
3. P395 (separate re-analysis of the same profile artifacts, research only): the self Ir of
   `find_segment_with_free_impl` in `grow64` is 86,023,128 Ir over 131,072 calls (mean
   656.3 Ir/call, 20.5 Ir/op), an **upper bound** of the per-class-cursor lever and about
   **42.6%** of the whole-process Ir gap (201,705,903 Ir). This is a share of the Ir gap,
   **not** a share of elapsed time. OBSERVED as Ir accounting; the "upper bound" reading is
   INFERRED (documented in P395).
4. On the user-time question the sources are distinct and must not be merged: the
   **P326 CPU-clock profiles** (AMD hosted runs) gave sampled user-gap shares (78–86% of
   the gap in user time for `grow64`; 91–97% in `wild`, 76–89% `phase`); **P380 T4** is a
   whole-process cpu-clock sample profile from the P380 campaign; **P380 T7** is a
   separate set of Callgrind calls from the same campaign — T4 and T7 are **not** one
   combined cpu-clock profile. These are CPU-clock profile fractions, **not** attribution
   of the wall-time ratio to page faults, syscalls, or any single mechanism.
   P326/P327/P380 had **no hardware PMU** on the hosted runners
   (P327's single local WSL2 Tiger Lake run had user-mode PMU but unusable paired timing).
   OBSERVED limitations, stated in the source docs.
5. Fault campaigns (P237, P238, CF3, P292) consistently show Sefer paying more minor page
   faults in the growth scenarios than mimalloc. P237 grow64: of the 33,817 extra
   `grow64` faults, sidecar touches are 17,576 and unhinted first writes 15,299, so the
   **combined** share is 32,875/33,817 ≈ 97.2%, verified against
   `P237_G1_LINUX_ATTRIBUTION.md:65-71`. Note: 97.2% is the **combined** sidecar +
   unhinted-first-write share, **not** the sidecar component alone. This share is stated
   under the *then*-default THP threshold of 16 (historical threshold caveat: the
   *current* tree default of `huge_page_after_segments` is **1** — changed 4 → 1 by task
   #283 on 2026-12-03; trajectory 16 → 4 → 1, OPEN_ITEMS.md CF3 card — so the P237
   "first 15 unhinted segments" mechanism is **historical**, and the P238 default-16
   measurement is a historical baseline, not the current tree). OBSERVED + corrected here
   (strongest source: OPEN_ITEMS CF3 card, current state section).
6. No general/safe across-scenario discovery-avoidance lever was demonstrated: P336 did
   show time wins in growth scenarios, but it fails the broader case (`wild`/`phase`
   regressions, a large `wild` RSS regression, and a correctness blocker):
   P253 (scan-skip: all six paired intervals contain 1, no activation oracle), P345
   (negative discovery cache: `find_segment_with_free_impl` CALL count 32,768 → 9 at scale
   0.03125 in `grow64`; the paired time outcome was measured at scale 1 — small and
   host-dependent, 16/21 intervals contain 1, `grow64` gains on two of three hosts; at
   scale 0.25 the suppression is weaker, 143,506/262,144 calls remaining — suppression and
   time were never co-measured at one scale),
   P335/P336 (time wins in growth scenarios but `wild`/`phase` regressions; P336 also a
   large `wild` RSS regression and a correctness blocker). OBSERVED; the reading
   "find-call reduction did not reduce elapsed time" is **withdrawn**: call suppression
   (scale 0.03125) and paired time (scale 1) were measured at different scales, at scale 0.25
   the suppression is weaker (143,506/262,144 calls remain) and `grow64` still gained on two
   hosts. **It is not established whether the find path is a real time cost.**
7. There is **no measured mechanism that closes any small-scenario gap**. The
   recommendation (§5) is a diagnostic-only P418 slot design: same-host rotated
   base/mi paired clean timing kept strictly separate from diagnostic/profile runs, plus
   per-phase minor-fault markers (requires a future, separately authorized judge
   instrumentation or an external wrapper — P404's `tail_phase_minflt` exists only for
   `large_dense`) and real PMU counters on a capable host. No behavior change pending
   results.

---

## 1. Evidence inventory by campaign (kept separate; no pooling)

Each entry: campaign → host/build/sample → what it measured → exact numerators and
denominators → evidence class → limits.

### 1.1 P380 — G1 small gap profile (anchor campaign)

- Doc: `docs/perf/P380_G1_SMALL_GAP_PROFILE_RESULTS.md` (companion note: it contains a
  typo citing `P372_G1_SMALL_LEVERS_RANKING.md`; the real file is
  `P372_G1_SMALL_GAP_LEVER_RANKING.md`), board `P380_G1_SMALL_GAP_PROFILE_RESULTS_summary.csv`
  (authoritative generated rows), artifacts `docs/perf/p380/`.
- Commit `d2ee8f7e`. Timed run `48270464109`: 8 paired repetitions, production + internals
  timed build, bench-internals diagnostic arm; one hosted AMD EPYC 9V74 runner (4 logical
  cores), Linux 7.0 azure, THP `madvise`, Rust 1.100.1. Profile run `48274767299`: cpu-clock
  FP profiles and plain Callgrind, scale 0.125, same hosted runner class. OBSERVED.
- **Paired time ratios (numerator Sefer, denominator mimalloc; judge `ns_per_op` timed
  window with the `smaps` sampler excluded per the P324 correction — NOT whole-process
  wall time; paired 95% interval):** `grow64` 1.2151 [1.1900;1.2409]; `growmix` 1.1317
  [1.0581;1.2105]; `regrow` 1.1745 [1.1347;1.2156]; `wild` 1.3080 [1.2879;1.3283];
  `phase` 1.1233 [1.1095;1.1373]; `large_dense` 2.970 (context only). The pairing
  arithmetic is the P380 paired slot reducer (`docs/perf/p380/p380_paired_slot.yml:237-258`:
  per-rep `ns_per_op` paired by (scenario, rep), Student-t df=7). OBSERVED.
- **Whole-process Callgrind Ir ratios (Sefer/mi, same campaign's profile run):**
  1.442 (658,464,127 / 456,758,224) `grow64`; 1.139 (99,203,483 / 87,074,099) `growmix`;
  0.963 (56,484,287 / 58,660,901) `regrow`; 1.031 (35,233,994 / 34,159,431) `wild`;
  0.998 (861,983,614 / 863,999,360) `phase`. OBSERVED. Limits: Callgrind is
  whole-process (includes setup/readout), one run per cell, scale 0.125, and is an
  instruction count, not time.
- **T7 Callgrind call counts (calls per 1000 ops; per-entry Ir):** `grow64` sefer find
  131,072 calls (31.2/1000; 656 Ir/call), carve 131,106 (31.3; 340), flush 261,111
  (62.3; 193), mi slow-path 32,801 (7.8); `growmix` find 11,420 (31.3; 594), carve 11,493
  (31.5; 532), flush 22,504 (61.7; 708), mi 42,442 (116.3); `regrow` find 6,211 (22.6;
  463), carve 5,794 (21.1; 531), flush 16,179 (59.0; 206), mi 22,448 (81.9); `wild`
  227/208/261, mi 270; `phase` 2756/2721/5554, mi 13,173 — about ≤1 sefer slow-path entry
  per 1000 ops in `wild`/`phase`. OBSERVED. Limit: per-entry Ir is instruction cost of a
  call, not time.
- **T4 profile:** whole-process samples, cpu-clock only, **no hardware PMU counters
  available on the hosted runner**; user-time source shares were computed on CPU-clock
  profiles, not on the timed cohorts. OBSERVED limitation. **The P380 user/cpu-clock
  share must not be read as a page-fault attribution of the paired time ratio.**
- **T4/T6 whole-process cpu-clock profile samples (P380 profile run, explicitly NOT
  paired-time shares; `P380_G1_SMALL_GAP_PROFILE_RESULTS.md:79-87,122-133`):** `grow64`
  page-fault cpu-clock samples 364/1703 (Sefer) vs 331/1384 (mi); page-zeroing samples
  169 (Sefer) vs 176 (mi); `AllocCore::find_segment_with_free_impl` is visible in the
  sefer user profile (10.0% of the cell's top-8 user period, T6). These are sample counts
  from whole-process `perf cpu-clock` profiles (setup and read-out included, per the
  P380 §3 caveat that "perf samples are whole-process … sample ratios are not time
  ratios"). They are **not** shares of the paired elapsed-time ratio and support no
  causal attribution. OBSERVED (profile samples).
- P380 paired summary also records `ns_per_op`, peak RSS, end RSS, faults and the
  user/kernel split per record (see §3.1); `discovery_scans` in the P380 lookup fields is
  the U31 counter scope only, **not** total find calls. OBSERVED (field scopes as stated
  in the doc/records).

### 1.2 P372 — lever ranking (no time estimate)

- Doc: `docs/perf/P372_G1_SMALL_GAP_LEVER_RANKING.md`. Explicitly: **no time estimate is
  derived from Ir**; ranking only. §3.4 visit-profile targets: active slots, kind rejects,
  bin empty, sidecar drain/outcomes, directory candidates, ingress; keep the early kind
  check. NO-GO levers listed: P335, P336, P345, prefetch. MaybeUninit recycled-flush
  ceiling 0.559/0.560 Ir/op. OBSERVED (a design document; its rankings are analysis, not
  measurements).

### 1.3 P320 / P324B — baselines

- P320 (`docs/perf/P320_G1_GAP_PROFILES.md`, two AMD runs): Callgrind Ir/op Sefer vs
  mimalloc: `grow64` 140.7%, `growmix` 116.8%, `wild` 106.7%, `regrow` 99.9%, `phase`
  101.3%, `grow1k` 91.2%. Established that `grow64`/`growmix` are instruction-heavy and
  `regrow`/`phase` are not instruction-limited. OBSERVED (Callgrind; not time).
- P324B (`docs/perf/P324B_G1_JUDGE_INTEL_AND_REPEATS.md`, seven runs): Intel host judge
  repeats; the P380 time ratios above are the current anchor; P324B is the broader
  baseline context for host variance. OBSERVED (paired time; see doc for per-run boards).

### 1.4 P326 / P327 — hardware/profile work

- P326 (`docs/perf/P326_G1_MEMORY_BOUND_SLOW_PATHS.md`): four sampler-free runs —
  47792726231 (Intel 8370C), 47792733330 (EPYC 9V45), 47792740476 and 47792747681
  (EPYC 7763); 16 timed pairs per scenario; CPU-clock profiles; THP `madvise`; Callgrind
  one run/cell at scale 0.25. AMD user sample share of the gap: 78–86% `grow64`, 54–64%
  `growmix`, 50–63% `regrow`, 91–97% `wild`, 76–89% `phase`; kernel ratios differ.
  Callgrind cache-simulation DLmr sefer/mi ratios: 1.637 `grow64`, 6.376 `growmix`,
  2.934 `regrow`, 1.410 `wild`, 1.944 `phase` — but P325's prefetch intervention against
  those simulated misses showed no time gain, so **the simulated misses are not
  established as the time cause**. Simulated branch-mispredict ratios are model-only.
  No hardware counters on the hosted runners; **no causal gap established** (the doc
  says so explicitly). OBSERVED + explicit limitation.
- P327 (`docs/perf/P327_G1_HARDWARE_COUNTERS_LOCAL.md`): single local host — Intel Core
  i7-11800H under WSL2, user-mode PMU only, five reps/process. Non-paired time extremely
  noisy (ratios ~0.55–1.96), so the PMU counters are paired but the timing is not usable
  for attribution. Active dTLB-walk vs cycles values (e.g. `growmix` +61.0 walk cycles/op
  against a +148.4 cycle gap) were **corrected in the doc to be descriptive, not a causal
  share** (`walk_active` overlaps stall events). THP `always` changed nothing. Flush
  prefetch follow-up: NO-GO. OBSERVED with explicit non-causality caveat; **PMU evidence
  exists only for this one WSL2 host and cannot be pooled with P380/P326.**

### 1.5 P237 / P238 / CF3 — faults, user/sys, syscalls, THP threshold

- P237 (`docs/perf/P237_G1_LINUX_ATTRIBUTION.md`): historical Linux run 46350527911,
  14 reps per arm, 10 ms user/kernel granularity, ratios of medians; fault profile is a
  **separate run** 46355520419 on a **different host** (do not join the two hosts'
  numbers). `grow64` faults 67,237 (Sefer) vs 33,463 (mi) and, in the separate fault run,
  67,239 vs 33,422; extra faults 33,817 accounted as sidecar 17,576 + 4 KiB unhinted first
  writes 15,299; the **combined** share is (17,576 + 15,299) / 33,817 = 32,875/33,817 =
   **97.2%** — a sidecar+unhinted-first-write total, not a sidecar-only share (verified
   against `P237_G1_LINUX_ATTRIBUTION.md:65-71`, column "sidecar + unhinted as a share of
   extra"). Syscalls per arm (Sefer/mi): mmap 570/24,
  munmap 549/2, brk 504/3, madvise 260/260. Similar tables for `growmix`/`regrow`;
  in `wild`/`phase` the first-write fault component and realloc dominate and the kernel
  gap is small — it does not explain their user-time gap. OBSERVED (historical hosts,
  medians of medians; 10 ms granularity).
- **THP threshold caveat:** P237's "first 15 unhinted segments" reasoning assumed the
  then-default threshold 16. The current tree default is **1** (`huge_page_after_segments`
  default changed 4 → 1 on 2026-12-03, task #283; trajectory 16 → 4 → 1; strongest source:
  the CF3 card in `docs/perf/OPEN_ITEMS.md` "Current state"). So the unhinted-first-writes
  mechanism is **historical**, not a description of the current tree. OBSERVED correction.
- P238 (`docs/perf/P238_G1_THP_THRESHOLD_LINUX.md`): hosted Linux run 46359562818, EPYC
  9V74, 9 reps; t1/t4 vs the **historical** t16 default: `grow64` time ratios 0.943/0.951,
  faults 52,874/55,749 vs 67,243 at t16; but `wild` RSS +48.6/+38.7 MiB and `phase`
  +18.5/+14.7 MiB; **no gap closure**. P238 measured the **historical default-16 baseline**
  — it is not a measurement of the current tree (default 1). The observed fault/time
  correlation (lower threshold → fewer `grow64` faults and lower time) comes **only** from
  this one historical P238 EPYC 9V74 campaign's t1/t4-vs-t16 comparison (other growth
  shapes recorded per the source doc); the current default=1 has **no adequate same-code
  direct 1-vs-4 matrix**, and the exact wild-only P283 datapoint (see candidate C1) is
  limited. This is a **campaign-specific observed correlation, NOT causality**. OBSERVED;
  campaign not comparable in time values with other campaigns (do not pool).
- CF3 (`docs/perf/CF3_HUGE_PAGE_THRESHOLD.md` + summary CSVs): WSL2 i7-11800H sweep
  n = 0/1/4/16/64/1024; time highly noisy; fault data recorded (e.g. minor faults
  `grow64` 331,728 / 53,882 / 56,937 / 69,166 / 118,078 for n=0/1/4/16/64 vs mi 33,432).
  OBSERVED (noisy-host sweep; used for thresholds and fault ordering, not time effects).

### 1.6 P253 — two distinct campaigns (do not merge)

- `P253_REFILL_SCAN_SKIP_NOGO.md` (lines 14–41): EPYC 9V74, 12 reps, scale 1, paired time:
  **all six scenario intervals contain 1**; **no activation oracle** (Callgrind totals do
  not prove the skip branch fired); Ir −1.58% in `grow64`. OBSERVED.
- `P253_G1_LEAFPOOL_LINUX.md` (run 46428072401, 9 reps, one hosted Linux runner) is a
  **different campaign** (leaf-chunk pool): p4/base time 0.926 `grow64`, 0.965 `growmix`,
  0.953 `regrow`; faults 55,747→40,395, 31,218→13,804, 20,495→11,775; RSS changes ≤2 MiB;
  `wild`/`phase` time ~neutral. OBSERVED. The two campaigns are **separate from each
  other** (different levers, different run IDs, different rep counts); neither is a test
  of today's cursor, and this document does not assert their chronological relation to
  any later campaign.

### 1.7 P335 / P336 / P344 / P345

- P335 (`docs/perf/P335_DIRECT_FREE_NO_GO.md`): runs 47930198743 and 47930210506 (EPYC
  7763), 47930220059 (EPYC 9V74), 12 reps; `grow64` x/b 0.968–0.976, `growmix`
  0.976–0.990, but `wild` 1.281–1.285, `phase` 1.193–1.219; alias defect (direct free
  touches the block body); memory/time trade documented. **NO-GO.** OBSERVED.
- P336 (`docs/perf/P336_CARVE_FIRST_PROTOTYPE.md`): three hosts (EPYC 9V74, 7763, Intel
  6975P-C), runs 48002765387 / 48002771944 / 48002779779, 12 reps; growth time wins
  (x/b 0.892–0.934 `grow64`), `wild` 1.030–1.082, **`wild` peak RSS x/b 1.724–1.726**
  (numerator `vx`, denominator `vb`), `Ok(0)`/`Err(())` static-review correctness blocker,
  no tests run with the cfg on. **NO-GO.** OBSERVED.
- P344 (`docs/perf/P344_VMA_UNIFORM_ADVICE_NO_GO.md`): runs 48019313976 / 48019322700 /
  48019331711, hosts 6975P-C / 7763 / 9V74, 12 reps; VMA count collapses (e.g. `grow64`
  660→113) with peak RSS 1.000 everywhere, time at the noise floor. **Do not infer OS
  syscall counts from VMA counts.** **NO-GO.** OBSERVED.
- P345 (`docs/perf/P345_NEGATIVE_DISCOVERY_CACHE.md`, verified against
  `P345_NEGATIVE_DISCOVERY_CACHE.md:9-16` and `docs/perf/p345x/proto/p345x_slot.yml:75-102`):
  three hosts 9V74 / 6975P-C / 7763, runs 48024740503 / 48024750779 / 48024760453, 12 pairs.
  **Scale facts:** the Callgrind CALL suppression of `find_segment_with_free_impl` in
  `grow64` — **32,768 → 9** — is at **scale 0.03125**; the paired **time** outcome was
  measured at **scale 1** (12 pairs, seven scenarios). At **scale 0.25** the suppression is
  markedly weaker — **143,506 of 262,144 calls remain** in `grow64` (cache disabled once the
  segment directory materializes) — and the `grow64` time outcome is host-dependent with
  **gains on two of three hosts** (run1 0.9609, run2 0.9715; run3 1.0023; source §0 items
  3 and 7). Overall 16/21 paired time intervals contain 1 (5/21 below 1, host-dependent);
  owner-private u64, peak RSS x/b 1.000 in all 21 cells; invalidation/production gate
  unproven. **NO-GO.** OBSERVED. No statement that "time does not depend on find count" is
  supported: the strong suppression and the time outcome are at different scales and were
  never co-measured.

### 1.8 P371 — slow-path diagnostic

- `docs/perf/P371_SLOW_PATH_DIAGNOSTIC_RESULTS.md`, run 48477924696: **10 jobs, 10
  repetitions each** (five scenarios × two arms {sefer, mi}; each cell is a separate job on
  a different host, independently built) — **not** "5×2×10 independent jobs". **Machine
  metadata missing from artifacts; non-paired and instrumented timing; counters are event
  populations; no matched-window Callgrind identity** (no same-window implementation-call
  correspondence; the P395 §5.1.1 identity check is not established). OBSERVED with heavy
  limits; cannot attribute time.
- Exact cursor-event observations carried into this report (all Sefer arm, min=max across
  the 10 reps in every cell; shares are event-population ratios, not avoided fractions):
  **`grow64` and `growmix` no-cursor discovery 100%** — `slow_no_cursor_then_discovery_magazine`
  1,048,576/1,048,576 (`grow64`) and 91,272/91,272 (`growmix`), all cursor-path counters 0.
  **`regrow`:** discovery 49,726, of which no-cursor-then-discovery-magazine 45,713 (91.93%)
  and cursor-miss-then-discovery-magazine 4,013 (8.07%); cursor hits 22,154 (44.55%), of
  which hit_refill_completed 18,439 (37.08%) and hit_followed_by_discovery 3,715 (7.47%).
  **`wild`:** discovery 4,312; cursor-miss-then-discovery-magazine 3,467 (80.40%),
  no-cursor-then-discovery-magazine 845 (19.60%); cursor hits 1,429 (33.14%). **`phase`:**
  discovery 12,445; cursor hits 7,168 (57.60%), misses 9,192 (73.86%; miss-then-discovery
  = all 9,192), no-cursor-then-discovery 3,253 (26.14%). Caveat (per the source): hit,
  miss and discovery populations are **not mutually exclusive** and must not be summed as
  if they partitioned discovery. The Sefer activation oracle passed 10/10 in every cell;
  all scalar-path and forced-rescue counters are 0. OBSERVED (event populations).

### 1.8a P288 / P322 / P324B — standing baselines (separate campaigns, distinct numbers)

- P288 (`docs/perf/P288_STANDING_VS_MIMALLOC_20261204.md`): run 47271416355, EPYC 9V45,
  `main` at `16887217`, seed 1, scale 1, 7 rounds of ABBA per scenario (14 runs per arm).
  Paired time ratios Sefer/mi: `grow64` 1.247, `grow1k` 1.060, `growmix` 1.252, `regrow`
  1.268, `wild` 1.275, `phase` 1.091, `large` 0.699. Peak RSS 7–12% above mi in the four
  growth scenarios, far below in `large`/`wild`/`phase`. OBSERVED (pre-P324 sampler
  definition — numbers keep the old `ns_per_op` definition; do not pool with P380).
- P322 (`docs/perf/P322_G1_SEEDS_VS_MIMALLOC.md`): seven runs (`47730748428`,
  `47730754503`, `47730759767`, `47731416222`, `47731429251`, `47731423469`,
  `47731435383`) on four host models, 16 odd seeds × scales 0.25/1 × six paired reps per
  seed; **17 of 22 ensembles are losses, all 11 at scale 1**; `wild` flips with scale
  (scale-1 losses 1.466/1.463 on 9V74, 1.078 on Intel; scale-0.25 wins 0.606–0.973); the
  seed is not the cause, the heap size is. OBSERVED (raw `ns_per_op` definition —
  pre-sampler correction).
- P324B (`docs/perf/P324B_G1_JUDGE_INTEL_AND_REPEATS.md`, seven runs on the
  sampler-corrected judge): Intel sampler cost ~5% of raw `wild` sefer time (vs ~14% on
  AMD); corrected Intel scale-1 ensembles `wild` 1.047–1.058, `phase` 1.043–1.048 (both
  still small losses); AMD repeats `wild` 1.237–1.295, `phase` 1.131–1.148; `grow64`
  1.283, `growmix` 1.138, `regrow` 1.073 on Intel (sampler share <0.6% there). At scale
  0.25 `wild` is a win on every measured host. OBSERVED (current anchor for host variance;
  the P380 time ratios in §0/§1.1 are the paired-time anchor for this report).
- **P329 counterexample (`docs/perf/P329_PAGE_FAULT_LEVERS_1MIB.md`, source §0 item 7):**
  in the three G1 runs (EPYC 7763 and two 9V74, 12 reps) the `medium-classes-wide` arm
  **cut minor faults while being slower** — e.g. `wild` ~2,893 faults vs ~8,944 with
  `m`/`b` time 1.055–1.096 and peak RSS 4.400×; `phase` time 1.021–1.100 with RSS 2.111×.
  **Direct counterexample: fewer faults, worse paired time** — fault counts do not predict
  paired time monotonically. Carried into hypothesis evaluation below (M2 refuter
  direction): the source itself states "the time is not the fault count".

### 1.9 P395 / P417 — re-analysis and cursor-absence research

- P395 (`docs/perf/P395_SMALL_SLOWPATH_RESEARCH.md`, separate re-analysis of the P380
  profile artifacts, research only): `grow64` self Ir of `find_segment_with_free_impl`
  86,023,128 / 131,072 = 656.3 mean, ~20.5 Ir/op, ~**42.6%** of the whole-process Ir gap
  201,705,903 — **explicitly an upper bound and an Ir share, not a time share**. L1
  doubling 16→32 slots costs +6,272 B vs the 8 B `HeapCore` pin headroom (9,472-byte pin)
  — NO-GO. P372 static user/`HeapCore` pin concerns recorded. OBSERVED (Ir accounting).
- P417 (`docs/perf/P417_SMALL_CURSOR_ABSENCE_RESEARCH.md`, referenced from the #384 update
  of the small-G1 OPEN_ITEMS card): cursor absence in `wild`/`phase` unexplained;
  recommendation to diagnose search-loop visits with matched-window identity before any
  cursor-time proposal. Research only.

### 1.10 P292 / P300 / P325 and other grep-relevant results

- P292 (`docs/perf/P292_G1_DECOMPOSITION.md`): EPYC 9V45, run 47319683265, 15 reps scale 1,
  9 reps scale 0.25. Whole-process CPU/user/kernel/minor-fault ratios (Sefer/mi):
  `grow64` CPU 1.192, user 1.227, kernel 1.142, minor faults 1.091; `growmix` 1.311 /
  1.348 / 1.254 / 1.504; `regrow` 1.265 / 1.298 / 1.198 / 1.393; `wild` 1.270 / 1.301 /
  1.161 / **12.403**; `phase` 1.130 / 1.101 / 1.497 / **8.809**. Callgrind simulated LL;
  **no causal proof**. OBSERVED; a single host; not pooled with P380.
- P300 (`docs/perf/P300_COLORING_TEST.md`): EPYC 9V74, run 47583704405, 9 reps; removing
  the simulated conflict misses changed nothing in time (CPU ratios `grow64` 1.024
  madvise / 1.030 always) — contradicts simulated conflict-miss causality. OBSERVED.
- P325 (`docs/perf/P325_SCAN_HINTS_NO_GO.md`): four runs, 16 reps; no scan-header-prefetch
  time gain, slight `grow64` costs; another intervention against the simulated cache
  misses that did not move time. **NO-GO.** OBSERVED.
- Grep for `grow64` also surfaces: P319 (primordial hint; realloc-chain win, `growmix`
  Intel cost), P329 (1 MiB zeroed faults), P342/P345/P344 above, P323/P323B (MT judge, no
  loss), P321 (`examples/p321_mt_judge`), and CF1 (pool sizing). Each is a separate
  campaign; only the ones above bear directly on the small-scenario mechanisms.

---

## 2. Candidate time mechanisms per scenario, labeled

Labels: **OBSERVED** (number in a committed record), **INFERRED** (one-step reading),
**HYPOTHESIS** (proposed, with refuter). Numerator/denominator named per figure.

Mechanism list (applies to all five scenarios; per-scenario status follows):

- **M1 OS calls (mmap/munmap/brk/madvise)**: OBSERVED counts only in P237 (historical
  host, medians): e.g. `grow64` mmap 570/24, munmap 549/2, brk 504/3, madvise 260/260
  (Sefer/mi). P344 explicitly forbids inferring syscalls from VMA counts in its campaign.
  No current-tree syscall campaign exists.
- **M2 minor/major page faults, first touch**: OBSERVED excess minor faults in growth
  scenarios (P237, P238, CF3, P292, P380 record fields). Two named sources in P237
  (sidecar touches; unhinted first writes under the historical threshold 16 — historical,
  default now 1); their combined share of extra `grow64` faults is 97.2%
  ((17,576+15,299)/33,817), not sidecar alone. **The P380 user-time ratio is not attributed to page faults anywhere;
  the P380 T4 shares are cpu-clock profile fractions.** Refuter for any "faults explain
  the time" claim: a same-host campaign showing paired time moving with paired fault
  deltas — none exists. Direct counterexample against monotone prediction: P329 cut
  minor faults (e.g. `wild` ~2,893 vs ~8,944) while paired time got worse (1.055–1.096
  `wild`, 1.021–1.100 `phase`) — fault counts do not predict paired time monotonically.
- **M3 segment reservations and small-segment THP**: OBSERVED that reservations exist and
  that threshold sweeps change fault counts (P238/CF3). The observed fault/time association
  is **only** a campaign-specific observed correlation from the historical P238 t1/t4 vs
  t16 comparison on one P238 EPYC 9V74 campaign (`grow64` time 0.943/0.951 and faults
  52,874/55,749 vs 67,243; other growth shapes per source) — **NOT causality**. The
  current default=1 has no adequate same-code direct 1-vs-4 matrix; the exact wild-only
  P283 datapoint (candidate C1) is limited. HYPOTHESIS that sub-2 MiB segment
  reservation/first-touch costs matter at the current default 1 — refuted only by a
  current-tree fault/time campaign; P344 shows VMA-count collapse alone does not move
  time.
- **M4 cache/TLB**: OBSERVED simulated (Callgrind DLmr) ratios (P326) and one-host PMU
  walk counters (P327); both disconfirmed as time causes by interventions (P300, P325,
  P327 flush prefetch NO-GO) and by P300's coloring test. Status: descriptive only.
- **M5 branches**: OBSERVED simulated mispredict ratios (P326, model-only) and one PMU
  host (`wild` 2.9× mispredicts, P327, descriptive). No current causal evidence.
- **M6 atomics/multithread**: no committed record implicates atomics for the
  single-threaded small scenarios. This is absence of evidence for *inter-thread*
  contention only (all cited campaigns are effectively 1-thread in the timed window);
  single-thread atomic-operation / cache-line transfer cost is **not measured** and is
  not dismissed. No OBSERVED excess.
- **M7 hot-path Ir**: OBSERVED Ir ratios (P320, P380, P395); established as Ir, not time;
  non-causal comparison only: the judge-window time ratio exceeds the whole-process Ir
  ratio in `regrow`/`wild`/`phase` and the Ir ratio exceeds the time ratio in
  `grow64`/`growmix` (see §0 item 2 — a ratio comparison, not a causal decomposition).
- **M8 zeroing**: OBSERVED only as the Intel 8370C `wild` win attributed in P326 to
  mimalloc zeroing whole huge pages (single host/campaign); no current-tree mechanism.

Per scenario (each line: mechanism → label → strength → refuter/limit):

### grow64

- Ir ratio 1.442 vs time 1.2151: **OBSERVED** (strong). Refuter of any "Ir explains all
  the time" claim: the time ratio itself (the Ir ratio exceeds the time ratio; these are two different measurements, so no per-instruction rate is derived).
- Slow-path entry frequency 31.2/1000 find + 62.3/1000 flush vs mi 7.8/1000: **OBSERVED**
  (strong). Limit: Ir/call, not time.
- Excess minor faults (P237 ~2×; P292 1.091): **OBSERVED**; attribution to time: none.
  First-touch support/limits from P380 T4/T6: page-fault cpu-clock samples 364/1703
  (Sefer) vs 331/1384 (mi) — similar shares (~21.4% vs ~23.9%) on both arms; whole-process
  cpu-clock profile samples only, **not paired-time shares**; supports that fault-path
  work is sampled on both arms, does not support a causal Sefer fault-time excess.
- Zeroing: P380 T4 page-zeroing samples 169 (Sefer) vs 176 (mi) in `grow64` — comparable
  populations on both arms; whole-process cpu-clock samples, not a time share; no
  mechanism inferred. (Compare M8: the only zeroing attribution on record is the P326
  Intel `wild` note.)
- Search path: `find_segment_with_free_impl` is visible in the Sefer user profile (10.0%
  of the `grow64` top-8 user period, P380 T6) with 656 Ir/call over 131,072 calls (T7)
  — whole-process cpu-clock samples and Ir, not paired-time shares; supports presence,
  not causal time cost.
- find-call reduction versus time: **NOT ESTABLISHED** (the earlier reading "no time movement" is withdrawn: calls and time were measured at different scales), evidence from P345 (32,768→9 calls at scale
  0.03125, 16/21 intervals contain 1; time outcome measured at scale 1 and host-dependent,
  with `grow64` gains on two of three hosts and a weaker suppression at scale 0.25,
  143,506/262,144 calls remaining) + P253 (intervals contain 1, no oracle); weak-moderate;
  limit: those levers changed other things too, and "no time movement when calls removed"
  bounds only the removable share of find cost on those hosts, at those scales.
- Branches/cache/TLB: **HYPOTHESIS**, disconfirmed interventions (P300/P325), weak.
- Atomics/zeroing: no OBSERVED role (M6 status: no inter-thread contention evidence —
  all workloads effectively single-threaded; single-thread atomic/cache-line cost
  unmeasured, see M6 bullet above).

### growmix

- Time 1.1317 [1.0581;1.2105] vs Ir 1.139: **OBSERVED** — the only scenario where Ir
  plausibly matches time; still not a causal proof (P380 wording).
- Slow-path cost per entry ~594/532/708 Ir vs mi 116.3 entries/1000: **OBSERVED**.
- Kernel component larger than other growth scenarios (P326 AMD kernel ratios 1.04–1.47;
  P292 kernel 1.254, faults 1.504): **OBSERVED**; not attributed to time.
- Simulated DLmr 6.376 with no time effect of the P325 intervention: **OBSERVED** limits
  any cache story.
- Atomics (M6): no OBSERVED inter-thread contention evidence (single-threaded
  workloads); single-thread atomic/cache-line cost unmeasured (see M6 bullet in §2).

### regrow

- Time 1.1745 [1.1347;1.2156] with Ir 0.963: **OBSERVED** — the judge-window time ratio is above the whole-process Ir ratio (two different measurements; no per-instruction rate is derived).
- Excess minor faults 1.393 (P292), fault tables P237: **OBSERVED**; no time attribution.
- **INFERRED/HYPOTHESIS**: first-touch / reservation costs per regrow cycle; refuter:
  per-phase fault markers (P418 slot, §4) — P404's phase split does not exist for small
  scenarios.
- Atomics (M6): no OBSERVED inter-thread contention evidence (single-threaded
  workloads); single-thread atomic/cache-line cost unmeasured (see M6 bullet in §2).

### wild

- Time 1.3080 [1.2879;1.3283] with Ir 1.031: **OBSERVED** — largest small-scenario gap,
  the time ratio is above the Ir ratio (different measurements).
- Minor faults ~12.4× (P292, single host): **OBSERVED** as a fault ratio; kernel time gap
  small there (P237), so faults do not explain the user gap; no time attribution exists.
- Branch mispredictions 2.9× (P327, one WSL2 host, descriptive): **OBSERVED** counter;
  causal status: none.
- Cursor absence in the directory/search path (P417, P371): **OBSERVED** event
  populations (P371 `wild`: discovery 4,312; cursor-miss-then-discovery 3,467/4,312 =
  80.40%, no-cursor-then-discovery 845/4,312 = 19.60%, cursor hits 1,429/4,312 = 33.14%);
  cause unknown; matched-window identity missing.
- **Any claim that faults or first touch cause the wild time gap is unsupported** — say
  so explicitly.
- Atomics (M6): no OBSERVED inter-thread contention evidence (single-threaded
  workloads); single-thread atomic/cache-line cost unmeasured (see M6 bullet in §2).

### phase

- Time 1.1233 [1.1095;1.1373] with Ir 0.998: **OBSERVED** — the time ratio is above the Ir ratio (different measurements).
- Minor faults 8.8× (P292) with kernel ratio 1.497: **OBSERVED**; no attribution.
  P329 counterexample applies here too: the fault-cutting `medium-classes-wide` arm was
  **slower** in `phase` (1.021–1.100) — fewer faults, worse time.
- Cursor populations (P371 `phase`): hits 7,168/12,445 = 57.60%, misses 9,192/12,445 =
  73.86%, no-cursor-then-discovery 3,253/12,445 = 26.14% — populations overlap and are
  not a partition. **OBSERVED**.
- Slow-path entries ≤1/1000 (P380 T7): **OBSERVED** — discovery is rare here; lever
  ranking (P372) accordingly de-prioritizes find-path levers for `phase`.
- Atomics (M6): no OBSERVED inter-thread contention evidence (single-threaded
  workloads); single-thread atomic/cache-line cost unmeasured (see M6 bullet in §2).

**Find-call reduction and elapsed time — campaign/scale facts only** (explicit, per the
#384 update; no generic "time does not depend on find count" claim is made): P345 cut
`grow64` find calls 32,768 → 9 **at scale 0.03125** while its paired **time** outcome was
measured **at scale 1** — small and host-dependent (16/21 intervals contain 1; `grow64`
gains on two of three hosts), and at **scale 0.25** the suppression is weaker (143,506 of
262,144 calls remain in `grow64`). Suppression and time were therefore never co-measured at
the same scale, so P345 does not establish that find-call reduction is or is not a time
cost. P253 had no activation oracle and all six paired intervals contain 1; P336 did move
`grow64` time on all three hosts (0.934/0.931/0.892) but regressed `wild` (1.030–1.082) and
`wild` peak RSS (×1.724–1.726, ~+86.4 MiB) plus a correctness blocker. **We do not assert a
cheap cache-local finding or first touch as the cause anywhere** — no data supports that.

---

## 3. Judge record fields available today (inspected, not changed)

- `examples/g1_wild_judge/enabled.rs:751-753` appends `user_ms`, `kernel_ms`, `faults`
  to the `os` record field — but the call site invokes `cpu_and_faults()` **only after
  the timer stop**, and `examples/g1_wild_judge/metrics.rs:33-35,85-102` shows
  `cpu_and_faults()` returns **cumulative process counters from process start**
  (Linux: `/proc/self/stat` fields minflt (10), utime (14), stime (15), clock ticks
  scaled ×10 ms; Windows: `PageFaultCount` from `K32GetProcessMemoryInfo`, not a
  minor/major split), **not deltas over the timed window**. So: **on Linux `faults` is
  minor faults; the record does not carry major faults.** (Verified from `metrics.rs`
  source before writing this.) **`user_ms`/`kernel_ms`/`faults` are currently available
  record fields, but they cannot by themselves attribute exact timed-window
  user/kernel/fault work — a pre/post wrapper or explicit instrumentation (reading the
  counters before and after the window) would be needed for that. They are not
  sufficient as-is for a timed-window attribution.**
- P380 paired records also carry `ns_per_op`, `peak_rss`, `end_rss` and the user/kernel
  split (with the cumulative-counter caveat above); the P380 lookup fields have only
  their stated scopes; `discovery_scans` is the U31 counter, not total find calls.
- `examples/g1_wild_judge/diag.rs`: reserved/released segment counters are OS segment
  counters with the documented caveat that small decommit wrapper **attempts** are not
  actual syscalls.
- `examples/g1_wild_judge/tail_diag.rs:3-10,41-70,108-130`: the D3 per-phase small-fault
  marker machinery (`tail_phase_minflt`) exists **only for `large_dense`** and is
  env-gated (`G1_TAIL_DIAG=1`); **no per-phase or per-generic fault record exists for the
  small scenarios**. Per-phase minflt for the small five would require a new, separately
  authorized judge addition or an external wrapper — out of scope here.
- The judge code is **forbidden to change in this task** (owner constraint: no `examples/`
  edits); the existing user/sys/fault fields are recordable as-is, with the §3 caveat
  above: they are cumulative process counters and cannot by themselves attribute exact
  timed-window user/kernel/fault work. A pre/post wrapper or instrumentation is required
  for that attribution.

---

## 4. Proposed manual-only diagnostic slot (draft; no dispatch)

File: `docs/perf/p418/p418_slot.yml`. It is a **preregistration / measurement design
document only**: explicit `workflow_dispatch` trigger, not referenced by any file under
`.github/workflows`, not runnable as written without the future instrumentation it
names, and it makes no GO/NO-GO claim. **The slot is non-runnable as written if the judge does
not emit the needed per-phase deltas** (§4 item 6b: per-boundary minflt/majflt and
user/sys deltas; see §3 for why today's fields cannot supply them). Key design decisions:

> **Update (2026-12-10, task #389 / P421 — slot made runnable; judge diagnostic implemented, docs part added):** the
> claims above describe the P418 draft and are superseded on the slot itself. The per-phase
> deltas now come from the judge diagnostic implemented in `examples/g1_wild_judge/`
> (`phase_diag.rs`, wired in `enabled.rs` and `scenarios.rs`): gated at BUILD TIME on
> `WJ_PHASE_DIAG` being present when the binary is compiled
> (`PHASE_DIAG = option_env!("WJ_PHASE_DIAG").is_some()`, the `WJ_THP` idiom) plus an
> active scenario, it reads cumulative `getrusage(RUSAGE_SELF)`
> counters (raw FFI, Linux only) at real phase boundaries and emits the `phase_deltas` field;
> a binary built without `WJ_PHASE_DIAG` compiles every hook away and its JSON carries NO
> extra key. *(Earlier wording of this note described a runtime `G1_PHASE_DIAG=1`
> environment gate; corrected 2026-12-10, task #389 slot-review repair — the gate is
> build-time `WJ_PHASE_DIAG`.)*
> The slot in `docs/perf/p418/p418_slot.yml` was revised in place into a runnable
> manual-only `workflow_dispatch` slot that harvests that capture by the P415-proven
> rep-first external pipeline (raw stdout preserved; `grep -a '^{'` ->
> `sed "s/^{/{\"rep\":$rep,/"` injecting ONLY the slot `rep` as the FIRST key — the judge
> RESULT JSON carries no `rep` key of its own, so no duplicate JSON keys and no
> last-wins reliance; no `label`/`capture`/`order` fields are injected ->
> `jq -e` verdict discarded to /dev/null -> the exact record written via
> `printf '%s\n' "$rec" >>`). TWO DISTINCT builds (P404/P410 lesson) in separate
> target dirs: a clean build (`production internals`, `WJ_PHASE_DIAG` unset at build
> time) supplies the entire clean paired series with no diagnostic env, and a diag
> build (built with `WJ_PHASE_DIAG=1` plus `production internals bench-internals
> alloc-decommit`) supplies the separate, non-paired diagnostic runs with rotated
> arms (2 reps, each arm leading exactly once). One dispatch = a matrix over all five
> small scenarios = one JOB PER SCENARIO, one scenario/job/host, no pooling;
> exactly 20 clean paired sefer/mi rows per scenario on the same host; the smoke in
> every job loops over all five scenarios, both binaries and both arms;
> `perf stat` runs only when the operator explicitly asserts a PMU-capable host and
> fails closed per event. A fail-closed validator/reducer lives in
> `docs/perf/p421/p421_slot_tools.py` and separately validates the REAL legacy
> P380/P410 record trees, whose schema carries no phase deltas (no claim that it
> does). Design report: `docs/perf/P421_SMALL_G1_PHASE_DIAGNOSTIC_DESIGN.md`.
> The remaining items 6b boundaries below describe what judge-side
> instrumentation could add beyond the implemented capture; this
> documentation task adds no further judge edits.

1. **One job per host** (dispatched per pinned hosted runner), same clean timing binary
   rotated `sefer`/`mi` with a **base-as-control** arm (sefer-vs-sefer) — diagnostic-only
   posture; no candidate code.
2. **Scenario matrix**: the small five (`grow64`, `growmix`, `regrow`, `wild`, `phase`);
   `large_dense` explicitly out of scope.
3. **Clean timing strictly separated from diagnostics/profile**: paired clean arms run
   without any diagnostic env or wrapper; diagnostic/profile arms (minflt phase markers,
   `perf stat`, Callgrind) run in **separate, labeled non-paired runs** so paired-time
   records are never contaminated.
4. **Identity and environment**: TWO builds per job — a **clean timing build**
   (`production internals` only) and a **diagnostic build** (`production internals
   bench-internals alloc-decommit`) — each with its SHA-256 and both identities recorded,
   plus git HEAD, rustc,
   CPU model/cores, MemTotal, THP `enabled`/`defrag`, khugepaged state, `Cargo.lock`
   hash; per-host records, never pooled. **Only the clean binary supplies paired
   timing; the diagnostic binary supplies counters and is never used for timing.**
5. **Invocation**: the judge takes positional CLI args `g1_wild_judge <scenario> <arm>
   <seed> [scale]` (`examples/g1_wild_judge/enabled.rs:262-279`), run at scale 1; no
   `WJ_ARM`/`WJ_SCENARIO`/`WJ_SEED`/`WJ_REPS` environment variables are passed
   (the judge does not consume them, and repetitions come from the loop count, not the
   judge). Raw stdout (RESULT lines plus exactly one JSON record) is preserved per run,
   and the reduction parses exactly the one JSON record separately — no verdict JSON is
   appended; a dedicated parser for this capture is explicitly a future item.
6. **What to record**: final minor/major counts (major requires the future instrumentation
   — today's `faults` field is minor-only on Linux, §3), user/kernel split (recorded as
   cumulative process counters today — **not** timed-window deltas; see §3 for the
   pre/post-wrapper requirement), RSS (peak/end), segment reservation deltas **if available** from the
   existing diag counters (with the diag.rs caveat), minflt phase markers **flagged as
   requiring a future separately authorized addition or an external wrapper** (P404's
   `tail_phase_minflt` is large_dense-only; no generic per-scenario phase record exists),
   and `perf stat` events — cycles, instructions, branches, branch-misses, cache
   (LLC-load-misses/loads), dTLB-load-misses/loads — with **fail-closed** behavior: if a
   requested event is unavailable or the run would multiplex, the event is recorded
   missing and no value is fabricated.
6a. **grow64 phase boundaries (definition)**: the measured window starts **immediately
   before** the measured allocation fill; the **fill phase ends after the last
   allocation**; the **teardown phase ends after the final free**. The paired clean-time
   series is separate from any diagnostics; these boundary definitions apply to the
   diagnostic phases only.
6b. **Per-phase counters wanted (currently missing)**: per-phase `minflt` delta,
   per-phase `majflt` delta, and per-phase user/sys time deltas (utime/stime) captured at
   the phase boundaries above. **These fields do not exist today**: the judge reads
   `cpu_and_faults()` only after the timer stop and returns cumulative process counters
   (no per-boundary deltas; no majflt anywhere), and P404's `tail_phase_minflt` is
   large_dense-only. Capturing them requires **separately authorized judge/wrapper
   work**; until then the slot is **non-runnable as written** and no phase deltas can be
   produced.
6c. **Diagnostic arm ordering**: the diagnostic `sefer`/`mi` arms **interleave/rotate on
   the same host** (rotated per scenario/repetition, as in the clean series) — the
   diagnostic runs must NOT execute all Sefer arms first and all mi arms after, which
   would confound host drift with arm.
6d. **`perf stat` validator (fail-closed)**: the validator must fail if the `perf stat`
   exit status is nonzero **OR** any requested event is absent, multiplexed, or has zero
   activity — i.e. a **per-event nonzero-activity check**, not just an exit-status check;
   any failed check records the event as missing and no value is fabricated.
6e. **Strict smoke**: the smoke step runs **both** the clean and the diagnostic binaries
   and validates the JSON output: **exactly one JSON object** on stdout, carrying `arm`,
   `scenario`, and a **positive** `peak_rss`; any deviation fails the smoke before the
   series starts.
6f. **Hypothesis-decision rule (conservative)**: hypotheses (e.g. first-touch/fault-time
   versus search-loop Ir/call cost) are distinguished by comparing per-phase fault/time
   deltas against search Ir/call counts and PMU signatures predicted by each hypothesis.
   **No mechanism is declared unless the phase deltas reconcile the final counters and the
   PMU/hypothesis predictions**; if they do not reconcile — or the required phase deltas
   are unavailable — the outcome is explicitly **"Declaration: none"** (conservative
   no-declaration).
7. **Callgrind Ir/calls only as a separate diagnostic** (never with timing claims).
8. **P404 lessons carried over** (`docs/perf/P404_LARGE_DENSE_TAIL_DIAGNOSTIC_DESIGN.md`,
   executed run `48452659707`): smoke labels before the series;
   host identity recorded; raw stdout preserved and exactly the one JSON record reduced
   separately (no verdict JSON appended); validate real record fields before analysis;
   per-host unpooled; preregistered rules;
   fail closed. P410 header lessons (smoke-first, identity, JSON-record handling,
   validate fields) likewise applied.
9. **Not pretending to be runnable**: the slot text states explicitly which steps depend
   on the not-yet-authorized phase-marker instrumentation and would be implemented either
   as a separate judge addition or as an external `/proc` sampler wrapper; nothing runs
   now. *(Updated 2026-12-10, task #389 / P421: superseded — the revised slot is runnable
   as a manual-only dispatch using the judge diagnostic now implemented in
   `examples/g1_wild_judge` (build-time `WJ_PHASE_DIAG` gate,
   `getrusage(RUSAGE_SELF)` boundary reads, `phase_deltas` output) and the external
   P415 rep-first grep/sed/jq pipeline; corrected 2026-12-10 in the #389 slot-review
   repair — an earlier version of this annotation said the runtime env gate
   `G1_PHASE_DIAG=1`, which does not match the implemented build-time gate; see the
   update note at the top of this section. This documentation task adds no further
   judge edits.)*

Full YAML draft: `docs/perf/p418/p418_slot.yml`.

---

## 5. Recommendation — one next step

A **diagnostic-only P418 slot** (§4): prioritize same-host per-phase/minor-fault
markers and the user/kernel split for all five small scenarios, plus real PMU counters
(cycles, instructions, branches/branch-misses, cache, dTLB) on a host that has a PMU,
with **P380-style clean paired timing kept in a separate, uncontaminated arm**.

On the pairing question: for **attribution**, use **same-host rotated base/mi
observations with a base-as-control arm** — i.e. within each job the arms are
`sefer`, `mi`, and `base` (sefer control) rotated in launch order, so confound shifts
(binar layout, runner drift) are observable; diagnostic counters are compared across
these controlled paired arms only. **No candidate settings** are dispatched; behavior
does not change pending results; the required per-phase fault instrumentation is flagged
as needing separate authorization (or an external wrapper) and no judge edit is made now.

---

## 6. Candidate settings inventory (defaults only, NO promotion)

Candidates recorded for completeness; **none is approved, none is proposed for
promotion**; each is a single setting with its memory/speed cost and evidence strength.
User-visible knob vs research-only measurement cfg is distinguished per row.

| Candidate | Setting | Memory cost | Speed evidence | Evidence strength | Verdict recorded |
|---|---|---|---|---|---|
| C1 `huge_page_after_segments(n)` trade | threshold n (user-visible knob; default trajectory 16→4→1) | P238 (historical t16 baseline): t1/t4 vs t16 saved faults 52,874/55,749 vs 67,243 but `wild` RSS +48.6/+38.7 MiB, `phase` +18.5/+14.7 MiB; one narrow P283/CF3 **wild-only** datapoint (G1 run 47087606531): `wild` 1.042× time and 119 vs 109 MiB peak RSS at threshold 1 vs 4 — source record **not archived** per OPEN_ITEMS (run ID is the only evidence); ≤2 MiB extra RSS per lightly-touched hinted segment | P238 `grow64` 0.943/0.951 (historical); no gap closure in any threshold campaign | OBSERVED (P238/CF3); **P238 is the historical default-16 measurement — the current default is 1**; the P283 wild-only point is narrow (one scenario, one run, unarchived record) and is **insufficient for a goal-wide decision**: a direct current-code threshold-1-vs-4 paired speed/RSS comparison across the relevant G1 scenarios is **still needed**; P238's t1/t4 vs historical t16 cannot substitute for a current-code 1-vs-4 comparison; campaigns not pooled (the wild point above does exist, so nothing directly measured is not claimed) | Already shipped default 1; revisit only if `wild` ~+4% or lean-heap RSS prove unacceptable (CF3 card trigger) |
| C2 MaybeUninit recycled-flush prefix | research-only Ir ceiling, **no behavioral flag exists** | no added bytes | ceiling 0.559/0.560 Ir/op (P372); time unknown | OBSERVED Ir only | Not promotable without time evidence; no flag proposed |
| C3 L1 magazine 16→32 slots | would enlarge magazine batch | +6,272 B per Tcache vs only 8 B `HeapCore` headroom; breaks the 9,472-byte `HeapCore` pin → NO-GO | — | OBSERVED (P395 size accounting) | NO-GO (pin) |
| C4 Negative discovery cache (one u64 per owner, ~8 B) | owner-private u64 | ~8 B per owner; peak RSS x/b 1.000 in all 21 cells (no delta at 3 decimals, P345) | P345: calls 32,768→9 at scale 0.03125 (143,506/262,144 remaining at scale 0.25) but time — measured at scale 1 — small/host-dependent, 16/21 intervals contain 1 | OBSERVED (three hosts) | NO-GO (time outcome; invalidation/production gate unproven) |
| C5 Carve-first refill | measurement cfg `p336_carve_first`; no memory in per-heap counters | +~86.4 MiB `wild` process peak RSS, x/b 1.724–1.726 | `grow64` 0.892–0.934 (three hosts) but `wild` 1.030–1.082 and `Ok(0)`/`Err(())` correctness blocker | OBSERVED (P336) | NO-GO |
| C6 Direct free | measurement cfg `p335_direct` | peak RSS +1.7/+2.5% in `wild`/`phase` (P335) | `grow64` 0.968–0.976, `growmix` 0.976–0.990, but `wild` 1.281–1.285, `phase` 1.193–1.219; alias defect | OBSERVED (P335) | NO-GO |
| C7 P253 leaf-chunk pool threshold 4 | already shipped as an **internal constant** (leaf chunks at index `POOL_FROM_CHUNK` (= 4) or higher come from the huge-page slab pool; verified `P253_G1_LEAFPOOL_LINUX.md:18-29`: "The shipped code differs in the constant (4, the arm `p4`)"; and `OPEN_ITEMS.md:367-372`, CF1 card: pool sizing default 4 / 16 MiB unchanged). **NOT the CF1 small-segment pool lever and NOT a user-configurable flag — do not conflate the two** | leaf-pool campaign faults ↓ (55,747→40,395 `grow64`), RSS ≤2 MiB (P253 leafpool, one host) | p4/base 0.926 `grow64`, 0.965 `growmix`, 0.953 `regrow` — **one hosted Linux runner only** | OBSERVED (single host; separate campaign from scan-skip and from CF1) | Candidate evidence only; no promotion from one host. For the threshold `huge_page_after_segments` 1→4 there is **no direct current-code comparison of speed or RSS**; the historical P238 t4/t1-vs-t16 cost data cannot answer the current 1-vs-4 question — missing measurement |
| C8 `LargeCacheConfig` changes | **not proposed** | — | — | P395 compatibility concern | No proposal |

Exact-data note (required): P335's numbers above are from `P335_DIRECT_FREE_NO_GO.md`
and P336's from `P336_CARVE_FIRST_PROTOTYPE.md`; they are distinct campaigns with
distinct run IDs and are never merged (the #384 card text already quotes them per
campaign).

---

## 7. Source list (committed docs used)

`docs/perf/P380_G1_SMALL_GAP_PROFILE_RESULTS.md` (+ `_summary.csv`),
`P372_G1_SMALL_GAP_LEVER_RANKING.md`, `P320_G1_GAP_PROFILES.md`,
`P324B_G1_JUDGE_INTEL_AND_REPEATS.md`, `P326_G1_MEMORY_BOUND_SLOW_PATHS.md`,
`P327_G1_HARDWARE_COUNTERS_LOCAL.md`, `P237_G1_LINUX_ATTRIBUTION.md`,
`P238_G1_THP_THRESHOLD_LINUX.md`, `CF3_HUGE_PAGE_THRESHOLD.md` (+ summary CSVs),
`P253_REFILL_SCAN_SKIP_NOGO.md`, `P253_G1_LEAFPOOL_LINUX.md`,
`P335_DIRECT_FREE_NO_GO.md`, `P336_CARVE_FIRST_PROTOTYPE.md`,
`P344_VMA_UNIFORM_ADVICE_NO_GO.md`, `P345_NEGATIVE_DISCOVERY_CACHE.md`,
`P371_SLOW_PATH_DIAGNOSTIC_RESULTS.md`, `P395_SMALL_SLOWPATH_RESEARCH.md`,
`P417_SMALL_CURSOR_ABSENCE_RESEARCH.md`, `P292_G1_DECOMPOSITION.md`,
`P300_COLORING_TEST.md`, `P325_SCAN_HINTS_NO_GO.md`, `P319_PRIMORDIAL_HINT_LEVER.md`,
`P329_PAGE_FAULT_LEVERS_1MIB.md`, `P404_LARGE_DENSE_TAIL_DIAGNOSTIC_DESIGN.md` /
`P404_LARGE_DENSE_TAIL_DIAGNOSTIC_RESULTS.md`, `P410_*` header lessons,
`P292`/`P300`/`P325` as above, `docs/perf/OPEN_ITEMS.md` (cards 150/CF3, 160/small-G1),
and the inspected judge sources `examples/g1_wild_judge/{metrics.rs,enabled.rs,diag.rs,tail_diag.rs}`
(read-only inspection; not modified).
