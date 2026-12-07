# P322 — over 16 seeds, Sefer loses to mimalloc in 17 of 22 G1 cells, in all 11 at scale 1; the seed is not the cause, the heap size is

`bench` — measurement only. This report changes no code, no default and no feature. Until now every standing comparison against mimalloc used seed 1 and one scale (P288, P292), and P292 found that the `wild` gap changes sign with the scale at the same seed. This report measures the G1 scenarios `wild`, `phase`, `growmix`, `regrow` and `grow64` over **16 odd seeds** (`1, 3, …, 31`; the judge maps a seed `s` to `s | 1`, so these are 16 distinct states) at scales 0.25 and 1 for the arms `sefer` (`production`), `mi` and `sys` (the system allocator), six paired repetitions per seed in six permutations of the three arms (each arm twice in every launch position of a cell), seven CI runs on four host models, system THP `madvise` (read, never changed). The loss rule was fixed before any data (`docs/research/321_standard_benchmark_coverage.md` section 7): a cell is a **LOSS** iff the point of the ensemble (geometric mean over the 16 seed ratios) is above 1.03 and the lower 95% bound (seed-cluster bootstrap, 10 000 resamples, seed 321) is above 1. The decision about any change stays with the owner.

## 0. Verdict

1. **17 of the 22 ensembles are losses, and all 11 at scale 1** (section 2, board and count). At scale 0.25, 6 of 11 are losses.
2. **The seed is not the cause.** In every one of the 17 losses all 16 seeds are above 1.03 (the smallest per-seed ratio in a loss is 1.033); the spread across seeds is small against the gap.
3. **The size of the heap is.** `wild` flips with the scale on every host measured: at scale 1 it is 1.466 [1.449; 1.482] and 1.463 [1.442; 1.484] on the AMD EPYC 9V74 and 1.078 [1.065; 1.090] on the Intel Xeon 6975P-C, at scale 0.25 it is 0.944 [0.907; 0.979] and 0.973 [0.944; 1.000] and 0.606 [0.589; 0.623]: Sefer is faster than mimalloc there (the second AMD 9V74 run is at the edge, its upper bound is 1.000). `regrow` and `phase` move less and depend on the host (`regrow` at 0.25: 0.989 [0.970; 1.007] on the EPYC 7763, 1.149 [1.134; 1.164] on the EPYC 9V45; `phase` at 0.25: 1.024 [1.007; 1.042] on the 9V45 but 1.091 [1.083; 1.100] on the 9V74); `grow64` and `growmix` lose at both scales.
4. **Sizes of the largest losses at scale 1:** `wild` 1.466 and 1.463 (AMD 9V74), `growmix` 1.178 [1.166; 1.191] (9V74) and 1.270 [1.247; 1.288] (9V45), `regrow` 1.283 [1.270; 1.302] (9V45) and 1.098 [1.088; 1.107] (7763), `grow64` 1.225 [1.208; 1.241] and 1.188 [1.162; 1.215], `phase` 1.178 [1.165; 1.194] and 1.132 [1.121; 1.145].
5. **Against the system allocator both are far ahead:** `sefer` / `sys` is at most 0.828 in every cell (0.256 to 0.828), `mi` / `sys` is between 0.217 and 1.311 (on the Intel host mimalloc is slower than the system allocator in `wild` at scale 0.25, 1.311), so the losses are against the best of the field, not a weakness against a plain allocator.
6. **Host coverage is thin for four of the five scenarios.** The non-`wild` runs were dispatched twice each and the pool gave AMD hosts every time (9V74, 9V45, 9V45, 7763); an Intel host was measured only for `wild`. A claim about Intel for `phase`, `growmix`, `regrow` and `grow64` needs further dispatches.
7. **What follows.** Every loss goes to the profiling packet of #320 with its `loss_id` in `run*/losses.jsonl` (raw pair identifiers, absolute gap, interval, binary hash); the scale dependence of `wild` (P292 point 4) says to profile the scale-1 heap, not a substitute. **Limits:** scales 0.25 and 1 only; hosted virtual machines; process-wide time per operation of the judge (no tails, no resident-set axis here); one binary for all arms; the system allocator is the host's glibc.

## 1. What was measured

Measurement branch `p322-measure-20261207` (workflow slot `g1-leafpool-paired.yml`, manual dispatch with the input `scenarios`; head `4a4d9580d55d2bcbf92647d6eee470e42f1c1e55`; the slot as it ran is `docs/perf/p322/measurement_branch.patch`). Runs: `47730748428`, `47730754503`, `47730759767` (`wild`), `47731416222` and `47731429251` (`phase`, `growmix`), `47731423469` and `47731435383` (`regrow`, `grow64`). One release build of `g1_wild_judge` per run (`--features production`, one hash per run in `data/binary.sha256`), a preflight launch before the sweep, then per cell (scenario, scale, seed) six repetitions, one process per arm, strictly sequential.

1. **Statistic.** Per seed the six paired logs of the per-operation time ratio, mean, Student-t interval (5 degrees of freedom); the ensemble is the geometric mean over the 16 seeds with a bootstrap over seeds (repetitions are resampled within the chosen seed). Absolute gaps and raw pair identifiers are in `losses.jsonl`.
2. **Oracles.** The reducer rejects a wrong record count, an unbalanced arm order, more than one binary hash, a judge checksum that differs across the three arms of a (scenario, scale, seed), a THP mode other than `madvise`, a seed collision and a non-finite ratio; its self-test plants each of these and the decision controls (all ratios 1; a planted slowdown of 1.10; one bad seed; an interval containing 1).
3. **A defect found by these runs, fixed here.** The median seed (the seed whose ratio is nearest to the median) was chosen with `min` over exact distances, but two seeds are exactly equidistant from the median of 16, so the choice depended on the last bit of `math.exp` of the platform: the CI outputs of run 7 named seed 3 where the same raw records on another platform named seed 19, and `--check` could pass or fail by luck. The tie is now broken by the rounded distance and then by the lower seed. The committed per-run outputs are regenerated from the committed raw records with the fixed reducer (`--check` byte-identical); the unmodified CI outputs are kept as `data/ci_*`. Ratios, intervals and loss flags do not change; only the `median_seed` column and the lines of a median-nearest seed in `losses.jsonl` can differ.
4. **Entry point under test:** direct `GlobalAlloc` calls on static allocator objects (no `#[global_allocator]`), as in P288, P292 and P311 to P318.

## 2. Tables

The cross-run tables follow (`docs/perf/p322/p322_summary_all.md`, byte-identical to the output of `p322_summary.mjs`; CSV `p322_summary_all.csv`; per-run reports, CSV and losses in `run1/` to `run7/`, raw records under `data/`).

All figures are derived by `p322_summary.mjs` from the committed per-run records; ratios are Sefer / mimalloc time per operation, ensembles are geometric means over 16 odd seeds (six paired repetitions per seed) with a seed-cluster bootstrap 95% interval; a cell is a LOSS iff the point is above 1.03 and the lower bound above 1.

Loss board, `sefer` / `mi`:

| scenario | scale | host | run | ensemble [95%] | seeds min / median / max | seeds above 1.03 | result |
|---|---|---|---|---:|---|---:|---|
| grow64 | 1.0 | AMD EPYC 7763 64-Core Processor | run7 | 1.188 [1.162; 1.215] | 1.134 / 1.184 / 1.279 | 16 of 16 | LOSS |
| grow64 | 1.0 | AMD EPYC 9V45 96-Core Processor | run5 | 1.225 [1.208; 1.241] | 1.161 / 1.231 / 1.278 | 16 of 16 | LOSS |
| grow64 | 0.25 | AMD EPYC 7763 64-Core Processor | run7 | 1.158 [1.137; 1.180] | 1.109 / 1.159 / 1.200 | 16 of 16 | LOSS |
| grow64 | 0.25 | AMD EPYC 9V45 96-Core Processor | run5 | 1.198 [1.164; 1.227] | 1.077 / 1.210 / 1.276 | 16 of 16 | LOSS |
| growmix | 1.0 | AMD EPYC 9V45 96-Core Processor | run6 | 1.270 [1.247; 1.288] | 1.170 / 1.274 / 1.326 | 16 of 16 | LOSS |
| growmix | 1.0 | AMD EPYC 9V74 80-Core Processor | run4 | 1.178 [1.166; 1.191] | 1.139 / 1.176 / 1.242 | 16 of 16 | LOSS |
| growmix | 0.25 | AMD EPYC 9V45 96-Core Processor | run6 | 1.251 [1.233; 1.281] | 1.203 / 1.245 / 1.392 | 16 of 16 | LOSS |
| growmix | 0.25 | AMD EPYC 9V74 80-Core Processor | run4 | 1.167 [1.155; 1.183] | 1.131 / 1.167 / 1.218 | 16 of 16 | LOSS |
| phase | 1.0 | AMD EPYC 9V45 96-Core Processor | run6 | 1.132 [1.121; 1.145] | 1.100 / 1.128 / 1.195 | 16 of 16 | LOSS |
| phase | 1.0 | AMD EPYC 9V74 80-Core Processor | run4 | 1.178 [1.165; 1.194] | 1.146 / 1.179 / 1.227 | 16 of 16 | LOSS |
| phase | 0.25 | AMD EPYC 9V45 96-Core Processor | run6 | 1.024 [1.007; 1.042] | 0.967 / 1.025 / 1.085 | 7 of 16 | no loss |
| phase | 0.25 | AMD EPYC 9V74 80-Core Processor | run4 | 1.091 [1.083; 1.100] | 1.073 / 1.089 / 1.115 | 16 of 16 | LOSS |
| regrow | 1.0 | AMD EPYC 7763 64-Core Processor | run7 | 1.098 [1.088; 1.107] | 1.072 / 1.097 / 1.124 | 16 of 16 | LOSS |
| regrow | 1.0 | AMD EPYC 9V45 96-Core Processor | run5 | 1.283 [1.270; 1.302] | 1.255 / 1.278 / 1.354 | 16 of 16 | LOSS |
| regrow | 0.25 | AMD EPYC 7763 64-Core Processor | run7 | 0.989 [0.970; 1.007] | 0.927 / 0.990 / 1.034 | 2 of 16 | no loss |
| regrow | 0.25 | AMD EPYC 9V45 96-Core Processor | run5 | 1.149 [1.134; 1.164] | 1.105 / 1.148 / 1.182 | 16 of 16 | LOSS |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run1 | 1.466 [1.449; 1.482] | 1.428 / 1.472 / 1.511 | 16 of 16 | LOSS |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run2 | 1.463 [1.442; 1.484] | 1.389 / 1.460 / 1.516 | 16 of 16 | LOSS |
| wild | 1.0 | Intel(R) Xeon(R) 6975P-C | run3 | 1.078 [1.065; 1.090] | 1.033 / 1.077 / 1.130 | 16 of 16 | LOSS |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run1 | 0.944 [0.907; 0.979] | 0.809 / 0.956 / 1.024 | 0 of 16 | no loss |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run2 | 0.973 [0.944; 1.000] | 0.895 / 0.969 / 1.037 | 1 of 16 | no loss |
| wild | 0.25 | Intel(R) Xeon(R) 6975P-C | run3 | 0.606 [0.589; 0.623] | 0.553 / 0.602 / 0.680 | 0 of 16 | no loss |

Ensembles: 22; LOSS 17; at scale 1.0: 11 of 11; at scale 0.25: 6 of 11. In every LOSS ensemble the share of seeds above 1.03 is all 16 of 16.

Context, the same cells against `System` (below 1: faster than the system allocator):

| scenario | scale | host | run | sefer / sys | mi / sys |
|---|---|---|---|---:|---:|
| grow64 | 1.0 | AMD EPYC 7763 64-Core Processor | run7 | 0.433 | 0.365 |
| grow64 | 1.0 | AMD EPYC 9V45 96-Core Processor | run5 | 0.406 | 0.332 |
| grow64 | 0.25 | AMD EPYC 7763 64-Core Processor | run7 | 0.436 | 0.377 |
| grow64 | 0.25 | AMD EPYC 9V45 96-Core Processor | run5 | 0.416 | 0.347 |
| growmix | 1.0 | AMD EPYC 9V45 96-Core Processor | run6 | 0.307 | 0.242 |
| growmix | 1.0 | AMD EPYC 9V74 80-Core Processor | run4 | 0.256 | 0.217 |
| growmix | 0.25 | AMD EPYC 9V45 96-Core Processor | run6 | 0.349 | 0.279 |
| growmix | 0.25 | AMD EPYC 9V74 80-Core Processor | run4 | 0.286 | 0.245 |
| phase | 1.0 | AMD EPYC 9V45 96-Core Processor | run6 | 0.479 | 0.423 |
| phase | 1.0 | AMD EPYC 9V74 80-Core Processor | run4 | 0.499 | 0.424 |
| phase | 0.25 | AMD EPYC 9V45 96-Core Processor | run6 | 0.500 | 0.489 |
| phase | 0.25 | AMD EPYC 9V74 80-Core Processor | run4 | 0.527 | 0.483 |
| regrow | 1.0 | AMD EPYC 7763 64-Core Processor | run7 | 0.334 | 0.304 |
| regrow | 1.0 | AMD EPYC 9V45 96-Core Processor | run5 | 0.377 | 0.294 |
| regrow | 0.25 | AMD EPYC 7763 64-Core Processor | run7 | 0.329 | 0.333 |
| regrow | 0.25 | AMD EPYC 9V45 96-Core Processor | run5 | 0.355 | 0.309 |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run1 | 0.823 | 0.562 |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run2 | 0.828 | 0.566 |
| wild | 1.0 | Intel(R) Xeon(R) 6975P-C | run3 | 0.766 | 0.711 |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run1 | 0.791 | 0.838 |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run2 | 0.788 | 0.810 |
| wild | 0.25 | Intel(R) Xeon(R) 6975P-C | run3 | 0.794 | 1.311 |


## 3. Reproduction

1. `gh workflow run g1-leafpool-paired.yml --ref p322-measure-20261207 -f scenarios=wild` (the branch is deleted after this report; re-create it by applying `docs/perf/p322/measurement_branch.patch` to this repository and dispatch). A dispatch lands on whichever host type the hosted pool gives; the host class is read from `machine.txt`.
2. Per run: `py -3 -I docs/perf/p322/p322_reducer.py <run>/data/raw.jsonl.gz --machine <run>/data/machine.txt --scenarios <list> --report <run>/report.md --csv <run>/summary.csv --losses <run>/losses.jsonl` (add `--check` to compare), and `node docs/perf/p322/p322_summary.mjs --dir docs/perf/p322 --check docs/perf/p322` for the cross-run tables.
