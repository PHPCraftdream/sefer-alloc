All figures are derived by `p316_summary.mjs` from the committed per-run records; ratios are geometric means of eight paired repetitions with a 95% interval, below 1 the first named arm is faster; resident sets are medians of the eight runs in MiB.

Time per operation, `sefer_thp2` / `sefer` and `sefer_thp4` / `sefer` (the lowered minimum against the shipped 8 MiB):

| host | THP | scenario | thp2 / sefer | thp4 / sefer |
|---|---|---|---:|---:|
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | wild | 1.027 [0.978; 1.079] | 0.998 [0.981; 1.016] |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | phase | 0.990 [0.974; 1.007] | 1.003 [0.990; 1.015] |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | large | 1.197 [1.180; 1.215] | 1.123 [1.105; 1.141] |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | grow64 | 0.994 [0.966; 1.022] | 0.982 [0.963; 1.002] |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | growmix | 0.991 [0.976; 1.006] | 0.994 [0.980; 1.008] |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | wild | 1.612 [1.537; 1.690] | 1.007 [0.987; 1.028] |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | phase | 1.301 [1.274; 1.330] | 1.003 [0.993; 1.013] |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | large | 1.531 [1.509; 1.554] | 1.178 [1.153; 1.203] |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | grow64 | 1.006 [0.995; 1.017] | 0.998 [0.986; 1.011] |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | growmix | 1.002 [0.997; 1.007] | 0.999 [0.993; 1.006] |
| Intel(R) Xeon(R) 6975P-C | madvise | wild | 1.019 [0.987; 1.053] | 1.026 [0.936; 1.125] |
| Intel(R) Xeon(R) 6975P-C | madvise | phase | 0.981 [0.949; 1.015] | 0.988 [0.953; 1.023] |
| Intel(R) Xeon(R) 6975P-C | madvise | large | 1.199 [1.185; 1.212] | 1.131 [1.109; 1.154] |
| Intel(R) Xeon(R) 6975P-C | madvise | grow64 | 1.000 [0.994; 1.006] | 1.000 [0.991; 1.008] |
| Intel(R) Xeon(R) 6975P-C | madvise | growmix | 1.003 [0.994; 1.011] | 1.004 [0.992; 1.016] |
| Intel(R) Xeon(R) 6975P-C | always | wild | 1.643 [1.595; 1.691] | 1.001 [0.991; 1.012] |
| Intel(R) Xeon(R) 6975P-C | always | phase | 1.325 [1.303; 1.347] | 1.004 [0.993; 1.015] |
| Intel(R) Xeon(R) 6975P-C | always | large | 1.528 [1.517; 1.540] | 1.185 [1.164; 1.207] |
| Intel(R) Xeon(R) 6975P-C | always | grow64 | 1.001 [0.989; 1.012] | 1.057 [0.925; 1.209] |
| Intel(R) Xeon(R) 6975P-C | always | growmix | 0.996 [0.989; 1.004] | 0.997 [0.981; 1.012] |
| AMD EPYC 9V74 80-Core Processor | madvise | wild | 0.982 [0.950; 1.015] | 1.000 [0.987; 1.013] |
| AMD EPYC 9V74 80-Core Processor | madvise | phase | 0.989 [0.966; 1.013] | 0.992 [0.974; 1.010] |
| AMD EPYC 9V74 80-Core Processor | madvise | large | 1.026 [1.016; 1.036] | 1.038 [1.024; 1.052] |
| AMD EPYC 9V74 80-Core Processor | madvise | grow64 | 1.003 [0.981; 1.025] | 0.996 [0.986; 1.005] |
| AMD EPYC 9V74 80-Core Processor | madvise | growmix | 0.997 [0.988; 1.006] | 1.009 [0.986; 1.032] |
| AMD EPYC 9V74 80-Core Processor | always | wild | 0.968 [0.934; 1.004] | 0.993 [0.988; 0.998] |
| AMD EPYC 9V74 80-Core Processor | always | phase | 1.051 [1.039; 1.064] | 1.031 [0.980; 1.085] |
| AMD EPYC 9V74 80-Core Processor | always | large | 1.099 [1.084; 1.114] | 1.050 [1.039; 1.060] |
| AMD EPYC 9V74 80-Core Processor | always | grow64 | 0.995 [0.976; 1.014] | 0.996 [0.974; 1.018] |
| AMD EPYC 9V74 80-Core Processor | always | growmix | 1.009 [0.982; 1.036] | 0.995 [0.989; 1.002] |

Peak resident set, `sefer` against the two lowered-minimum arms (MiB, ratio to `sefer` in brackets) and `mi`:

| host | THP | scenario | sefer | thp2 | thp4 | mi | AnonHugePages at the peak sefer / thp2 / thp4 / mi |
|---|---|---|---:|---:|---:|---:|---|
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | wild | 119 | 183 (1.54) | 119 (1.00) | 421 | 88 / 156 / 88 / 416 |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | phase | 314 | 314 (1.00) | 314 (1.00) | 547 | 296 / 296 / 296 / 542 |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | large | 528 | 681 (1.29) | 627 (1.19) | 1228 | 510 / 666 / 610 / 1224 |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | grow64 | 1304 | 1304 (1.00) | 1304 (1.00) | 1162 | 1164 / 1164 / 1164 / 1030 |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | growmix | 1305 | 1305 (1.00) | 1305 (1.00) | 1162 | 1270 / 1270 / 1270 / 1136 |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | wild | 123 | 1126 (9.13) | 133 (1.07) | 421 | 92 / 1106 / 102 / 416 |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | phase | 316 | 1016 (3.21) | 316 (1.00) | 547 | 300 / 1010 / 300 / 542 |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | large | 732 | 1261 (1.72) | 906 (1.24) | 1228 | 716 / 1256 / 892 / 1224 |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | grow64 | 1305 | 1305 (1.00) | 1305 (1.00) | 1162 | 1294 / 1294 / 1294 / 1156 |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | growmix | 1308 | 1308 (1.00) | 1308 (1.00) | 1164 | 1296 / 1296 / 1296 / 1142 |
| Intel(R) Xeon(R) 6975P-C | madvise | wild | 119 | 184 (1.54) | 119 (1.00) | 421 | 88 / 156 / 88 / 416 |
| Intel(R) Xeon(R) 6975P-C | madvise | phase | 314 | 314 (1.00) | 314 (1.00) | 547 | 296 / 296 / 296 / 542 |
| Intel(R) Xeon(R) 6975P-C | madvise | large | 528 | 681 (1.29) | 627 (1.19) | 1228 | 510 / 666 / 610 / 1224 |
| Intel(R) Xeon(R) 6975P-C | madvise | grow64 | 1304 | 1304 (1.00) | 1304 (1.00) | 1162 | 1164 / 1164 / 1164 / 1030 |
| Intel(R) Xeon(R) 6975P-C | madvise | growmix | 1305 | 1305 (1.00) | 1305 (1.00) | 1162 | 1270 / 1270 / 1270 / 1136 |
| Intel(R) Xeon(R) 6975P-C | always | wild | 124 | 1126 (9.12) | 133 (1.07) | 421 | 92 / 1106 / 102 / 416 |
| Intel(R) Xeon(R) 6975P-C | always | phase | 316 | 1016 (3.21) | 316 (1.00) | 547 | 300 / 1010 / 300 / 542 |
| Intel(R) Xeon(R) 6975P-C | always | large | 733 | 1261 (1.72) | 906 (1.24) | 1228 | 716 / 1256 / 892 / 1224 |
| Intel(R) Xeon(R) 6975P-C | always | grow64 | 1305 | 1305 (1.00) | 1305 (1.00) | 1162 | 1294 / 1294 / 1294 / 1156 |
| Intel(R) Xeon(R) 6975P-C | always | growmix | 1308 | 1308 (1.00) | 1308 (1.00) | 1164 | 1296 / 1296 / 1296 / 1142 |
| AMD EPYC 9V74 80-Core Processor | madvise | wild | 119 | 184 (1.54) | 119 (1.00) | 421 | 88 / 156 / 88 / 416 |
| AMD EPYC 9V74 80-Core Processor | madvise | phase | 314 | 314 (1.00) | 314 (1.00) | 547 | 296 / 296 / 296 / 542 |
| AMD EPYC 9V74 80-Core Processor | madvise | large | 528 | 681 (1.29) | 627 (1.19) | 1228 | 510 / 666 / 610 / 1224 |
| AMD EPYC 9V74 80-Core Processor | madvise | grow64 | 1304 | 1304 (1.00) | 1304 (1.00) | 1162 | 1164 / 1164 / 1164 / 1030 |
| AMD EPYC 9V74 80-Core Processor | madvise | growmix | 1305 | 1305 (1.00) | 1305 (1.00) | 1162 | 1270 / 1270 / 1270 / 1136 |
| AMD EPYC 9V74 80-Core Processor | always | wild | 123 | 1126 (9.13) | 133 (1.08) | 421 | 92 / 1106 / 102 / 416 |
| AMD EPYC 9V74 80-Core Processor | always | phase | 316 | 1016 (3.21) | 316 (1.00) | 547 | 300 / 1010 / 300 / 542 |
| AMD EPYC 9V74 80-Core Processor | always | large | 732 | 1261 (1.72) | 906 (1.24) | 1228 | 716 / 1256 / 892 / 1224 |
| AMD EPYC 9V74 80-Core Processor | always | grow64 | 1305 | 1305 (1.00) | 1305 (1.00) | 1162 | 1294 / 1294 / 1294 / 1156 |
| AMD EPYC 9V74 80-Core Processor | always | growmix | 1308 | 1308 (1.00) | 1308 (1.00) | 1164 | 1296 / 1296 / 1296 / 1142 |

Preregistered criteria (candidate GO needs, in every target scenario: time ratio at most 0.8 with the upper interval bound below 1, and peak resident set growth at most 1.1 of `sefer` and at most 64 MiB absolute):

| host | THP | scenario | arm | time ratio | time criterion | peak RSS delta (MiB) | peak RSS ratio | memory criterion | cell |
|---|---|---|---|---:|---|---:|---:|---|---|
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | wild | sefer_thp2 | 1.027 [0.978; 1.079] | not met | 64 | 1.54 | not met | REJECT |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | wild | sefer_thp4 | 0.998 [0.981; 1.016] | not met | -0 | 1.00 | met | REJECT |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | phase | sefer_thp2 | 0.990 [0.974; 1.007] | not met | 0 | 1.00 | met | REJECT |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | phase | sefer_thp4 | 1.003 [0.990; 1.015] | not met | -0 | 1.00 | met | REJECT |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | large | sefer_thp2 | 1.197 [1.180; 1.215] | not met | 153 | 1.29 | not met | REJECT |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | madvise | large | sefer_thp4 | 1.123 [1.105; 1.141] | not met | 99 | 1.19 | not met | REJECT |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | wild | sefer_thp2 | 1.612 [1.537; 1.690] | not met | 1003 | 9.13 | not met | REJECT |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | wild | sefer_thp4 | 1.007 [0.987; 1.028] | not met | 9 | 1.07 | met | REJECT |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | phase | sefer_thp2 | 1.301 [1.274; 1.330] | not met | 700 | 3.21 | not met | REJECT |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | phase | sefer_thp4 | 1.003 [0.993; 1.013] | not met | -0 | 1.00 | met | REJECT |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | large | sefer_thp2 | 1.531 [1.509; 1.554] | not met | 529 | 1.72 | not met | REJECT |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | always | large | sefer_thp4 | 1.178 [1.153; 1.203] | not met | 174 | 1.24 | not met | REJECT |
| Intel(R) Xeon(R) 6975P-C | madvise | wild | sefer_thp2 | 1.019 [0.987; 1.053] | not met | 64 | 1.54 | not met | REJECT |
| Intel(R) Xeon(R) 6975P-C | madvise | wild | sefer_thp4 | 1.026 [0.936; 1.125] | not met | 0 | 1.00 | met | REJECT |
| Intel(R) Xeon(R) 6975P-C | madvise | phase | sefer_thp2 | 0.981 [0.949; 1.015] | not met | -0 | 1.00 | met | REJECT |
| Intel(R) Xeon(R) 6975P-C | madvise | phase | sefer_thp4 | 0.988 [0.953; 1.023] | not met | -0 | 1.00 | met | REJECT |
| Intel(R) Xeon(R) 6975P-C | madvise | large | sefer_thp2 | 1.199 [1.185; 1.212] | not met | 153 | 1.29 | not met | REJECT |
| Intel(R) Xeon(R) 6975P-C | madvise | large | sefer_thp4 | 1.131 [1.109; 1.154] | not met | 99 | 1.19 | not met | REJECT |
| Intel(R) Xeon(R) 6975P-C | always | wild | sefer_thp2 | 1.643 [1.595; 1.691] | not met | 1003 | 9.12 | not met | REJECT |
| Intel(R) Xeon(R) 6975P-C | always | wild | sefer_thp4 | 1.001 [0.991; 1.012] | not met | 9 | 1.07 | met | REJECT |
| Intel(R) Xeon(R) 6975P-C | always | phase | sefer_thp2 | 1.325 [1.303; 1.347] | not met | 700 | 3.21 | not met | REJECT |
| Intel(R) Xeon(R) 6975P-C | always | phase | sefer_thp4 | 1.004 [0.993; 1.015] | not met | -0 | 1.00 | met | REJECT |
| Intel(R) Xeon(R) 6975P-C | always | large | sefer_thp2 | 1.528 [1.517; 1.540] | not met | 529 | 1.72 | not met | REJECT |
| Intel(R) Xeon(R) 6975P-C | always | large | sefer_thp4 | 1.185 [1.164; 1.207] | not met | 174 | 1.24 | not met | REJECT |
| AMD EPYC 9V74 80-Core Processor | madvise | wild | sefer_thp2 | 0.982 [0.950; 1.015] | not met | 64 | 1.54 | not met | REJECT |
| AMD EPYC 9V74 80-Core Processor | madvise | wild | sefer_thp4 | 1.000 [0.987; 1.013] | not met | -0 | 1.00 | met | REJECT |
| AMD EPYC 9V74 80-Core Processor | madvise | phase | sefer_thp2 | 0.989 [0.966; 1.013] | not met | 0 | 1.00 | met | REJECT |
| AMD EPYC 9V74 80-Core Processor | madvise | phase | sefer_thp4 | 0.992 [0.974; 1.010] | not met | 0 | 1.00 | met | REJECT |
| AMD EPYC 9V74 80-Core Processor | madvise | large | sefer_thp2 | 1.026 [1.016; 1.036] | not met | 153 | 1.29 | not met | REJECT |
| AMD EPYC 9V74 80-Core Processor | madvise | large | sefer_thp4 | 1.038 [1.024; 1.052] | not met | 99 | 1.19 | not met | REJECT |
| AMD EPYC 9V74 80-Core Processor | always | wild | sefer_thp2 | 0.968 [0.934; 1.004] | not met | 1003 | 9.13 | not met | REJECT |
| AMD EPYC 9V74 80-Core Processor | always | wild | sefer_thp4 | 0.993 [0.988; 0.998] | not met | 9 | 1.08 | met | REJECT |
| AMD EPYC 9V74 80-Core Processor | always | phase | sefer_thp2 | 1.051 [1.039; 1.064] | not met | 700 | 3.21 | not met | REJECT |
| AMD EPYC 9V74 80-Core Processor | always | phase | sefer_thp4 | 1.031 [0.980; 1.085] | not met | 0 | 1.00 | met | REJECT |
| AMD EPYC 9V74 80-Core Processor | always | large | sefer_thp2 | 1.099 [1.084; 1.114] | not met | 529 | 1.72 | not met | REJECT |
| AMD EPYC 9V74 80-Core Processor | always | large | sefer_thp4 | 1.050 [1.039; 1.060] | not met | 174 | 1.24 | not met | REJECT |

Cells: 36; time criterion met in 0; memory criterion violated in 21; passing cells 0. Candidate GO needs every cell to pass: REJECT.
