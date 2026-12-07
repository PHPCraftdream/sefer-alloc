# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: AMD (cpu `AMD EPYC 7763 64-Core Processor (4 logical cores)`), OS `Linux 7.0.0-1020-azure x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `a72d324c1bc6ccca661192f7bc8c1aa04c0d4ece99d640488953c8d480928c22` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| regrow | 0.25 | 0.989 [0.970; 1.007] | 0.927 | 0.990 | 1.034 | 11 | 0.25 | 0.12 | no |
| regrow | 1.0 | 1.098 [1.088; 1.107] | 1.072 | 1.097 | 1.124 | 5 | 1.00 | 1.00 | LOSS |
| grow64 | 0.25 | 1.158 [1.137; 1.180] | 1.109 | 1.159 | 1.200 | 19 | 1.00 | 1.00 | LOSS |
| grow64 | 1.0 | 1.188 [1.162; 1.215] | 1.134 | 1.184 | 1.279 | 15 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `grow64` scale 0.25 seed 1: exp(L_s) = 1.158 [1.065; 1.260] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 3: exp(L_s) = 1.155 [1.067; 1.250] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 5: exp(L_s) = 1.167 [1.072; 1.271] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 7: exp(L_s) = 1.117 [1.025; 1.217] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 9: exp(L_s) = 1.144 [1.060; 1.235] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 11: exp(L_s) = 1.109 [1.037; 1.186] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 13: exp(L_s) = 1.191 [1.058; 1.341] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 15: exp(L_s) = 1.133 [1.064; 1.206] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 17: exp(L_s) = 1.138 [1.028; 1.260] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 19: exp(L_s) = 1.200 [1.067; 1.350] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 21: exp(L_s) = 1.169 [1.077; 1.270] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 23: exp(L_s) = 1.192 [1.117; 1.271] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 25: exp(L_s) = 1.168 [1.083; 1.260] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 27: exp(L_s) = 1.136 [1.029; 1.254] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 29: exp(L_s) = 1.159 [1.071; 1.255] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 31: exp(L_s) = 1.196 [1.127; 1.269] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 1: exp(L_s) = 1.177 [1.105; 1.253] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 3: exp(L_s) = 1.225 [1.211; 1.239] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 7: exp(L_s) = 1.134 [1.043; 1.234] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 9: exp(L_s) = 1.145 [1.048; 1.251] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 11: exp(L_s) = 1.182 [1.113; 1.256] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 13: exp(L_s) = 1.205 [1.178; 1.232] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 15: exp(L_s) = 1.279 [1.159; 1.411] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 17: exp(L_s) = 1.205 [1.186; 1.225] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 19: exp(L_s) = 1.152 [1.049; 1.266] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 21: exp(L_s) = 1.167 [1.091; 1.248] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 23: exp(L_s) = 1.184 [1.117; 1.255] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 25: exp(L_s) = 1.144 [1.045; 1.252] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 27: exp(L_s) = 1.194 [1.085; 1.313] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 29: exp(L_s) = 1.208 [1.186; 1.231] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 31: exp(L_s) = 1.229 [1.206; 1.253] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 1: exp(L_s) = 1.121 [1.100; 1.142] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 3: exp(L_s) = 1.099 [1.071; 1.129] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 5: exp(L_s) = 1.124 [1.089; 1.160] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 7: exp(L_s) = 1.112 [1.087; 1.137] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 9: exp(L_s) = 1.115 [1.071; 1.161] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 11: exp(L_s) = 1.092 [1.071; 1.113] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 13: exp(L_s) = 1.088 [1.060; 1.117] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 15: exp(L_s) = 1.099 [1.082; 1.116] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 17: exp(L_s) = 1.096 [1.054; 1.140] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 19: exp(L_s) = 1.088 [1.059; 1.118] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 21: exp(L_s) = 1.098 [1.073; 1.124] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 23: exp(L_s) = 1.075 [1.009; 1.146] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 25: exp(L_s) = 1.096 [1.035; 1.161] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 27: exp(L_s) = 1.072 [1.040; 1.105] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 29: exp(L_s) = 1.083 [1.056; 1.112] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 31: exp(L_s) = 1.104 [1.057; 1.152] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| regrow | 0.25 | sefer/sys | 0.329 [0.325; 0.334] | 0.318 | 0.329 | 0.346 | 7 | 0.00 | 0.00 |
| regrow | 0.25 | mi/sys | 0.333 [0.328; 0.339] | 0.325 | 0.331 | 0.350 | 7 | 0.00 | 0.00 |
| regrow | 1.0 | sefer/sys | 0.334 [0.331; 0.337] | 0.327 | 0.332 | 0.346 | 1 | 0.00 | 0.00 |
| regrow | 1.0 | mi/sys | 0.304 [0.302; 0.306] | 0.298 | 0.303 | 0.310 | 3 | 0.00 | 0.00 |
| grow64 | 0.25 | sefer/sys | 0.436 [0.434; 0.440] | 0.429 | 0.436 | 0.446 | 13 | 0.00 | 0.00 |
| grow64 | 0.25 | mi/sys | 0.377 [0.370; 0.383] | 0.360 | 0.378 | 0.394 | 11 | 0.00 | 0.00 |
| grow64 | 1.0 | sefer/sys | 0.433 [0.428; 0.442] | 0.425 | 0.430 | 0.464 | 5 | 0.00 | 0.00 |
| grow64 | 1.0 | mi/sys | 0.365 [0.359; 0.371] | 0.351 | 0.362 | 0.392 | 5 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-fc84d6567146d036fc9d285a4fb28ebc` ensemble `grow64` scale 0.25 sefer/mi: point 1.158047 CI [1.136639, 1.180377] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-33da0e75b4af088bdf2d27b22b4f6e45` seed seed 1 `grow64` scale 0.25 sefer/mi: point 1.158476 CI [1.065145, 1.259986] (Student-t 95%, df=5)
- `p322-72ea0d0dbd84f7b74db269f1d5aa95c8` seed seed 3 `grow64` scale 0.25 sefer/mi: point 1.155099 CI [1.067225, 1.250207] (Student-t 95%, df=5)
- `p322-b852586ffe9eef9e8c6da3463fdfd2bb` seed seed 5 `grow64` scale 0.25 sefer/mi: point 1.167494 CI [1.072449, 1.270963] (Student-t 95%, df=5)
- `p322-db1fb3e5648801f01d6709d4e684dc23` seed seed 7 `grow64` scale 0.25 sefer/mi: point 1.11706 CI [1.02527, 1.217067] (Student-t 95%, df=5)
- `p322-7959fe0e77d502b2983c377ad0378702` seed seed 9 `grow64` scale 0.25 sefer/mi: point 1.143781 CI [1.05961, 1.234639] (Student-t 95%, df=5)
- `p322-63d5baae619eb9fe1b0b814a21b524b9` seed seed 11 `grow64` scale 0.25 sefer/mi: point 1.108879 CI [1.036955, 1.185791] (Student-t 95%, df=5)
- `p322-af6c576e5d1437640353052dbac71459` seed seed 13 `grow64` scale 0.25 sefer/mi: point 1.191225 CI [1.057942, 1.3413] (Student-t 95%, df=5)
- `p322-14199f3f71b8ed3d1d905efc82f0539c` seed seed 15 `grow64` scale 0.25 sefer/mi: point 1.13302 CI [1.064488, 1.205964] (Student-t 95%, df=5)
- `p322-15e923097c845152a4d84c79c3862120` seed seed 17 `grow64` scale 0.25 sefer/mi: point 1.13788 CI [1.027708, 1.259863] (Student-t 95%, df=5)
- `p322-506b572fbfe00e16250ba19fbe50ea58` seed seed 19 `grow64` scale 0.25 sefer/mi: point 1.200452 CI [1.067132, 1.350429] (Student-t 95%, df=5)
- `p322-efa82dc2a925f0655740b39a36b44c78` seed seed 21 `grow64` scale 0.25 sefer/mi: point 1.169473 CI [1.07696, 1.269932] (Student-t 95%, df=5)
- `p322-1b5765b83e188e8a2589cb20f7bd4c4a` seed seed 23 `grow64` scale 0.25 sefer/mi: point 1.191561 CI [1.117158, 1.27092] (Student-t 95%, df=5)
- `p322-641613b8f95c8d38dc2d4def19878e95` seed seed 25 `grow64` scale 0.25 sefer/mi: point 1.167941 CI [1.083012, 1.25953] (Student-t 95%, df=5)
- `p322-cf1d81a5f47e38c2b689ac0e2b4ae445` seed seed 27 `grow64` scale 0.25 sefer/mi: point 1.136068 CI [1.029401, 1.253787] (Student-t 95%, df=5)
- `p322-6d8f14a0f6a1f1ef7a8131a2e068630d` seed seed 29 `grow64` scale 0.25 sefer/mi: point 1.159187 CI [1.070829, 1.254836] (Student-t 95%, df=5)
- `p322-0d6ac48e850d7d47309e1109ebdea634` seed seed 31 `grow64` scale 0.25 sefer/mi: point 1.196181 CI [1.127337, 1.269228] (Student-t 95%, df=5)
- `p322-a47b809890455d288248f5b17f5b6534` ensemble `grow64` scale 1.0 sefer/mi: point 1.187807 CI [1.161756, 1.214757] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-5c8d54164d47ca880a89940b9558ff9b` seed seed 1 `grow64` scale 1.0 sefer/mi: point 1.176608 CI [1.104554, 1.253363] (Student-t 95%, df=5)
- `p322-fd51ef1bacf90b95ab08c2b39f3894bd` seed seed 3 `grow64` scale 1.0 sefer/mi: point 1.224788 CI [1.210931, 1.238804] (Student-t 95%, df=5)
- `p322-727d4765bfa8879e6c7bda6c77291230` seed seed 7 `grow64` scale 1.0 sefer/mi: point 1.134307 CI [1.042902, 1.233724] (Student-t 95%, df=5)
- `p322-4239f325c69a8e008cc7facbc12c883f` seed seed 9 `grow64` scale 1.0 sefer/mi: point 1.144894 CI [1.048095, 1.250633] (Student-t 95%, df=5)
- `p322-02bbda972bd1c2114ae1534c1015055b` seed seed 11 `grow64` scale 1.0 sefer/mi: point 1.18229 CI [1.112512, 1.256445] (Student-t 95%, df=5)
- `p322-22a7190900a20349e3d8a41383140d39` seed seed 13 `grow64` scale 1.0 sefer/mi: point 1.204815 CI [1.178232, 1.231998] (Student-t 95%, df=5)
- `p322-dc8f2eedc7d3d5e821a008b757dee38d` seed seed 15 `grow64` scale 1.0 sefer/mi: point 1.278632 CI [1.159061, 1.410538] (Student-t 95%, df=5)
- `p322-f0cab2060e5b6553f3918b5b629be7db` seed seed 17 `grow64` scale 1.0 sefer/mi: point 1.205301 CI [1.186015, 1.224901] (Student-t 95%, df=5)
- `p322-5a2670ce5b44a83b912d48dc962d1033` seed seed 19 `grow64` scale 1.0 sefer/mi: point 1.152463 CI [1.049465, 1.265569] (Student-t 95%, df=5)
- `p322-da7eb842670b94d35f905d9c7ab858a2` seed seed 21 `grow64` scale 1.0 sefer/mi: point 1.167018 CI [1.090911, 1.248435] (Student-t 95%, df=5)
- `p322-3bab921728a65075d55876e10d5d04da` seed seed 23 `grow64` scale 1.0 sefer/mi: point 1.184334 CI [1.117359, 1.255324] (Student-t 95%, df=5)
- `p322-4d1591aeafe8f525b013f83c3ba06417` seed seed 25 `grow64` scale 1.0 sefer/mi: point 1.144022 CI [1.044958, 1.252478] (Student-t 95%, df=5)
- `p322-c4159aea63792befd254d2df90c1e6ad` seed seed 27 `grow64` scale 1.0 sefer/mi: point 1.193848 CI [1.085426, 1.3131] (Student-t 95%, df=5)
- `p322-75479384d5bf4aa991573455983df05a` seed seed 29 `grow64` scale 1.0 sefer/mi: point 1.20827 CI [1.185942, 1.231017] (Student-t 95%, df=5)
- `p322-cbe99309a93ae9ec88c4c343b9517390` seed seed 31 `grow64` scale 1.0 sefer/mi: point 1.229182 CI [1.206287, 1.252511] (Student-t 95%, df=5)
- `p322-7fb0ce57af02b375d0e18ec9b5ad41eb` ensemble `regrow` scale 1.0 sefer/mi: point 1.097508 CI [1.087697, 1.107204] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-8d35c3ba7d67c097672f8d0523a22b3c` seed seed 1 `regrow` scale 1.0 sefer/mi: point 1.120591 CI [1.099708, 1.141872] (Student-t 95%, df=5)
- `p322-33b22873619f14271334b69ec9b5e162` seed seed 3 `regrow` scale 1.0 sefer/mi: point 1.099388 CI [1.070795, 1.128744] (Student-t 95%, df=5)
- `p322-fda586975d9941b784d654c77bff46a7` seed seed 5 `regrow` scale 1.0 sefer/mi: point 1.123725 CI [1.088855, 1.15971] (Student-t 95%, df=5)
- `p322-9f9c9c501543197ddb2c979787606544` seed seed 7 `regrow` scale 1.0 sefer/mi: point 1.111595 CI [1.086558, 1.137208] (Student-t 95%, df=5)
- `p322-9f5af0336033b49a662ada0b8559d255` seed seed 9 `regrow` scale 1.0 sefer/mi: point 1.115156 CI [1.071421, 1.160675] (Student-t 95%, df=5)
- `p322-6aedbe89cae4f49dde77469aa61446c4` seed seed 11 `regrow` scale 1.0 sefer/mi: point 1.091718 CI [1.071009, 1.112828] (Student-t 95%, df=5)
- `p322-52f7bf6ccd8216dfcea9bf381ef85596` seed seed 13 `regrow` scale 1.0 sefer/mi: point 1.088164 CI [1.060106, 1.116965] (Student-t 95%, df=5)
- `p322-ca81ccc9abd2b2a2987845222b7698c6` seed seed 15 `regrow` scale 1.0 sefer/mi: point 1.099267 CI [1.082456, 1.11634] (Student-t 95%, df=5)
- `p322-d8bc801dfc2639751cc0737b46756cd3` seed seed 17 `regrow` scale 1.0 sefer/mi: point 1.095996 CI [1.053588, 1.14011] (Student-t 95%, df=5)
- `p322-8bcb0321c39454f107d14327a280881f` seed seed 19 `regrow` scale 1.0 sefer/mi: point 1.087989 CI [1.058512, 1.118287] (Student-t 95%, df=5)
- `p322-6d4089fce13b7802166447f335e8ba5e` seed seed 21 `regrow` scale 1.0 sefer/mi: point 1.097886 CI [1.072841, 1.123516] (Student-t 95%, df=5)
- `p322-8f4977becb683ab49191f959b36a23cd` seed seed 23 `regrow` scale 1.0 sefer/mi: point 1.075067 CI [1.008831, 1.145651] (Student-t 95%, df=5)
- `p322-9ff6e16d6134c34650de22e5c21d73a2` seed seed 25 `regrow` scale 1.0 sefer/mi: point 1.096273 CI [1.035243, 1.1609] (Student-t 95%, df=5)
- `p322-a8375d697879a13957464cd2dca599d1` seed seed 27 `regrow` scale 1.0 sefer/mi: point 1.071787 CI [1.039676, 1.104891] (Student-t 95%, df=5)
- `p322-09b171f66616bf1586b71b680d41fc6b` seed seed 29 `regrow` scale 1.0 sefer/mi: point 1.083209 CI [1.055562, 1.111579] (Student-t 95%, df=5)
- `p322-93fe2dd41f9e3675d72f80428da415b8` seed seed 31 `regrow` scale 1.0 sefer/mi: point 1.103851 CI [1.057297, 1.152456] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
