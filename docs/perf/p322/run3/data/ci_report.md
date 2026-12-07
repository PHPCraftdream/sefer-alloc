# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: Intel (cpu `Intel(R) Xeon(R) 6975P-C (4 logical cores)`), OS `Linux 7.0.0-1018-aws x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `58d5ea7f0edc28e415e2e84bf2a3baa60a525eed45a0d231a65e2ec9836fcccb` (ONE hash for all 576 launches).
Plan: N = 576 = 1 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| wild | 0.25 | 0.606 [0.589; 0.623] | 0.553 | 0.602 | 0.680 | 11 | 0.00 | 0.00 | no |
| wild | 1.0 | 1.078 [1.065; 1.090] | 1.033 | 1.077 | 1.130 | 23 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `wild` scale 1.0 seed 1: exp(L_s) = 1.053 [1.031; 1.075] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 3: exp(L_s) = 1.123 [1.111; 1.135] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 5: exp(L_s) = 1.069 [1.051; 1.087] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 7: exp(L_s) = 1.078 [1.056; 1.101] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 9: exp(L_s) = 1.084 [1.066; 1.103] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 11: exp(L_s) = 1.106 [1.055; 1.160] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 13: exp(L_s) = 1.063 [1.048; 1.079] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 15: exp(L_s) = 1.067 [1.048; 1.086] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 17: exp(L_s) = 1.076 [1.061; 1.092] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 19: exp(L_s) = 1.078 [1.054; 1.103] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 21: exp(L_s) = 1.065 [1.027; 1.104] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 23: exp(L_s) = 1.130 [1.107; 1.154] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 25: exp(L_s) = 1.080 [1.048; 1.114] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 27: exp(L_s) = 1.033 [1.016; 1.050] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 29: exp(L_s) = 1.060 [1.049; 1.072] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 31: exp(L_s) = 1.079 [1.048; 1.110] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| wild | 0.25 | sefer/sys | 0.794 [0.781; 0.808] | 0.756 | 0.784 | 0.836 | 3 | 0.00 | 0.00 |
| wild | 0.25 | mi/sys | 1.311 [1.273; 1.349] | 1.196 | 1.310 | 1.447 | 5 | 1.00 | 1.00 |
| wild | 1.0 | sefer/sys | 0.766 [0.758; 0.774] | 0.737 | 0.763 | 0.800 | 23 | 0.00 | 0.00 |
| wild | 1.0 | mi/sys | 0.711 [0.706; 0.715] | 0.696 | 0.709 | 0.726 | 1 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-360fe4fa7c55bdbfd053a27f33e7b8ab` ensemble `wild` scale 1.0 sefer/mi: point 1.077556 CI [1.065465, 1.09035] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-c7f2e43a9a0826f69ac4d4f9b0808e31` seed seed 1 `wild` scale 1.0 sefer/mi: point 1.052888 CI [1.031074, 1.075163] (Student-t 95%, df=5)
- `p322-f1205c3126d16d311abf8c63503fb064` seed seed 3 `wild` scale 1.0 sefer/mi: point 1.12303 CI [1.111003, 1.135187] (Student-t 95%, df=5)
- `p322-47277da210731fb989ec820e866e3c35` seed seed 5 `wild` scale 1.0 sefer/mi: point 1.068701 CI [1.05086, 1.086846] (Student-t 95%, df=5)
- `p322-5dd652726c5f37e6be2405fcf2e3438a` seed seed 7 `wild` scale 1.0 sefer/mi: point 1.078498 CI [1.056157, 1.10131] (Student-t 95%, df=5)
- `p322-e29c527622bc858903e11fa1307e81a8` seed seed 9 `wild` scale 1.0 sefer/mi: point 1.084314 CI [1.066354, 1.102577] (Student-t 95%, df=5)
- `p322-bf90b1011064b06b9055fae9553aeab0` seed seed 11 `wild` scale 1.0 sefer/mi: point 1.106249 CI [1.055367, 1.159583] (Student-t 95%, df=5)
- `p322-7d035eb13eef86568edd6e8f880d8c7e` seed seed 13 `wild` scale 1.0 sefer/mi: point 1.063058 CI [1.047681, 1.07866] (Student-t 95%, df=5)
- `p322-6b7fd11da3c2d0ad904426b3b3eb1d12` seed seed 15 `wild` scale 1.0 sefer/mi: point 1.066748 CI [1.048202, 1.085622] (Student-t 95%, df=5)
- `p322-d0f51a50eb3711391a6c881666185ea8` seed seed 17 `wild` scale 1.0 sefer/mi: point 1.076288 CI [1.061033, 1.091763] (Student-t 95%, df=5)
- `p322-109df2f6f84fae62255e7e71946853ce` seed seed 19 `wild` scale 1.0 sefer/mi: point 1.078397 CI [1.054418, 1.102921] (Student-t 95%, df=5)
- `p322-27f2507116ac94db493251b722b88326` seed seed 21 `wild` scale 1.0 sefer/mi: point 1.064647 CI [1.026524, 1.104186] (Student-t 95%, df=5)
- `p322-a9c14953b49f241068c925368ad83d12` seed seed 23 `wild` scale 1.0 sefer/mi: point 1.130178 CI [1.107326, 1.153501] (Student-t 95%, df=5)
- `p322-b5654f5cf26410cd51deb1aedf4027de` seed seed 25 `wild` scale 1.0 sefer/mi: point 1.080352 CI [1.047904, 1.113804] (Student-t 95%, df=5)
- `p322-b11c68cc7da2691eac91fd2b841d0fd1` seed seed 27 `wild` scale 1.0 sefer/mi: point 1.032709 CI [1.015715, 1.049988] (Student-t 95%, df=5)
- `p322-4ec320a4404564e7f4c2953da2b7439d` seed seed 29 `wild` scale 1.0 sefer/mi: point 1.060443 CI [1.04931, 1.071694] (Student-t 95%, df=5)
- `p322-4c25bce30b7c836ca05fdcd85b7dd653` seed seed 31 `wild` scale 1.0 sefer/mi: point 1.078628 CI [1.047961, 1.110192] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
