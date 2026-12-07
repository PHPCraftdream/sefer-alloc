# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: AMD (cpu `AMD EPYC 7763 64-Core Processor (4 logical cores)`), OS `Linux 7.0.0-1020-azure x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `f224e817d7cfa67ee44fc0a0c20652c448db5c14c21db643d67969316f286124` (ONE hash for all 1728 launches).
Plan: N = 1728 = 3 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| growmix | 0.25 | 1.118 [1.098; 1.135] | 1.038 | 1.127 | 1.159 | 5 | 1.00 | 1.00 | LOSS |
| growmix | 1.0 | 1.165 [1.154; 1.174] | 1.126 | 1.168 | 1.188 | 15 | 1.00 | 1.00 | LOSS |
| grow64 | 0.25 | 1.139 [1.115; 1.163] | 1.069 | 1.127 | 1.216 | 31 | 1.00 | 1.00 | LOSS |
| grow64 | 1.0 | 1.160 [1.134; 1.185] | 1.089 | 1.153 | 1.235 | 11 | 1.00 | 1.00 | LOSS |
| regrow | 0.25 | 1.019 [0.997; 1.041] | 0.960 | 1.023 | 1.057 | 23 | 0.69 | 0.44 | no |
| regrow | 1.0 | 1.113 [1.106; 1.120] | 1.100 | 1.112 | 1.138 | 9 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `grow64` scale 0.25 seed 1: exp(L_s) = 1.110 [1.067; 1.155] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 3: exp(L_s) = 1.089 [1.004; 1.182] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 7: exp(L_s) = 1.122 [1.039; 1.212] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 9: exp(L_s) = 1.113 [1.019; 1.215] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 11: exp(L_s) = 1.177 [1.096; 1.264] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 13: exp(L_s) = 1.203 [1.165; 1.242] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 15: exp(L_s) = 1.126 [1.028; 1.232] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 17: exp(L_s) = 1.129 [1.037; 1.229] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 19: exp(L_s) = 1.108 [1.008; 1.219] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 21: exp(L_s) = 1.152 [1.050; 1.263] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 23: exp(L_s) = 1.185 [1.153; 1.218] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 25: exp(L_s) = 1.117 [1.011; 1.235] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 27: exp(L_s) = 1.184 [1.116; 1.256] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 29: exp(L_s) = 1.140 [1.043; 1.247] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 31: exp(L_s) = 1.216 [1.209; 1.223] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 1: exp(L_s) = 1.189 [1.111; 1.272] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 3: exp(L_s) = 1.089 [1.003; 1.183] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 5: exp(L_s) = 1.221 [1.209; 1.234] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 7: exp(L_s) = 1.186 [1.094; 1.285] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 9: exp(L_s) = 1.120 [1.027; 1.223] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 11: exp(L_s) = 1.235 [1.212; 1.259] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 13: exp(L_s) = 1.140 [1.037; 1.253] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 15: exp(L_s) = 1.175 [1.107; 1.248] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 17: exp(L_s) = 1.187 [1.068; 1.320] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 19: exp(L_s) = 1.156 [1.058; 1.264] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 21: exp(L_s) = 1.206 [1.191; 1.222] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 23: exp(L_s) = 1.130 [1.031; 1.239] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 25: exp(L_s) = 1.146 [1.054; 1.247] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 27: exp(L_s) = 1.149 [1.044; 1.264] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 29: exp(L_s) = 1.118 [1.012; 1.234] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 31: exp(L_s) = 1.118 [1.014; 1.232] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 1: exp(L_s) = 1.143 [1.057; 1.237] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 3: exp(L_s) = 1.125 [1.087; 1.164] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 5: exp(L_s) = 1.159 [1.117; 1.203] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 7: exp(L_s) = 1.145 [1.120; 1.170] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 9: exp(L_s) = 1.149 [1.127; 1.171] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 11: exp(L_s) = 1.116 [1.080; 1.155] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 13: exp(L_s) = 1.136 [1.115; 1.156] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 15: exp(L_s) = 1.132 [1.104; 1.160] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 19: exp(L_s) = 1.134 [1.118; 1.150] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 21: exp(L_s) = 1.078 [1.022; 1.136] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 23: exp(L_s) = 1.102 [1.019; 1.191] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 25: exp(L_s) = 1.129 [1.073; 1.188] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 27: exp(L_s) = 1.112 [1.078; 1.146] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 29: exp(L_s) = 1.094 [1.046; 1.145] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 31: exp(L_s) = 1.111 [1.069; 1.154] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 1: exp(L_s) = 1.163 [1.140; 1.187] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 3: exp(L_s) = 1.146 [1.105; 1.189] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 5: exp(L_s) = 1.170 [1.147; 1.193] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 7: exp(L_s) = 1.144 [1.089; 1.202] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 9: exp(L_s) = 1.171 [1.162; 1.180] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 11: exp(L_s) = 1.166 [1.137; 1.196] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 13: exp(L_s) = 1.170 [1.149; 1.192] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 15: exp(L_s) = 1.188 [1.130; 1.248] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 17: exp(L_s) = 1.176 [1.139; 1.213] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 19: exp(L_s) = 1.126 [1.063; 1.192] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 21: exp(L_s) = 1.153 [1.131; 1.176] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 23: exp(L_s) = 1.184 [1.166; 1.203] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 25: exp(L_s) = 1.167 [1.121; 1.215] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 27: exp(L_s) = 1.169 [1.127; 1.212] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 29: exp(L_s) = 1.165 [1.149; 1.182] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 31: exp(L_s) = 1.175 [1.167; 1.182] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 7: exp(L_s) = 1.040 [1.014; 1.068] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 17: exp(L_s) = 1.051 [1.027; 1.077] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 23: exp(L_s) = 1.057 [1.020; 1.096] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 1: exp(L_s) = 1.119 [1.101; 1.138] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 3: exp(L_s) = 1.100 [1.074; 1.126] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 5: exp(L_s) = 1.113 [1.096; 1.129] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 7: exp(L_s) = 1.112 [1.092; 1.132] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 9: exp(L_s) = 1.138 [1.097; 1.180] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 11: exp(L_s) = 1.100 [1.080; 1.120] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 13: exp(L_s) = 1.117 [1.098; 1.136] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 15: exp(L_s) = 1.105 [1.083; 1.128] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 17: exp(L_s) = 1.101 [1.070; 1.132] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 19: exp(L_s) = 1.105 [1.086; 1.124] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 21: exp(L_s) = 1.123 [1.086; 1.161] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 23: exp(L_s) = 1.112 [1.080; 1.145] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 25: exp(L_s) = 1.134 [1.117; 1.152] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 27: exp(L_s) = 1.117 [1.090; 1.144] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 29: exp(L_s) = 1.104 [1.086; 1.122] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 31: exp(L_s) = 1.108 [1.084; 1.133] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| growmix | 0.25 | sefer/sys | 0.318 [0.316; 0.322] | 0.310 | 0.318 | 0.328 | 5 | 0.00 | 0.00 |
| growmix | 0.25 | mi/sys | 0.285 [0.281; 0.290] | 0.277 | 0.283 | 0.312 | 17 | 0.00 | 0.00 |
| growmix | 1.0 | sefer/sys | 0.297 [0.295; 0.299] | 0.291 | 0.297 | 0.302 | 15 | 0.00 | 0.00 |
| growmix | 1.0 | mi/sys | 0.255 [0.253; 0.258] | 0.250 | 0.255 | 0.262 | 19 | 0.00 | 0.00 |
| grow64 | 0.25 | sefer/sys | 0.440 [0.437; 0.441] | 0.434 | 0.440 | 0.443 | 23 | 0.00 | 0.00 |
| grow64 | 0.25 | mi/sys | 0.386 [0.377; 0.395] | 0.361 | 0.391 | 0.415 | 5 | 0.00 | 0.00 |
| grow64 | 1.0 | sefer/sys | 0.429 [0.427; 0.432] | 0.424 | 0.429 | 0.439 | 17 | 0.00 | 0.00 |
| grow64 | 1.0 | mi/sys | 0.370 [0.363; 0.378] | 0.352 | 0.371 | 0.390 | 3 | 0.00 | 0.00 |
| regrow | 0.25 | sefer/sys | 0.349 [0.344; 0.353] | 0.340 | 0.348 | 0.363 | 11 | 0.00 | 0.00 |
| regrow | 0.25 | mi/sys | 0.342 [0.337; 0.348] | 0.330 | 0.338 | 0.358 | 31 | 0.00 | 0.00 |
| regrow | 1.0 | sefer/sys | 0.346 [0.344; 0.349] | 0.341 | 0.345 | 0.354 | 7 | 0.00 | 0.00 |
| regrow | 1.0 | mi/sys | 0.311 [0.309; 0.313] | 0.305 | 0.310 | 0.319 | 7 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-fc84d6567146d036fc9d285a4fb28ebc` ensemble `grow64` scale 0.25 sefer/mi: point 1.139228 CI [1.114633, 1.16339] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-33da0e75b4af088bdf2d27b22b4f6e45` seed seed 1 `grow64` scale 0.25 sefer/mi: point 1.109896 CI [1.066831, 1.154699] (Student-t 95%, df=5)
- `p322-72ea0d0dbd84f7b74db269f1d5aa95c8` seed seed 3 `grow64` scale 0.25 sefer/mi: point 1.089173 CI [1.003559, 1.18209] (Student-t 95%, df=5)
- `p322-db1fb3e5648801f01d6709d4e684dc23` seed seed 7 `grow64` scale 0.25 sefer/mi: point 1.12184 CI [1.038507, 1.21186] (Student-t 95%, df=5)
- `p322-7959fe0e77d502b2983c377ad0378702` seed seed 9 `grow64` scale 0.25 sefer/mi: point 1.113117 CI [1.01949, 1.215342] (Student-t 95%, df=5)
- `p322-63d5baae619eb9fe1b0b814a21b524b9` seed seed 11 `grow64` scale 0.25 sefer/mi: point 1.176782 CI [1.095897, 1.263637] (Student-t 95%, df=5)
- `p322-af6c576e5d1437640353052dbac71459` seed seed 13 `grow64` scale 0.25 sefer/mi: point 1.202771 CI [1.164885, 1.24189] (Student-t 95%, df=5)
- `p322-14199f3f71b8ed3d1d905efc82f0539c` seed seed 15 `grow64` scale 0.25 sefer/mi: point 1.125579 CI [1.028109, 1.23229] (Student-t 95%, df=5)
- `p322-15e923097c845152a4d84c79c3862120` seed seed 17 `grow64` scale 0.25 sefer/mi: point 1.12889 CI [1.037166, 1.228726] (Student-t 95%, df=5)
- `p322-506b572fbfe00e16250ba19fbe50ea58` seed seed 19 `grow64` scale 0.25 sefer/mi: point 1.108123 CI [1.007732, 1.218515] (Student-t 95%, df=5)
- `p322-efa82dc2a925f0655740b39a36b44c78` seed seed 21 `grow64` scale 0.25 sefer/mi: point 1.151856 CI [1.050402, 1.263109] (Student-t 95%, df=5)
- `p322-1b5765b83e188e8a2589cb20f7bd4c4a` seed seed 23 `grow64` scale 0.25 sefer/mi: point 1.185145 CI [1.152874, 1.21832] (Student-t 95%, df=5)
- `p322-641613b8f95c8d38dc2d4def19878e95` seed seed 25 `grow64` scale 0.25 sefer/mi: point 1.117483 CI [1.011123, 1.23503] (Student-t 95%, df=5)
- `p322-cf1d81a5f47e38c2b689ac0e2b4ae445` seed seed 27 `grow64` scale 0.25 sefer/mi: point 1.183988 CI [1.115833, 1.256306] (Student-t 95%, df=5)
- `p322-6d8f14a0f6a1f1ef7a8131a2e068630d` seed seed 29 `grow64` scale 0.25 sefer/mi: point 1.140288 CI [1.042594, 1.247135] (Student-t 95%, df=5)
- `p322-0d6ac48e850d7d47309e1109ebdea634` seed seed 31 `grow64` scale 0.25 sefer/mi: point 1.21576 CI [1.20858, 1.222982] (Student-t 95%, df=5)
- `p322-a47b809890455d288248f5b17f5b6534` ensemble `grow64` scale 1.0 sefer/mi: point 1.159688 CI [1.134142, 1.18459] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-5c8d54164d47ca880a89940b9558ff9b` seed seed 1 `grow64` scale 1.0 sefer/mi: point 1.188663 CI [1.111077, 1.271666] (Student-t 95%, df=5)
- `p322-fd51ef1bacf90b95ab08c2b39f3894bd` seed seed 3 `grow64` scale 1.0 sefer/mi: point 1.088847 CI [1.00261, 1.182502] (Student-t 95%, df=5)
- `p322-cfa8806acf61747b32706134fb6b9f22` seed seed 5 `grow64` scale 1.0 sefer/mi: point 1.221164 CI [1.208933, 1.23352] (Student-t 95%, df=5)
- `p322-727d4765bfa8879e6c7bda6c77291230` seed seed 7 `grow64` scale 1.0 sefer/mi: point 1.185868 CI [1.094322, 1.285071] (Student-t 95%, df=5)
- `p322-4239f325c69a8e008cc7facbc12c883f` seed seed 9 `grow64` scale 1.0 sefer/mi: point 1.120389 CI [1.026593, 1.222756] (Student-t 95%, df=5)
- `p322-02bbda972bd1c2114ae1534c1015055b` seed seed 11 `grow64` scale 1.0 sefer/mi: point 1.235186 CI [1.211607, 1.259223] (Student-t 95%, df=5)
- `p322-22a7190900a20349e3d8a41383140d39` seed seed 13 `grow64` scale 1.0 sefer/mi: point 1.139814 CI [1.036726, 1.253154] (Student-t 95%, df=5)
- `p322-dc8f2eedc7d3d5e821a008b757dee38d` seed seed 15 `grow64` scale 1.0 sefer/mi: point 1.175355 CI [1.106529, 1.248461] (Student-t 95%, df=5)
- `p322-f0cab2060e5b6553f3918b5b629be7db` seed seed 17 `grow64` scale 1.0 sefer/mi: point 1.187339 CI [1.067623, 1.320479] (Student-t 95%, df=5)
- `p322-5a2670ce5b44a83b912d48dc962d1033` seed seed 19 `grow64` scale 1.0 sefer/mi: point 1.156324 CI [1.058116, 1.263646] (Student-t 95%, df=5)
- `p322-da7eb842670b94d35f905d9c7ab858a2` seed seed 21 `grow64` scale 1.0 sefer/mi: point 1.206315 CI [1.190572, 1.222265] (Student-t 95%, df=5)
- `p322-3bab921728a65075d55876e10d5d04da` seed seed 23 `grow64` scale 1.0 sefer/mi: point 1.130189 CI [1.030553, 1.239459] (Student-t 95%, df=5)
- `p322-4d1591aeafe8f525b013f83c3ba06417` seed seed 25 `grow64` scale 1.0 sefer/mi: point 1.146188 CI [1.053731, 1.246758] (Student-t 95%, df=5)
- `p322-c4159aea63792befd254d2df90c1e6ad` seed seed 27 `grow64` scale 1.0 sefer/mi: point 1.148968 CI [1.044495, 1.26389] (Student-t 95%, df=5)
- `p322-75479384d5bf4aa991573455983df05a` seed seed 29 `grow64` scale 1.0 sefer/mi: point 1.117531 CI [1.012405, 1.233573] (Student-t 95%, df=5)
- `p322-cbe99309a93ae9ec88c4c343b9517390` seed seed 31 `grow64` scale 1.0 sefer/mi: point 1.117962 CI [1.014285, 1.232237] (Student-t 95%, df=5)
- `p322-17a4f12173dc255702cfa170373b173d` ensemble `growmix` scale 0.25 sefer/mi: point 1.118422 CI [1.097538, 1.134699] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-88bf714231a19a31fed0b4ca567ec036` seed seed 1 `growmix` scale 0.25 sefer/mi: point 1.143424 CI [1.056901, 1.237029] (Student-t 95%, df=5)
- `p322-f0bfd9d3a7d4dc96350b8261b4884dd0` seed seed 3 `growmix` scale 0.25 sefer/mi: point 1.124925 CI [1.087223, 1.163934] (Student-t 95%, df=5)
- `p322-f06a169fbb3f05ac1dba3a9b657ded9a` seed seed 5 `growmix` scale 0.25 sefer/mi: point 1.159332 CI [1.117291, 1.202956] (Student-t 95%, df=5)
- `p322-eebebb6db3f61e4c0ae079da259472f2` seed seed 7 `growmix` scale 0.25 sefer/mi: point 1.144505 CI [1.11992, 1.169629] (Student-t 95%, df=5)
- `p322-0be86ddb1ec92e6a5eb86b1677a75654` seed seed 9 `growmix` scale 0.25 sefer/mi: point 1.148815 CI [1.126615, 1.171451] (Student-t 95%, df=5)
- `p322-ea1712c1a104fbf84a37ac0288479a92` seed seed 11 `growmix` scale 0.25 sefer/mi: point 1.116451 CI [1.079623, 1.154535] (Student-t 95%, df=5)
- `p322-fa8953377caf93114666bfb1c046aa79` seed seed 13 `growmix` scale 0.25 sefer/mi: point 1.135775 CI [1.115459, 1.156461] (Student-t 95%, df=5)
- `p322-ee24fe91a377c06bdeeb4fb5815c7ad4` seed seed 15 `growmix` scale 0.25 sefer/mi: point 1.131809 CI [1.104424, 1.159873] (Student-t 95%, df=5)
- `p322-3467588bbf1ece853bf79ad447698c03` seed seed 19 `growmix` scale 0.25 sefer/mi: point 1.133951 CI [1.11843, 1.149687] (Student-t 95%, df=5)
- `p322-072ae77ba1eb8e1f82323cf75eda97ac` seed seed 21 `growmix` scale 0.25 sefer/mi: point 1.077639 CI [1.022138, 1.136153] (Student-t 95%, df=5)
- `p322-81a37113478087a638c454c5a82b2d43` seed seed 23 `growmix` scale 0.25 sefer/mi: point 1.101531 CI [1.018588, 1.191228] (Student-t 95%, df=5)
- `p322-8098f9cc1645d964236a716a24cbbee3` seed seed 25 `growmix` scale 0.25 sefer/mi: point 1.129195 CI [1.073155, 1.18816] (Student-t 95%, df=5)
- `p322-3228edd942f9cabcc7374a5e7bd510d1` seed seed 27 `growmix` scale 0.25 sefer/mi: point 1.111522 CI [1.078102, 1.145978] (Student-t 95%, df=5)
- `p322-0be3ea01f6cb36a002ddcb39416829ec` seed seed 29 `growmix` scale 0.25 sefer/mi: point 1.094206 CI [1.045728, 1.144932] (Student-t 95%, df=5)
- `p322-3347ce2cb0a11749640d9ba41efad89e` seed seed 31 `growmix` scale 0.25 sefer/mi: point 1.110547 CI [1.068715, 1.154016] (Student-t 95%, df=5)
- `p322-4726070fc637952e2deca3b41a39d96d` ensemble `growmix` scale 1.0 sefer/mi: point 1.164501 CI [1.154145, 1.173919] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-f0f4495f093c2e0be26f4372b07094c2` seed seed 1 `growmix` scale 1.0 sefer/mi: point 1.163093 CI [1.139769, 1.186895] (Student-t 95%, df=5)
- `p322-671f7e58296af1ab01e40b537beadca8` seed seed 3 `growmix` scale 1.0 sefer/mi: point 1.146459 CI [1.105308, 1.189141] (Student-t 95%, df=5)
- `p322-40e6c4cf0f59bd4d5ed026880b32fbba` seed seed 5 `growmix` scale 1.0 sefer/mi: point 1.169712 CI [1.146709, 1.193176] (Student-t 95%, df=5)
- `p322-a295a44cc279fda255f34d6835a17255` seed seed 7 `growmix` scale 1.0 sefer/mi: point 1.144118 CI [1.089014, 1.20201] (Student-t 95%, df=5)
- `p322-cd0aff27ef014f26f28cd16a3fbf79c7` seed seed 9 `growmix` scale 1.0 sefer/mi: point 1.171126 CI [1.162235, 1.180086] (Student-t 95%, df=5)
- `p322-508100bbaa05edb1f59f10e9018d2ffa` seed seed 11 `growmix` scale 1.0 sefer/mi: point 1.166089 CI [1.137025, 1.195895] (Student-t 95%, df=5)
- `p322-c73dfd0bd3d25a258d3b909afbf85429` seed seed 13 `growmix` scale 1.0 sefer/mi: point 1.170402 CI [1.149087, 1.192113] (Student-t 95%, df=5)
- `p322-e110ede4006c43b8dee99c7a1d6755e6` seed seed 15 `growmix` scale 1.0 sefer/mi: point 1.187964 CI [1.130399, 1.24846] (Student-t 95%, df=5)
- `p322-1777ee606756933475719f3744b709fb` seed seed 17 `growmix` scale 1.0 sefer/mi: point 1.175811 CI [1.139485, 1.213294] (Student-t 95%, df=5)
- `p322-0384b637bc3adf5e01b1e024a5a1ff29` seed seed 19 `growmix` scale 1.0 sefer/mi: point 1.125709 CI [1.063493, 1.191565] (Student-t 95%, df=5)
- `p322-d41b9a692e26103c0b9ec3ffa26eb101` seed seed 21 `growmix` scale 1.0 sefer/mi: point 1.153429 CI [1.130926, 1.176379] (Student-t 95%, df=5)
- `p322-a9e1d7440b1291f50212486e09863790` seed seed 23 `growmix` scale 1.0 sefer/mi: point 1.184226 CI [1.16593, 1.202809] (Student-t 95%, df=5)
- `p322-6af95f068a3726063741f826e854432e` seed seed 25 `growmix` scale 1.0 sefer/mi: point 1.166791 CI [1.120596, 1.214891] (Student-t 95%, df=5)
- `p322-d07c8fce5e28ac64d7f7d1c968a103e3` seed seed 27 `growmix` scale 1.0 sefer/mi: point 1.168717 CI [1.127076, 1.211896] (Student-t 95%, df=5)
- `p322-cb9a68fde160c28367ba3af8474eaa18` seed seed 29 `growmix` scale 1.0 sefer/mi: point 1.165435 CI [1.149474, 1.181618] (Student-t 95%, df=5)
- `p322-71246f007280ade86a000e3e0e5c3ff1` seed seed 31 `growmix` scale 1.0 sefer/mi: point 1.174526 CI [1.167149, 1.181951] (Student-t 95%, df=5)
- `p322-6918caf17fb51ecdd256875c086034e1` seed seed 7 `regrow` scale 0.25 sefer/mi: point 1.040241 CI [1.013576, 1.067608] (Student-t 95%, df=5)
- `p322-372bcc410ec73de2623126f60b528740` seed seed 17 `regrow` scale 0.25 sefer/mi: point 1.051404 CI [1.026769, 1.07663] (Student-t 95%, df=5)
- `p322-6b2cfe0f52f35a41e1997e188fb7892e` seed seed 23 `regrow` scale 0.25 sefer/mi: point 1.057088 CI [1.020004, 1.095521] (Student-t 95%, df=5)
- `p322-7fb0ce57af02b375d0e18ec9b5ad41eb` ensemble `regrow` scale 1.0 sefer/mi: point 1.112817 CI [1.106055, 1.12036] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-8d35c3ba7d67c097672f8d0523a22b3c` seed seed 1 `regrow` scale 1.0 sefer/mi: point 1.119493 CI [1.101412, 1.137871] (Student-t 95%, df=5)
- `p322-33b22873619f14271334b69ec9b5e162` seed seed 3 `regrow` scale 1.0 sefer/mi: point 1.099729 CI [1.074047, 1.126025] (Student-t 95%, df=5)
- `p322-fda586975d9941b784d654c77bff46a7` seed seed 5 `regrow` scale 1.0 sefer/mi: point 1.112521 CI [1.095897, 1.129397] (Student-t 95%, df=5)
- `p322-9f9c9c501543197ddb2c979787606544` seed seed 7 `regrow` scale 1.0 sefer/mi: point 1.11159 CI [1.091571, 1.131976] (Student-t 95%, df=5)
- `p322-9f5af0336033b49a662ada0b8559d255` seed seed 9 `regrow` scale 1.0 sefer/mi: point 1.13781 CI [1.097286, 1.179831] (Student-t 95%, df=5)
- `p322-6aedbe89cae4f49dde77469aa61446c4` seed seed 11 `regrow` scale 1.0 sefer/mi: point 1.099621 CI [1.079602, 1.120011] (Student-t 95%, df=5)
- `p322-52f7bf6ccd8216dfcea9bf381ef85596` seed seed 13 `regrow` scale 1.0 sefer/mi: point 1.116789 CI [1.098348, 1.13554] (Student-t 95%, df=5)
- `p322-ca81ccc9abd2b2a2987845222b7698c6` seed seed 15 `regrow` scale 1.0 sefer/mi: point 1.105453 CI [1.083249, 1.128113] (Student-t 95%, df=5)
- `p322-d8bc801dfc2639751cc0737b46756cd3` seed seed 17 `regrow` scale 1.0 sefer/mi: point 1.100504 CI [1.070067, 1.131805] (Student-t 95%, df=5)
- `p322-8bcb0321c39454f107d14327a280881f` seed seed 19 `regrow` scale 1.0 sefer/mi: point 1.10497 CI [1.085782, 1.124497] (Student-t 95%, df=5)
- `p322-6d4089fce13b7802166447f335e8ba5e` seed seed 21 `regrow` scale 1.0 sefer/mi: point 1.122553 CI [1.0856, 1.160764] (Student-t 95%, df=5)
- `p322-8f4977becb683ab49191f959b36a23cd` seed seed 23 `regrow` scale 1.0 sefer/mi: point 1.112112 CI [1.080419, 1.144735] (Student-t 95%, df=5)
- `p322-9ff6e16d6134c34650de22e5c21d73a2` seed seed 25 `regrow` scale 1.0 sefer/mi: point 1.134109 CI [1.116874, 1.15161] (Student-t 95%, df=5)
- `p322-a8375d697879a13957464cd2dca599d1` seed seed 27 `regrow` scale 1.0 sefer/mi: point 1.116599 CI [1.089701, 1.144162] (Student-t 95%, df=5)
- `p322-09b171f66616bf1586b71b680d41fc6b` seed seed 29 `regrow` scale 1.0 sefer/mi: point 1.103788 CI [1.085847, 1.122026] (Student-t 95%, df=5)
- `p322-93fe2dd41f9e3675d72f80428da415b8` seed seed 31 `regrow` scale 1.0 sefer/mi: point 1.108312 CI [1.0844, 1.132752] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
