# P627 — G1 standing with a random link order per round: design (preregistered before any data)

Task #564. Measurement only: no runtime code and no default changes.

## 1. Questions

1. Is current `production` within the owner's G1 goal against mimalloc when the interval includes code layout? Time: the upper bound of the paired 95% interval of sefer/mi is at most 1.10. Memory: a violation is median peak RSS ratio > 1.10 and delta > 64 MiB.
2. Does unconditional `carve-first` meet the same goal, and what does it change against `sefer`?

P626 answered question 1 with one link order per job. The same source linked in twelve orders then moved the `grow64` ratio on Xeon 6975P-C from 0.982 to 1.115 (`P626_G1_STANDING_CPU_CLASS_RESULTS.md` section 3), so its cells near 1.10 are not evidence.

Carve-first was rejected in P419 because peak RSS in `wild` grew from 121.1 to 193.7 MiB against sefer itself. The owner's memory gate is mimalloc (decision of 2026-12-19), which used 422.9 MiB there. P419 also used an instrumented build from before `compact-segment-prefix`.

## 2. Arms and builds

| arm | build | role |
|---|---|---|
| `sefer` | A: `production` | current default |
| `sefer_control` | A, same binary | host-noise anchor |
| `sefer_carve1` | B: `production carve-first`, `WJ_CARVE1_SHIPPING=1` | candidate |
| `mi` | A | comparator, mimalloc 0.1.52 |

Each build is linked twelve times with `--shuffle-sections=.text*=SEED`, seeds 1 to 12. Round r uses seed r for all arms. All 24 binaries must differ. `WJ_CARVE1_SHIPPING` lets the judge run `sefer_carve1` without the counters of `bench-internals`; a separate diagnostic build proves on the same host that carve-first serves blocks in all five small scenarios. No time is taken from that build.

Entry point: the `GlobalAlloc` methods called by `examples/g1_wild_judge`, not an installed `#[global_allocator]`.

## 3. Collection

Seven scenarios, 12 rounds, 8 launches per round: the arm list rotated by the round number, then mirrored. Each arm holds each position three times. 672 fresh processes per job, seed 1, scale 1. One job is one host and one CPU class.

## 4. Estimators and validity

- Time per scenario: per round the mean of the arm's two launches over the mean of mi's two; geometric mean of the 12 ratios with a two-sided 95% Student-t interval, df = 11. The rounds differ in link order, so the interval covers it.
- Memory: medians of the 24 launches per arm, the P608 dual rule.
- The record oracles of P626 apply: operation count, checksum, compact layout, complete grid. Each record must come from the build its arm belongs to.
- Anchor: the `sefer_control`/`sefer` geometric mean must lie in [0.94, 1.06]. Otherwise the time cell of that job and scenario is excluded for both candidates.

## 5. Verdicts and stopping

- Per CPU class, scenario, axis and candidate, from exactly the first three valid jobs in run-id order. P if all three pass, F if any does not. Later jobs are descriptive. Classes are never pooled. All jobs come from one source tree, lock file and rustc.
- Stop when 7763, 9V74, 9V45 and 6975P-C are covered (three valid jobs in every scenario), or after **40** dispatches. These four classes were 43 of the 49 jobs of P626. Other classes are evaluated when they reach three jobs.
- `sefer_carve1`/`sefer` time and RSS are reported per selected job. They carry no verdict.

## 6. Use of the result

- The `sefer` table replaces P626 as the G1 standing on time.
- `sefer_carve1` is offered to the owner only if it turns at least one F of `sefer` into P and turns no P into F, on time and memory. The RSS growth against `sefer` is shown next to it. Only the owner changes a default.
- If `grow64` is P for `sefer`, the conditional carve-first work (P621 S1/S2, P622 D0) has no G1 target left and is closed.

## 7. Files

`docs/perf/p627/p627_tools.py` (order, collect, reduce, pack, digest, selftest; reuses the P626 modules) and `.github/workflows/p627_slot.yml` (manual only, artifacts kept 30 days).
