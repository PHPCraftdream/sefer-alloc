# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: Intel (cpu `Intel(R) Xeon(R) 6975P-C (4 logical cores)`), OS `Linux 7.0.0-1018-aws x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `60696558a504a9d49aae8345fa358e82d1ceea6e304d67df8f52e9ceffad4258` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| wild | 0.25 | 0.594 [0.576; 0.612] | 0.549 | 0.587 | 0.646 | 11 | 0.00 | 0.00 | no |
| wild | 1.0 | 1.047 [1.035; 1.060] | 1.014 | 1.047 | 1.108 | 3 | 1.00 | 0.81 | LOSS |
| phase | 0.25 | 1.002 [0.990; 1.014] | 0.968 | 1.002 | 1.034 | 7 | 0.62 | 0.06 | no |
| phase | 1.0 | 1.043 [1.036; 1.049] | 1.025 | 1.041 | 1.069 | 19 | 1.00 | 0.94 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `phase` scale 1.0 seed 5: exp(L_s) = 1.038 [1.027; 1.048] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 7: exp(L_s) = 1.035 [1.013; 1.057] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 9: exp(L_s) = 1.046 [1.031; 1.061] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 11: exp(L_s) = 1.043 [1.030; 1.056] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 13: exp(L_s) = 1.035 [1.008; 1.063] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 15: exp(L_s) = 1.042 [1.032; 1.053] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 17: exp(L_s) = 1.050 [1.029; 1.071] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 19: exp(L_s) = 1.069 [1.045; 1.094] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 21: exp(L_s) = 1.044 [1.034; 1.054] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 23: exp(L_s) = 1.040 [1.021; 1.059] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 25: exp(L_s) = 1.040 [1.022; 1.058] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 27: exp(L_s) = 1.047 [1.037; 1.056] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 29: exp(L_s) = 1.055 [1.041; 1.070] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 1: exp(L_s) = 1.046 [1.030; 1.062] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 3: exp(L_s) = 1.108 [1.087; 1.129] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 5: exp(L_s) = 1.045 [1.032; 1.059] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 7: exp(L_s) = 1.061 [1.041; 1.080] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 11: exp(L_s) = 1.075 [1.033; 1.119] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 13: exp(L_s) = 1.033 [1.024; 1.041] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 15: exp(L_s) = 1.056 [1.043; 1.069] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 17: exp(L_s) = 1.052 [1.034; 1.071] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 19: exp(L_s) = 1.048 [1.036; 1.060] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 25: exp(L_s) = 1.050 [1.030; 1.070] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 27: exp(L_s) = 1.032 [1.005; 1.059] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 31: exp(L_s) = 1.047 [1.033; 1.062] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| wild | 0.25 | sefer/sys | 0.785 [0.774; 0.797] | 0.745 | 0.788 | 0.819 | 7 | 0.00 | 0.00 |
| wild | 0.25 | mi/sys | 1.322 [1.277; 1.367] | 1.163 | 1.355 | 1.451 | 31 | 1.00 | 1.00 |
| wild | 1.0 | sefer/sys | 0.751 [0.744; 0.759] | 0.730 | 0.748 | 0.786 | 3 | 0.00 | 0.00 |
| wild | 1.0 | mi/sys | 0.717 [0.711; 0.726] | 0.699 | 0.717 | 0.754 | 23 | 0.00 | 0.00 |
| phase | 0.25 | sefer/sys | 0.537 [0.533; 0.541] | 0.527 | 0.536 | 0.557 | 7 | 0.00 | 0.00 |
| phase | 0.25 | mi/sys | 0.536 [0.530; 0.542] | 0.521 | 0.535 | 0.554 | 15 | 0.00 | 0.00 |
| phase | 1.0 | sefer/sys | 0.472 [0.470; 0.474] | 0.466 | 0.471 | 0.480 | 19 | 0.00 | 0.00 |
| phase | 1.0 | mi/sys | 0.453 [0.450; 0.455] | 0.447 | 0.452 | 0.463 | 1 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-3466193cf6ebb0e0c0a5171f2d0d8a99` ensemble `phase` scale 1.0 sefer/mi: point 1.04257 CI [1.03607, 1.049038] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-a15284df64d92ddc1348c578bce27cc6` seed seed 5 `phase` scale 1.0 sefer/mi: point 1.037535 CI [1.026797, 1.048386] (Student-t 95%, df=5)
- `p322-99fb2e86333d3e58d81bac03dd91ace7` seed seed 7 `phase` scale 1.0 sefer/mi: point 1.0349 CI [1.012907, 1.057371] (Student-t 95%, df=5)
- `p322-d583e1231d09ceb37ceb9abb6cc09325` seed seed 9 `phase` scale 1.0 sefer/mi: point 1.046275 CI [1.031345, 1.061422] (Student-t 95%, df=5)
- `p322-dc0d2a57714ac526f8cc43079b47683d` seed seed 11 `phase` scale 1.0 sefer/mi: point 1.043027 CI [1.029908, 1.056313] (Student-t 95%, df=5)
- `p322-ba27583076abd93d736b9c41d70af5d7` seed seed 13 `phase` scale 1.0 sefer/mi: point 1.03515 CI [1.007794, 1.06325] (Student-t 95%, df=5)
- `p322-ad2389022cf131257e7df973aed72c87` seed seed 15 `phase` scale 1.0 sefer/mi: point 1.042138 CI [1.031704, 1.052678] (Student-t 95%, df=5)
- `p322-57866793498c588190e2e969662dc63a` seed seed 17 `phase` scale 1.0 sefer/mi: point 1.049741 CI [1.028957, 1.070944] (Student-t 95%, df=5)
- `p322-a225710361b82af4757b6a6d6d6144f0` seed seed 19 `phase` scale 1.0 sefer/mi: point 1.069317 CI [1.045042, 1.094156] (Student-t 95%, df=5)
- `p322-710274632c37cca75005b9dd3059a2ec` seed seed 21 `phase` scale 1.0 sefer/mi: point 1.044135 CI [1.033959, 1.054411] (Student-t 95%, df=5)
- `p322-c8d7f2e99488057925bc769fd0ec9ced` seed seed 23 `phase` scale 1.0 sefer/mi: point 1.03968 CI [1.021151, 1.058545] (Student-t 95%, df=5)
- `p322-95fb20395f5fefd633ab112e3b12677b` seed seed 25 `phase` scale 1.0 sefer/mi: point 1.039668 CI [1.022106, 1.057533] (Student-t 95%, df=5)
- `p322-54eb1ff0e88535fdd8a70c1f02825618` seed seed 27 `phase` scale 1.0 sefer/mi: point 1.0466 CI [1.03682, 1.056472] (Student-t 95%, df=5)
- `p322-329a1b760732c54a4982ec622e32b29c` seed seed 29 `phase` scale 1.0 sefer/mi: point 1.055228 CI [1.040884, 1.06977] (Student-t 95%, df=5)
- `p322-360fe4fa7c55bdbfd053a27f33e7b8ab` ensemble `wild` scale 1.0 sefer/mi: point 1.047216 CI [1.034858, 1.059855] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-c7f2e43a9a0826f69ac4d4f9b0808e31` seed seed 1 `wild` scale 1.0 sefer/mi: point 1.045977 CI [1.030321, 1.061871] (Student-t 95%, df=5)
- `p322-f1205c3126d16d311abf8c63503fb064` seed seed 3 `wild` scale 1.0 sefer/mi: point 1.107765 CI [1.087093, 1.12883] (Student-t 95%, df=5)
- `p322-47277da210731fb989ec820e866e3c35` seed seed 5 `wild` scale 1.0 sefer/mi: point 1.044985 CI [1.031603, 1.058539] (Student-t 95%, df=5)
- `p322-5dd652726c5f37e6be2405fcf2e3438a` seed seed 7 `wild` scale 1.0 sefer/mi: point 1.060565 CI [1.04149, 1.07999] (Student-t 95%, df=5)
- `p322-bf90b1011064b06b9055fae9553aeab0` seed seed 11 `wild` scale 1.0 sefer/mi: point 1.074789 CI [1.03277, 1.118517] (Student-t 95%, df=5)
- `p322-7d035eb13eef86568edd6e8f880d8c7e` seed seed 13 `wild` scale 1.0 sefer/mi: point 1.032772 CI [1.024359, 1.041255] (Student-t 95%, df=5)
- `p322-6b7fd11da3c2d0ad904426b3b3eb1d12` seed seed 15 `wild` scale 1.0 sefer/mi: point 1.055836 CI [1.042771, 1.069065] (Student-t 95%, df=5)
- `p322-d0f51a50eb3711391a6c881666185ea8` seed seed 17 `wild` scale 1.0 sefer/mi: point 1.052351 CI [1.033823, 1.071211] (Student-t 95%, df=5)
- `p322-109df2f6f84fae62255e7e71946853ce` seed seed 19 `wild` scale 1.0 sefer/mi: point 1.048262 CI [1.036281, 1.060382] (Student-t 95%, df=5)
- `p322-b5654f5cf26410cd51deb1aedf4027de` seed seed 25 `wild` scale 1.0 sefer/mi: point 1.049864 CI [1.030301, 1.069799] (Student-t 95%, df=5)
- `p322-b11c68cc7da2691eac91fd2b841d0fd1` seed seed 27 `wild` scale 1.0 sefer/mi: point 1.031824 CI [1.005247, 1.059104] (Student-t 95%, df=5)
- `p322-4c25bce30b7c836ca05fdcd85b7dd653` seed seed 31 `wild` scale 1.0 sefer/mi: point 1.04711 CI [1.032532, 1.061893] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
