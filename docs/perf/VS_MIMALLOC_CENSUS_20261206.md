# VS mimalloc — comparative census of committed measurements (2026-12-06)

docs-only census for task #306. No code, no defaults, no OPEN_ITEMS edits; no measurement was run for
this document. Everything below is read from files already committed at repo HEAD `ea152f0a30c651b00a5680bdcd1386eb3fe80f23`.

Not named as evidence here: reports that are referenced elsewhere in the repo but have no committed
file in `docs/perf/` under that name — in particular no file `P269*` or `P276*` exists in this tree
(P276 is cited only as a prose reference inside `docs/perf/OPEN_ITEMS.md:143`).

Later than the census base: P300 (`docs/perf/P300_COLORING_TEST.md`, 2026-12-06) is a measurement of an opt-in coloring on the G1 scenarios and is not a standing against mimalloc; it only confirms, on another runner (AMD EPYC 9V74), that the G1 gap to mimalloc reproduces. The design document for lever E (`docs/research/302_single_class_tiles_design.md`) is also later and adds no measurement.

---

## 1. Scope, conventions, key

- **Census as of** HEAD `ea152f0a`. Every number is copied from a committed report; nothing is
  re-measured, re-derived beyond explicitly marked `derived` rows, and nothing from uncommitted
  artifacts is represented as checked-in data.
- **Sign convention:** a ratio `Sefer / mimalloc > 1` means Sefer is **slower**; `< 1` means Sefer is
  **faster**. For throughput (Mops/s) tables the reports print `mimalloc / sefer` throughput ratios;
  no conversion is applied. For identical completed work the inverse relation between throughput
  and time makes the source ratio `mi Mops / sefer Mops` numerically equal to the time ratio
  `time sefer / time mi`, so those rows are source values copied with no reciprocal taken — the same
  point §3.5 states locally for the MT shim table ("for the same work `mi Mops / sefer Mops` is
  directly the time ratio ... no reciprocal taken").
- **Directly measured vs not:** most ratios below are directly measured within-run paired ratios.
  Where a figure is a ratio of two separate measurements (e.g. P284's ns-per-instruction, P288 vs
  P237 context rows) it is marked **derived** and the formula
  is stated. Where no committed measurement exists, that is said plainly ("no measurement").
- **Dates / commit identity / run IDs** are given per table row wherever the source records them.
  Many older reports do not print a measurement date in the file; where the source does not state
  one, the date is given as the report's own header date or "not stated in source".
- **CI intervals** are reproduced only where the source contains them.
- **Machine fields:** CPU model, vCPUs, THP mode are given where the source records them; anything
  the source does not record is **unknown**, not guessed.
- **Percentage policy:** no new percentages are introduced. Percentages copied from sources carry
  the source's numerator/denominator. Preference everywhere is ratios and table values.
- "G1 scenarios" = the seven scenarios of the growth/wild judge family: `grow64`, `grow1k`,
  `growmix`, `regrow`, `wild`, `phase`, `large`. Test/bench names are referred to only through the
  committed report files that describe them; no test is named directly.
- Line references are repo-relative `file:line` under `docs/perf/` unless prefixed `README.md:` or
  `docs/`.

---

## 2. Main current standing: the seven G1 scenarios

### 2.1 P288 — the current paired standing (latest committed data for this family)

Source: `docs/perf/P288_STANDING_VS_MIMALLOC_20261204.md` (verdict `:7-32`; the
correction withdrawing the "not instruction-bound" clause is `:22-32`). Run identity `:34-40`: workflow
`g1-wild-judge.yml` run `47271416355`, `main` at `16887217`, hosted Linux, AMD EPYC 9V45, 4 vCPU,
kernel 7.0.0-1020-azure, THP `madvise`. Method `:44-47`:
one run, 7 rounds of ABBA per scenario, 14 runs per arm; paired statistic = geometric mean over
rounds of per-round mean ratios with a 95% t interval on logs (6 df); the judge's headline is the
ratio of per-arm minima. RSS ratio = ratio of per-arm medians of peak RSS. Result table `:49-57`.

| scenario | judge headline (min/min) | paired time Sefer/mi [95% CI] | Sefer peak RSS MiB (median) | mimalloc peak RSS MiB (median) | RSS ratio | commit | source |
|---|---:|---:|---:|---:|---:|---|---|
| grow64 | 1.226 | 1.247 [1.197; 1.299] | 1304 | 1162 | 1.122 | `16887217` | `docs/perf/P288_STANDING_VS_MIMALLOC_20261204.md:49-57` |
| grow1k | 1.066 | 1.060 [1.047; 1.073] | 1119 | 1042 | 1.074 | `16887217` | same table |
| growmix | 1.256 | 1.252 [1.240; 1.264] | 1305 | 1162 | 1.123 | `16887217` | same table |
| regrow | 1.239 | 1.268 [1.249; 1.287] | 661 | 589 | 1.123 | `16887217` | same table |
| large | 0.692 | 0.699 [0.694; 0.703] | 528 | 1228 | 0.430 | `16887217` | same table |
| wild | 1.273 | 1.275 [1.256; 1.295] | 119 | 421 | 0.283 | `16887217` | same table |
| phase | 1.098 | 1.091 [1.081; 1.100] | 314 | 547 | 0.574 | `16887217` | same table |

Headline judgement (from the verdict, `:7-32`): Sefer slower than mimalloc in six of seven,
faster in `large`; every listed interval excludes 1; the judge's own headline agrees with the paired
ratio within 0.03 in every scenario. "Faster in every scenario" is explicitly not met. One run on
one shared runner CPU: the intervals describe this run's rounds, not runner-to-runner variation
(`:59-61` of section "What is not claimed"). Windows is not measured (`:63`).

### 2.2 P292 — scale-1 resource decomposition on the current main (second estimator, same family)

Source: `docs/perf/P292_G1_DECOMPOSITION.md`. Run `47319683265` (workflow `g1-leafpool-paired.yml`
slot), measurement branch base `main` at `688d7884`, AMD EPYC 9V45, 4 vCPU, L3 32 MiB, THP `madvise` (identity `:45-49`). Native paired method `:51-54`: 15 ABBA repetitions at scale 1, 9 at scale 0.25,
672 runs; Callgrind with simulated cache (32 MiB LL, 16-way) method `:55-62` — 28 runs; statistics as in P288
(`:51-54`). Verdict points `:14-41`; scale-1 native table `:97-105`; Ir/cache tables
`:107-139`; scale-0.25 tables `:141-183`.

**Scale 1, native paired ratios (all directly measured, `docs/perf/P292_G1_DECOMPOSITION.md:97-105`):**

| scenario | judge ns/op Sefer/mi [CI] | process CPU user+kernel [CI] | user CPU [CI] | kernel CPU [CI] | minor faults [CI] | peak RSS [CI] |
|---|---:|---:|---:|---:|---:|---:|
| grow64 | 1.202 [1.157; 1.250] | 1.192 [1.148; 1.238] | 1.227 [1.164; 1.292] | 1.142 [1.080; 1.207] | 1.091 [1.091; 1.091] | 1.122 [1.122; 1.122] |
| grow1k | 1.066 [1.023; 1.111] | 1.030 [0.991; 1.071] | 0.841 [0.774; 0.913] | 1.116 [1.066; 1.169] | 1.625 [1.625; 1.626] | 1.074 [1.074; 1.074] |
| growmix | 1.286 [1.262; 1.310] | 1.311 [1.288; 1.335] | 1.348 [1.305; 1.392] | 1.254 [1.208; 1.302] | 1.504 [1.504; 1.504] | 1.123 [1.123; 1.123] |
| regrow | 1.274 [1.266; 1.282] | 1.265 [1.257; 1.273] | 1.298 [1.265; 1.331] | 1.198 [1.129; 1.271] | 1.393 [1.393; 1.393] | 1.123 [1.123; 1.123] |
| wild | 1.265 [1.248; 1.282] | 1.270 [1.253; 1.287] | 1.301 [1.268; 1.335] | 1.161 [1.098; 1.228] | 12.403 [12.396; 12.410] | 0.283 [0.283; 0.283] |
| phase | 1.117 [1.106; 1.129] | 1.130 [1.118; 1.142] | 1.101 [1.085; 1.118] | 1.497 [1.409; 1.590] | 8.809 [8.803; 8.815] | 0.574 [0.574; 0.574] |
| large | 0.691 [0.678; 0.705] | 0.679 [0.667; 0.691] | 0.488 [0.362; 0.659] | 0.688 [0.669; 0.708] | 5.650 [5.645; 5.654] | 0.430 [0.430; 0.430] |

**Callgrind instruction counts — a separate metric, not time.** Whole-process Ir per operation
(`:107-115`): grow64 Sefer 144.29 vs mi 108.95 (ratio 1.324); grow1k 153.48 / 184.04 (0.834);
growmix 275.86 / 240.09 (1.149); regrow 197.64 / 214.85 (0.920); wild 166.02 / 154.36 (1.076);
phase 151.25 / 151.95 (0.995); large 1146.52 / 2071.57 (0.553). These are instruction counts;
calling them "time" would be wrong. The "share of the CPU gap explained by Ir"
(ln Ir ratio / ln CPU ratio) is **derived** in the source and marked as such there.

**Simulated cache figures** (`:117-139`, LL 32 MiB): total LL read misses Sefer/mimalloc per
scenario: grow64 1.38, grow1k 1.44, growmix 3.60, regrow 1.26, wild 5.86, phase 1.85, large 6.67.
Allocator-code-only LL read misses concentrate in few Sefer functions
(e.g. grow64: 7,295,736 of Sefer's allocator misses, 7,200,303 in `find_segment_with_free_impl`;
growmix: `flush_class_internal` 2,777,220, `lane_bank_chance` 1,116,933, `find_segment_with_free_impl`
650,184 of 5,019,825; wild: `lane_second_chance` 240,682 + `lane_bank_chance` 200,089 of 485,447).
Absolute values in the source table. These are Callgrind's cache model, **not hardware counters**;
whether they carry the time gap is not established (`:28,38-41,320-324`).

**Scale 0.25 (separate reading, `:141-183`):** the `wild` gap depends on the heap size — CPU ratio
0.925 [0.881; 0.971] at scale 0.25 (judge ns/op 0.847, interval below 1) against 1.270 at scale 1;
`regrow` 1.179 vs 1.265; `phase` 1.053 vs 1.130; grow64 / growmix / grow1k / large stable. The
scale-0.25 decomposition must not be read as an explanation of the scale-1 gap (`:47-50`).

### 2.3 P288 vs P292: different estimators, not a contradiction

P288 is one runner run whose paired statistic averages 7 rounds; P292 is a different run (15
repetitions, different main commit `688d7884` vs `16887217`, plus process-CPU from `wait4`
accounting instead of the judge's ns/op). Their per-scenario ratios differ by up to ~0.03–0.07
(e.g. growmix 1.252 vs 1.311 CPU / 1.286 judge; grow64 1.247 vs 1.192 CPU / 1.202 judge; grow1k
1.060 vs 1.030, interval containing 1). Both are honest estimates of the same standing; the
difference is estimator (round-mean vs repetition-mean, wall ns/op vs process CPU) plus a small
commit delta, not an error. P292's own cross-check of its judge column against P288 is at
`docs/perf/P288_STANDING_VS_MIMALLOC_20261204.md:39-42` and `docs/perf/P292_G1_DECOMPOSITION.md:38-42`.

**Withdrawn claim, recorded explicitly:** P288's original point 4 clause "it is not
instruction-bound (P284: time per instruction)" is **withdrawn** (external-review correction,
`docs/perf/P288_STANDING_VS_MIMALLOC_20261204.md:22-32`): P284 measured the RP2 owner phase, not
G1, and even there the picture differs per cell (64-byte cells: 1.25–1.34 times mimalloc's
instructions at 1.87–2.06 times its time; 16×1024: 0.61 times the instructions at 2.33 times the
time); P284's ns/Ir is a derived ratio of two separate measurements, not a counter reading. No
report decomposes the six G1 gaps on `16887217` itself; P292 decomposes on `688d7884`. No
root-cause extrapolation is made in this census.

---

## 3. Additional comparisons by requested family

### 3.1 Historical G1 maps (marked old — superseded by P288/P292 for the current standing)

| map | platform / host | commit | headline ratios (Sefer/mi) | status | source |
|---|---|---|---|---|---|
| LM-1 | Windows, i7-11800H, shared | `c495edc9` | all 7 slower: grow64 1.730, grow1k 1.490, regrow 1.412, growmix 1.300, wild 1.520, phase 1.143, large 1.278 (each with CI, all >1) | old | `docs/perf/LM1_LOSS_MAP.md:55-66` |
| WG-1 (after AO-1, WILD-2) | Windows, same host | `338875ab` | all 7 slower, improved from LM-1: grow64 1.212, grow1k 1.090, regrow 1.352, growmix 1.328, wild 1.405, phase 1.141, large 1.223 | old | `docs/perf/WG1_WINDOWS_MAP_AFTER_AO1.md:24-32` |
| J5 | Windows, dev host | `875ddcd6` | mimalloc ahead 6/7: grow64 1.155, grow1k 1.045 (tie), regrow 1.226, growmix 1.155, wild 1.315, phase 1.046, large 1.292 | old | `docs/perf/J5_WINDOWS_JUDGE_MAP.md:25-33` |
| J6 | Linux (WSL2, same host) | `875ddcd6` | mimalloc ahead 6/7: grow64 1.326, grow1k 1.320, regrow 1.316, growmix 1.407, wild 1.113, phase 1.122, large 0.105 (Sefer ahead) | old | `docs/perf/J6_LINUX_JUDGE_MAP.md:22-30` |
| J9 (after J8) | Windows + Linux/WSL2 | `9c5f5494` | Windows mimalloc ahead 5/7 (grow64 1.137, regrow 1.276, growmix 1.220, wild 1.280, large 1.253; grow1k, phase ties); Linux mimalloc ahead 6/7 (grow64 1.244, grow1k 1.329, regrow 1.326, growmix 1.410, wild 1.089, phase 1.107; large 0.099 Sefer ahead) | old; its mimalloc control arm moved against J5/J6 in 10 of 14 cells (the source's stated cell count), so cross-campaign absolute ns/op is not used (`docs/perf/J9_POST_J8_JUDGE_MAP.md:19-50,47-49`) | `docs/perf/J9_POST_J8_JUDGE_MAP.md:23-43` |
| P217 loss map | Windows, i7-11800H, hard 10 % CPU cap (`capc 10`; source `:144-145`) | `4e1f0b6e` | LOSS regrow 1.247, growmix 1.159, wild 1.250, large 1.401; grow64 / grow1k / phase difference not established (intervals contain 1; parity is not claimed by the source) | old; pre-sidecar-lever tree | `docs/perf/P217_ADAPTIVE_PROMOTION.md:27-40` |
| P237 judge | hosted Linux (judge run `46350527911`, profile run `46355520419`; different CPUs) | `093c922b` | ratio of medians: grow64 1.399, grow1k 1.706, growmix 1.524, regrow 1.408, large 0.719, wild 1.388, phase 1.206 | old; different runner CPU and statistic (ratio of medians vs paired) — context only per P288 (`:39-42`) | `docs/perf/P237_G1_LINUX_ATTRIBUTION.md:10,34-42` |

Historical G1 facts that remain valid as attributions of their own commits: P237's two fault sources
(sidecar class-code leaf chunks from the `System` allocator in 4 KiB chunks; first 15 small segments
unhinted under the then-current threshold) account for these exact source counts, written as count pairs with the order numerator/denominator
(numerator: sidecar-chain plus 4 KiB first-write faults;
denominator: Sefer faults minus mimalloc faults): grow64 `32,875/33,817`, grow1k `32,876/33,785`, growmix `35,210/38,399`, regrow `25,261/25,906`
(`docs/perf/P237_G1_LINUX_ATTRIBUTION.md:68-71`). The threshold default changed to 1 on
2026-12-03, so on the current tree only the primordial mapping is unhinted
(`docs/perf/OPEN_ITEMS.md:149`).

### 3.2 P253 — leaf-chunk pool (prototype) and the scan-skip NO-GO

**Leafpool** (`docs/perf/P253_G1_LEAFPOOL_LINUX.md`): branch `p253-leafpool-20261130` at prototype
commit `31a6dfb3`, run `46428072401`, one hosted runner — Linux AWS, Intel Xeon 6975P-C, 4 vCPU,
16 GB, THP `madvise` (`docs/perf/P253_g1_leafpool_paired_46428072401_machine.txt:1-9`). Arms: `b`
(pool off, behaviour of main), `p16`, `p4` (the shipped constant), `ctl` (b again), `mi`; 9
repetitions, 6 G1 scenarios, 270 runs; medians of per-repetition ratios (`:28-34`). Key result
(`:39-47` summary table; per-scenario tables `:57-113`):

| scenario | p4 time / b time (median of ratios, faster-in count) | ns/op over mimalloc, b → p4 | page faults b → p4 |
|---|---:|---:|---|
| grow64 | 0.926 (9/9) | 1.262 → 1.176 | 55,747 → 40,395 |
| grow1k | 0.933 (9/9) | 1.219 → 1.128 | 24,997 → 9,643 |
| growmix | 0.965 (9/9) | 1.286 → 1.229 | 31,218 → 13,804 |
| regrow | 0.953 (9/9) | 1.180 → 1.127 | 20,495 → 11,775 |
| wild | 1.004 (3/9) | 1.003 → 1.007 | 9,531 → 9,496 |
| phase | 1.002 (4/9) | 1.035 → 1.035 | 10,961 → 9,574 |

Prototype-vs-shipped distinction is explicit in the source (`:18-23`): the measured commit is a
prototype; the shipped code differs in the constant (4) and in how the pool is queried, stated to be
the same test on Linux. These "ns/op over mimalloc" columns are point ratios of medians from one
run, not paired intervals. **Important:** these ratios predate PR 377 / PR 380; the current standing
is P288, not this table.

**Scan-skip NO-GO** (`docs/perf/P253_REFILL_SCAN_SKIP_NOGO.md`): measurement-branch commit
`83b7cc2654`, never merged; run `46887387229` (AMD EPYC 9V74, 12 repetitions, 6 scenarios, paired
base/head/ctl/mi; identity `:68-76`, verdict `:14-41`). Paired head/base 95% interval contains 1 in
all six scenarios (grow64 0.997 (0.968–1.027), grow1k 0.987 (0.975–1.000), growmix 0.999
(0.972–1.028), regrow 1.003 (0.977–1.030), wild 1.008 (0.988–1.029), phase 1.005 (0.992–1.018);
table `:56-63`). In the four growth scenarios the exact Ir/op differences over base (difference/base, in that order) are −2.29/144.96, −2.30/153.60, −2.02/276.98, −2.69/197.49 (grow64/grow1k/growmix/regrow), without moving time; RSS and faults
unchanged. **No path-activation evidence exists** (no skip counter in the artifact; `:34-41`), so
"mechanism active but worthless" vs "inactive" is not distinguished. Verdict: NO-GO for the lever
as measured.

### 3.3 RP2 remote-free wave / owner phase / full cycle

Historical first attribution (`docs/perf/RP2_REMOTE_FREE_RECLAIM.md`, Linux WSL2, `main` `c0ee7dfb`,
medians of 7 processes per arm, table `:57-92`): wave of foreign frees is a Sefer win (ratios
0.32–0.50); owner re-allocation phase is a loss (16×64 B 1.94, 64×64 B 1.75, 16×1024 B 3.95, 4×64 B
1.63); wave+owner sums 1.15 / 1.33 / 1.22 / 2.29; longest single alloc 10.9–58.0 times mimalloc's.
Owner-phase instructions 264.6 vs 124.5 Ir per block, ratio 2.13 (Callgrind; `:123`).

Judge-based measurement (`docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md`): two runs — base
run `47123347965` on main `732a0189` (Intel Xeon Platinum 8370C) and variant run `47135856760`
(Intel Xeon Platinum 8573C; numbers compared only inside a run, `:52-58`). Paired owner/full/wave
ratios of the base run, 9 repetitions per cell (`:75-82`):

| cell | owner [95% CI] | full cycle [95% CI] | wave [95% CI] |
|---|---:|---:|---:|
| 4×64 | 1.54 [1.46; 1.62] | 1.14 [1.11; 1.18] | 0.44 [0.42; 0.46] |
| 16×64 | 1.82 [1.79; 1.85] | 1.14 [1.13; 1.16] | 0.42 [0.40; 0.44] |
| 64×64 | 1.87 [1.82; 1.91] | 1.18 [1.16; 1.21] | 0.44 [0.43; 0.45] |
| 16×1024 | 4.66 [4.55; 4.79] | 1.78 [1.71; 1.86] | 0.30 [0.25; 0.35] |

Longest single owner call 28–108 times mimalloc's (ratio of two upper-middle medians — derived, no
paired claim for the tail mode; `:91-101`). After the two runtime changes (huge-page threshold 1,
PR 377; adaptive small pool, PR 380/378-head `17947f2e`), owner phase 1.37–3.56 with the owner-phase
page-fault count at mimalloc's (466/1860/7417/116 vs 461/1845/7385/117; `:132-146` variants tables,
`:221-239` per-variant shift table) — remaining gap is CPU work, not faults.

`docs/perf/P284_RP2_OWNER_PHASE_ATTRIBUTION.md` (three + one manual runs on measurement branch
`p284-rp2-owner-ir-20261203`, never merged; base `main` `2e5c44ef`; identities `:39-53`): native
paired owner-phase ratios with machine-default THP 1.90 [1.64; 2.20] (4×64), 2.05 [1.95; 2.16]
(16×64), 2.26 [1.99; 2.57] (16×1024), 1.94 [1.82; 2.06] (64×64) (`:622-628`); with THP off
1.70 / 1.87 / 1.40 / 1.74 — the ratio persists, so huge pages are not the cause (`:715-721`). Fault
counts equal mimalloc's (`:629-663`). Instruction attribution (run 1, Callgrind, toggle-collect on
the owner loop): Ir ratio 1.25 / 1.34 / 1.34 / 0.61 per cell; ns/Ir ratio 1.66 / 1.54 / 1.39 / 3.84
— **derived** (ratio of two separate measurements; `:652-663`). Note: P281's variant run measured
PR 378 on its head `17947f2e`, which never landed as such (PR 380 replaced it); CHANGELOG states the
landed head differs and the A/B was not repeated (`CHANGELOG.md:16`).

Current P288/P292 standing does not include the RP2 judge; the RP2 owner phase remains open,
separately from the seven G1 scenarios (P288 `:45-46`).

### 3.4 Benchmark small direct / churn / churn-write; cold / fresh / steady

Three committed tables of the direct/churn family exist. All are Windows dev host (11th Gen Intel
Core i7-11800H), criterion-style short samples, production feature set; ratio columns are
mimalloc/sefer of ns-per-pair, i.e. printed "× faster" readings; ratios are point estimates on a
host the source itself calls noisy (`README.md:1120-1166` normativity note).

**README criterion table, last committed criterion table (stale relative to current main)**
(measured 2026-11-04, NL-9 tree, PR #201; `README.md:1264-1334` — the README itself states this table
is not refreshed and stays at NL-9 values, `README.md:1325-1334`):

| group | size | Sefer ns | mimalloc ns | printed ratio |
|---|---:|---:|---:|---:|
| churn + write | 16 B | 6.8 | 11.7 | 1.73× faster |
| churn + write | 64 B | 7.1 | 10.7 | 1.50× faster |
| churn + write | 256 B | 7.9 | 15.3 | 1.94× faster |
| churn + write | 1024 B | 10.8 | 105.4 | 9.77× faster |
| churn non-writing | 16 B | 7.6 | 12.7 | 1.67× faster |
| churn non-writing | 64 B | 6.9 | 13.4 | 1.93× faster |
| churn non-writing | 256 B | 7.0 | 30.8 | 4.40× faster |
| churn non-writing | 1024 B | 8.7 | 97.7 | 11.17× faster |
| warm bulk burst | 16 B | 6.1 | 6.9 | 1.14× faster |
| warm bulk burst | 64 B | 6.9 | 9.6 | 1.39× faster |
| warm bulk burst | 256 B | 6.9 | 11.0 | 1.59× faster |
| warm bulk burst | 1024 B | 6.7 | 21.5 | 3.19× faster |

Same-day second run: the 16 B "faster" cells are ties within noise (run 2 reads 1.01× slower bulk
burst 16 B, 1.00× churn+write 16 B); from 64 B up the lead holds in both runs
(`README.md:1306-1313`). A later full double run at `d5e89119` under a hard CPU cap did **not**
reproduce itself (30 of 48 canonical cells differ >2× between the two runs), so the README tables
stay at NL-9 values (`README.md:1330-1334`) — the criterion tables are therefore stale relative to
current main.

**README paired short-sample table (BT1 method; measured 2026-11-25 at `8390fee6`, `large-cache-adaptive`
in production, hard CPU cap; `README.md:1341-1399`; method `docs/perf/BT1_PAIRED_BENCH_TABLE.md:1-30`):**

| regime | size | Sefer ns/pair | mimalloc ns/pair | printed ratio |
|---|---|---:|---:|---:|
| steady, warm bulk burst | 16 B | 4.2 | 4.6 | 1.08× faster |
| steady, warm bulk burst | 64 B | 3.8 | 6.2 | 1.64× faster |
| steady, warm bulk burst | 256 B | 4.4 | 7.7 | 1.76× faster |
| steady, warm bulk burst | 1024 B | 6.1 | 15.9 | 2.61× faster |
| steady, churn non-writing | 16 B | 4.0 | 5.6 | 1.41× faster |
| steady, churn non-writing | 64 B | 3.9 | 6.0 | 1.54× faster |
| steady, churn non-writing | 256 B | 4.0 | 9.3 | 2.35× faster |
| steady, churn non-writing | 1024 B | 4.0 | 16.9 | 4.28× faster |
| steady, churn + write | 16 B | 4.2 | 5.5 | 1.32× faster |
| steady, churn + write | 64 B | 4.1 | 5.6 | 1.37× faster |
| steady, churn + write | 256 B | 4.2 | 8.8 | 2.08× faster |
| steady, churn + write | 1024 B | 4.4 | 19.1 | 4.31× faster |
| fresh:16, churn non-writing | 16 B | 3.9 | 5.4 | 1.38× faster |
| fresh:16, churn non-writing | 64 B | 3.9 | 7.0 | 1.78× faster |
| fresh:16, churn non-writing | 256 B | 4.0 | 8.6 | 2.17× faster |
| fresh:16, churn non-writing | 1024 B | 4.3 | 65.9 | 15.29× faster |
| fresh:16, churn + write | 16 B | 4.1 | 5.6 | 1.34× faster |
| fresh:16, churn + write | 64 B | 4.2 | 7.3 | 1.74× faster |
| fresh:16, churn + write | 256 B | 4.5 | 8.8 | 1.95× faster |
| fresh:16, churn + write | 1024 B | 5.1 | 66.2 | 13.09× faster |

**FINAL_COMPARATIVE (2026-11-15, `d093edd7`, WSL2 + Windows under a hard CPU cap, relative numbers
only by its own header; `docs/perf/FINAL_COMPARATIVE_BENCH_20261115.md:1-16,31-79`):** Sefer faster
than mimalloc in every sized bulk/churn/churn+write cell (16 B bulk 1.19× … 1024 B churn 20.06×);
losses only in `Churn + teardown` 1024 B (1.40× slower) and the **manual** realloc chain
`manual_realloc_sim` 1.14× slower (388.7 vs 342.1 ns — a manual grow chain, not
`GlobalAlloc::realloc`).

Cold-path committed evidence (instruction counts — a separate metric, not time): the deterministic
gate row `cold_alloc_free_256x16b` reads 30,587 Ir (thin-LTO) / 35,484 Ir (no-LTO) against mimalloc
30,289 Ir in both profiles at the #224 update; a later update (`#235`, PR #322) drops the no-LTO
row to 31,769 Ir and the production-only row to 30,580 vs mimalloc 29,997
(`docs/perf/OPEN_ITEMS.md:127-133`; `README.md:1341` region note; `docs/perf/P259_CLASS_TILE_RECORDS.md:236-237`
records the pre/post tile-records values: thin-LTO sefer 29,494 → 30,330 vs mimalloc 29,996,
i.e. sefer/mimalloc 0.983 → 1.011; no-LTO 29,878 → 30,390 vs 29,997, 0.996 → 1.013). These are Ir,
never wall-clock. No committed current **wall-clock cold vs mimalloc** paired table was found in
the sources searched beyond the FINAL_COMPARATIVE / fresh-set rows above.

### 3.5 MT (larson / mstress)

**Post-shim measurement (not a current-main rerun)** (`docs/perf/G1_MT1_HARNESS_SHIM.md`): the harness previously
inlined one arm and not the other; the fix puts each alloc/dealloc behind an `#[inline(never)]`
shim (`:15-27`). Shim A/B, Windows, best-of-6-runs per arm (`:66-75`):

| workload | T | main: mi/sefer Mops | shim: mi/sefer Mops | shim time sefer/mi (source throughput ratio; for the same work `mi Mops / sefer Mops` is directly the time ratio `sefer time / mi time`, no reciprocal taken) |
|---|---:|---:|---:|---:|
| larson | 1 | 1.444 | 1.221 | 1.221 (mimalloc faster) |
| larson | 2 | 0.832 | 0.674 | 0.674 (Sefer faster) |
| larson | 4 | 0.860 | 0.711 | 0.711 (Sefer faster) |
| mstress | 1 | 1.337 | 1.268 | 1.268 (mimalloc faster) |
| mstress | 2 | 1.136 | 0.899 | 0.899 (Sefer faster) |
| mstress | 4 | 1.045 | 0.876 | 0.876 (Sefer faster) |

Note: the shim report prints `mi Mops / sefer Mops` for identical work, so that column already
reads as the time ratio Sefer/mi — the values above are the source's own numbers, not converted.

P281's latest owner-phase evidence is a separate RP2 shape, not part of this MT post-shim shape.

Linux shim A/B (`:55-64`): larson T=1 cycles sefer/mi 1.409 → 1.165 after shim (store-forward stalls
2,073,533 → 74); mstress T=1 moved the other way 1.077 → 1.140 (the old harness favoured Sefer by
inlining). T ≥ 2: Sefer ahead on both OSes, but Windows mimalloc arms vary between runs (source
example: mstress T=4 best-of-6 158.1 vs 126.7 Mops across builds),
so T ≥ 2 ratios are indicative only (`:85-87`). These runs are historical as of the sources stated
in `G1_MT1_HARNESS_SHIM.md:89-102`: base `5c104553`, shim tree `0a9ee1f9`, machines Windows10/WSL2
i7-11800H, rustc 1.97 — they are not current production results. The shim's T=1 larson and mstress
losses (time sefer/mi 1.221 / 1.268) are its own-commit findings (card 145 per `:83-84`); a later
MT measurement (P217 below) reads T=1 as Sefer wins, so they must not be called the latest word
on T=1.

**P217 MT table (a later, discordant measurement — pre-harness-shim-timeframe source, later report)**
(`docs/perf/P217_ADAPTIVE_PROMOTION.md:51-68`, MT section; run identity `:140-153`): `main`
`4e1f0b6e`, Windows 10 Pro, 11th Gen Intel Core i7-11800H x16, rustc 1.97.0, hard 10 % CPU cap
(`capc 10`; the source states absolute ns/op and ms are inflated and only within-run ratios are
used, `:144-145`). Method `:53`: `examples/malloc_macro.rs`, 6 runs, median throughput; the
source's ratio column is **time ratio = `mi Mops / sefer Mops`** — below 1 means Sefer faster.
Method caveat `:55`: the Mops columns are the **legacy worker-window throughput**, not completed
alloc+free pairs over full time (handoff blocks counted at sender and receiver only when drained
inside the worker window; post-join receipts fall outside both the numerator and the elapsed
time) — the archive's "op = one alloc+free pair" banner names the intended unit, not what the
column counts. Source caution `:66-68`: only the T=1 cells are readable — under the cap several
threads share a throttled quota, collapsing absolute throughput (larson T=4 at 2–3 Mops) and
making the T>1 cells scheduler artefacts; **no conclusion is drawn from T>1**.

Both source tables, labelled, with the source's own caution applied:

| cell | sefer Mops | mi Mops | time ratio sefer/mi (`mi Mops / sefer Mops`, per source `:53`) | source readability (`:66-68`) |
|---|---:|---:|---:|---|
| larson T=1 | 16.10 | 14.79 | 0.919 | readable; only T=1 supported |
| mstress T=1 | 16.58 | 8.26 | 0.498 | readable; only T=1 supported |
| larson T=2 | 25.63 | 21.84 | 0.852 | unreadable (scheduler artefact); no conclusion |
| larson T=4 | 2.63 | 1.96 | 0.744 | unreadable; no conclusion |
| mstress T=2 | 2.77 | 23.88 | 8.605 | unreadable; no conclusion |
| mstress T=4 | 4.18 | 4.48 | 1.073 | unreadable; no conclusion |

Only the two T=1 values (0.919, 0.498) are quoted as supported; all T>1 entries above are copied
for completeness with the source's explicit no-conclusion flag. The source does not document any
explicit harness-revision relationship (it predates or is outside the harness-shim timeframe in
its own text; no statement ties it to the shim commit), so it is characterised only by its run
commit `4e1f0b6e` and date.

**Contradiction, stated but not adjudicated:** P217's readable T=1 cells read Sefer **faster**
than mimalloc (0.919 larson, 0.498 mstress time ratios) on the *same nominal host family*
(i7-11800H, Windows) and under the same hard-cap discipline as the shim A/B, which read T=1 as
Sefer **slower** (1.221 / 1.268). The runs differ in commit (`4e1f0b6e` vs shim tree `0a9ee1f9`
vs base `5c104553`), run identity, and workload axis (the shim report's Mops vs P217's
legacy-worker-window Mops, both flagged by their sources as throughput of a particular counting
convention). Both are point estimates without intervals. Which is right for any given tree is
not established by any committed source; no adjudication is made here. P217 is the later report,
so the shim's T=1 losses are not presented as the current or final state.

**J4 paired MT table** (`docs/perf/J4_MT_PAIRED_TABLE.md`, main `c75c0e52`, WSL2, ABBA, 10 samples
per cell, verdict by disjoint ranges; `:13-35`; table dated 2026-11-05 in docs — historical,
not a current-main rerun): mimalloc ahead in 0 of 8 cells; Sefer ahead 5 of 8
(larson T=2 1.33×, T=4 1.36×, T=8 1.52×; mstress T=2 1.16×, T=8 1.36×); ties 3 (larson T=1 1.00×,
mstress T=1 1.00×, mstress T=4 1.17×). These ratios are throughput medians, so >1 favours Sefer —
note the opposite sign to the time-ratio convention of this census.

**README historical MT tables** (`README.md:1448-1502`): flagged historical 0.2.0 numbers, predating
the shim fix; mimalloc ahead at T=1 (larson 1.36×, mstress 1.28× slower for Sefer), Sefer ahead at
T ≥ 2. The README itself says these are not current-build; the shim report holds the current A/B.
**Conclusion for the census:** there is no committed MT measurement on current main. The
committed MT evidence is on older trees and **diverges at T=1**: the shim A/B (historical trees
per `G1_MT1_HARNESS_SHIM.md:89-102`) and the README 0.2.0 tables read T=1 as a loss to mimalloc,
while the later P217 report (main `4e1f0b6e`, hard 10 % cap) reads its supported T=1 cells as
Sefer wins (0.919 / 0.498 time ratios) and explicitly draws no conclusion from T>1 (`:66-68`);
J4 (`c75c0e52`) reads T=1 as ties. None of these is a current production result, so the current
T=1 standing is **unknown**, not a loss; at T ≥ 2 the committed evidence shows no loss as of
those runs. Cross-thread ("xthread") behaviour beyond these two workloads has no dedicated
committed measurement.

### 3.6 Large blocks and memory / RSS

**J13 Large THP hint — historical NO-GO** (`docs/perf/J13_LARGE_BLOCK_THP.md`, Linux WSL2, THP
`always [madvise] never`, 12 blocks × 2 repeats; identity `:9-12`, table `:16-33`, gates `:29-37`,
decision `:39-41`): base-arm Sefer/mimalloc ratios were up to 2.333 (`cycle 4096 MiB`) before the
candidate and roughly 0.73–1.20 after it in most cells; the sparse-touch `edge 128 MiB` cell
regressed 8.323 [6.958; 9.956] (x/base, wholly above the kill limit) and RSS gates failed. NO-GO;
no `src/` change merged; Windows unmeasured by construction, THP modes `always`/`never` unmeasured.

**P289 THP-always attribution** (`docs/perf/P289_THP_ALWAYS_ATTRIBUTION.md`, run `47274217867`,
AMD EPYC 9V74, `wild` and `phase`, 2 runs per cell, medians of 2; `:9-38`, tables `:42-56`): under
system THP `always`, Sefer peak RSS is 9.45× (`wild`) and 3.24× (`phase`) its own `madvise` value
and 2.68× / 1.86× mimalloc's; ns/op 1.53× / 1.20× mimalloc's under `always`; mimalloc does not move
between modes (its arena is advised by the allocator itself). Extra memory sits in the same large
anonymous mappings, huge-backed and sparsely touched (resident fractions 0.44 / 0.45 / 0.25 under
`always` vs 0.01 or less under `madvise`); which allocator structure those mappings are is not
established (`:30-33`).

**P290 Large no-THP lever** (`docs/perf/P290_LARGE_NOHUGEPAGE_LEVER.md`, run `47280471800`, Intel
Xeon Platinum 8370C, measurement branch, lever vs base vs mimalloc, 5 repetitions; `:9-36`, tables
`:44-68`): the lever (explicit no-THP advice on a fresh Large reservation below the advice minimum)
under `always` lowers Sefer to 0.599 [0.570; 0.630] (`wild`), 0.777 [0.774; 0.780] (`phase`),
0.643 [0.638; 0.647] (`large`) of the base and cuts peak RSS 1126→123 MiB (`wild`), 1016→316
(`phase`), 1261→732 (`large`); growth and `madvise` do not move. Against mimalloc under `always`
the lever build reaches wild 1.081, phase 1.049, large 0.770, grow64 1.210, growmix 1.102 — near
its own `madvise` rows. **Not in main:** the report changes no production code; the product change
is a separate task, so the current committed standing (P288, THP `madvise`) does not include it.

**Large/realloc table (README, `README.md:1165-1208`)** — measured 2026-07-06 post-X-arc, Windows
dev host: `alloc(4 MiB)+free` ~58.6 ns vs mimalloc ~716 ns (~12.2× faster), 16 MiB ~13.5×, 64 MiB
~33×; realloc grow geometric ~1.8× faster than mimalloc (~238 µs vs ~431 µs), neighbour-pressure
~3,350× (in-place vs copy; re-verified 2026-08-04 by the R34-23 gate after the earlier published
9.7 µs figure was found physically impossible). Very dated, pre-sidecar architecture; kept here as
historical context, not current standing. Current committed Large standing is P288 `large` 0.699
(P288's `large` scenario is a Large-span workload on the current tree) and the P290 lever rows.

### 3.7 P259 — class-code tile records (shipped change; G1-adjacent paired evidence)

`docs/perf/P259_CLASS_TILE_RECORDS.md` (run `46784739228`, Intel Xeon 6975P, THP `madvise`, 12
repetitions, base/head/ctl/mi, Callgrind cache simulation; verdict `:7-24`, identity `:72-75`):
shipped with a documented grow64 cost (time head/base 1.005 [1.001–1.010]; Ir/op +1.56 of base
143.40) and improvements elsewhere (grow1k 0.930 [0.926–0.934], regrow 0.970, wild 0.980; growmix /
phase intervals contain 1). Head/mi intervals: gap remained in five of six scenarios on that CPU
(e.g. growmix 1.165 [1.152–1.177], grow64 1.270 [1.262–1.278]); wild's interval contained 1 on that
CPU and commit. Point estimates of one CI job, within-run ratios only.

---

## 4. Ranked losses *outside* the seven G1 scenarios (Sefer slower than mimalloc)

Ranking rule: by the slow ratio the source itself provides, largest first, ranked among the latest
committed observation per non-G1 family. Only source-confirmed `> 1` point values or intervals
are ranked; a source flagging its own cells unreadable or no-conclusion (P217's T>1) is not
ranked from them, and P217's T=1 values are wins (< 1), so P217 contributes no ranked loss row —
its discordant T=1 evidence is carried as a caveat on rows 6–7 instead. Rows whose base/source
commit is older than current main (notably the P281 rows and the post-shim/J4/P217 MT rows, all
historical trees per `G1_MT1_HARNESS_SHIM.md:89-102`, J4's `c75c0e52` and P217's `4e1f0b6e`) are
evidence about their own commits only; they are not proof of a loss on current main. Confidence labels:
(A) interval excludes 1 in a paired design; (B) interval intersects 1; (C) paired process range
/disjoint-ranges method; (D) source point estimate, no interval; (E) historical-invalid / currently
stale. Self-comparison base/lever ratios (e.g. head/base improvements, P290 lever/base) are not
ranked — they are not mimalloc losses.

| rank | family / cell | ratio (source metric) | source value | confidence | source |
|---|---|---:|---|---|---|
| 1 | RP2 owner phase, 16×1024 (P281 base run) | time Sefer/mi | 4.66 [4.55; 4.79] | A (CI excludes 1; paired, 9 reps) | `docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md:75-82` |
| 2 | RP2 owner phase, 64×64 | 1.87 [1.82; 1.91] | as above | A | same |
| 3 | RP2 owner phase, 16×64 | 1.82 [1.79; 1.85] | as above | A | same |
| 4 | RP2 owner phase, 4×64 | 1.54 [1.46; 1.62] | as above | A | same |
| 5 | Churn + teardown, 1024 B (FINAL_COMPARATIVE) | time sefer/mi | 1.40× (32.2 vs 22.9 ns) | D (point; diagnostic composite, not a clean per-pair figure per source) | `docs/perf/FINAL_COMPARATIVE_BENCH_20261115.md:66-69` |
| 6 | MT macro, mstress T=1 (post-shim A/B, Windows) | time sefer/mi (source prints `mi Mops / sefer Mops` for the same work) | 1.268 (source value, best-of-6 per arm) | D (point, best-of-runs; **discordant with later P217**, which reads T=1 mstress 0.498 — a win — at its own commit `4e1f0b6e`; historical, not current) | `docs/perf/G1_MT1_HARNESS_SHIM.md:42-44,66-76,96`; discordance `docs/perf/P217_ADAPTIVE_PROMOTION.md:51-68` |
| 7 | MT macro, larson T=1 (post-shim A/B, Windows) | time sefer/mi (same source metric) | 1.221 (source value) | D (**discordant with later P217**, larson T=1 0.919 at `4e1f0b6e`; historical, not current) | `docs/perf/G1_MT1_HARNESS_SHIM.md:42-44,66-76`; discordance `docs/perf/P217_ADAPTIVE_PROMOTION.md:51-68` |
| 8 | manual realloc grow chain (`manual_realloc_sim`) | time sefer/mi | 1.14× (388.7 vs 342.1 ns) | D (point estimate, single capped run; explicitly "relative numbers only") | `docs/perf/FINAL_COMPARATIVE_BENCH_20261115.md:71-74` |
| 9 | cold 256×16B production gate row (256 blocks of 16 B each, not 256-byte blocks) | Ir sefer/mi | 1.011 thin-LTO (30,330/29,996); 1.013 no-LTO post-#223; no-LTO 1.059 at #224 (31,769 vs 29,997 = 1.059, derived: 31769/29997) — **Ir, not time** | D (deterministic instruction counts; not a wall-clock loss) | `docs/perf/P259_CLASS_TILE_RECORDS.md:236-237`; `docs/perf/OPEN_ITEMS.md:127-133` |
| 10 | MT macro, T=1 both workloads (README historical) | time sefer/mi | larson 1.36×, mstress 1.28× | E (historical 0.2.0, pre-shim harness, legacy throughput axis; superseded by rows 6–7) | `README.md:1479-1496` |

Note: the former J13 `edge 128 MiB` row is removed from this ranking — its 8.323 [6.958; 9.956]
figure is candidate/base (a self-comparison against the report's own base arm), not a
Sefer/mimalloc loss, so it is not a ranked mimalloc loss (`docs/perf/J13_LARGE_BLOCK_THP.md:16-37`).

Notes on requested items: a **cold bulk tiny small alloc wall-clock loss** to mimalloc is not
confirmed by any committed table — the warm/fresh/steady tables above show the 16 B cells as ties
or narrow wins, and the only current cold evidence is the Ir gate row (rank 9, instruction counts,
not time). **Large THP sparse edge** as a current sefer/mimalloc loss: the committed current-tree
comparisons (P288 `large` 0.699 under `madvise`) show Sefer faster; the THP-`always` regression is
documented in P289 (Sefer/mimalloc RSS 2.68 / 1.86, ns/op 1.53 / 1.20, 2 runs per cell, no CI) but
that is a non-default system mode. **Realloc**: the only committed realloc-vs-mimalloc loss is the
manual grow chain (rank 8); the README realloc rows are wins but date from 2026-08 and the R34-23
re-verification. **No committed non-G1 measurement on current main** exists at all — none was run on the current
production tree, so none can prove a loss there. The committed evidence diverges across older
commits (P281/P284 owner phase, the shim A/B, the later discordant P217 MT table, J4's separate
MT data), so the **current non-G1 standing is unknown**, not a confirmed loss or win. The RP2
owner-phase
paired intervals (P281/P284) and the T=1 point estimates (post-shim/J4/P217) are evidence at
their own prior source commits — historical trees per `G1_MT1_HARNESS_SHIM.md:89-102`, J4's
`c75c0e52` and P217's `4e1f0b6e` —
not measurements of current main, and carry accordingly lower confidence as indicators of the
current standing; none of the ranked historical-base rows should be read as a current production
figure.

---

## 5. Obsolescence and contradictions

- **Report → main production deltas.** P288 measures `main` `16887217`; P292 measures `main`
  `688d7884` (measurement branch on top of it). Both are later than every other committed
  comparative map; the runtime levers merged 27 Nov – 3 Dec (leaf-chunk pool, sidecar slab pool,
  tile records, own-thread free bank, carve preflight, huge-page threshold 1 PR 377, adaptive small
  pool PR 380) sit between P237 and P288 (`CHANGELOG.md:10-22`, `docs/perf/P288_STANDING_VS_MIMALLOC_20261204.md:36-40`).
- **P281's PR-378 variants measured an unlanded head:** the adaptive-pool effect was measured on PR
  378 head `17947f2e`; the landed change is PR 380, a different commit, and the A/B was not repeated
  on it (`CHANGELOG.md:16`). Treat P281's "+#378 / both" columns as evidence about the mechanism,
  not about the shipped commit.
- **P284 measured `main` `2e5c44ef`,** before PRs 377/380 landed (`docs/perf/P284_RP2_OWNER_PHASE_ATTRIBUTION.md:39-44`);
  its owner-phase ratios (1.90–2.26) differ from P281's post-PR figures (1.37–3.56) by machine and
  mimalloc build; the source forbids cross-run comparison (`:715-721` region, §9 "What this report
  does not claim").
- **P284-derived "time per instruction" was misapplied to G1 and withdrawn** (see §2.3): the
  correction is `docs/perf/P288_STANDING_VS_MIMALLOC_20261204.md:22-32`.
- **Old Windows maps (LM-1, WG-1, J5, J9-Windows, P217)** all predate the 27 Nov – 3 Dec levers and
  the P253-prototype tree; J9 additionally documents that its mimalloc control arm moved against
  J5/J6 in 10 of 14 cells between campaigns,
  making cross-campaign absolute comparisons invalid (`docs/perf/J9_POST_J8_JUDGE_MAP.md:47-49`).
  J9's own Linux `large` 0.099/0.105 vs J5's Windows `large` 1.292 is a platform difference the
  sources note, not a contradiction to resolve here.
- **README vs paired results:** the README criterion small-alloc tables are stale at NL-9 (a later
  double run did not reproduce itself; `README.md:1330-1334`); the README paired table is at
  `8390fee6` (task #217 tree) with a hard CPU cap; the final comparative run is `d093edd7` under the
  same cap and labels itself "relative numbers, not canonical". None of these is a current-main
  paired table. The README's MT tables are explicitly historical (`README.md:1450-1453`).
- **P288 vs P237 CPU/statistic estimator:** P237 used the ratio of medians of 14 runs on a different
  runner CPU (1.21–1.71 in six scenarios); P288 uses paired geometric-mean-of-round-ratios with CI
  (1.060–1.275). P288 itself marks the P237 figures as context, not a paired comparison
  (`:39-42`). They are not contradictory; they are different estimators on different code and CPUs.
- **P253 measured prototype vs shipped code:** the leafpool table's commit `31a6dfb3` is a
  prototype; the shipped code differs in the pool constant and query shape (`docs/perf/P253_G1_LEAFPOOL_LINUX.md:18-23`);
  its mimalloc-relative columns are pre-PR377/380 and must not be read as the current gap.
- **No root-cause extrapolation is made in this census:** the committed causes (P237 fault sources,
  P284 owner-phase refill instructions, P289 sparse THP mappings) are attached to their own commits
  and system modes only. Whether the simulated LL misses of P292 carry the G1 time gap is
  explicitly not established by its own report (`docs/perf/P292_G1_DECOMPOSITION.md:28,38-41,320-324`).
- **No uncommitted or artifact-only numbers are represented here as checked-in data.** Where a
  source relies on non-committed raw files (e.g. P292's Callgrind `.out` files retained only in a
  30-day artifact, `docs/perf/P292_G1_DECOMPOSITION.md:46-48`; P237's fault dumps, `docs/perf/P237_G1_LINUX_ATTRIBUTION.md:26-28`),
  this census cites only the committed report tables.

---

## 6. Gaps — not measured in the committed sources searched

Each line means: **not found in committed sources searched** for the current tree. Absence of a
committed measurement is not the claim that no difference exists.

- **Windows, current paired production map vs mimalloc:** none after J9 (main `9c5f5494`, pre-lever
  wave). The current P288/P292 standing is Linux-only; P288 states "Windows is not measured"
  (`docs/perf/P288_STANDING_VS_MIMALLOC_20261204.md:62`).
- **macOS:** no current paired production vs-mimalloc measurement found (the only macOS trace found
  is a std-lock incident note in the changelog; no perf table). Not measured in the sources searched.
- **Tiny exact operator paths (alloc/free hot-path sub-cases):** covered only by instruction-count
  gates (Ir rows, `docs/perf/OPEN_ITEMS.md:127-133`) and the small-family tables of §3.4; no
  per-operator wall-clock decomposition vs mimalloc on current main.
- **Multithreading beyond larson/mstress (xthread):** the RP2 owner-phase judge (P281/P284) is the
  only current-shape cross-thread measurement; general cross-thread workload families beyond it have
  historical/harness-level coverage only (J4, shim report, README historical). No current paired
  cross-thread family table was found.
- **`realloc` real path:** the committed loss is the *manual* grow-chain simulation
  (`manual_realloc_sim`); a paired wall-clock measurement of the actual `GlobalAlloc::realloc`
  current path vs mimalloc was not found (README realloc rows are 2026-08 and pre-sidecar).
- **`calloc` / `alloc_zeroed` (zeroed allocation):** no committed calloc-vs-mimalloc comparison
  found in the sources searched; no committed comparison exists for this gap.
- **Aligned allocations (align > granularity paths):** no committed aligned-allocation-vs-mimalloc
  paired comparison on current main found in the sources searched; no committed comparison exists
  for this gap.
- **Memory/RSS beyond P288 / P289 / P290 / J13:** peak-RSS coverage exists only for the seven G1
  scenarios (P288, P292), the THP-mode studies (P289/P290, non-default mode) and the historical J13
  Large cells; no current RSS map for MT workloads, RP2 shapes, or the small direct/churn families
  was found.
- **THP states:** committed coverage is `madvise` (P288/P292/P253/P259 runners) and `always` vs
  `madvise` (P289/P290, J13 historical WSL2). THP `never`, and Windows large-page behaviour, are
  not measured in the committed sources searched (J13 states Windows was unmeasured by construction,
  `docs/perf/J13_LARGE_BLOCK_THP.md:41`).
- **Platforms/hardware counters:** no committed measurement with hardware performance counters
  exists; every committed cache figure is Callgrind simulation (P292 `:38-41` and `:320-324`, P284 `:715-721`).
- **The six G1 gaps on commit `16887217` itself:** decomposed nowhere; the latest decomposition
  (P292) is on `688d7884`, and P220 (referenced by P288 `:26-30`) predates the lever wave.

---

## 7. Source index (files actually verified in this tree)

`docs/perf/`: `P288_STANDING_VS_MIMALLOC_20261204.md`, `P292_G1_DECOMPOSITION.md`,
`P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md`, `P284_RP2_OWNER_PHASE_ATTRIBUTION.md`,
`P253_G1_LEAFPOOL_LINUX.md`, `P253_REFILL_SCAN_SKIP_NOGO.md`,
`P253_g1_leafpool_paired_46428072401_machine.txt`, `P259_CLASS_TILE_RECORDS.md`,
`P237_G1_LINUX_ATTRIBUTION.md`, `P217_ADAPTIVE_PROMOTION.md`, `P289_THP_ALWAYS_ATTRIBUTION.md`,
`P290_LARGE_NOHUGEPAGE_LEVER.md`, `J13_LARGE_BLOCK_THP.md`, `J4_MT_PAIRED_TABLE.md`,
`J5_WINDOWS_JUDGE_MAP.md`, `J6_LINUX_JUDGE_MAP.md`, `J9_POST_J8_JUDGE_MAP.md`,
`G1_MT1_HARNESS_SHIM.md`, `WG1_WINDOWS_MAP_AFTER_AO1.md`, `LM1_LOSS_MAP.md`,
`RP2_REMOTE_FREE_RECLAIM.md`, `BT1_PAIRED_BENCH_TABLE.md`,
`FINAL_COMPARATIVE_BENCH_20261115.md`; plus `README.md` (Performance section),
`docs/ALLOC_BENCH.md`, `CHANGELOG.md`, `docs/perf/OPEN_ITEMS.md`.

Verified absent from this tree (referenced elsewhere but not present as files): `P269*`, `P276*`
(P276 appears only as a prose reference at `docs/perf/OPEN_ITEMS.md:143`).
