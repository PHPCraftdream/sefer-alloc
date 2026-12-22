# P632: the rare slow mode of `production-fast` (measurement-only)

Task #580. `bench`: no runtime code, default or feature of the shipped crates changed. No speedup is claimed for shipped code and nothing here is a G1 verdict. Written by `docs/perf/p632/p632_report.py`; data and commands in `docs/perf/p632/README.md`, all counts in `docs/perf/P632_PRODUCTION_FAST_SLOW_MODE_RESULTS_summary.csv`.

## 1. What was looked for

- In P627 and P630 some launches of `production-fast` in scenario `phase` were much slower than the rest, with the same work.
- Entry point: the `GlobalAlloc` methods of a static `SeferAlloc` called by `examples/g1_wild_judge`, not an installed `#[global_allocator]`; single thread, scenario `phase` only, GitHub-hosted Linux x86_64, rustc 1.100.1 (20ddd0171 2026-11-25); base: main `c4ef09314`.

## 2. Stage 1: the mode was not reproduced

Run 51146091392 (fork `<fork>`), commit `1d1c27f96`, tag `archive/p632-slow-mode-stage1`, 10 jobs. **Every build had a probe compiled into the judge** (it recorded addresses and could pad the heap), and a python parent started the launches. Part A, address randomisation on:

| CPU class | `production-fast` slow / launches | `production` slow / launches | confirmed stack offsets | verdict |
|---|---|---|---|---|
| EPYC 7763 | 2/420 (0.5 %) | 3/280 (1.1 %) | 0 | NOT REPRODUCED |
| Xeon 8370C | 1/210 (0.5 %) | 0/140 (0.0 %) | 0 | NOT REPRODUCED |
| Xeon 8573C | 0/630 (0.0 %) | 1/420 (0.2 %) | 0 | NOT REPRODUCED |
| EPYC 9V45 | 13/420 (3.1 %) | 12/280 (4.3 %) | 1 | INCONCLUSIVE |
| EPYC 9V74 | 3/420 (0.7 %) | 2/280 (0.7 %) | 0 | NOT REPRODUCED |

- On four of the five CPU classes the answer is NOT REPRODUCED. On EPYC 9V45 it is INCONCLUSIVE: `production-fast` had slow launches, but `production` had a larger share, so the mode of `production-fast` was not shown there either.
- With no reproduced class, no knockout of stage 1 has a verdict for the mechanism.

## 3. Stage 2: unmodified binaries reproduce it

Run 51163041887 (fork `<fork>`), commit `cc277c046`, tag `archive/p632-slow-mode-stage2`, 10 jobs, 12 link orders per build. `f` = `production-fast`, `fs` = `f` with lever `s` of P631 (no grouped links for a contiguous flush run), `p` = `production`. A launch is slow above 1.15 x the median of its job, part, condition and build. Baseline: launched as P631 launched (`env -i` with `PATH` and `HOME`).

| CPU class | `f` | `fs` | `p` | `f` - `p`, points | rule on `fs` |
|---|---|---|---|---|---|
| Xeon 6975P-C | 13/240 (5.4 %) | 3/240 (1.2 %) | 0/240 (0.0 %) | 5.4 | reduces the mode; removal is not shown |
| EPYC 7763 | 30/480 (6.2 %) | 4/480 (0.8 %) | 3/480 (0.6 %) | 5.6 | REMOVES the mode |
| Xeon 8573C | 42/720 (5.8 %) | 6/720 (0.8 %) | 1/720 (0.1 %) | 5.7 | REMOVES the mode |
| EPYC 9V45 | 11/240 (4.6 %) | 2/240 (0.8 %) | 1/240 (0.4 %) | 4.2 | reduces the mode; removal is not shown |
| EPYC 9V74 | 44/720 (6.1 %) | 9/720 (1.2 %) | 8/720 (1.1 %) | 5.0 | REMOVES the mode |
| all five | 140/2400 (5.8 %) | 24/2400 (1.0 %) | 13/2400 (0.5 %) | 5.3 | REMOVES the mode |

**Reproduced on all five CPU classes** (class by class, jobs pooled). Of 10 single jobs 1 is INCONCLUSIVE (on EPYC 9V74); a single job is only indicative.

How slow a slow launch is (median ns per operation of all launches; median of the slow ones over it):

| CPU class | `f` ns | slow | `fs` ns | slow | `p` ns | slow |
|---|---|---|---|---|---|---|
| Xeon 6975P-C | 11.89 | 1.41 | 11.94 | 1.19 | 12.19 | - |
| EPYC 7763 | 17.76 | 1.18 | 17.69 | 1.25 | 18.85 | 1.20 |
| Xeon 8573C | 15.74 | 1.37 | 15.79 | 1.17 | 16.01 | 1.68 |
| EPYC 9V45 | 11.04 | 1.29 | 10.99 | 1.21 | 11.45 | 1.15 |
| EPYC 9V74 | 15.44 | 1.24 | 15.39 | 1.33 | 16.39 | 1.17 |

## 4. One factor at a time

Pooled over the five classes. The rules: a factor switches the mode off if its arm is far below `f` and no higher than `production`; it has no effect at two thirds of `f` or more. A class with few launches often only reaches "partial or unclear".

| Factor | slow / launches | pool | by class |
|---|---|---|---|
| environment block of stage 1 | 73/1200 (6.1 %) | no effect | 6975P-C no effect; 7763 no effect; 8573C no effect; 9V45 no effect; 9V74 no effect |
| python launcher | 67/1200 (5.6 %) | no effect | 6975P-C no effect; 7763 no effect; 8573C no effect; 9V45 no effect; 9V74 no effect |
| probe code in the judge | 4/1200 (0.3 %) | SWITCHES THE MODE OFF | 6975P-C partial or unclear; 7763 partial or unclear; 8573C switches the mode off; 9V45 partial or unclear; 9V74 switches the mode off |
| probe code, probe environment | 9/1200 (0.8 %) | SWITCHES THE MODE OFF | 6975P-C partial or unclear; 7763 partial or unclear; 8573C switches the mode off; 9V45 partial or unclear; 9V74 switches the mode off |
| the whole stage 1 set-up | 11/1200 (0.9 %) | SWITCHES THE MODE OFF | 6975P-C partial or unclear; 7763 partial or unclear; 8573C switches the mode off; 9V45 partial or unclear; 9V74 switches the mode off |
| no other load before (part A0) | 79/1500 (5.3 %) | no effect | 6975P-C no effect; 7763 no effect; 8573C no effect; 9V45 partial or unclear; 9V74 no effect |

- The environment block, the python launcher and the absence of earlier load have **no effect**.
- **Probe code compiled into the judge switches the mode off**, with or without its variables. This explains why stage 1 did not see it.
- **No stack offset is slow repeatedly**: part B (256 offsets without randomisation, `f` and `fs`) confirmed no offset in any job, so the knockout part did not run.

## 5. `fs`

`fs` had 24/2400 (1.0 %) slow launches against 13/2400 (0.5 %) of `production` and 140/2400 (5.8 %) of `f`, pooled: a difference to `production` of 0.5 percentage points (shares of launches). By the frozen rule the pool answer is that `fs` removes the mode; on EPYC 9V45 and Xeon 6975P-C alone the rule only answers that it reduces it. In words: `fs` brings the share down to about the level of `production`.

## 6. What is established and what is not

- Established: the mode exists in unmodified `production-fast` binaries on five CPU classes, and depends on what is compiled into the binary.
- **The mechanism is not established.** Inference, not proof: it depends on code or data placement. **It can come back with any edit**, with `fs` in place as well.
- **Trigger to reopen:** in the next series the share of slow launches of `production-fast` exceeds that of `production` by more than 5 percentage points.
- **The data of this report already meets that number**: 140/2400 (5.8 %) of `f` against 13/2400 (0.5 %) of `production` is 5.3 percentage points (slow as defined above). The trigger therefore means "the mode is still there at the level measured here", not a rise above it.

## 7. Not covered

Other scenarios, multi-threaded loads, Windows, macOS, ARM, hosts other than GitHub-hosted runners, hardware counters.
