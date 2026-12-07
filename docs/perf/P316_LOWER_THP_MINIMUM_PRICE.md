# P316 — a lower `huge_page_block_min_bytes` buys no time on G1 and costs resident set; the preregistered criteria reject it on all three hosts

`bench` — measurement only. This report changes no code, no default and no feature. P315 (`docs/perf/P315_THP_ADVICE_LEVER.md`) found that a huge-page configuration (`huge_page_mode` Always, a lower block minimum) makes the x2 realloc chain up to 4 MiB 1.4 to 2 times faster than the shipped default, and left the decision about the default minimum (8 MiB) open until the resident-set price is known on the sparse-touch scenarios that motivated it (P290). This report measures that price with the judge of PR 422 (`examples/g1_wild_judge`, arms `sefer` (default), `sefer_thp2` and `sefer_thp4` (Always with a 2 and 4 MiB minimum), `mi`; scenarios `wild`, `phase`, `large` and the controls `grow64`, `growmix`; seed 1, scale 1) under system THP `madvise` (the hosted default) and `always`, eight repetitions per cell in two balanced Williams squares, 320 launches per run, three runs on three hosts. The acceptance criteria were fixed in the reducer and in `docs/research/316_thp_min_cost_judge.md` before any data. The decision stays with the owner.

## 0. Verdict

1. **The preregistered criteria reject the lower minimum.** Candidate GO needs, in every target scenario and arm, a time ratio of at most 0.80 with the upper 95% bound below 1, and a peak resident-set growth of at most 1.10 of `sefer` and at most 64 MiB. Of the 36 cells (3 hosts, 2 THP modes, 3 target scenarios, 2 arms) the time criterion is met in none, the memory criterion is violated in 21, and no cell passes (section 2, last table).
2. **Under `madvise`, the hosted default, there is no time gain on G1 and `large` gets slower.** For `sefer_thp2`, `wild` is at 1.027, 1.019 and 0.982 and `phase` at 0.990, 0.981 and 0.989 of the default (all intervals contain 1); `large` is 1.197 [1.180; 1.215] and 1.199 [1.185; 1.212] on the two Intel hosts and 1.026 [1.016; 1.036] on the AMD host. The controls `grow64` and `growmix` do not move.
3. **The resident-set price under `madvise`:** `wild` grows by 54% (119 to 183 or 184 MiB, 64 or 65 MiB more) for `sefer_thp2`, `large` by 29% (528 to 681 MiB), `phase` not at all; for `sefer_thp4` `wild` and `phase` do not move and `large` grows by 19% (627 MiB) and is slower by 1.123, 1.131 and 1.038.
4. **Under `always`, a 2 MiB minimum brings back the regression that the Large no-hugepage policy of PR 394 removed** (P290, P303): peak resident set of `wild` 123 to 1126 MiB (9.1 times), `phase` 316 to 1016 MiB (3.2 times), `large` 732 to 1261 MiB (1.7 times) on all three hosts; on the two Intel hosts the time is 1.612 [1.537; 1.690] and 1.643 [1.595; 1.691] of the default for `wild`, 1.301 and 1.325 for `phase` and 1.531 and 1.528 for `large`; on the AMD host the time penalty is smaller (0.968 [0.934; 1.004] for `wild`, 1.051 for `phase`, 1.099 for `large`) but the resident-set price is the same. A 4 MiB minimum leaves `wild` and `phase` unchanged under `always` and costs 24% of resident set on `large` (906 MiB) with a time ratio of 1.178 and 1.185 on the Intel hosts.
5. **So the x2 realloc chain gain of P315 does not come free on G1.** The shipped default of 8 MiB stays; the question that remains is a targeted construction (for example advice only for blocks that grow through realloc, not for fresh allocations) which this slot does not measure.
6. **Context against mimalloc (medians, not paired):** the peak resident set of mimalloc in `wild` is 421 MiB against 119 MiB of Sefer and in `phase` 542 MiB against 314 MiB; Sefer's memory is far below mimalloc's, so memory is not the constraint on the time gap that P288 and P292 measured; it is the constraint on this lever.
7. **Limits.** Seed 1 and scale 1 only (P292 found that the `wild` gap depends on the heap size, so other scales and seeds may move the numbers); hosted virtual machines; two Intel hosts and one AMD host, the pool chose them; the `smaps` snapshot of repetition 1 adds sampling overhead to that repetition; `AnonHugePages` is residency evidence, not an attribution; no tail latency, no long-lived process, no installed `#[global_allocator]`. **Not measured:** a targeted realloc-only construction, scales and seeds beyond 1.

## 1. What was measured

Measurement branch `p316-measure-20261207` (workflow slot `g1-leafpool-paired.yml`, manual dispatch; head `7d045cafa51878090d157002182a53a17576b769`; the slot as it ran is `docs/perf/p316/measurement_branch.patch`), three dispatches of the same head: runs `47721785783` (Intel Xeon Platinum 8370C), `47721790689` (Intel Xeon 6975P-C) and `47721795433` (AMD EPYC 9V74). One release build of `g1_wild_judge` with `--features production`; the slot sets the system THP mode through `sudo tee`, and the driver reads it back before and after every launch (a drift or a mismatch rejects the run); per (mode, scenario, repetition) the four arms launch in one row of a balanced Williams square; ratios are per-repetition paired, geometric mean, 95% Student-t interval (eight repetitions, 7 degrees of freedom); resident sets are medians of the eight runs.

1. **Config oracle.** Both lowered-minimum arms are verified before the workload (resolved and runtime tuples equal the request, no conflict deltas) and the reducer requires advised bytes above 0 where the workload has blocks of the matching size (`large` for both arms, `wild` for the 2 MiB arm); `phase`, `grow64` and `growmix` have no eligible blocks and serve as controls.
2. **A defect found by these runs, fixed before this report.** The reducer of the slot stopped on `machine.txt`: the driver writes the identity block once per mode invocation and the parser rejected the repeated keys, so the three CI jobs completed all 320 launches and failed in the reducer step. PR 422's last commit accepts repeated keys with equal values (conflicting values are still rejected); the committed per-run reports regenerate from the committed raw records with that reducer (`--check` byte-identical). The CI jobs published no report.
3. **Entry point under test:** direct `GlobalAlloc` calls on static allocator objects (no `#[global_allocator]`), as in P311 to P318.

## 2. Tables

The cross-run tables follow (`docs/perf/p316/p316_summary_all.md`, byte-identical to the output of `p316_summary.mjs`; CSV `p316_summary_all.csv`; per-run reports and CSV `run1/` to `run3/`, with the raw records and the `smaps` snapshots under `data/`).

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


## 3. Reproduction

1. `gh workflow run g1-leafpool-paired.yml --ref p316-measure-20261207` (the branch is deleted after this report; re-create it by applying `docs/perf/p316/measurement_branch.patch` to the tree of PR 422 and dispatch). A dispatch lands on whichever host type the hosted pool gives; the host class is read from `machine.txt`.
2. Per run: `py -3 -I docs/perf/p316/p316_reducer.py <run>/data/raw.jsonl.gz --report <run>/p316_report.md --csv <run>/p316_summary.csv` (add `--check` to compare), and `node docs/perf/p316/p316_summary.mjs --dir docs/perf/p316 --check docs/perf/p316` for the cross-run tables.
