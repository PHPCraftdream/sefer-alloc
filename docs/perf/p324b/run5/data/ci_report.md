# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: Intel (cpu `INTEL(R) XEON(R) PLATINUM 8573C (4 logical cores)`), OS `Linux 7.0.0-1020-azure x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `cba0f86eaf87e97e751371b98fade8e13ed2722d7c6c8cb993dc5a0fe5834731` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| wild | 0.25 | 0.583 [0.562; 0.603] | 0.501 | 0.588 | 0.648 | 11 | 0.00 | 0.00 | no |
| wild | 1.0 | 1.058 [1.037; 1.076] | 0.968 | 1.052 | 1.104 | 3 | 0.94 | 0.94 | LOSS |
| phase | 0.25 | 1.001 [0.993; 1.010] | 0.967 | 1.003 | 1.028 | 31 | 0.62 | 0.00 | no |
| phase | 1.0 | 1.043 [1.023; 1.056] | 0.981 | 1.049 | 1.076 | 1 | 0.94 | 0.81 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `phase` scale 1.0 seed 1: exp(L_s) = 1.076 [1.037; 1.117] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 3: exp(L_s) = 1.059 [1.028; 1.091] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 9: exp(L_s) = 1.051 [1.016; 1.087] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 11: exp(L_s) = 1.053 [1.048; 1.059] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 13: exp(L_s) = 1.050 [1.039; 1.062] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 17: exp(L_s) = 1.048 [1.017; 1.079] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 19: exp(L_s) = 1.048 [1.040; 1.057] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 21: exp(L_s) = 1.048 [1.043; 1.054] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 23: exp(L_s) = 1.052 [1.037; 1.067] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 25: exp(L_s) = 1.042 [1.035; 1.050] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 27: exp(L_s) = 1.048 [1.033; 1.063] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 29: exp(L_s) = 1.052 [1.043; 1.060] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 31: exp(L_s) = 1.058 [1.048; 1.069] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 1: exp(L_s) = 1.064 [1.035; 1.095] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 3: exp(L_s) = 1.104 [1.092; 1.117] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 5: exp(L_s) = 1.057 [1.023; 1.092] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 9: exp(L_s) = 1.037 [1.006; 1.068] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 11: exp(L_s) = 1.102 [1.087; 1.117] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 13: exp(L_s) = 1.086 [1.012; 1.165] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 15: exp(L_s) = 1.034 [1.005; 1.064] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 17: exp(L_s) = 1.068 [1.027; 1.111] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 19: exp(L_s) = 1.045 [1.020; 1.071] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 21: exp(L_s) = 1.048 [1.024; 1.072] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 23: exp(L_s) = 1.100 [1.073; 1.127] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 25: exp(L_s) = 1.041 [1.020; 1.063] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 27: exp(L_s) = 1.039 [1.025; 1.053] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 31: exp(L_s) = 1.044 [1.012; 1.076] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| wild | 0.25 | sefer/sys | 0.783 [0.773; 0.794] | 0.759 | 0.776 | 0.815 | 7 | 0.00 | 0.00 |
| wild | 0.25 | mi/sys | 1.343 [1.292; 1.402] | 1.197 | 1.318 | 1.607 | 23 | 1.00 | 1.00 |
| wild | 1.0 | sefer/sys | 0.747 [0.737; 0.758] | 0.726 | 0.741 | 0.777 | 23 | 0.00 | 0.00 |
| wild | 1.0 | mi/sys | 0.706 [0.700; 0.716] | 0.690 | 0.706 | 0.759 | 29 | 0.00 | 0.00 |
| phase | 0.25 | sefer/sys | 0.537 [0.533; 0.541] | 0.522 | 0.539 | 0.548 | 23 | 0.00 | 0.00 |
| phase | 0.25 | mi/sys | 0.537 [0.532; 0.541] | 0.521 | 0.536 | 0.546 | 7 | 0.00 | 0.00 |
| phase | 1.0 | sefer/sys | 0.482 [0.480; 0.485] | 0.474 | 0.483 | 0.494 | 1 | 0.00 | 0.00 |
| phase | 1.0 | mi/sys | 0.462 [0.457; 0.472] | 0.453 | 0.459 | 0.496 | 15 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-3466193cf6ebb0e0c0a5171f2d0d8a99` ensemble `phase` scale 1.0 sefer/mi: point 1.04291 CI [1.023419, 1.055681] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-da6bf0a448adb9c0d0b9bb659986efca` seed seed 1 `phase` scale 1.0 sefer/mi: point 1.076363 CI [1.036855, 1.117377] (Student-t 95%, df=5)
- `p322-5b5fe89fbdf21eef1fa23a6282128a96` seed seed 3 `phase` scale 1.0 sefer/mi: point 1.059029 CI [1.027839, 1.091165] (Student-t 95%, df=5)
- `p322-d583e1231d09ceb37ceb9abb6cc09325` seed seed 9 `phase` scale 1.0 sefer/mi: point 1.050893 CI [1.015522, 1.087496] (Student-t 95%, df=5)
- `p322-dc0d2a57714ac526f8cc43079b47683d` seed seed 11 `phase` scale 1.0 sefer/mi: point 1.053403 CI [1.04771, 1.059128] (Student-t 95%, df=5)
- `p322-ba27583076abd93d736b9c41d70af5d7` seed seed 13 `phase` scale 1.0 sefer/mi: point 1.050262 CI [1.038702, 1.061951] (Student-t 95%, df=5)
- `p322-57866793498c588190e2e969662dc63a` seed seed 17 `phase` scale 1.0 sefer/mi: point 1.047795 CI [1.017236, 1.079273] (Student-t 95%, df=5)
- `p322-a225710361b82af4757b6a6d6d6144f0` seed seed 19 `phase` scale 1.0 sefer/mi: point 1.048475 CI [1.039626, 1.0574] (Student-t 95%, df=5)
- `p322-710274632c37cca75005b9dd3059a2ec` seed seed 21 `phase` scale 1.0 sefer/mi: point 1.04831 CI [1.042593, 1.054058] (Student-t 95%, df=5)
- `p322-c8d7f2e99488057925bc769fd0ec9ced` seed seed 23 `phase` scale 1.0 sefer/mi: point 1.051935 CI [1.03749, 1.066582] (Student-t 95%, df=5)
- `p322-95fb20395f5fefd633ab112e3b12677b` seed seed 25 `phase` scale 1.0 sefer/mi: point 1.042483 CI [1.035389, 1.049625] (Student-t 95%, df=5)
- `p322-54eb1ff0e88535fdd8a70c1f02825618` seed seed 27 `phase` scale 1.0 sefer/mi: point 1.048134 CI [1.033376, 1.063102] (Student-t 95%, df=5)
- `p322-329a1b760732c54a4982ec622e32b29c` seed seed 29 `phase` scale 1.0 sefer/mi: point 1.05178 CI [1.043386, 1.060242] (Student-t 95%, df=5)
- `p322-16b23edf3c2329b4cd15cfaca3084e06` seed seed 31 `phase` scale 1.0 sefer/mi: point 1.058078 CI [1.047659, 1.0686] (Student-t 95%, df=5)
- `p322-360fe4fa7c55bdbfd053a27f33e7b8ab` ensemble `wild` scale 1.0 sefer/mi: point 1.05751 CI [1.037227, 1.076102] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-c7f2e43a9a0826f69ac4d4f9b0808e31` seed seed 1 `wild` scale 1.0 sefer/mi: point 1.064325 CI [1.034559, 1.094947] (Student-t 95%, df=5)
- `p322-f1205c3126d16d311abf8c63503fb064` seed seed 3 `wild` scale 1.0 sefer/mi: point 1.104446 CI [1.091799, 1.11724] (Student-t 95%, df=5)
- `p322-47277da210731fb989ec820e866e3c35` seed seed 5 `wild` scale 1.0 sefer/mi: point 1.057047 CI [1.022929, 1.092304] (Student-t 95%, df=5)
- `p322-e29c527622bc858903e11fa1307e81a8` seed seed 9 `wild` scale 1.0 sefer/mi: point 1.036963 CI [1.006371, 1.068485] (Student-t 95%, df=5)
- `p322-bf90b1011064b06b9055fae9553aeab0` seed seed 11 `wild` scale 1.0 sefer/mi: point 1.101915 CI [1.087485, 1.116537] (Student-t 95%, df=5)
- `p322-7d035eb13eef86568edd6e8f880d8c7e` seed seed 13 `wild` scale 1.0 sefer/mi: point 1.085737 CI [1.012278, 1.164527] (Student-t 95%, df=5)
- `p322-6b7fd11da3c2d0ad904426b3b3eb1d12` seed seed 15 `wild` scale 1.0 sefer/mi: point 1.033806 CI [1.004679, 1.063777] (Student-t 95%, df=5)
- `p322-d0f51a50eb3711391a6c881666185ea8` seed seed 17 `wild` scale 1.0 sefer/mi: point 1.068009 CI [1.026673, 1.111009] (Student-t 95%, df=5)
- `p322-109df2f6f84fae62255e7e71946853ce` seed seed 19 `wild` scale 1.0 sefer/mi: point 1.045431 CI [1.020236, 1.071248] (Student-t 95%, df=5)
- `p322-27f2507116ac94db493251b722b88326` seed seed 21 `wild` scale 1.0 sefer/mi: point 1.047713 CI [1.02435, 1.071608] (Student-t 95%, df=5)
- `p322-a9c14953b49f241068c925368ad83d12` seed seed 23 `wild` scale 1.0 sefer/mi: point 1.099748 CI [1.073278, 1.12687] (Student-t 95%, df=5)
- `p322-b5654f5cf26410cd51deb1aedf4027de` seed seed 25 `wild` scale 1.0 sefer/mi: point 1.041425 CI [1.019889, 1.063416] (Student-t 95%, df=5)
- `p322-b11c68cc7da2691eac91fd2b841d0fd1` seed seed 27 `wild` scale 1.0 sefer/mi: point 1.038896 CI [1.024672, 1.053317] (Student-t 95%, df=5)
- `p322-4c25bce30b7c836ca05fdcd85b7dd653` seed seed 31 `wild` scale 1.0 sefer/mi: point 1.043622 CI [1.012323, 1.075889] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
