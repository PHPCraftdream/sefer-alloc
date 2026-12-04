# P292 — decomposition of the six G1 gaps against mimalloc: instructions, simulated cache misses, user and kernel time

`bench` — measurement only. This report changes no code, no default and no feature. P288 measured the size of the gaps between SeferAlloc
(`production`) and mimalloc in the seven G1 scenarios (six slower, one faster) and, correctly, no cause; its point 5 withdrew the clause "not
instruction-bound". This report decomposes each scenario on the current `main`: process CPU time split into user and kernel, minor faults, peak
resident set, instruction counts by who executes them, and simulated cache misses by function, at the scale of the P288 headline (1) and at a quarter
of it, in one paired CI run.

## 0. Verdict

All figures are Sefer / mimalloc on one hosted runner (AMD EPYC 9V45, 4 vCPU, L3 32 MiB, THP `madvise`, 15 ABBA repetitions at scale 1 and 9 at scale
0.25); the tables of §2 carry the 95% intervals. "Simulated" means Callgrind's cache model (32 MiB last-level cache, 16-way), not a hardware counter.

1. **The P288 gaps reproduce.** Process CPU ratio at scale 1: `grow64` 1.192, `growmix` 1.311, `regrow` 1.265, `wild` 1.270, `phase` 1.130, `grow1k` 1.030
   (interval contains 1) and `large` 0.679; the judge's own time per operation gives 1.202, 1.286, 1.274, 1.265, 1.117, 1.066 and 0.691 against P288's
   1.247, 1.252, 1.268, 1.275, 1.091, 1.060 and 0.699.
2. **Instructions explain the gap in one scenario fully, in two partly, and in three not at all.** Instruction ratio (Callgrind, whole process) against CPU
   ratio: `grow64` 1.324 against 1.192 (Sefer needs fewer CPU seconds per instruction, 0.900; the gap is instructions); `growmix` 1.149 against 1.311 and
   `wild` 1.076 against 1.270 (ln Ir ratio / ln CPU ratio = 0.51 and 0.30: the rest is time per instruction); `grow1k` 0.834, `regrow` 0.920 and `phase`
   0.995 against 1.030 (no gap), 1.265 and 1.130 (Sefer executes fewer instructions than mimalloc and is slower in `regrow` and `phase`). `large`: 0.553
   against 0.679, Sefer is faster. The time per instruction is the ratio of two separate measurements, not a counter.
3. **In the scenarios where instructions do not explain the time, the allocator code of Sefer takes far more simulated last-level read misses than
   mimalloc's, and they sit in few functions.** Simulated LL read misses in allocator code, Sefer (mimalloc): `grow64` 7,295,736 (36,598), of which
   7,200,303 in `find_segment_with_free_impl` (0.215 per judge operation, 0.43 per allocation); `grow1k` 471,583 (4,802), 450,198 in the same function;
   `growmix` 5,019,825 (43,755): `flush_class_internal` 2,777,220, `lane_bank_chance` 1,116,933, `find_segment_with_free_impl` 650,184; `regrow` 661,035
   (308,281): `find_segment_with_free_impl` 319,160, `try_drain_freelist_batch` 289,442; `wild` 485,447 (1,558): `lane_second_chance` 240,682,
   `lane_bank_chance` 200,089; `phase` 372,093 (12,234). Total simulated LL read misses of the process, Sefer / mimalloc: 1.38, 1.44, 3.60, 1.26, 5.86,
   1.85 and 6.67 (`large`). Whether these misses carry the time gap is **not established** here: no hardware counter exists on the runner.
4. **The `wild` gap depends on the heap size.** CPU ratio 0.925 at scale 0.25 (interval below 1 on the judge's time per operation, 0.847) against 1.270 at
   scale 1; the allocator's simulated LL read misses grow from 5,950 to 485,447. `regrow` moves from 1.179 to 1.265 and `phase` from 1.053 to 1.130.
   `grow64`, `growmix`, `grow1k` and `large` are stable across the two scales. The decomposition of §2 at scale 0.25 must not be read as an explanation
   of the scale 1 gap.
5. **User time carries the gap; kernel time is secondary.** User CPU ratio at scale 1: `grow64` 1.227, `growmix` 1.348, `regrow` 1.298, `wild` 1.301,
   `phase` 1.101, `grow1k` 0.841; kernel CPU: 1.142, 1.254, 1.198, 1.161, 1.497, 1.116. `grow1k` loses only in the kernel (minor faults 1.625, peak RSS
   1.074). Peak RSS is 1.074 to 1.123 in the four growth scenarios and 0.283 (`wild`), 0.574 (`phase`), 0.430 (`large`) elsewhere; minor faults are
   8.8 to 12.4 times mimalloc's in `wild` and `phase`; the judge's record shows `AnonHugePages` at the peak of 416 MiB (mimalloc) against 88 MiB (Sefer)
   in `wild` (medians of the 15 runs per arm at scale 1).
6. **What this does not show.** It does not show that removing the simulated misses removes the time gap (the coloring probe P221 removed simulated
   conflict misses and was NULL in time on its host; it was not run on this runner with huge pages), and it does not separate the cost of a miss from the
   cost of the instructions around it. It is one runner type and one THP mode; each Callgrind figure is one run of a nearly deterministic program (the
   instruction totals of two runs of the same cell agree to within 0.002%, §1 point 4).

## 1. What was measured

Measurement branch `p292-g1-decomp-20261204` (two commits, `docs/perf/p292/measurement_branch.patch`; final commit `8c95c16770c53e0896aef7fead341648142bdf8a`,
tree `24fa26858248ed21216fb6121fdcd0a982cf4419`, base `main` at `688d7884`), workflow `g1-leafpool-paired.yml` slot, run `47319683265`, manual dispatch.
Two builds of `examples/g1_wild_judge` with `--features production`: `plain` (native runs) and `lt` (the same source with `CARGO_PROFILE_RELEASE_DEBUG=
line-tables-only`, Callgrind runs; the sha256 of both is in `p292/bin.sha256`). Machine: `p292/machine.txt` (Linux 7.0.0-1020-azure, AMD EPYC 9V45, 4 vCPU,
L3 32 MiB, THP `enabled` madvise, rustc 1.100.1, valgrind 3.26.0).

1. **Native paired runs.** Per scale (1 with 15 repetitions, 0.25 with 9), per scenario and repetition four runs in order ABBA or BAAB (alternating with
   repetition and scenario) of the arms `sefer` and `mi`, seed 1, one process per run: 672 runs. `.github/p292/run_one.py` records the judge's record and
   `wait4`'s resource usage (user and kernel CPU, minor and major faults, peak resident set). The statistic is, per repetition, the ratio of the means of the two
   runs per arm, then the geometric mean over the repetitions with a 95% t interval on the logs (14 and 8 degrees of freedom).
2. **Callgrind.** `valgrind --tool=callgrind --cache-sim=yes --LL=33554432,16,64 --dump-line=yes` over the whole process of the `lt` build, per scenario and
   arm, at scale 0.25 and at scale 1: 28 runs. The function listings (`callgrind_annotate --inclusive=no --threshold=100`) are in `p292/callgrind/`. Each
   listing's header states the simulated cache (the reducer asserts 33,554,432 B in all 28). A second configuration (the cache valgrind derives from the
   host: 536,870,912 B, 2-way, larger than the working set of every scenario) was also run; its listings are not committed (they show cold misses only);
   they were in the run's artifact, retained for 30 days.
3. **Oracles.** The reducer asserts, for every (scale, scenario): the same checksum and operation count in all runs of both arms; two runs per arm and
   repetition; for every Callgrind pair the same operation count and checksum, a scale equal to the requested one, and that the listed functions cover at
   least 98.5% of the program totals and that the three categories of §2 partition them.
4. **A pilot.** Run `47317575217` (commit `7e055ef5`, 7 and 5 repetitions, Callgrind at scale 0.25 only, four minutes) preceded it with the same design. Its
   Callgrind instruction totals at scale 0.25 agree with this run's to within 0.002% (`growmix` Sefer 197,339,769 against 197,339,809 Ir, `wild` Sefer
   119,534,764 against 119,533,164). Its raw data is not committed.
5. **Not committed:** the raw `.out` files of Callgrind (28 files, 5.1 MB gzip in the artifact: the tables derive from the listings; their sha256 is not
   recorded) and the second cache configuration.

## 2. Tables

Order: native paired ratios at scale 1 and at scale 0.25; per scale, instruction count against process CPU time, instructions per judge operation by who
executes them (the judge harness, the allocator code, libc and libm), and simulated misses with the 32 MiB last-level cache; then, at scale 1, the five
allocator functions with the most instructions and the four with the most simulated LL read misses, per arm. Statistics: paired ratios as in §1; all other
columns are single runs of Callgrind. The category of a row is decided by its source file (and, for core-library code inlined into a function, by the
enclosing function); "allocator" includes the code of Sefer's crates or mimalloc's C sources and whatever core code is inlined into them.

| scale 1, 15 repetitions | judge ns per op, Sefer / mimalloc [95% interval] | process CPU (user + kernel), Sefer / mimalloc [95% interval] | user CPU, Sefer / mimalloc [95% interval] | kernel CPU, Sefer / mimalloc [95% interval] | minor faults, Sefer / mimalloc [95% interval] | peak RSS, Sefer / mimalloc [95% interval] |
|---|---:|---:|---:|---:|---:|---:|
| grow64 | 1.202 [1.157; 1.250] | 1.192 [1.148; 1.238] | 1.227 [1.164; 1.292] | 1.142 [1.080; 1.207] | 1.091 [1.091; 1.091] | 1.122 [1.122; 1.122] |
| grow1k | 1.066 [1.023; 1.111] | 1.030 [0.991; 1.071] | 0.841 [0.774; 0.913] | 1.116 [1.066; 1.169] | 1.625 [1.625; 1.626] | 1.074 [1.074; 1.074] |
| growmix | 1.286 [1.262; 1.310] | 1.311 [1.288; 1.335] | 1.348 [1.305; 1.392] | 1.254 [1.208; 1.302] | 1.504 [1.504; 1.504] | 1.123 [1.123; 1.123] |
| regrow | 1.274 [1.266; 1.282] | 1.265 [1.257; 1.273] | 1.298 [1.265; 1.331] | 1.198 [1.129; 1.271] | 1.393 [1.393; 1.393] | 1.123 [1.123; 1.123] |
| wild | 1.265 [1.248; 1.282] | 1.270 [1.253; 1.287] | 1.301 [1.268; 1.335] | 1.161 [1.098; 1.228] | 12.403 [12.396; 12.410] | 0.283 [0.283; 0.283] |
| phase | 1.117 [1.106; 1.129] | 1.130 [1.118; 1.142] | 1.101 [1.085; 1.118] | 1.497 [1.409; 1.590] | 8.809 [8.803; 8.815] | 0.574 [0.574; 0.574] |
| large | 0.691 [0.678; 0.705] | 0.679 [0.667; 0.691] | 0.488 [0.362; 0.659] | 0.688 [0.669; 0.708] | 5.650 [5.645; 5.654] | 0.430 [0.430; 0.430] |

| scale 0.25, 9 repetitions | judge ns per op, Sefer / mimalloc [95% interval] | process CPU (user + kernel), Sefer / mimalloc [95% interval] | user CPU, Sefer / mimalloc [95% interval] | kernel CPU, Sefer / mimalloc [95% interval] | minor faults, Sefer / mimalloc [95% interval] | peak RSS, Sefer / mimalloc [95% interval] |
|---|---:|---:|---:|---:|---:|---:|
| grow64 | 1.218 [1.182; 1.256] | 1.221 [1.186; 1.257] | 1.323 [1.248; 1.402] | 1.073 [0.990; 1.163] | 1.233 [1.233; 1.233] | 1.111 [1.111; 1.111] |
| grow1k | 1.045 [1.005; 1.088] | 1.055 [1.017; 1.093] | 0.787 [0.650; 0.953] | 1.183 [1.072; 1.306] | 2.939 [2.936; 2.942] | 1.058 [1.058; 1.058] |
| growmix | 1.225 [1.201; 1.249] | 1.256 [1.233; 1.280] | 1.244 [1.174; 1.318] | 1.274 [1.176; 1.380] | 2.188 [2.187; 2.189] | 1.118 [1.118; 1.118] |
| regrow | 1.147 [1.054; 1.248] | 1.179 [1.079; 1.289] | 1.104 [0.973; 1.253] | 1.317 [1.098; 1.579] | 2.085 [2.084; 2.086] | 1.097 [1.096; 1.097] |
| wild | 0.847 [0.806; 0.890] | 0.925 [0.881; 0.971] | 1.163 [0.906; 1.493] | 0.724 [0.568; 0.924] | 2.652 [2.650; 2.655] | 0.280 [0.280; 0.280] |
| phase | 1.044 [1.028; 1.060] | 1.053 [1.037; 1.069] | 1.064 [1.041; 1.088] | 0.970 [0.823; 1.144] | 3.263 [3.259; 3.267] | 0.704 [0.703; 0.704] |
| large | 0.637 [0.629; 0.645] | 0.686 [0.678; 0.693] | n/a (a zero sample) | 0.687 [0.667; 0.709] | 3.821 [3.810; 3.832] | 0.450 [0.450; 0.450] |

| scale 1 | judge ops | Ir per op, Sefer | Ir per op, mimalloc | Ir ratio, Sefer / mimalloc | process CPU ratio (native, 15 repetitions) | CPU per Ir ratio, derived | share of the CPU gap explained by Ir (ln Ir ratio / ln CPU ratio) |
|---|---:|---:|---:|---:|---:|---:|---:|
| grow64 | 33,554,432 | 144.29 | 108.95 | 1.324 | 1.192 | 0.900 | 1.60 |
| grow1k | 2,097,152 | 153.48 | 184.04 | 0.834 | 1.030 | 1.235 | no CPU gap (interval contains 1) |
| growmix | 2,920,386 | 275.86 | 240.09 | 1.149 | 1.311 | 1.141 | 0.51 |
| regrow | 2,191,530 | 197.64 | 214.85 | 0.920 | 1.265 | 1.375 | none (Ir ratio at or below 1) |
| wild | 8,573,461 | 166.02 | 154.36 | 1.076 | 1.270 | 1.181 | 0.30 |
| phase | 36,626,747 | 151.25 | 151.95 | 0.995 | 1.130 | 1.135 | none (Ir ratio at or below 1) |
| large | 10,374 | 1146.52 | 2071.57 | 0.553 | 0.679 | 1.226 | no CPU gap (interval contains 1) |

| scale 1 | arm | judge | allocator | libc, libm, loader | total (Ir per op) |
|---|---|---:|---:|---:|---:|
| grow64 | Sefer | 75.88 | 68.05 | 0.36 | 144.29 |
| grow64 | mimalloc | 71.00 | 37.91 | 0.03 | 108.95 |
| grow1k | Sefer | 75.90 | 76.79 | 0.79 | 153.48 |
| grow1k | mimalloc | 71.02 | 112.49 | 0.53 | 184.04 |
| growmix | Sefer | 113.48 | 143.55 | 18.83 | 275.86 |
| growmix | mimalloc | 110.53 | 111.12 | 18.45 | 240.09 |
| regrow | Sefer | 103.42 | 75.46 | 18.76 | 197.64 |
| regrow | mimalloc | 99.04 | 97.35 | 18.47 | 214.85 |
| wild | Sefer | 104.66 | 42.04 | 19.31 | 166.02 |
| wild | mimalloc | 101.51 | 33.94 | 18.91 | 154.36 |
| phase | Sefer | 103.17 | 29.34 | 18.73 | 151.25 |
| phase | mimalloc | 98.32 | 35.11 | 18.51 | 151.95 |
| large | Sefer | 107.45 | 875.89 | 163.18 | 1146.52 |
| large | mimalloc | 103.26 | 1899.43 | 68.88 | 2071.57 |

| scale 1, LL 32 MiB | arm | D1 read misses | LL read misses | LL write misses | LL read misses in allocator code | LL read misses, Sefer / mimalloc | D1 read misses, Sefer / mimalloc |
|---|---|---:|---:|---:|---:|---:|---:|
| grow64 | Sefer | 27,456,403 | 26,174,557 | 19,965,373 | 7,295,736 | 1.38 | 1.36 |
| grow64 | mimalloc | 20,262,370 | 18,913,336 | 18,903,477 | 36,598 |  |  |
| grow1k | Sefer | 1,725,184 | 1,538,690 | 2,267,490 | 471,583 | 1.44 | 1.30 |
| grow1k | mimalloc | 1,330,414 | 1,071,707 | 2,256,491 | 4,802 |  |  |
| growmix | Sefer | 9,805,926 | 6,943,330 | 2,978,984 | 5,019,825 | 3.60 | 1.29 |
| growmix | mimalloc | 7,595,509 | 1,928,722 | 2,684,940 | 43,755 |  |  |
| regrow | Sefer | 2,364,246 | 1,976,172 | 1,936,331 | 661,035 | 1.26 | 1.00 |
| regrow | mimalloc | 2,370,450 | 1,568,898 | 1,787,041 | 308,281 |  |  |
| wild | Sefer | 5,906,591 | 595,540 | 144,636 | 485,447 | 5.86 | 0.86 |
| wild | mimalloc | 6,846,035 | 101,635 | 117,267 | 1,558 |  |  |
| phase | Sefer | 13,882,441 | 897,450 | 691,329 | 372,093 | 1.85 | 0.50 |
| phase | mimalloc | 27,511,235 | 486,152 | 622,154 | 12,234 |  |  |
| large | Sefer | 78,741 | 24,141 | 13,271 | 18,064 | 6.67 | 2.41 |
| large | mimalloc | 32,605 | 3,619 | 12,977 | 465 |  |  |

| scale 0.25 | judge ops | Ir per op, Sefer | Ir per op, mimalloc | Ir ratio, Sefer / mimalloc | process CPU ratio (native, 9 repetitions) | CPU per Ir ratio, derived | share of the CPU gap explained by Ir (ln Ir ratio / ln CPU ratio) |
|---|---:|---:|---:|---:|---:|---:|---:|
| grow64 | 8,388,608 | 148.63 | 109.01 | 1.363 | 1.221 | 0.895 | 1.55 |
| grow1k | 524,288 | 161.31 | 185.30 | 0.871 | 1.055 | 1.211 | none (Ir ratio at or below 1) |
| growmix | 731,010 | 269.96 | 240.92 | 1.121 | 1.256 | 1.121 | 0.50 |
| regrow | 549,126 | 207.43 | 215.82 | 0.961 | 1.179 | 1.227 | none (Ir ratio at or below 1) |
| wild | 699,371 | 170.92 | 162.84 | 1.050 | 0.925 | 0.881 | no CPU gap (interval contains 1) |
| phase | 7,649,293 | 150.79 | 152.16 | 0.991 | 1.053 | 1.063 | none (Ir ratio at or below 1) |
| large | 2,610 | 1379.74 | 1987.91 | 0.694 | 0.686 | 0.988 | no CPU gap (interval contains 1) |

| scale 0.25 | arm | judge | allocator | libc, libm, loader | total (Ir per op) |
|---|---|---:|---:|---:|---:|
| grow64 | Sefer | 75.88 | 72.41 | 0.33 | 148.63 |
| grow64 | mimalloc | 71.01 | 37.93 | 0.07 | 109.01 |
| grow1k | Sefer | 75.97 | 83.41 | 1.93 | 161.31 |
| grow1k | mimalloc | 71.09 | 113.08 | 1.12 | 185.30 |
| growmix | Sefer | 113.55 | 136.71 | 19.69 | 269.96 |
| growmix | mimalloc | 110.58 | 111.32 | 19.01 | 240.92 |
| regrow | Sefer | 103.53 | 84.01 | 19.89 | 207.43 |
| regrow | mimalloc | 99.09 | 97.50 | 19.22 | 215.82 |
| wild | Sefer | 113.47 | 37.70 | 19.75 | 170.92 |
| wild | mimalloc | 109.81 | 34.17 | 18.86 | 162.84 |
| phase | Sefer | 103.43 | 28.86 | 18.50 | 150.79 |
| phase | mimalloc | 98.54 | 35.20 | 18.42 | 152.16 |
| large | Sefer | 120.86 | 843.61 | 415.27 | 1379.74 |
| large | mimalloc | 117.07 | 1682.69 | 188.14 | 1987.91 |

| scale 0.25, LL 32 MiB | arm | D1 read misses | LL read misses | LL write misses | LL read misses in allocator code | LL read misses, Sefer / mimalloc | D1 read misses, Sefer / mimalloc |
|---|---|---:|---:|---:|---:|---:|---:|
| grow64 | Sefer | 8,682,453 | 7,742,839 | 5,006,838 | 3,021,242 | 1.64 | 1.72 |
| grow64 | mimalloc | 5,059,341 | 4,729,825 | 4,726,906 | 9,225 |  |  |
| grow1k | Sefer | 561,256 | 472,362 | 569,368 | 204,042 | 1.75 | 1.68 |
| grow1k | mimalloc | 334,285 | 269,437 | 565,079 | 1,301 |  |  |
| growmix | Sefer | 2,354,298 | 1,437,164 | 749,755 | 1,155,345 | 6.37 | 1.40 |
| growmix | mimalloc | 1,684,611 | 225,626 | 673,651 | 2,307 |  |  |
| regrow | Sefer | 785,812 | 371,463 | 454,402 | 238,786 | 2.93 | 1.36 |
| regrow | mimalloc | 579,248 | 126,580 | 415,512 | 16,117 |  |  |
| wild | Sefer | 470,377 | 21,182 | 9,675 | 5,950 | 1.41 | 0.75 |
| wild | mimalloc | 629,555 | 15,023 | 7,750 | 273 |  |  |
| phase | Sefer | 2,097,853 | 98,526 | 109,532 | 41,518 | 1.94 | 0.43 |
| phase | mimalloc | 4,868,053 | 50,688 | 94,566 | 269 |  |  |
| large | Sefer | 12,275 | 7,377 | 4,838 | 4,281 | 3.00 | 1.69 |
| large | mimalloc | 7,258 | 2,455 | 4,467 | 270 |  |  |

| scale 1 | arm | rank | allocator function (enclosing) | Ir per op | LL read misses (32 MiB) | LL write misses (32 MiB) |
|---|---|---:|---|---:|---:|---:|
| grow64 | Sefer | 1 | `enabled::a_dealloc` | 13.87 | 1 | 0 |
| grow64 | Sefer | 2 | `::flush_class_internal` | 12.06 | 555 | 16,519 |
| grow64 | Sefer | 3 | `::try_carve_batch` | 10.63 | 32,839 | 0 |
| grow64 | Sefer | 4 | `enabled::a_alloc` | 9.91 | 1 | 0 |
| grow64 | Sefer | 5 | `::find_segment_with_free_impl` | 8.55 | 7,200,303 | 0 |
| grow64 | mimalloc | 1 | `mi_theap_malloc_aligned` | 10.98 | 1 | 0 |
| grow64 | mimalloc | 2 | `mi_free` | 10.51 | 12,305 | 0 |
| grow64 | mimalloc | 3 | `_mi_page_malloc_zero` | 6.00 | 0 | 0 |
| grow64 | mimalloc | 4 | `mi_malloc_aligned` | 3.00 | 0 | 0 |
| grow64 | mimalloc | 5 | `mi_page_free_list_extend` | 2.63 | 0 | 16,777,264 |
| grow1k | Sefer | 1 | `::try_carve_batch` | 18.87 | 1 | 32,839 |
| grow1k | Sefer | 2 | `enabled::a_dealloc` | 13.87 | 1 | 0 |
| grow1k | Sefer | 3 | `::flush_class_internal` | 12.08 | 551 | 1,062 |
| grow1k | Sefer | 4 | `enabled::a_alloc` | 9.91 | 1 | 0 |
| grow1k | Sefer | 5 | `::find_segment_with_free_impl` | 8.56 | 450,198 | 0 |
| grow1k | mimalloc | 1 | `mi_page_queue_find_free_ex` | 17.16 | 0 | 0 |
| grow1k | mimalloc | 2 | `mi_theap_malloc_aligned` | 10.75 | 1 | 0 |
| grow1k | mimalloc | 3 | `mi_free` | 10.60 | 1,522 | 0 |
| grow1k | mimalloc | 4 | `_mi_malloc_generic` | 6.88 | 1 | 0 |
| grow1k | mimalloc | 5 | `mi_theap_malloc_zero_aligned_at_generic` | 6.25 | 0 | 0 |
| growmix | Sefer | 1 | `::flush_class_internal` | 51.12 | 2,777,220 | 4,767 |
| growmix | Sefer | 2 | `dealloc_fast::lane_bank_chance` | 20.74 | 1,116,933 | 4 |
| growmix | Sefer | 3 | `::try_carve_batch` | 16.72 | 25,154 | 35,725 |
| growmix | Sefer | 4 | `enabled::a_alloc` | 9.91 | 24 | 0 |
| growmix | Sefer | 5 | `::find_segment_with_free_impl` | 8.70 | 650,184 | 0 |
| growmix | mimalloc | 1 | `mi_page_queue_find_free_ex` | 15.95 | 0 | 0 |
| growmix | mimalloc | 2 | `mi_free` | 10.58 | 26,270 | 0 |
| growmix | mimalloc | 3 | `mi_theap_malloc_aligned` | 9.69 | 3 | 0 |
| growmix | mimalloc | 4 | `_mi_malloc_generic` | 8.30 | 1 | 0 |
| growmix | mimalloc | 5 | `mi_theap_malloc_zero_aligned_at_generic` | 6.19 | 0 | 0 |
| regrow | Sefer | 1 | `::flush_class_internal` | 12.58 | 1,284 | 3,943 |
| regrow | Sefer | 2 | `enabled::a_dealloc` | 11.48 | 8 | 0 |
| regrow | Sefer | 3 | `::try_carve_batch` | 11.17 | 12,516 | 17,786 |
| regrow | Sefer | 4 | `enabled::a_alloc` | 9.91 | 22 | 0 |
| regrow | Sefer | 5 | `::find_segment_with_free_impl` | 6.18 | 319,160 | 2 |
| regrow | mimalloc | 1 | `mi_page_queue_find_free_ex` | 11.42 | 244 | 0 |
| regrow | mimalloc | 2 | `mi_free` | 10.60 | 11,895 | 0 |
| regrow | mimalloc | 3 | `mi_theap_malloc_aligned` | 9.71 | 12 | 0 |
| regrow | mimalloc | 4 | `_mi_malloc_generic` | 7.94 | 7 | 1 |
| regrow | mimalloc | 5 | `_mi_page_malloc_zero` | 5.98 | 280,761 | 0 |
| wild | Sefer | 1 | `dealloc_fast::lane_second_chance` | 15.72 | 240,682 | 0 |
| wild | Sefer | 2 | `enabled::a_alloc` | 9.90 | 252 | 0 |
| wild | Sefer | 3 | `enabled::a_dealloc` | 5.51 | 1 | 0 |
| wild | Sefer | 4 | `dealloc_fast::lane_bank_chance` | 4.90 | 200,089 | 0 |
| wild | Sefer | 5 | `::free_magazine_park` | 1.93 | 1 | 721 |
| wild | mimalloc | 1 | `mi_theap_malloc_aligned` | 10.96 | 1 | 0 |
| wild | mimalloc | 2 | `mi_free` | 10.51 | 5 | 0 |
| wild | mimalloc | 3 | `_mi_page_malloc_zero` | 5.99 | 1,216 | 0 |
| wild | mimalloc | 4 | `mi_malloc_aligned` | 3.00 | 0 | 0 |
| wild | mimalloc | 5 | `_mi_malloc_generic` | 0.34 | 1 | 0 |
| phase | Sefer | 1 | `enabled::a_dealloc` | 13.63 | 1 | 0 |
| phase | Sefer | 2 | `enabled::a_alloc` | 9.90 | 198 | 0 |
| phase | Sefer | 3 | `::free_magazine_park` | 1.86 | 1 | 4,520 |
| phase | Sefer | 4 | `::refill_magazine_miss` | 1.52 | 1,190 | 0 |
| phase | Sefer | 5 | `dealloc_fast::lane_second_chance` | 0.58 | 43,687 | 0 |
| phase | mimalloc | 1 | `mi_theap_malloc_aligned` | 10.94 | 1 | 0 |
| phase | mimalloc | 2 | `mi_free` | 10.54 | 84 | 0 |
| phase | mimalloc | 3 | `_mi_page_malloc_zero` | 5.99 | 11,635 | 0 |
| phase | mimalloc | 4 | `mi_malloc_aligned` | 3.00 | 0 | 0 |
| phase | mimalloc | 5 | `mi_page_queue_find_free_ex` | 0.54 | 0 | 0 |
| large | Sefer | 1 | `::alloc_large_without_magazine` | 189.76 | 1,406 | 2,828 |
| large | Sefer | 2 | `::drain_large_sidecar_ingress_hot_bounded` | 91.56 | 0 | 0 |
| large | Sefer | 3 | `::prepare` | 70.28 | 4 | 208 |
| large | Sefer | 4 | `::register_payload` | 63.06 | 87 | 22 |
| large | Sefer | 5 | `::locate` | 62.76 | 11 | 0 |
| large | mimalloc | 1 | `mi_bchunk_try_find_and_clearNC` | 284.58 | 0 | 0 |
| large | mimalloc | 2 | `mi_page_map_set_range_prim` | 211.95 | 1 | 2,027 |
| large | mimalloc | 3 | `mi_bbitmap_try_find_and_clearNC` | 109.94 | 5 | 0 |
| large | mimalloc | 4 | `mi_bbitmap_chunkmap_try_clear.isra.0` | 108.26 | 0 | 0 |
| large | mimalloc | 5 | `mi_bitmap_setN` | 90.95 | 102 | 0 |

| scale 1 | arm | rank | allocator function (enclosing), by LL read misses | LL read misses (32 MiB) | per judge op |
|---|---|---:|---|---:|---:|
| grow64 | Sefer | 1 | `::find_segment_with_free_impl` | 7,200,303 | 0.215 |
| grow64 | Sefer | 2 | `::drop` | 35,869 | 0.001 |
| grow64 | Sefer | 3 | `::try_carve_batch` | 32,839 | 0.001 |
| grow64 | Sefer | 4 | `::drain_sidecar_ingress` | 15,281 | 0.000 |
| grow64 | mimalloc | 1 | `mi_free` | 12,305 | 0.000 |
| grow64 | mimalloc | 2 | `_mi_arenas_page_unabandon` | 12,300 | 0.000 |
| grow64 | mimalloc | 3 | `mi_abandoned_page_try_reclaim` | 6,151 | 0.000 |
| grow64 | mimalloc | 4 | `mi_free_try_collect_mt` | 2,050 | 0.000 |
| grow1k | Sefer | 1 | `::find_segment_with_free_impl` | 450,198 | 0.215 |
| grow1k | Sefer | 2 | `::drain_sidecar_ingress` | 16,188 | 0.008 |
| grow1k | Sefer | 3 | `::drop` | 3,011 | 0.001 |
| grow1k | Sefer | 4 | `::flush_class_internal` | 551 | 0.000 |
| grow1k | mimalloc | 1 | `mi_free` | 1,522 | 0.001 |
| grow1k | mimalloc | 2 | `_mi_arenas_page_unabandon` | 1,522 | 0.001 |
| grow1k | mimalloc | 3 | `mi_abandoned_page_try_reclaim` | 758 | 0.000 |
| grow1k | mimalloc | 4 | `mi_stats_add.part.0` | 355 | 0.000 |
| growmix | Sefer | 1 | `::flush_class_internal` | 2,777,220 | 0.951 |
| growmix | Sefer | 2 | `dealloc_fast::lane_bank_chance` | 1,116,933 | 0.382 |
| growmix | Sefer | 3 | `::find_segment_with_free_impl` | 650,184 | 0.223 |
| growmix | Sefer | 4 | `dealloc_fast::lane_miss` | 155,942 | 0.053 |
| growmix | mimalloc | 1 | `mi_free` | 26,270 | 0.009 |
| growmix | mimalloc | 2 | `_mi_arenas_page_unabandon` | 6,250 | 0.002 |
| growmix | mimalloc | 3 | `mi_abandoned_page_try_reclaim` | 5,283 | 0.002 |
| growmix | mimalloc | 4 | `_mi_page_retire` | 2,999 | 0.001 |
| regrow | Sefer | 1 | `::find_segment_with_free_impl` | 319,160 | 0.146 |
| regrow | Sefer | 2 | `::try_drain_freelist_batch` | 289,442 | 0.132 |
| regrow | Sefer | 3 | `::drain_sidecar_ingress` | 20,934 | 0.010 |
| regrow | Sefer | 4 | `::drop` | 14,249 | 0.007 |
| regrow | mimalloc | 1 | `_mi_page_malloc_zero` | 280,761 | 0.128 |
| regrow | mimalloc | 2 | `mi_free` | 11,895 | 0.005 |
| regrow | mimalloc | 3 | `_mi_arenas_page_unabandon` | 6,630 | 0.003 |
| regrow | mimalloc | 4 | `mi_abandoned_page_try_reclaim` | 3,715 | 0.002 |
| wild | Sefer | 1 | `dealloc_fast::lane_second_chance` | 240,682 | 0.028 |
| wild | Sefer | 2 | `dealloc_fast::lane_bank_chance` | 200,089 | 0.023 |
| wild | Sefer | 3 | `::drain_sidecar_ingress` | 10,724 | 0.001 |
| wild | Sefer | 4 | `::dealloc_large_at_base` | 9,464 | 0.001 |
| wild | mimalloc | 1 | `_mi_page_malloc_zero` | 1,216 | 0.000 |
| wild | mimalloc | 2 | `mi_bitmap_setN` | 84 | 0.000 |
| wild | mimalloc | 3 | `mi_stats_add.part.0` | 71 | 0.000 |
| wild | mimalloc | 4 | `_mi_strlcpy` | 42 | 0.000 |
| phase | Sefer | 1 | `::flush_class_internal` | 122,958 | 0.003 |
| phase | Sefer | 2 | `dealloc_fast::lane_bank_chance` | 66,715 | 0.002 |
| phase | Sefer | 3 | `::find_segment_with_free_impl` | 56,319 | 0.002 |
| phase | Sefer | 4 | `dealloc_fast::lane_second_chance` | 43,687 | 0.001 |
| phase | mimalloc | 1 | `_mi_page_malloc_zero` | 11,635 | 0.000 |
| phase | mimalloc | 2 | `mi_bitmap_setN` | 151 | 0.000 |
| phase | mimalloc | 3 | `mi_stats_add.part.0` | 95 | 0.000 |
| phase | mimalloc | 4 | `mi_free` | 84 | 0.000 |
| large | Sefer | 1 | `::dealloc_large_at_base` | 7,608 | 0.733 |
| large | Sefer | 2 | `dealloc_fast::lane_miss` | 3,824 | 0.369 |
| large | Sefer | 3 | `::drain_sidecar_ingress` | 2,378 | 0.229 |
| large | Sefer | 4 | `::alloc_large_without_magazine` | 1,406 | 0.136 |
| large | mimalloc | 1 | `mi_bitmap_setN` | 102 | 0.010 |
| large | mimalloc | 2 | `mi_bchunk_xsetNC` | 97 | 0.009 |
| large | mimalloc | 3 | `mi_stats_add.part.0` | 87 | 0.008 |
| large | mimalloc | 4 | `_mi_page_malloc_zero` | 60 | 0.006 |

Simulated last-level cache, from the header of every listing: 33,554,432 B, 16-way, 64 B lines.


## 3. What is not claimed

- No causal claim about time from simulated misses (no hardware counter on hosted runners), and none about the aliasing of 4 MiB-aligned segment metadata
  in the real caches: the pattern of §0 point 3 is consistent with it and was not tested on this CPU.
- No claim for other runner CPUs (P253 and P288 saw the phase and wild gaps move with the CPU model), other THP modes, or Windows and macOS.
- The scale 0.25 tables describe a quarter-size heap; the scale 1 tables are the headline.
- The category of a row whose source is the core library is decided by its enclosing function (§2): a heuristic. The three-way split partitions the
  listing; it is not a profile of cost.

## 4. Reproduction

```text
node docs/perf/p292/decomp_report.mjs --csv <out.csv>                                      # prints the tables, writes the CSV
node docs/perf/p292/decomp_report.mjs --check docs/perf/P292_G1_DECOMPOSITION.md          # every table row of this report, verbatim
```

Summary CSV: `docs/perf/P292_G1_DECOMPOSITION_summary.csv`. Raw data: `docs/perf/p292/` (`native.jsonl.gz`, `callgrind/`, `machine.txt`, `bin.sha256`,
`measurement_branch.patch`).
