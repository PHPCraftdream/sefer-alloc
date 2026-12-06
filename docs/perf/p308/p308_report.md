# P308 non-G1 standing slot — paired ratios (Sefer / mimalloc)

Derived only from the raw JSONL + machine identity files of workflow
`.github/workflows/g1-leafpool-paired.yml` (both jobs, same HEAD). Time ratio > 1 means Sefer slower.
HEAD `717628dbe3ac5df6c8cf21ddb974232928479254`, rustc `rustc 1.100.1 (20ddd0171 2026-11-25)` / `rustc 1.100.1 (20ddd0171 2026-11-25)`,
CPU A: AMD EPYC 9V74 80-Core Processor x4; CPU B: AMD EPYC 7763 64-Core Processor x4; OS A: Linux 7.0.0-1020-azure x86_64; OS B: Linux 7.0.0-1020-azure x86_64; THP madvise (both, recorded).
9 repetitions, paired per-rep log ratios, geometric mean with 95% two-sided t interval (df 8).

## rp2 total mode (clean production vs mimalloc; oracle launch per rep not timed; metric owner_phase_total_ns)

| cell | time ratio Sefer/mi, gm [95% CI] | peak RSS median, Sefer / mimalloc (KiB) | RSS ratio |
|---|---:|---:|---:|
| total_S4_B64 | 0.903 [0.823; 0.990] | 24684 / 24550 | 1.005
| total_S16_B64 | 0.937 [0.881; 0.997] | 85528 / 83194 | 1.028
| total_S64_B64 | 1.084 [1.063; 1.106] | 334658 / 324084 | 1.033
| total_S16_B1024 | 0.865 [0.777; 0.962] | 67266 / 68964 | 0.975

## mt probe (larson/mstress, T=1/4; ABBA/BAAB quadruple per (cell, rep), ratio of paired arm means; time ratio = mean mi rate / mean sefer rate)

| cell | time ratio Sefer/mi, gm [95% CI] | peak RSS median, Sefer / mimalloc (KiB) | RSS ratio |
|---|---:|---:|---:|
| larson_T1 | 0.937 [0.839; 1.047] | 21976 / 21976 | 1.000
| larson_T4 | 0.878 [0.745; 1.036] | 21976 / 21976 | 1.000
| mstress_T1 | 0.767 [0.740; 0.796] | 21976 / 21976 | 1.000
| mstress_T4 | 0.897 [0.795; 1.012] | 21976 / 21976 | 1.000

## realloc direct gate (production alloc-stats internals, --samples 1; ABBA/BAAB quadruple per rep, all 12 cells per process; ratio of paired arm means)

| cell | time ratio Sefer/mi, gm [95% CI] | peak RSS median, Sefer / mimalloc (KiB) | RSS ratio |
|---|---:|---:|---:|
| geometric_x2_4mib/copied | 4.414 [4.193; 4.647] | 21948 / 21948 | 1.000
| geometric_x2_4mib/untouched | 0.716 [0.638; 0.803] | 21948 / 21948 | 1.000
| geometric_x2_1mib/copied | 0.191 [0.173; 0.211] | 21948 / 21948 | 1.000
| geometric_x2_1mib/untouched | 0.195 [0.146; 0.260] | 21948 / 21948 | 1.000
| geometric_x1p5_1mib/copied | 1.965 [1.812; 2.132] | 21948 / 21948 | 1.000
| geometric_x1p5_1mib/untouched | 0.185 [0.159; 0.215] | 21948 / 21948 | 1.000
| geometric_x1p25_1mib/copied | 3.825 [3.308; 4.423] | 21948 / 21948 | 1.000
| geometric_x1p25_1mib/untouched | 0.331 [0.287; 0.383] | 21948 / 21948 | 1.000
| shrink_grow_osc/copied | 1.532 [1.386; 1.693] | 21948 / 21948 | 1.000
| shrink_grow_osc/untouched | 1.478 [1.306; 1.672] | 21948 / 21948 | 1.000
| neighbour_pressure/copied | 0.036 [0.029; 0.045] | 21948 / 21948 | 1.000
| neighbour_pressure/untouched | 0.001 [0.001; 0.001] | 21948 / 21948 | 1.000

## bench_table_paired (production; all three arms in one process, 6 permutations in-process; 9 processes)

whole-process aggregate RSS only; no per-arm RSS is claimable for this family

| cell | time ratio Sefer/mi, gm [95% CI] | peak RSS median, Sefer / mimalloc (KiB) | RSS ratio |
|---|---:|---:|---:|
| direct/16B | 1.146 [1.130; 1.162] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| direct/64B | 0.885 [0.798; 0.980] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| direct/256B | 0.606 [0.574; 0.640] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| direct/1024B | 0.366 [0.360; 0.372] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn/16B | 0.699 [0.687; 0.710] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn/64B | 0.629 [0.616; 0.642] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn/256B | 0.423 [0.379; 0.471] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn/1024B | 0.269 [0.252; 0.287] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn_write/16B | 0.739 [0.727; 0.752] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn_write/64B | 0.723 [0.710; 0.737] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn_write/256B | 0.462 [0.445; 0.480] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn_write/1024B | 0.327 [0.312; 0.343] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)

