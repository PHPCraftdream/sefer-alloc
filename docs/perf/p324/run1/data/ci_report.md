# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: AMD (cpu `AMD EPYC 9V74 80-Core Processor (4 logical cores)`), OS `Linux 7.0.0-1020-azure x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `f224e817d7cfa67ee44fc0a0c20652c448db5c14c21db643d67969316f286124` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| wild | 0.25 | 0.866 [0.841; 0.891] | 0.802 | 0.867 | 0.918 | 15 | 0.00 | 0.00 | no |
| wild | 1.0 | 1.258 [1.244; 1.272] | 1.227 | 1.256 | 1.309 | 23 | 1.00 | 1.00 | LOSS |
| phase | 0.25 | 1.064 [1.053; 1.074] | 1.031 | 1.066 | 1.090 | 31 | 1.00 | 1.00 | LOSS |
| phase | 1.0 | 1.137 [1.118; 1.161] | 1.079 | 1.126 | 1.228 | 17 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `phase` scale 0.25 seed 1: exp(L_s) = 1.078 [1.053; 1.103] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 3: exp(L_s) = 1.070 [1.025; 1.116] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 5: exp(L_s) = 1.079 [1.017; 1.144] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 9: exp(L_s) = 1.056 [1.012; 1.101] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 11: exp(L_s) = 1.063 [1.026; 1.101] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 13: exp(L_s) = 1.082 [1.069; 1.095] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 15: exp(L_s) = 1.071 [1.041; 1.102] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 17: exp(L_s) = 1.060 [1.027; 1.094] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 21: exp(L_s) = 1.081 [1.063; 1.099] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 27: exp(L_s) = 1.077 [1.048; 1.106] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 29: exp(L_s) = 1.046 [1.009; 1.084] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 31: exp(L_s) = 1.090 [1.072; 1.109] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 1: exp(L_s) = 1.143 [1.089; 1.198] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 5: exp(L_s) = 1.139 [1.118; 1.160] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 7: exp(L_s) = 1.189 [1.027; 1.378] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 9: exp(L_s) = 1.123 [1.089; 1.158] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 11: exp(L_s) = 1.124 [1.097; 1.151] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 13: exp(L_s) = 1.124 [1.037; 1.218] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 15: exp(L_s) = 1.130 [1.103; 1.157] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 17: exp(L_s) = 1.228 [1.032; 1.461] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 19: exp(L_s) = 1.120 [1.089; 1.151] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 21: exp(L_s) = 1.107 [1.063; 1.154] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 23: exp(L_s) = 1.129 [1.110; 1.148] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 25: exp(L_s) = 1.124 [1.077; 1.173] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 27: exp(L_s) = 1.123 [1.089; 1.159] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 29: exp(L_s) = 1.168 [1.075; 1.270] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 31: exp(L_s) = 1.145 [1.118; 1.173] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 1: exp(L_s) = 1.255 [1.186; 1.327] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 3: exp(L_s) = 1.282 [1.236; 1.329] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 5: exp(L_s) = 1.227 [1.177; 1.280] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 7: exp(L_s) = 1.253 [1.219; 1.288] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 9: exp(L_s) = 1.229 [1.197; 1.261] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 11: exp(L_s) = 1.303 [1.263; 1.345] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 13: exp(L_s) = 1.239 [1.177; 1.305] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 15: exp(L_s) = 1.259 [1.217; 1.302] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 17: exp(L_s) = 1.243 [1.216; 1.269] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 19: exp(L_s) = 1.247 [1.212; 1.283] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 21: exp(L_s) = 1.261 [1.224; 1.299] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 23: exp(L_s) = 1.309 [1.270; 1.348] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 25: exp(L_s) = 1.261 [1.189; 1.337] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 27: exp(L_s) = 1.234 [1.177; 1.293] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 29: exp(L_s) = 1.257 [1.229; 1.285] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 31: exp(L_s) = 1.269 [1.216; 1.324] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| wild | 0.25 | sefer/sys | 0.729 [0.720; 0.738] | 0.706 | 0.723 | 0.764 | 3 | 0.00 | 0.00 |
| wild | 0.25 | mi/sys | 0.842 [0.815; 0.870] | 0.783 | 0.841 | 0.931 | 3 | 0.00 | 0.00 |
| wild | 1.0 | sefer/sys | 0.744 [0.735; 0.752] | 0.714 | 0.740 | 0.775 | 23 | 0.00 | 0.00 |
| wild | 1.0 | mi/sys | 0.591 [0.585; 0.597] | 0.563 | 0.592 | 0.605 | 1 | 0.00 | 0.00 |
| phase | 0.25 | sefer/sys | 0.522 [0.519; 0.525] | 0.514 | 0.521 | 0.531 | 5 | 0.00 | 0.00 |
| phase | 0.25 | mi/sys | 0.490 [0.486; 0.496] | 0.478 | 0.490 | 0.506 | 25 | 0.00 | 0.00 |
| phase | 1.0 | sefer/sys | 0.503 [0.497; 0.512] | 0.491 | 0.499 | 0.536 | 17 | 0.00 | 0.00 |
| phase | 1.0 | mi/sys | 0.442 [0.439; 0.447] | 0.435 | 0.441 | 0.455 | 3 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-2da8641ce81e734af446dcc385c416a3` ensemble `phase` scale 0.25 sefer/mi: point 1.064077 CI [1.053124, 1.074472] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-019c1c6cbf445b2c61ddd51a23060fa4` seed seed 1 `phase` scale 0.25 sefer/mi: point 1.077636 CI [1.052655, 1.10321] (Student-t 95%, df=5)
- `p322-0e9b6be70f00086d8c0af946da6c8cbd` seed seed 3 `phase` scale 0.25 sefer/mi: point 1.069885 CI [1.025293, 1.116416] (Student-t 95%, df=5)
- `p322-2f211594ba7044df5acc6895b840d60f` seed seed 5 `phase` scale 0.25 sefer/mi: point 1.078653 CI [1.016679, 1.144404] (Student-t 95%, df=5)
- `p322-bec83a7d0ef1b5f3a0529fe907cb8113` seed seed 9 `phase` scale 0.25 sefer/mi: point 1.055918 CI [1.012303, 1.101412] (Student-t 95%, df=5)
- `p322-b0a5fd945ff7e2748f7e355a3fd71271` seed seed 11 `phase` scale 0.25 sefer/mi: point 1.062751 CI [1.025615, 1.101232] (Student-t 95%, df=5)
- `p322-30f948f6f2d9d43abb12aff09e446899` seed seed 13 `phase` scale 0.25 sefer/mi: point 1.081539 CI [1.06869, 1.094543] (Student-t 95%, df=5)
- `p322-6256cb9e8f1738ba09d0203b61a4c47d` seed seed 15 `phase` scale 0.25 sefer/mi: point 1.071007 CI [1.040713, 1.102181] (Student-t 95%, df=5)
- `p322-d5e509b34514a8616ce650bfa5555d8d` seed seed 17 `phase` scale 0.25 sefer/mi: point 1.059917 CI [1.027103, 1.093778] (Student-t 95%, df=5)
- `p322-0261442547c74cc2d20fffafc66a9c97` seed seed 21 `phase` scale 0.25 sefer/mi: point 1.08086 CI [1.062842, 1.099184] (Student-t 95%, df=5)
- `p322-59a870e9614f065f2e2aea8eaad4f9f1` seed seed 27 `phase` scale 0.25 sefer/mi: point 1.076908 CI [1.048125, 1.106483] (Student-t 95%, df=5)
- `p322-75d412ed246933a76c436cb51e22fe91` seed seed 29 `phase` scale 0.25 sefer/mi: point 1.046077 CI [1.009212, 1.08429] (Student-t 95%, df=5)
- `p322-367762bd0e7c8d60b7c5326546f28c37` seed seed 31 `phase` scale 0.25 sefer/mi: point 1.090253 CI [1.071896, 1.108924] (Student-t 95%, df=5)
- `p322-8d8f1cc057355aa62e08ef906ad96629` ensemble `phase` scale 1.0 sefer/mi: point 1.136656 CI [1.118076, 1.160797] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-4d7d45213fa8d84900db224abe9c4085` seed seed 1 `phase` scale 1.0 sefer/mi: point 1.14251 CI [1.089368, 1.198244] (Student-t 95%, df=5)
- `p322-21c367af0ce8a848d17ad2264580bda8` seed seed 5 `phase` scale 1.0 sefer/mi: point 1.139024 CI [1.118195, 1.16024] (Student-t 95%, df=5)
- `p322-2204df33655559b793928301efb5847a` seed seed 7 `phase` scale 1.0 sefer/mi: point 1.18949 CI [1.026677, 1.378121] (Student-t 95%, df=5)
- `p322-c26b1e330947354beb4c33b195af91b9` seed seed 9 `phase` scale 1.0 sefer/mi: point 1.123287 CI [1.089335, 1.158298] (Student-t 95%, df=5)
- `p322-4172cbb6fba04ddf697d94e30283c8b0` seed seed 11 `phase` scale 1.0 sefer/mi: point 1.124054 CI [1.097337, 1.151421] (Student-t 95%, df=5)
- `p322-9bb859ef0bce3d5c667f8a3f7915a045` seed seed 13 `phase` scale 1.0 sefer/mi: point 1.123711 CI [1.036763, 1.217951] (Student-t 95%, df=5)
- `p322-d70b8b6689c2d49c437f57f2c4973103` seed seed 15 `phase` scale 1.0 sefer/mi: point 1.129594 CI [1.102985, 1.156846] (Student-t 95%, df=5)
- `p322-b1b905618d78336243e2323570c650b4` seed seed 17 `phase` scale 1.0 sefer/mi: point 1.227863 CI [1.03226, 1.46053] (Student-t 95%, df=5)
- `p322-bbe1793c0399373c10fa50054ea8d285` seed seed 19 `phase` scale 1.0 sefer/mi: point 1.119767 CI [1.089314, 1.151071] (Student-t 95%, df=5)
- `p322-be8cd174387d56b65936274e0f925952` seed seed 21 `phase` scale 1.0 sefer/mi: point 1.107178 CI [1.062544, 1.153687] (Student-t 95%, df=5)
- `p322-abd1cfef665cb6110324ea012663a032` seed seed 23 `phase` scale 1.0 sefer/mi: point 1.128545 CI [1.109862, 1.147542] (Student-t 95%, df=5)
- `p322-70fd1c261ee26fca9cb7af70b58907f4` seed seed 25 `phase` scale 1.0 sefer/mi: point 1.123649 CI [1.076654, 1.172695] (Student-t 95%, df=5)
- `p322-8163cb9f818d61e46bb8227a94c12285` seed seed 27 `phase` scale 1.0 sefer/mi: point 1.12325 CI [1.089039, 1.158537] (Student-t 95%, df=5)
- `p322-3617566768977afa3b002f2e20c9d930` seed seed 29 `phase` scale 1.0 sefer/mi: point 1.168473 CI [1.075425, 1.269571] (Student-t 95%, df=5)
- `p322-b0f13a4085070783643a1af3a92e4fe2` seed seed 31 `phase` scale 1.0 sefer/mi: point 1.145133 CI [1.11765, 1.173293] (Student-t 95%, df=5)
- `p322-ebc948ca500f995e3242c0849720cc6b` ensemble `wild` scale 1.0 sefer/mi: point 1.257723 CI [1.243858, 1.271721] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-a8f4fc622d1bb473bd80d76e226cd34c` seed seed 1 `wild` scale 1.0 sefer/mi: point 1.254799 CI [1.186391, 1.327152] (Student-t 95%, df=5)
- `p322-84de7a43d09ce9d879eb8487036cc372` seed seed 3 `wild` scale 1.0 sefer/mi: point 1.281547 CI [1.236035, 1.328734] (Student-t 95%, df=5)
- `p322-4b7435ab5f26a4b92c247f0031efc78c` seed seed 5 `wild` scale 1.0 sefer/mi: point 1.22745 CI [1.177162, 1.279886] (Student-t 95%, df=5)
- `p322-46686ba31399e092ec9ebfa34abed9c5` seed seed 7 `wild` scale 1.0 sefer/mi: point 1.252895 CI [1.218775, 1.28797] (Student-t 95%, df=5)
- `p322-e1ec9a6da08c5ef26292261cd7a4c75b` seed seed 9 `wild` scale 1.0 sefer/mi: point 1.228897 CI [1.197466, 1.261152] (Student-t 95%, df=5)
- `p322-7a89535a7fa23a4435c4a66a8aea591f` seed seed 11 `wild` scale 1.0 sefer/mi: point 1.303437 CI [1.263144, 1.345016] (Student-t 95%, df=5)
- `p322-0685c60ff85f54c434c929d3692bd4d0` seed seed 13 `wild` scale 1.0 sefer/mi: point 1.239362 CI [1.177116, 1.304901] (Student-t 95%, df=5)
- `p322-d2685f7bf38436339883bd3212426181` seed seed 15 `wild` scale 1.0 sefer/mi: point 1.259235 CI [1.21746, 1.302442] (Student-t 95%, df=5)
- `p322-c800d7d4cfe9e2a1cab92077128f8e17` seed seed 17 `wild` scale 1.0 sefer/mi: point 1.242541 CI [1.21619, 1.269463] (Student-t 95%, df=5)
- `p322-1f1bc42f1bf15e0f05e14a4ad5e4d220` seed seed 19 `wild` scale 1.0 sefer/mi: point 1.247032 CI [1.212062, 1.28301] (Student-t 95%, df=5)
- `p322-3041010c959c99931b400a9e214a5f38` seed seed 21 `wild` scale 1.0 sefer/mi: point 1.260855 CI [1.22364, 1.299202] (Student-t 95%, df=5)
- `p322-883ce4c9d7df28cea748539de5b63687` seed seed 23 `wild` scale 1.0 sefer/mi: point 1.308687 CI [1.270384, 1.348144] (Student-t 95%, df=5)
- `p322-63339ea3c85c267d8a3ba75e766a04d7` seed seed 25 `wild` scale 1.0 sefer/mi: point 1.260741 CI [1.189264, 1.336514] (Student-t 95%, df=5)
- `p322-132fdc7005daefbf984c237a02c23bc6` seed seed 27 `wild` scale 1.0 sefer/mi: point 1.233889 CI [1.177271, 1.293229] (Student-t 95%, df=5)
- `p322-5eaa3d9333d1796654aba5c56ece8331` seed seed 29 `wild` scale 1.0 sefer/mi: point 1.256693 CI [1.228555, 1.285476] (Student-t 95%, df=5)
- `p322-d28b738c3c2e8e8df8d93d98cc953184` seed seed 31 `wild` scale 1.0 sefer/mi: point 1.268834 CI [1.215561, 1.324442] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
