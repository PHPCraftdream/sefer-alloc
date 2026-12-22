# P627 — G1 standing with a random link order per round: design (preregistered before any data)

Task #564. Measurement only: no runtime code and no default changes.

Sections 1 to 7 are the original text. The dated amendment in section 8 was written before any series data; sentences it replaces are marked **[superseded: 8.x]** and kept.

## 1. Questions

1. Is current `production` within the owner's G1 goal against mimalloc when the interval includes code layout? Time: the upper bound of the paired 95% interval of sefer/mi is at most 1.10. Memory: a violation is median peak RSS ratio > 1.10 and delta > 64 MiB. **[superseded: 8.1 — the G1 thresholds stand, the arm asked about changes]**
2. Does unconditional `carve-first` meet the same goal, and what does it change against `sefer`? **[superseded: 8.1]**

P626 answered question 1 with one link order per job. The same source linked in twelve orders then moved the `grow64` ratio on Xeon 6975P-C from 0.982 to 1.115 (`P626_G1_STANDING_CPU_CLASS_RESULTS.md` section 3), so its cells near 1.10 are not evidence.

Carve-first was rejected in P419 because peak RSS in `wild` grew from 121.1 to 193.7 MiB against sefer itself. The owner's memory gate is mimalloc (decision of 2026-12-19), which used 422.9 MiB there. P419 also used an instrumented build from before `compact-segment-prefix`.

## 2. Arms and builds

| arm | build | role |
|---|---|---|
| `sefer` | A: `production` | current default |
| `sefer_control` | A, same binary | host-noise anchor |
| `sefer_carve1` | B: `production carve-first`, `WJ_CARVE1_SHIPPING=1` | candidate |
| `mi` | A | comparator, mimalloc 0.1.52 |

**[superseded: 8.2 — the arm table above and the builds paragraph below]**

Each build is linked twelve times with `--shuffle-sections=.text*=SEED`, seeds 1 to 12. Round r uses seed r for all arms. All 24 binaries must differ. `WJ_CARVE1_SHIPPING` lets the judge run `sefer_carve1` without the counters of `bench-internals`; a separate diagnostic build proves on the same host that carve-first serves blocks in all five small scenarios. No time is taken from that build. **[superseded in part: 8.2 and 8.4 — the diagnostic build stays, on `production-fast carve-first`]**

Entry point: the `GlobalAlloc` methods called by `examples/g1_wild_judge`, not an installed `#[global_allocator]`.

## 3. Collection

Seven scenarios, 12 rounds, 8 launches per round: the arm list rotated by the round number, then mirrored. Each arm holds each position three times. 672 fresh processes per job, seed 1, scale 1. One job is one host and one CPU class. **[superseded: 8.3 — seed, scale and one job per host stand]**

## 4. Estimators and validity

- Time per scenario: per round the mean of the arm's two launches over the mean of mi's two; geometric mean of the 12 ratios with a two-sided 95% Student-t interval, df = 11. The rounds differ in link order, so the interval covers it. **[superseded in part: 8.3 — five launches, not two]**
- Memory: medians of the 24 launches per arm, the P608 dual rule. **[superseded in part: 8.3 — 60 launches per arm]**
- The record oracles of P626 apply: operation count, checksum, compact layout, complete grid. Each record must come from the build its arm belongs to.
- Anchor: the `sefer_control`/`sefer` geometric mean must lie in [0.94, 1.06]. Otherwise the time cell of that job and scenario is excluded for both candidates. **[superseded in part: 8.3 — for all three candidates]**

## 5. Verdicts and stopping

- Per CPU class, scenario, axis and candidate, from exactly the first three valid jobs in run-id order. P if all three pass, F if any does not. Later jobs are descriptive. Classes are never pooled. All jobs come from one source tree, lock file and rustc. **[extended: 8.5]**
- Stop when 7763, 9V74, 9V45 and 6975P-C are covered (three valid jobs in every scenario), or after **40** dispatches. These four classes were 43 of the 49 jobs of P626. Other classes are evaluated when they reach three jobs. **[extended: 8.5 and 8.6 — which dispatches count]**
- `sefer_carve1`/`sefer` time and RSS are reported per selected job. They carry no verdict. **[superseded: 8.7]**

## 6. Use of the result

- The `sefer` table replaces P626 as the G1 standing on time. **[stands for plain `production`; see 8.7]**
- `sefer_carve1` is offered to the owner only if it turns at least one F of `sefer` into P and turns no P into F, on time and memory. The RSS growth against `sefer` is shown next to it. Only the owner changes a default. **[superseded: 8.7]**
- If `grow64` is P for `sefer`, the conditional carve-first work (P621 S1/S2, P622 D0) has no G1 target left and is closed. **[superseded: 8.7]**

## 7. Files

`docs/perf/p627/p627_tools.py` (order, collect, reduce, pack, digest, selftest; reuses the P626 modules) and `.github/workflows/p627_slot.yml` (manual only, artifacts kept 30 days).

## 8. Amendment, 2026-12-22 (task #569; before any series data)

No series job exists. Run 50993948062 (EPYC 7763) was a tooling trial and never enters the series.

### 8.1 Why, and the questions

Owner decision of 2026-12-22: a speedup that costs memory does not go into `production`; it is switched on by one Cargo feature, `production-fast` = `production` + `small-lane-batch` (which implies `free-lane-own-bank`). The feature is added outside this task and must be in the series commit.

1. Does `production-fast` meet the G1 goal against mimalloc? (primary)
2. Where does plain `production` stand? (reported, same rules)
3. Should `carve-first` join `production-fast`?

The G1 thresholds are those of section 1.

### 8.2 Arms and builds

| arm | build | judge arm | role |
|---|---|---|---|
| `sefer` | A: `production` | `sefer` | plain default |
| `sefer_control` | A, same binary | `sefer_control` | host-noise anchor |
| `sefer_fast` | B: `production-fast` | `sefer` | primary candidate |
| `sefer_fast_carve1` | C: `production-fast carve-first`, `WJ_CARVE1_SHIPPING=1` | `sefer_carve1` | candidate |
| `mi` | A | `mi` | comparator, mimalloc 0.1.52 |

The old `sefer_carve1` arm on plain `production` is dropped: the question is now about `production-fast`. Each build is linked twelve times, seeds 1 to 12; round r uses seed r for all arms; all 36 binaries must differ. No timed build has `bench-internals`.

### 8.3 Arm order and estimators

A round is five blocks of five launches. Each block holds every arm once, and the five blocks are the five cyclic shifts of one cycle, so inside every round each arm holds each block position exactly once. The starting shift moves with the round number; even rounds run the cycle backwards, so an arm is not always followed by the same arm. 25 launches per round, 2100 per job.

Reason for this size. The job has 12 rounds and five arms. No order can give every arm every absolute position of a round equally often: each absolute position has 12 launches per scenario, and 12 is not divisible by 5. Balance is therefore per position inside a block of five, and it needs the number of launches per arm and round to be a multiple of five. Five is the smallest. Every arm also has the same mean launch index inside every round, so a linear drift within a round cancels in that round.

Time per scenario: per round the mean of the arm's five launches over the mean of mi's five; the rest of section 4 stands. Memory: medians of 60 launches per arm. The `sefer_control`/`sefer` anchor excludes the time cell of all three candidates.

`raw.jsonl` keeps only the fields the oracles and estimators read (`KEEP` in `p627_tools.py`), about 1.5 MB per job against the packer's limit of 2 MiB per file. Full records would be about 4.6 MB.

Job length, estimated from the step times of run 50993948062 (diagnostic build 46 s; 24 links in 169 s; 672 launches in 187 s; whole job 6 min 56 s): 2100 launches about 9.7 min, 36 links about 4.2 min, diagnostic build and setup about 1 min, the callgrind step of 8.4 not measured (assumed at most 3 min). About 16 to 18 min against a timeout of 120 min. Artifacts are kept 30 days, so the series is downloaded and packed within 30 days of its first dispatch.

### 8.4 Activation evidence and VOID

Evidence taken on the measured host in every job:

| what | evidence | binaries |
|---|---|---|
| `small-lane-batch` compiled into B and C, not into A | `objdump`: no `prefetchw` in any of the 12 A binaries, at least one in each B and C binary | all 36 timed binaries |
| its write prefetch executes | `B1` and `C1` under callgrind (`wild`, scale 0.02, no time taken): `prefetchw` instructions have nonzero execution counts | two timed binaries |
| carve-first serves blocks | the diagnostic build `production-fast carve-first internals bench-internals`, five small scenarios, counter above zero | diagnostic |
| each launch ran the right binary | the launch records build and link order; `binary_mode` is `feature_on` only for C | every launch |
| feature composition | the `production-fast` and `small-lane-batch` lines of `Cargo.toml`; the `production` line holds none of the candidate features | source |

A job is VOID if any of these fails, or if a record oracle fails (operation count, checksum, compact layout, complete grid). A VOID job counts as a dispatch and is listed with its reason.

Not proven per job: that the grouped free-list links are used. The 64-slot magazine and the compact bank are compile-time choices with no run-time switch.

### 8.5 Which runs count

1. A job is identified by run id and attempt. **Only attempt 1 is evidence.** The workflow stops a re-run in its first step, and a packed later attempt is VOID. To get more data, dispatch a new run.
2. A dispatch whose note starts with `trial` is a tooling trial. The note is in the run title and is fixed at dispatch. A trial is never evidence and does not count toward 40. Run 50993948062 is a trial.
3. The **series commit** is the head commit of the series dispatch with the lowest run id. A job from any other commit is VOID, and so is a job whose tree, lock file or rustc differ from the first valid job. Dispatch every run from one tag that is not moved.
4. The results directory holds `dispatches.tsv`, the unedited output of `gh run list` (command in the header of `p627_tools.py`). Every series run in it counts toward 40, with or without data; only the first 40 by run id can be selected. The digest refuses a packed run that the list lacks and a run that is not completed. Every completed run that uploaded raw records is packed.
5. No run is cancelled, deleted or left out because of what it shows. A run is VOID only for the reasons of 8.4 and of this section, none of which reads a time or an RSS. Selection stays the first three valid jobs in run-id order.
6. If the series commit cannot produce a valid job, the series is restarted only by a new dated amendment, written while no valid job exists.

### 8.6 Stop rule

Unchanged: stop when 7763, 9V74, 9V45 and 6975P-C each have three valid jobs in every scenario, or after 40 series dispatches. The digest prints no answer of 8.7 before that.

### 8.7 Answers, frozen

- **`production-fast` against mimalloc (primary):** MET if every `sefer_fast` cell of the four stop classes (seven scenarios, time and memory) is P and no evaluated class has an F; NOT MET if any evaluated class has an F; otherwise NOT SHOWN.
- **Plain `production`:** the same rule, reported only. Its table is the G1 standing of `production` on time.
- **`carve-first` joins `production-fast`** only if all of: the four stop classes are covered; at least one cell is F for `sefer_fast` and P for `sefer_fast_carve1`; no cell is P for `sefer_fast` and not P for `sefer_fast_carve1`. Time and memory cells both count, over every evaluated class. The result is a recommendation: only the owner changes a feature. `carve-first` is also switched on at run time, so adding it to the feature does not by itself turn it on.
- **Conditional carve-first work (P621 S1/S2, P622 D0):** closed if the `grow64` time cell of `sefer_fast` is P on all four stop classes. Time only, because carve-first costs memory and cannot repair a memory cell.
- Reported with no verdict: `sefer_fast`/`sefer` and `sefer_fast_carve1`/`sefer_fast`, time and peak RSS, per selected job.

### 8.8 Limits

- Single-threaded scenarios only. Multi-threaded loads are not covered, including the memory of the larger thread cache of `small-lane-batch` with many threads.
- Linux x86_64 hosted runners only. Windows is not covered.
- Entry point as in section 2: the `GlobalAlloc` methods called by the judge, not an installed `#[global_allocator]`.
- 56 cells per candidate on the stop classes and no multiplicity correction: a single F-to-P cell can be chance.

### 8.9 Files

As in section 7; the selftest moved to `docs/perf/p627/p627_selftest.py` and still runs as `p627_tools.py --selftest`. The P626 reducer now takes the number of launches per round from the grid (still two for P626).
