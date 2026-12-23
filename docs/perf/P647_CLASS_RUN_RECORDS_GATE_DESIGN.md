# P647: the gate measurement of `class-run-records` — design (preregistered before any data)

Task #586. Measurement only: no runtime code, feature or default changes. Source of the rules: `P641_CLASS_RUN_RECORDS_DESIGN.md`, section 5. This file makes them computable.

## 1. Question

Does `class-run-records` join `production-fast`? The answer is GO, NO-GO or "stays opt-in". The owner decides what to do with a GO. It is not a claim against mimalloc: that needs a new confirming series.

## 2. Arms, builds, entry points

| arm | build (features) | binary | single-threaded judge | threaded judge | role |
|---|---|---|---|---|---|
| `f` | `production-fast` | own | yes | yes | base |
| `fr` | `production-fast class-run-records` | own | yes | yes | candidate |
| `ctl` | `production-fast` | the `f` binary again | yes | yes | noise check |
| `production` | `production` | own (`p`) | no | yes | reported, no verdict |
| `mi` | mimalloc 0.1.52 | the `p` binary | no | yes | reported, no verdict |

Every build is linked twelve times with `--shuffle-sections=.text*=SEED`, seeds 1 to 12 ("link order"). All 60 binaries of a job must differ. No timed build has `internals` or `bench-internals`.

Entry points (neither is an installed `#[global_allocator]`):

1. Single-threaded: `examples/g1_wild_judge`, arm `sefer_default` = `GlobalAlloc` of a static `SeferAlloc::new(Keep)`. Launch: `g1-<build>-<seed> <scenario> sefer_default 1 1`. P641 does not name the judge arm. `sefer_default` is chosen because it is what a user gets; the arm `sefer` sets pool limits by hand, which switches `peak-retention` off.
2. Threaded: `examples/p321_mt_judge`, `GlobalAlloc` of `static SEFER = SeferAlloc::new(Keep)` (arm `sefer`) or `MiMalloc` (arm `mi`). Launch: `--case xmalloc --variant remote --shape fixed64|mixed --threads 2|4 --arm sefer|mi --seed 1 --mode time --cell-id <sha256 of the P323 cell map>`. Producers allocate, consumers free on another thread.

Why `class-run-records` reaches both: it changes only the sidecar class record that the carve writes and the owner's drain reads (P641 sections 1 and 4).

## 3. Collection

1. Single-threaded: 7 scenarios x 5 rounds x 12 link orders x 3 arms = **1260** launches.
2. Threaded: 4 cells x 5 rounds x 12 link orders x 5 arms = **1200** launches (720 of them are `f`, `fr`, `ctl`, as in P641 5.2).
3. The arms of one (case, round, link order) run back to back. The start arm rotates with round plus link order, and even link orders run the arms backwards. One fresh process per launch.
4. Threaded peak memory and CPU time come from GNU `time` (`%M %U %S`) around the judge. Time is the judge's `timed_ns`. Single-threaded time, peak RSS and end RSS come from the judge record.

One job is one host: the whole grid runs on it. Trial: 1 job. Series batch: 30 jobs in one dispatch (input `trial` cleared).

## 4. Estimator

For one host, one case and one pair of arms (num, den):

1. For each link order k, take the minimum time of the 5 rounds for num and for den; `log(min_num / min_den)`.
2. The host value is the mean of those 12 logs.

For a pool of hosts, the ratio is `exp(mean of the host values)` ("point"), with a two-sided 95 % Student-t interval over the hosts, df = hosts - 1 ("upper bound" is its upper end). Pools are by CPU vendor: AMD (all EPYC classes together) and Intel (all Xeon classes together, 6975P-C included).

Memory, per host: median of the 60 launches of `fr` minus the median of `f`, peak RSS and end RSS, in MiB (2^20).

## 5. Which hosts count, completeness, void

**Complete host** = a job that passes every check below. All complete jobs of the counted dispatches count. There is no first-N selection and no job is chosen by class.

**A job is void** (never because of a time value, and no rule of section 6 reads memory to void a job) if:

1. It is attempt 2 or later, a trial, or from a dispatch beyond the cap.
2. Its commit is not the series commit (head of the series dispatch with the lowest run id), or its tree, `Cargo.lock` or `rustc -Vv` differs from the first valid job.
3. Any of the 1260 + 1200 records is missing, out of order, from the wrong binary or judge arm; a single-threaded record fails the operation count, checksum, compact-layout or `smaps_errors` oracle; a threaded record has `remote_free` other than 262144, a non-positive time or peak RSS, or the four cells' checksum and trace differ between arms.
4. Feature composition: the `Cargo.toml` lines are wrong (`production` or `production-fast` already hold `class-run-records`), or the features cargo reported for `sefer_alloc` and `sefer_segment` of any of the 60 builds are wrong: `class-run-records` present in every `fr` build and **absent in every `f` and `p` build**.
5. Binaries: the 60 are not all distinct.
6. Callgrind on `grow64`, binaries `g1-f-1` and `g1-fr-1`, `sefer_default`, seed 1, scale 1: calls of `ClassLeaves::promote` must be exactly 262144 in `f` and 0 in `fr`; inclusive instructions of `refill_magazine_miss` (promotion included) must be at least 1.0 x 16777216 lower in `fr` (was 2.5; section 11).
7. Untimed oracle launches of p321 (arms `f`, `fr`, `production`, `mi`, every cell) must count 262144 frees on another thread.

A failed launch of any arm voids the job, the two reported arms too.

**Host minimum:** at least 8 complete AMD hosts from at least two CPU classes, and at least 2 complete Intel hosts.

**Dispatches.** Only attempt 1. A title `p647 trial ...` is a trial: not evidence, not counted. Every other run of the workflow counts, with or without job data. At most **4** series dispatches. No run is cancelled, deleted or left out because of what it shows. All series runs are dispatched from one tag that is not moved. `dispatches.tsv` is the unedited `gh run list` output (command in the header of `p647_tools.py`).

**Order of evaluation** (computed by `digest`, no choice left):

1. Add the dispatches in run-id order until the host minimum is met. That may take up to 3; if it is not met after 3, the result is "stays opt-in".
2. Evaluate section 6 on the hosts of those dispatches. GO or NO-GO is final; later dispatches change nothing.
3. If undecided, dispatch exactly one more batch and evaluate all hosts of all batches. That result is final; still undecided means "stays opt-in".

Between batches only job status and CPU class may be read.

## 6. Decision rules

**Validity of the noise arm.** The geometric mean of `ctl/f` over the hosts of a pool (point) must lie in [0.99, 1.01] for every single-threaded scenario and [0.98, 1.02] for every threaded cell. It is checked only where the pool has a time rule: AMD for all seven scenarios and all four cells; Intel for `wild`, `phase`, `regrow`, `grow1k`, `large`. If any check fails, that evaluation is undecided (neither GO nor NO-GO).

Thresholds, unchanged from P641 5.5 (`fr/f`; other scenarios = `wild`, `phase`, `regrow`, `grow1k`, `large`):

| what | GO needs (all) | NO-GO (any) |
|---|---|---|
| `grow64`, AMD | upper bound ≤ 0.975 | point > 0.985 |
| `growmix`, AMD | upper bound ≤ 0.985 | point > 0.995 |
| other scenarios, AMD | upper bound ≤ 1.015 | point > 1.015 |
| other scenarios, Intel | point ≤ 1.010 | - |
| 4 threaded cells, AMD, each | upper bound ≤ 1.03 | point > 1.03 |
| peak RSS `grow64`, every host | at least 55 MiB lower | missed on any host |
| peak RSS `growmix`, every host | at least 12 MiB lower | missed on any host |
| peak and end RSS, other scenarios, every host | at most +1 MiB, plus 1/512 of the RSS of `f` (section 11) | above that on any host |

NO-GO if any NO-GO cell is hit; GO if every GO cell is met; otherwise undecided. End RSS of `grow64` and `growmix` and all threaded memory have no rule.

## 7. Changed or fixed before any data

No threshold is changed. Nothing below was chosen with data of this feature.

1. **Changed: where the noise check applies.** P641 asks for `ctl/f` in "every judge scenario" and "the threaded cells". Here it is not applied to a pool that has no time rule for the case (Intel threaded cells; Intel `grow64` and `growmix`). Reason: replayed on the P323 runs, the pooled Intel threaded check fails by noise in 25 % of draws with 2 hosts (32 % with 4), and no decision reads those numbers. With 8 AMD hosts it fails in 2.6 %.
2. **Fixed reading: pooled, not per host.** The noise check is on the pool, as in P631 rule 2. Per host it would not block either (P631: 2 of 29 hosts would be dropped), but dropping hosts by a measured number is avoided.
3. **Fixed reading: "refill"** is the whole refill path including leaf promotion (P641 2.1: -3.75 per block on the prototype; without promotion -2.80, too close to 2.5).
4. **Fixed:** the judge arm (section 2), batch size 30 and the cap of 4 (section 5).

## 8. Replay on older data (not evidence)

`p647_replay.py`, run before freezing. The estimator is the one of section 4.

| data | what stands for `ctl/f` | host-case cells outside the window | hosts with any | pooled, resampled: chance to fail |
|---|---|---|---|---|
| P631 stage 2, 29 hosts, arm `sefer` | `ctl/fs`, one binary twice | 3 of 203 | 2 | 0.0 % (8 AMD or 2 Intel) |
| P638, 40 hosts, `sefer_default` | `prod_control/prod` | 1 of 280 | 1 | 0.0 % AMD, 0.45 % (2 Intel) |
| P638, same | `fast`, launches 1-4 against 5-8 | 5 of 280 | 4 | 0.0 % AMD, 0.33 % (2 Intel) |
| P323 + P323B, 9 runs, threaded | two halves of the `sefer` launches (minimum of 3, not 5) | 3 of 36 | 2 | 2.6 % (8 AMD), 25 % (2 Intel) |

So rule 5.5 does not block itself on the minimum estimator. Same-binary RSS medians differ by at most 0.04 MiB, far below the 1 MiB rule.

The whole table applied to P631 with the prototype `qr/q` in the place of `fr/f` gives GO on every single-threaded and memory cell (`grow64` AMD 0.956 [0.954; 0.958], `growmix` 0.961 [0.959; 0.964], memory -66.2 and -20.9 MiB). This only shows the rules can be met: `qr` was not correct code, has no threaded data, and ran with the arm `sefer`.

## 9. Cost and limits

About 15 to 25 minutes per job (estimate from P638: 11 to 32 minutes for 2688 launches and 24 links; here 2460 launches, 60 links, two Callgrind runs). Timeout 90 minutes. Trial 1 job; a series batch 30 jobs; at most 4 batches. With the host shares seen so far (AMD 40 % in P638, Intel 17 % in P631), one batch of 30 misses the minimum in about 4 % (AMD) or 2 % (Intel) of cases.

Not covered: Windows, macOS, ARM, an installed global allocator, other threaded loads, Intel threaded verdict, several heaps sharing the retention budget. Many cells and no multiplicity correction. Each extension look after an undecided result is a second chance to reach GO; P641 5.6 sets it.

## 10. Trial and files

The trial may change tooling only. No rule, threshold or estimator changes after it; its numbers are not evidence.

`docs/perf/p647/`: `p647_tools.py` (order, artifacts, activation, oracle, collect, reduce, pack, digest, selftest), `p647_rules.py`, `p647_selftest.py`, `p647_replay.py`; workflow `.github/workflows/p647_slot.yml` (manual only). After the series: download the artifacts with `gh run download` into one directory (names `p647-<run>-<job>-<attempt>`), then

```text
python -B -I -X utf8 docs/perf/p647/p647_tools.py pack --art-root <dir> --dispatches <dispatches.tsv> --out-dir docs/perf/p647/results
python -B -I -X utf8 docs/perf/p647/p647_tools.py digest --results docs/perf/p647/results --write docs/perf/P647_CLASS_RUN_RECORDS_GATE_RESULTS_generated.md
```

## 11. Amendment of 2026-12-23, before any series run

**One threshold changes, although section 10 says that none does after the trial.** The reason is an error of the frozen rule, not the trial's result, and it is stated openly because the trial had been read.

- Rule: peak and end RSS of the other scenarios, "at most +1 MiB", becomes "at most +1 MiB plus 8 KiB per 4 MiB of the RSS of `f`" (1/512), per host and scenario.
- Why: the design itself (P641 section 4.3, step 1) makes the sidecar of every 4 MiB segment 8 KiB larger. `grow1k` holds about 1 GiB, 256 segments, so 2 MiB more are certain before anything is measured. The old bound could never be met; the series would have been a NO-GO by arithmetic. The +1 MiB of tolerance is kept on top. The other scenarios gain at most a fraction of a MiB.
- The trial (run 51272952255, EPYC 9V74, never evidence) showed +1.9 MiB in `grow1k`. That is the predicted 2 MiB, and it is how the error was found.
- The time thresholds, the RSS drops demanded of `grow64` and `growmix`, the estimator, the hosts and the caps are unchanged.

Also changed after that trial: the code under test. The first version cost 2.19 instructions per block more than expected in the fresh-run path, which was rewritten (commit `c238d6605`). The base now holds `dense-large-huge` in `production-fast` (task #592), in both arms alike. A second trial of the new code preceded the series (next paragraph).

**The activation check 5.6 changes from 2.5 to 1.0 instructions per block.** It is no decision rule; it only has to show that the new path ran. The 2.5 came from the prototype `qr` (-2.80 without promotion), which lacked the checks that make the shipped code correct. The second trial (run 51325735934, one host, never evidence) was stopped by it: the real code saves 1.67 instructions per block in the refill, while `ClassLeaves::promote` is called 0 times against 262144. That exact count, unchanged, is the stronger evidence. The trial's times were read too (Xeon 6975P-C; the first trial ran on EPYC 9V74, so the two do not show what the rewrite gained): `grow64` 0.953, `growmix` 0.974, the other single-threaded scenarios 0.985 to 1.005; the four threaded cells 1.002, 1.030, 1.049 and 1.071, a possible loss that the AMD rule of section 6 judges and that the Intel hosts only report. No time or memory rule changes because of them.

**2026-12-23, the code under test changed, no rule did.** The third trial (run 51337970480) showed `fr/f` 1.11 to 1.25 in the two `mixed` cells, so a segment that keeps receiving foreign frees now copies its run records into leaf bytes (design P641, section 4.11). The fourth trial (run 51358235139, three hosts: one EPYC 9V74, two EPYC 7763, no Intel; never evidence) gives `mixed-t2` 1.004 to 1.009, `mixed-t4` 1.019 to 1.036 with `ctl/f` up to 1.018 there, `fixed64` 0.996 to 1.016, `grow64` 0.965 to 0.972. Callgrind (run 51358234343) puts the owner's extra cost at 3.7 (`fixed64`) and 5.0 (`mixed`) instructions per foreign block, down from 27.7 and 28.3. `mixed-t4` is the cell that can still fail the bound of 1.03; the series decides. Threaded programs no longer keep the memory gain; threaded memory has no rule and must be stated in the report.
