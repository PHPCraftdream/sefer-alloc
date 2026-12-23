# P638 — confirming series of `production-fast` against mimalloc: design (preregistered before any data)

Task #581. Measurement only: no runtime code, feature or default changes.

## 1. Why and question

P627 answered NOT MET. Since then the shipped `production-fast` changed: no grouped links for a contiguous run, a one-line issue prefetch, bounded retention after the peak (`peak-retention`, `P637_PEAK_RETENTION_DESIGN.md`). The levers were chosen after seeing P631 data, so only a new series on the shipped code gives a verdict.

**Question (the only verdict):** does `production-fast` meet the G1 goal against mimalloc?

## 2. Arms and builds

| arm | build | judge arm | role |
|---|---|---|---|
| `prod` | A: `production` | `sefer_default` | reported |
| `prod_control` | A, same binary | `sefer_default` | host-noise anchor |
| `fast` | B: `production-fast` | `sefer_default` | candidate |
| `mi` | A | `mi` | comparator, mimalloc 0.1.52 |

`sefer_default` is `SeferAlloc::new(Keep)`, what a user gets. P627 used the judge arm `sefer`, which sets the pool knobs 4 and 32, so `prod` here is **not** the P627 configuration. The judge accepts the name `sefer_control` only for the `sefer` configuration, so the control is the same name launched twice; the launch record (grid position and binary label) tells the two apart.

Each build is linked twelve times with `--shuffle-sections=.text*=SEED`, seeds 1 to 12; round r uses seed r for all arms; all 24 timed binaries must differ. No timed build has `internals` or `bench-internals`. Entry point: the `GlobalAlloc` methods of a static `SeferAlloc` called by `examples/g1_wild_judge`, not an installed `#[global_allocator]`, the layer of P627.

## 3. Collection

Seven scenarios, 12 rounds, seed 1, scale 1. A round is eight blocks of four launches; each block holds every arm once, the blocks are cyclic shifts of one cycle (two full sets), so every arm holds every block position twice per round. The starting shift moves with the round number; even rounds run the cycle backwards. Eight launches per arm and round, 2688 fresh processes per job. One job is one host and one CPU class.

Expected job length, from the step times of P627 series run 51109962805 (2100 launches in 481 s, 36 links in 227 s, diagnostic build 38 s, whole job 13 min): 2688 launches about 10 min, 24 links about 2.5 min, the rest about 1.5 min; about 14 min, timeout 120 min. Artifacts are kept 30 days, so the series is downloaded and packed within 30 days of its first dispatch.

## 4. Estimators, cell rules, verdict

Those of P627, computed by the same code (`p638_tools.py` imports `p626_slot_tools.py`, `p626_cells.py` and `p627_tools.py`):

- Time per scenario: per round the mean of the arm's eight launches over the mean of mi's eight; geometric mean of the 12 ratios with a two-sided 95 % Student-t interval, df 11. A cell passes when the upper bound is at most 1.10.
- Memory: medians of the 96 launches per arm; a violation is ratio > 1.10 and delta > 64 MiB.
- Anchor: the `prod_control`/`prod` geometric mean must lie in [0.94, 1.06], else the time cell of that job and scenario is excluded.
- Per CPU class, scenario and axis: exactly the first three valid jobs in run-id order; P if all three pass, F if any does not. Classes are never pooled for the verdict.
- Stop classes EPYC 7763, 9V74, 9V45 and Xeon 6975P-C. Stop when each has three valid jobs in every scenario, or after 40 series dispatches. No verdict and no ratio is printed before that.
- **Verdict:** MET if every cell of the four stop classes (seven scenarios, time and memory) is P and no evaluated class has an F; NOT MET if any evaluated class has an F; otherwise NOT SHOWN. It is not softened.

**Stated openly:** P631 stage 2 puts `wild` on EPYC 9V74 close to the bound (the throwaway arm nearest to the shipped bundle had a point ratio above 1.10 on two of nine hosts, the upper bound on five). NOT MET is a likely outcome.

**After the series there is no new round of lever search.** If the verdict is NOT MET, the failing cells and the options go to the owner.

## 5. Reported without a verdict

1. Per class, `fast`/`mi`, `prod`/`mi` and `fast`/`prod` pooled over all valid jobs: geometric mean of the job ratios (jobs whose anchor passed for that scenario), t interval over jobs.
2. Share of slow launches (above 1.15 x the median of job, scenario and arm) of `fast` and `prod` in `phase` and `wild`, over all valid jobs, per class and together, with the P632 trigger (difference above 5 percentage points) printed as reached or not.
3. End RSS, peak RSS and process CPU time (user + kernel) of all four arms, because `peak-retention` delays the return of memory.

## 6. Which runs count and VOID

The rules of P627 sections 8.5 and 8.6, unchanged: only attempt 1 is evidence; a note starting with `trial` marks a tooling trial (never evidence, not counted); the series commit is the head commit of the series dispatch with the lowest run id, and a job from another commit, tree, lock file or rustc is VOID; every series run in `dispatches.tsv` counts toward 40; no run is cancelled, deleted or left out because of what it shows. All runs are dispatched from one tag that is not moved. If the series commit cannot produce a valid job, the series is restarted only by a dated amendment written while no valid job exists.

`dispatches.tsv` is the unedited output of `gh run list --workflow p638_slot.yml` (full command in the header of `p638_tools.py`), taken with `-R` on the repository the series is dispatched in. The workflow can be dispatched only once it is on that repository's default branch.

## 7. Activation evidence in every job

A job is VOID if any of these fails, or a record oracle fails (operation count, checksum, compact layout, complete grid, right binary in every launch).

| what | evidence |
|---|---|
| feature composition | `Cargo.toml` lines: `production-fast` holds `production`, `small-lane-batch`, `peak-retention`; the `production` line holds none of the candidate features |
| write prefetch compiled in B only | `objdump`: no `prefetchw` in any of the 12 A binaries, at least one in every B binary |
| it executes | binary `B1` under callgrind (`wild`, scale 0.02, no time taken): nonzero execution count |
| retention policy runs | a diagnostic build of B (`production-fast internals bench-internals`, no time taken) runs `grow64` and `wild` with `sefer_default`: record `p637` shows `on`, pool limit 256 segments, budget 768 MiB, no config conflict; in `grow64` a pool share above zero |
| retention acts in the timed binaries | `grow64`: median end RSS of `fast` at least 1.5 x that of `prod` |

Where the bounds come from:

- Limit 256 and budget 768 MiB are the constants of P637.
- Pool share above zero is expected in `grow64` only: it fills about 257 segments of 64-byte blocks, above the `production` ceiling of 64, and P637 allows segments above 64 only on a share. For `wild` the design note predicts no share at the end, so none is required; the values are recorded.
- 1.5 is set by the task, well below the expectation. P631 stage 2 measured `grow64` end RSS 208 MiB without retention (arm `p`, pool ceiling 32) and 1110 MiB with the unbounded throwaway lever. `sefer_default` has ceiling 64, so `prod` is inferred at about 340 MiB and `fast` at about 1100 MiB, a ratio near 3. This is an inference; the shipped code was not measured.
- This is the one VOID rule that reads a memory number (P627 had none). It reads end RSS, which no verdict uses; peak RSS and time are never read by a VOID rule.

## 8. Check of the rules on old data (not evidence)

`p638_replay.py`, run before freezing. P627 (24 jobs): the anchor rule excludes 0 of 168 job-scenario cells, no class needs more than three jobs, and the P638 reducer reproduces the 336 P627 job ratios exactly; slow-launch differences were +4.1 (`phase`) and +4.9 (`wild`) points, just under the trigger. P631 stage 2 (29 complete hosts): a same-binary pair leaves the anchor window in 0 of 203 cells; arm `qm` shows no memory violation and would have F cells (`wild` on 7763 and 9V74, `grow64` on 9V45) by the first three hosts of a class; `grow64` end RSS over `production` is 5.34 with retention and 1.00 without, so the 1.5 bound separates the two. The rules do not block themselves.

## 9. Limits

Single-threaded scenarios, Linux x86_64 hosted runners; not Windows, not an installed global allocator. 56 cells and no multiplicity correction.

## 10. Files

`docs/perf/p638/` (`p638_tools.py`: order, collect, prefetch-exec, reduce, pack, digest, selftest; `p638_selftest.py`; `p638_replay.py`) and `.github/workflows/p638_slot.yml` (manual only).
