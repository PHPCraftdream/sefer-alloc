# P337 cross-run performance board

Ratios are paired geometric-mean timed ns/op ratios from the slot reports, with 95% two-sided Student-t CIs (df 8); they are not the per-launch point ratios in `p337_summary.csv`. Every ratio is **numerator arm / denominator arm**; `<1` means the numerator is faster. For the four Sefer arms, both denominators are reported: `arm/mi` and `arm/sefer`. `sefer/sefer` is the identity 1.000 [1.000; 1.000].

## Run provenance and raw artifacts

| Run | Host | HEAD | Run ID | Binary SHA-256 | Raw log SHA-256 | Raw lines | Raw bytes | Raw gzip bytes | Raw gzip SHA-256 | Retention |
|---|---|---|---:|---|---|---:|---:|---:|---|---|
| run1 | AMD EPYC 9V74 80-Core Processor (4 logical cores; Linux; THP `[madvise]`) | `6a36cc2b5bf0f2aa2c7331cb300c3b0e99d83101` | 48059967914 | `c6748d007c8b12e797aac22e6e85225bf5d1076c7491ba787e91e9625a2fb574` | `4791389b23c6f36028c13a1f58e08cd55b42ddb0ce24aa5e6b3c2af393a7fecf` | 32400 | 147550252 | 3966953 | `418f95b83a497b42a2a96c21170d97a6918f07239e99d9f638f6df0a8c00124e` | 30 days |
| run2 | AMD EPYC 9V74 80-Core Processor (4 logical cores; Linux; THP `[madvise]`) | `6a36cc2b5bf0f2aa2c7331cb300c3b0e99d83101` | 48059978496 | `37c331a6f25790e41c3152b76b96cb3d01c51acfb09d866977f5ed88860262a0` | `d8622118c183cc429d44a89e0c446fbfbcd4707312872bfd69d5be6f2d50c0a3` | 32400 | 147549781 | 3976479 | `236f7ed268a2b966cfae2386e0464469551cc365329a06ab23ef3d73b1776eff` | 30 days |
| run3 | AMD EPYC 7763 64-Core Processor (4 logical cores; Linux; THP `[madvise]`) | `6a36cc2b5bf0f2aa2c7331cb300c3b0e99d83101` | 48059945351 | `0241f7fa6e17c28a6278625df6308585210bbfa0a6545566aae08c3130235a2f` | `91c014cd3282991546bd5fd53e4f52334a1f78ba6ee93f7ef9eb9e8a155f80ed` | 32400 | 147586984 | 3992975 | `aff4d36abe4490ae535091e0a0ab2586bd8bf48d9677ae464bb9441cff2f15cf` | 30 days |

## Paired timing ratios and intervals

Each row names its numerator and denominator. Values are geometric-mean paired ratios [95% CI] from that run's slot report.

### z1m-warm

| Run | Numerator arm | arm / mi | arm / sefer |
|---|---|---:|---:|
| run1 | sefer | 0.995 [0.990; 1.000] | 1.000 [1.000; 1.000] |
| run1 | sefer-alloc-only | 1.092 [1.076; 1.108] | 1.097 [1.085; 1.110] |
| run1 | sefer-realloc-move | 0.993 [0.987; 0.998] | 0.998 [0.996; 0.999] |
| run1 | sefer-usable-prefix | 1.093 [1.077; 1.108] | 1.098 [1.086; 1.110] |
| run2 | sefer | 0.986 [0.978; 0.995] | 1.000 [1.000; 1.000] |
| run2 | sefer-alloc-only | 1.071 [1.053; 1.088] | 1.086 [1.061; 1.111] |
| run2 | sefer-realloc-move | 0.986 [0.979; 0.994] | 1.000 [0.997; 1.003] |
| run2 | sefer-usable-prefix | 1.071 [1.052; 1.090] | 1.086 [1.059; 1.113] |
| run3 | sefer | 1.260 [1.255; 1.265] | 1.000 [1.000; 1.000] |
| run3 | sefer-alloc-only | 1.136 [1.130; 1.142] | 0.902 [0.896; 0.908] |
| run3 | sefer-realloc-move | 1.258 [1.255; 1.262] | 0.999 [0.996; 1.002] |
| run3 | sefer-usable-prefix | 1.136 [1.130; 1.141] | 0.902 [0.896; 0.907] |

### z1m-fresh

| Run | Numerator arm | arm / mi | arm / sefer |
|---|---|---:|---:|
| run1 | sefer | 1.094 [1.090; 1.097] | 1.000 [1.000; 1.000] |
| run1 | sefer-alloc-only | 1.132 [1.126; 1.138] | 1.035 [1.031; 1.039] |
| run1 | sefer-realloc-move | 1.087 [1.082; 1.091] | 0.994 [0.992; 0.995] |
| run1 | sefer-usable-prefix | 1.132 [1.127; 1.137] | 1.035 [1.031; 1.040] |
| run2 | sefer | 1.089 [1.079; 1.098] | 1.000 [1.000; 1.000] |
| run2 | sefer-alloc-only | 1.069 [1.059; 1.080] | 0.982 [0.964; 1.001] |
| run2 | sefer-realloc-move | 1.080 [1.070; 1.091] | 0.993 [0.990; 0.995] |
| run2 | sefer-usable-prefix | 1.070 [1.059; 1.081] | 0.983 [0.964; 1.002] |
| run3 | sefer | 1.331 [1.327; 1.335] | 1.000 [1.000; 1.000] |
| run3 | sefer-alloc-only | 1.093 [1.091; 1.095] | 0.821 [0.819; 0.824] |
| run3 | sefer-realloc-move | 1.326 [1.322; 1.330] | 0.996 [0.995; 0.997] |
| run3 | sefer-usable-prefix | 1.093 [1.091; 1.095] | 0.821 [0.819; 0.824] |

### realloc-x2-4mib-copied

| Run | Numerator arm | arm / mi | arm / sefer |
|---|---|---:|---:|
| run1 | sefer | 1.696 [1.617; 1.779] | 1.000 [1.000; 1.000] |
| run1 | sefer-alloc-only | 1.690 [1.606; 1.778] | 0.996 [0.991; 1.002] |
| run1 | sefer-realloc-move | 0.965 [0.919; 1.013] | 0.569 [0.564; 0.574] |
| run1 | sefer-usable-prefix | 1.042 [0.994; 1.092] | 0.614 [0.610; 0.618] |
| run2 | sefer | 1.732 [1.661; 1.806] | 1.000 [1.000; 1.000] |
| run2 | sefer-alloc-only | 1.731 [1.664; 1.800] | 0.999 [0.994; 1.004] |
| run2 | sefer-realloc-move | 1.005 [0.973; 1.037] | 0.580 [0.574; 0.586] |
| run2 | sefer-usable-prefix | 1.095 [1.058; 1.135] | 0.632 [0.627; 0.638] |
| run3 | sefer | 1.302 [1.291; 1.314] | 1.000 [1.000; 1.000] |
| run3 | sefer-alloc-only | 1.301 [1.286; 1.315] | 0.999 [0.994; 1.003] |
| run3 | sefer-realloc-move | 0.721 [0.714; 0.729] | 0.554 [0.551; 0.556] |
| run3 | sefer-usable-prefix | 0.811 [0.801; 0.822] | 0.623 [0.617; 0.629] |

### realloc-x1p25-1mib-copied

| Run | Numerator arm | arm / mi | arm / sefer |
|---|---|---:|---:|
| run1 | sefer | 1.590 [1.523; 1.661] | 1.000 [1.000; 1.000] |
| run1 | sefer-alloc-only | 1.596 [1.530; 1.665] | 1.003 [0.993; 1.014] |
| run1 | sefer-realloc-move | 1.609 [1.539; 1.682] | 1.012 [0.999; 1.025] |
| run1 | sefer-usable-prefix | 1.600 [1.534; 1.669] | 1.006 [0.993; 1.019] |
| run2 | sefer | 1.654 [1.553; 1.762] | 1.000 [1.000; 1.000] |
| run2 | sefer-alloc-only | 1.655 [1.574; 1.741] | 1.001 [0.981; 1.021] |
| run2 | sefer-realloc-move | 1.670 [1.581; 1.764] | 1.009 [0.996; 1.023] |
| run2 | sefer-usable-prefix | 1.671 [1.584; 1.763] | 1.010 [0.993; 1.028] |
| run3 | sefer | 1.393 [1.345; 1.444] | 1.000 [1.000; 1.000] |
| run3 | sefer-alloc-only | 1.392 [1.348; 1.437] | 0.999 [0.982; 1.017] |
| run3 | sefer-realloc-move | 1.401 [1.360; 1.444] | 1.006 [0.992; 1.019] |
| run3 | sefer-usable-prefix | 1.382 [1.332; 1.435] | 0.992 [0.977; 1.007] |

### realloc-x2-4mib-copied-warm

| Run | Numerator arm | arm / mi | arm / sefer |
|---|---|---:|---:|
| run1 | sefer | 3.108 [3.053; 3.164] | 1.000 [1.000; 1.000] |
| run1 | sefer-alloc-only | 3.109 [3.050; 3.169] | 1.000 [0.998; 1.002] |
| run1 | sefer-realloc-move | 1.624 [1.589; 1.661] | 0.523 [0.519; 0.526] |
| run1 | sefer-usable-prefix | 1.782 [1.750; 1.814] | 0.573 [0.570; 0.576] |
| run2 | sefer | 3.043 [2.949; 3.141] | 1.000 [1.000; 1.000] |
| run2 | sefer-alloc-only | 3.021 [2.931; 3.114] | 0.993 [0.985; 1.001] |
| run2 | sefer-realloc-move | 1.620 [1.578; 1.664] | 0.532 [0.528; 0.537] |
| run2 | sefer-usable-prefix | 1.795 [1.752; 1.840] | 0.590 [0.581; 0.599] |
| run3 | sefer | 2.250 [2.208; 2.293] | 1.000 [1.000; 1.000] |
| run3 | sefer-alloc-only | 2.265 [2.229; 2.302] | 1.007 [0.997; 1.016] |
| run3 | sefer-realloc-move | 1.132 [1.117; 1.148] | 0.503 [0.499; 0.508] |
| run3 | sefer-usable-prefix | 1.299 [1.274; 1.325] | 0.577 [0.573; 0.582] |

### realloc-x1p25-1mib-copied-warm

| Run | Numerator arm | arm / mi | arm / sefer |
|---|---|---:|---:|
| run1 | sefer | 1.629 [1.611; 1.647] | 1.000 [1.000; 1.000] |
| run1 | sefer-alloc-only | 1.630 [1.611; 1.649] | 1.001 [0.992; 1.009] |
| run1 | sefer-realloc-move | 1.639 [1.618; 1.661] | 1.006 [0.998; 1.015] |
| run1 | sefer-usable-prefix | 1.642 [1.619; 1.665] | 1.008 [0.995; 1.021] |
| run2 | sefer | 1.550 [1.490; 1.612] | 1.000 [1.000; 1.000] |
| run2 | sefer-alloc-only | 1.559 [1.499; 1.621] | 1.006 [0.995; 1.017] |
| run2 | sefer-realloc-move | 1.562 [1.514; 1.611] | 1.008 [0.992; 1.023] |
| run2 | sefer-usable-prefix | 1.545 [1.490; 1.603] | 0.997 [0.986; 1.008] |
| run3 | sefer | 1.423 [1.361; 1.488] | 1.000 [1.000; 1.000] |
| run3 | sefer-alloc-only | 1.411 [1.369; 1.454] | 0.991 [0.965; 1.018] |
| run3 | sefer-realloc-move | 1.400 [1.353; 1.447] | 0.983 [0.958; 1.010] |
| run3 | sefer-usable-prefix | 1.402 [1.364; 1.442] | 0.985 [0.965; 1.006] |

## Narrow realloc-move vs current sefer: x2 cells

Ratio is `sefer-realloc-move / sefer` (numerator / denominator); percent reduction is `100 × (1 − ratio)` with interval endpoints transformed as `[100×(1−CI high), 100×(1−CI low)]`. A positive reduction means the numerator arm is faster.

### realloc-x2-4mib-copied

| Run | Numerator / denominator | Ratio [95% CI] | Reduction [95% CI] |
|---|---|---:|---:|
| run1 | sefer-realloc-move / sefer | 0.569 [0.564; 0.574] | 43.1% [42.6%; 43.6%] |
| run2 | sefer-realloc-move / sefer | 0.580 [0.574; 0.586] | 42.0% [41.4%; 42.6%] |
| run3 | sefer-realloc-move / sefer | 0.554 [0.551; 0.556] | 44.6% [44.4%; 44.9%] |

### realloc-x2-4mib-copied-warm

| Run | Numerator / denominator | Ratio [95% CI] | Reduction [95% CI] |
|---|---|---:|---:|
| run1 | sefer-realloc-move / sefer | 0.523 [0.519; 0.526] | 47.7% [47.4%; 48.1%] |
| run2 | sefer-realloc-move / sefer | 0.532 [0.528; 0.537] | 46.8% [46.3%; 47.2%] |
| run3 | sefer-realloc-move / sefer | 0.503 [0.499; 0.508] | 49.7% [49.2%; 50.1%] |

## Unchanged comparison blocks

‘Unchanged’ identifies the requested comparison scope only; it does not assert performance equivalence. The two x1.25 Small-chain cells end at 96,256 B (~94 KiB), **not 1 MiB**. The z1m cells are included unchanged for context.

### realloc-x1p25-1mib-copied

| Run | Numerator / denominator | Ratio [95% CI] |
|---|---|---:|
| run1 | sefer / sefer | 1.000 [1.000; 1.000] |
| run1 | sefer-alloc-only / sefer | 1.003 [0.993; 1.014] |
| run1 | sefer-realloc-move / sefer | 1.012 [0.999; 1.025] |
| run1 | sefer-usable-prefix / sefer | 1.006 [0.993; 1.019] |
| run2 | sefer / sefer | 1.000 [1.000; 1.000] |
| run2 | sefer-alloc-only / sefer | 1.001 [0.981; 1.021] |
| run2 | sefer-realloc-move / sefer | 1.009 [0.996; 1.023] |
| run2 | sefer-usable-prefix / sefer | 1.010 [0.993; 1.028] |
| run3 | sefer / sefer | 1.000 [1.000; 1.000] |
| run3 | sefer-alloc-only / sefer | 0.999 [0.982; 1.017] |
| run3 | sefer-realloc-move / sefer | 1.006 [0.992; 1.019] |
| run3 | sefer-usable-prefix / sefer | 0.992 [0.977; 1.007] |

### realloc-x1p25-1mib-copied-warm

| Run | Numerator / denominator | Ratio [95% CI] |
|---|---|---:|
| run1 | sefer / sefer | 1.000 [1.000; 1.000] |
| run1 | sefer-alloc-only / sefer | 1.001 [0.992; 1.009] |
| run1 | sefer-realloc-move / sefer | 1.006 [0.998; 1.015] |
| run1 | sefer-usable-prefix / sefer | 1.008 [0.995; 1.021] |
| run2 | sefer / sefer | 1.000 [1.000; 1.000] |
| run2 | sefer-alloc-only / sefer | 1.006 [0.995; 1.017] |
| run2 | sefer-realloc-move / sefer | 1.008 [0.992; 1.023] |
| run2 | sefer-usable-prefix / sefer | 0.997 [0.986; 1.008] |
| run3 | sefer / sefer | 1.000 [1.000; 1.000] |
| run3 | sefer-alloc-only / sefer | 0.991 [0.965; 1.018] |
| run3 | sefer-realloc-move / sefer | 0.983 [0.958; 1.010] |
| run3 | sefer-usable-prefix / sefer | 0.985 [0.965; 1.006] |

### z1m-warm

| Run | Numerator / denominator | Ratio [95% CI] |
|---|---|---:|
| run1 | sefer / sefer | 1.000 [1.000; 1.000] |
| run1 | sefer-alloc-only / sefer | 1.097 [1.085; 1.110] |
| run1 | sefer-realloc-move / sefer | 0.998 [0.996; 0.999] |
| run1 | sefer-usable-prefix / sefer | 1.098 [1.086; 1.110] |
| run2 | sefer / sefer | 1.000 [1.000; 1.000] |
| run2 | sefer-alloc-only / sefer | 1.086 [1.061; 1.111] |
| run2 | sefer-realloc-move / sefer | 1.000 [0.997; 1.003] |
| run2 | sefer-usable-prefix / sefer | 1.086 [1.059; 1.113] |
| run3 | sefer / sefer | 1.000 [1.000; 1.000] |
| run3 | sefer-alloc-only / sefer | 0.902 [0.896; 0.908] |
| run3 | sefer-realloc-move / sefer | 0.999 [0.996; 1.002] |
| run3 | sefer-usable-prefix / sefer | 0.902 [0.896; 0.907] |

### z1m-fresh

| Run | Numerator / denominator | Ratio [95% CI] |
|---|---|---:|
| run1 | sefer / sefer | 1.000 [1.000; 1.000] |
| run1 | sefer-alloc-only / sefer | 1.035 [1.031; 1.039] |
| run1 | sefer-realloc-move / sefer | 0.994 [0.992; 0.995] |
| run1 | sefer-usable-prefix / sefer | 1.035 [1.031; 1.040] |
| run2 | sefer / sefer | 1.000 [1.000; 1.000] |
| run2 | sefer-alloc-only / sefer | 0.982 [0.964; 1.001] |
| run2 | sefer-realloc-move / sefer | 0.993 [0.990; 0.995] |
| run2 | sefer-usable-prefix / sefer | 0.983 [0.964; 1.002] |
| run3 | sefer / sefer | 1.000 [1.000; 1.000] |
| run3 | sefer-alloc-only / sefer | 0.821 [0.819; 0.824] |
| run3 | sefer-realloc-move / sefer | 0.996 [0.995; 0.997] |
| run3 | sefer-usable-prefix / sefer | 0.821 [0.819; 0.824] |

## Timed-phase medians

Probe-reported timed-phase medians; arm ordering is explicitly `mi`, `sefer`, `sefer-alloc-only`, `sefer-realloc-move`, `sefer-usable-prefix`. Units: minflt (faults), stime (µs), RSS delta (KiB), AnonHugePages delta/end (KiB).

| Run | Cell | Measure | mi | sefer | sefer-alloc-only | sefer-realloc-move | sefer-usable-prefix |
|---|---|---|---:|---:|---:|---:|---:|
| run1 | z1m-warm | minflt (faults) | 25 | 16130 | 2 | 16130 | 2 |
| run1 | z1m-warm | stime (µs) | 1488 | 21959.5 | 379 | 21965 | 345.5 |
| run1 | z1m-warm | RSS delta (KiB) | 27424 | 64516 | 4 | 64516 | 4 |
| run1 | z1m-warm | AnonHugePages delta (KiB) | 26624 | 0 | 0 | 0 | 0 |
| run1 | z1m-warm | AnonHugePages end (KiB) | 98304 | 0 | 131072 | 0 | 131072 |
| run1 | z1m-fresh | minflt (faults) | 74 | 33782 | 265 | 33783 | 265 |
| run1 | z1m-fresh | stime (µs) | 6716 | 44991 | 22196 | 43845.5 | 22207 |
| run1 | z1m-fresh | RSS delta (KiB) | 140084 | 131640 | 260160 | 131644 | 260160 |
| run1 | z1m-fresh | AnonHugePages delta (KiB) | 139264 | 0 | 260096 | 0 | 260096 |
| run1 | z1m-fresh | AnonHugePages end (KiB) | 143360 | 0 | 262144 | 0 | 262144 |
| run1 | realloc-x2-4mib-copied | minflt (faults) | 8 | 1099 | 1099 | 588 | 588 |
| run1 | realloc-x2-4mib-copied | stime (µs) | 873 | 1465.5 | 1459 | 870 | 934 |
| run1 | realloc-x2-4mib-copied | RSS delta (KiB) | 14340 | 2388 | 2388 | 4432 | 6476 |
| run1 | realloc-x2-4mib-copied | AnonHugePages delta (KiB) | 14336 | 0 | 0 | 4096 | 6144 |
| run1 | realloc-x2-4mib-copied | AnonHugePages end (KiB) | 18432 | 0 | 0 | 4096 | 6144 |
| run1 | realloc-x1p25-1mib-copied | minflt (faults) | 1 | 143 | 143 | 143 | 143 |
| run1 | realloc-x1p25-1mib-copied | stime (µs) | 195 | 286 | 288 | 288 | 287 |
| run1 | realloc-x1p25-1mib-copied | RSS delta (KiB) | 2048 | 536 | 536 | 536 | 536 |
| run1 | realloc-x1p25-1mib-copied | AnonHugePages delta (KiB) | 2048 | 0 | 0 | 0 | 0 |
| run1 | realloc-x1p25-1mib-copied | AnonHugePages end (KiB) | 6144 | 0 | 0 | 0 | 0 |
| run1 | realloc-x2-4mib-copied-warm | minflt (faults) | 3 | 999 | 999 | 488 | 488 |
| run1 | realloc-x2-4mib-copied-warm | stime (µs) | 474 | 1340 | 1339 | 743 | 809 |
| run1 | realloc-x2-4mib-copied-warm | RSS delta (KiB) | 6144 | 2096 | 2096 | 4140 | 6184 |
| run1 | realloc-x2-4mib-copied-warm | AnonHugePages delta (KiB) | 6144 | 0 | 0 | 4096 | 6144 |
| run1 | realloc-x2-4mib-copied-warm | AnonHugePages end (KiB) | 18432 | 0 | 0 | 4096 | 6144 |
| run1 | realloc-x1p25-1mib-copied-warm | minflt (faults) | 1 | 128 | 128 | 128 | 128 |
| run1 | realloc-x1p25-1mib-copied-warm | stime (µs) | 206 | 284 | 284 | 286 | 286 |
| run1 | realloc-x1p25-1mib-copied-warm | RSS delta (KiB) | 2048 | 492 | 492 | 492 | 492 |
| run1 | realloc-x1p25-1mib-copied-warm | AnonHugePages delta (KiB) | 2048 | 0 | 0 | 0 | 0 |
| run1 | realloc-x1p25-1mib-copied-warm | AnonHugePages end (KiB) | 14336 | 0 | 0 | 0 | 0 |
| run2 | z1m-warm | minflt (faults) | 25 | 16130 | 2 | 16130 | 2 |
| run2 | z1m-warm | stime (µs) | 1495 | 21972.5 | 243.5 | 21296.5 | 226 |
| run2 | z1m-warm | RSS delta (KiB) | 27424 | 64516 | 4 | 64516 | 4 |
| run2 | z1m-warm | AnonHugePages delta (KiB) | 26624 | 0 | 0 | 0 | 0 |
| run2 | z1m-warm | AnonHugePages end (KiB) | 98304 | 0 | 131072 | 0 | 131072 |
| run2 | z1m-fresh | minflt (faults) | 74 | 33783 | 264 | 33782 | 265 |
| run2 | z1m-fresh | stime (µs) | 6742 | 44799 | 22801 | 43616 | 22798 |
| run2 | z1m-fresh | RSS delta (KiB) | 140084 | 131644 | 260160 | 131640 | 260160 |
| run2 | z1m-fresh | AnonHugePages delta (KiB) | 139264 | 0 | 260096 | 0 | 260096 |
| run2 | z1m-fresh | AnonHugePages end (KiB) | 143360 | 0 | 262144 | 0 | 262144 |
| run2 | realloc-x2-4mib-copied | minflt (faults) | 8 | 1099 | 1099 | 588 | 588 |
| run2 | realloc-x2-4mib-copied | stime (µs) | 837 | 1467 | 1462 | 884 | 958 |
| run2 | realloc-x2-4mib-copied | RSS delta (KiB) | 14340 | 2388 | 2388 | 4432 | 6476 |
| run2 | realloc-x2-4mib-copied | AnonHugePages delta (KiB) | 14336 | 0 | 0 | 4096 | 6144 |
| run2 | realloc-x2-4mib-copied | AnonHugePages end (KiB) | 18432 | 0 | 0 | 4096 | 6144 |
| run2 | realloc-x1p25-1mib-copied | minflt (faults) | 1 | 143 | 143 | 143 | 143 |
| run2 | realloc-x1p25-1mib-copied | stime (µs) | 188 | 285 | 286 | 286 | 286 |
| run2 | realloc-x1p25-1mib-copied | RSS delta (KiB) | 2048 | 536 | 536 | 536 | 536 |
| run2 | realloc-x1p25-1mib-copied | AnonHugePages delta (KiB) | 2048 | 0 | 0 | 0 | 0 |
| run2 | realloc-x1p25-1mib-copied | AnonHugePages end (KiB) | 6144 | 0 | 0 | 0 | 0 |
| run2 | realloc-x2-4mib-copied-warm | minflt (faults) | 3 | 999 | 999 | 488 | 488 |
| run2 | realloc-x2-4mib-copied-warm | stime (µs) | 488 | 1346.5 | 1342 | 761 | 831 |
| run2 | realloc-x2-4mib-copied-warm | RSS delta (KiB) | 6144 | 2096 | 2096 | 4140 | 6184 |
| run2 | realloc-x2-4mib-copied-warm | AnonHugePages delta (KiB) | 6144 | 0 | 0 | 4096 | 6144 |
| run2 | realloc-x2-4mib-copied-warm | AnonHugePages end (KiB) | 18432 | 0 | 0 | 4096 | 6144 |
| run2 | realloc-x1p25-1mib-copied-warm | minflt (faults) | 1 | 128 | 128 | 128 | 128 |
| run2 | realloc-x1p25-1mib-copied-warm | stime (µs) | 215 | 285 | 284 | 284 | 283 |
| run2 | realloc-x1p25-1mib-copied-warm | RSS delta (KiB) | 2048 | 492 | 492 | 492 | 492 |
| run2 | realloc-x1p25-1mib-copied-warm | AnonHugePages delta (KiB) | 2048 | 0 | 0 | 0 | 0 |
| run2 | realloc-x1p25-1mib-copied-warm | AnonHugePages end (KiB) | 14336 | 0 | 0 | 0 | 0 |
| run3 | z1m-warm | minflt (faults) | 25 | 16130 | 2 | 16130 | 2 |
| run3 | z1m-warm | stime (µs) | 1708.5 | 24848 | 236 | 24991 | 228.5 |
| run3 | z1m-warm | RSS delta (KiB) | 27424 | 64516 | 4 | 64516 | 4 |
| run3 | z1m-warm | AnonHugePages delta (KiB) | 26624 | 0 | 0 | 0 | 0 |
| run3 | z1m-warm | AnonHugePages end (KiB) | 98304 | 0 | 131072 | 0 | 131072 |
| run3 | z1m-fresh | minflt (faults) | 74 | 33782 | 264 | 33782 | 264 |
| run3 | z1m-fresh | stime (µs) | 8574 | 52269 | 30694 | 50927.5 | 30714 |
| run3 | z1m-fresh | RSS delta (KiB) | 140084 | 131640 | 260156 | 131640 | 260156 |
| run3 | z1m-fresh | AnonHugePages delta (KiB) | 139264 | 0 | 260096 | 0 | 260096 |
| run3 | z1m-fresh | AnonHugePages end (KiB) | 143360 | 0 | 262144 | 0 | 262144 |
| run3 | realloc-x2-4mib-copied | minflt (faults) | 8 | 1099 | 1099 | 588 | 588 |
| run3 | realloc-x2-4mib-copied | stime (µs) | 1140 | 1490 | 1486 | 884.5 | 984 |
| run3 | realloc-x2-4mib-copied | RSS delta (KiB) | 14340 | 2388 | 2388 | 4432 | 6476 |
| run3 | realloc-x2-4mib-copied | AnonHugePages delta (KiB) | 14336 | 0 | 0 | 4096 | 6144 |
| run3 | realloc-x2-4mib-copied | AnonHugePages end (KiB) | 18432 | 0 | 0 | 4096 | 6144 |
| run3 | realloc-x1p25-1mib-copied | minflt (faults) | 1 | 143 | 143 | 143 | 143 |
| run3 | realloc-x1p25-1mib-copied | stime (µs) | 271 | 334 | 333 | 334 | 334 |
| run3 | realloc-x1p25-1mib-copied | RSS delta (KiB) | 2048 | 536 | 536 | 536 | 536 |
| run3 | realloc-x1p25-1mib-copied | AnonHugePages delta (KiB) | 2048 | 0 | 0 | 0 | 0 |
| run3 | realloc-x1p25-1mib-copied | AnonHugePages end (KiB) | 6144 | 0 | 0 | 0 | 0 |
| run3 | realloc-x2-4mib-copied-warm | minflt (faults) | 3 | 999 | 999 | 488 | 488 |
| run3 | realloc-x2-4mib-copied-warm | stime (µs) | 654 | 1372 | 1368.5 | 760 | 861 |
| run3 | realloc-x2-4mib-copied-warm | RSS delta (KiB) | 6144 | 2096 | 2096 | 4140 | 6184 |
| run3 | realloc-x2-4mib-copied-warm | AnonHugePages delta (KiB) | 6144 | 0 | 0 | 4096 | 6144 |
| run3 | realloc-x2-4mib-copied-warm | AnonHugePages end (KiB) | 18432 | 0 | 0 | 4096 | 6144 |
| run3 | realloc-x1p25-1mib-copied-warm | minflt (faults) | 1 | 128 | 128 | 128 | 128 |
| run3 | realloc-x1p25-1mib-copied-warm | stime (µs) | 266 | 337 | 336 | 335 | 335.5 |
| run3 | realloc-x1p25-1mib-copied-warm | RSS delta (KiB) | 2048 | 492 | 492 | 492 | 492 |
| run3 | realloc-x1p25-1mib-copied-warm | AnonHugePages delta (KiB) | 2048 | 0 | 0 | 0 | 0 |
| run3 | realloc-x1p25-1mib-copied-warm | AnonHugePages end (KiB) | 14336 | 0 | 0 | 0 | 0 |

## Activation totals per Sefer arm

Totals are report-observed activation telemetry, presented by shoulder/origin; bytes are submitted bytes.

| Run | Shoulder / origin (arm) | Alloc attempts | Alloc bytes | realloc_move attempts | realloc_move bytes |
|---|---|---:|---:|---:|---:|
| run1 | default / none (`sefer`) | 0 | 0 | 0 | 0 |
| run1 | alloc-only / alloc (`sefer-alloc-only`) | 266760 | 1118872535040 | 0 | 0 |
| run1 | realloc-move / payload-prefix (`sefer-realloc-move`) | 0 | 0 | 2160 | 9059696640 |
| run1 | usable-prefix / alloc + usable-prefix realloc_move (`sefer-usable-prefix`) | 266760 | 1118872535040 | 2160 | 18119393280 |
| run2 | default / none (`sefer`) | 0 | 0 | 0 | 0 |
| run2 | alloc-only / alloc (`sefer-alloc-only`) | 266760 | 1118872535040 | 0 | 0 |
| run2 | realloc-move / payload-prefix (`sefer-realloc-move`) | 0 | 0 | 2160 | 9059696640 |
| run2 | usable-prefix / alloc + usable-prefix realloc_move (`sefer-usable-prefix`) | 266760 | 1118872535040 | 2160 | 18119393280 |
| run3 | default / none (`sefer`) | 0 | 0 | 0 | 0 |
| run3 | alloc-only / alloc (`sefer-alloc-only`) | 266760 | 1118872535040 | 0 | 0 |
| run3 | realloc-move / payload-prefix (`sefer-realloc-move`) | 0 | 0 | 2160 | 9059696640 |
| run3 | usable-prefix / alloc + usable-prefix realloc_move (`sefer-usable-prefix`) | 266760 | 1118872535040 | 2160 | 18119393280 |

## Input-checked findings

Assertions verified against every run: `sefer-realloc-move / sefer` 95% CIs are entirely below 1 for both cold and warm x2 cells (6/6 run×cell intervals); the same numerator/denominator CIs contain 1 for both x1.25 cells (6/6).

For `sefer-usable-prefix / sefer` over all 18 run×cell ensembles, computed intervals are 8 below 1, 7 containing 1, and 3 above 1. Classification is based on the full reported CI, not point estimate.

Chain endpoint checks: x2 = 4,194,304 B; x1.25 = 96,256 B (~94 KiB, not 1 MiB). No performance claim is made beyond the observed input intervals.
