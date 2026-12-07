# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: AMD (cpu `AMD EPYC 9V45 96-Core Processor (4 logical cores)`), OS `Linux 7.0.0-1020-azure x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `b15c124c9493b7d46279e5d67072a0eadb93b8af00dfac4f76758463089519bf` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| phase | 0.25 | 1.024 [1.007; 1.042] | 0.967 | 1.025 | 1.085 | 13 | 0.75 | 0.44 | no |
| phase | 1.0 | 1.132 [1.121; 1.145] | 1.100 | 1.128 | 1.195 | 25 | 1.00 | 1.00 | LOSS |
| growmix | 0.25 | 1.251 [1.233; 1.281] | 1.203 | 1.245 | 1.392 | 31 | 1.00 | 1.00 | LOSS |
| growmix | 1.0 | 1.270 [1.247; 1.288] | 1.170 | 1.274 | 1.326 | 21 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `growmix` scale 0.25 seed 1: exp(L_s) = 1.240 [1.223; 1.258] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 3: exp(L_s) = 1.203 [1.164; 1.245] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 5: exp(L_s) = 1.217 [1.170; 1.265] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 7: exp(L_s) = 1.246 [1.209; 1.284] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 9: exp(L_s) = 1.242 [1.206; 1.279] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 11: exp(L_s) = 1.251 [1.212; 1.292] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 13: exp(L_s) = 1.281 [1.260; 1.301] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 15: exp(L_s) = 1.245 [1.219; 1.271] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 17: exp(L_s) = 1.246 [1.195; 1.299] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 19: exp(L_s) = 1.272 [1.246; 1.299] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 21: exp(L_s) = 1.228 [1.191; 1.266] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 23: exp(L_s) = 1.269 [1.227; 1.312] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 25: exp(L_s) = 1.212 [1.189; 1.235] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 27: exp(L_s) = 1.241 [1.218; 1.264] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 29: exp(L_s) = 1.247 [1.224; 1.271] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 31: exp(L_s) = 1.392 [1.111; 1.744] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 1: exp(L_s) = 1.303 [1.207; 1.407] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 3: exp(L_s) = 1.273 [1.253; 1.292] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 7: exp(L_s) = 1.280 [1.264; 1.296] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 9: exp(L_s) = 1.271 [1.260; 1.282] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 11: exp(L_s) = 1.280 [1.262; 1.299] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 13: exp(L_s) = 1.262 [1.234; 1.290] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 15: exp(L_s) = 1.253 [1.242; 1.263] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 17: exp(L_s) = 1.290 [1.267; 1.314] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 19: exp(L_s) = 1.285 [1.260; 1.311] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 21: exp(L_s) = 1.326 [1.189; 1.477] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 23: exp(L_s) = 1.276 [1.256; 1.296] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 25: exp(L_s) = 1.249 [1.232; 1.266] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 27: exp(L_s) = 1.259 [1.238; 1.280] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 29: exp(L_s) = 1.264 [1.247; 1.281] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 31: exp(L_s) = 1.284 [1.268; 1.299] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 5: exp(L_s) = 1.043 [1.016; 1.070] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 27: exp(L_s) = 1.033 [1.008; 1.058] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 1: exp(L_s) = 1.122 [1.109; 1.136] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 3: exp(L_s) = 1.128 [1.096; 1.161] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 5: exp(L_s) = 1.131 [1.105; 1.159] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 7: exp(L_s) = 1.146 [1.123; 1.169] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 9: exp(L_s) = 1.126 [1.108; 1.146] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 11: exp(L_s) = 1.146 [1.100; 1.194] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 13: exp(L_s) = 1.132 [1.096; 1.168] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 15: exp(L_s) = 1.121 [1.101; 1.142] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 17: exp(L_s) = 1.156 [1.128; 1.185] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 19: exp(L_s) = 1.128 [1.118; 1.139] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 21: exp(L_s) = 1.111 [1.074; 1.148] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 23: exp(L_s) = 1.119 [1.090; 1.149] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 25: exp(L_s) = 1.195 [1.097; 1.302] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 27: exp(L_s) = 1.121 [1.110; 1.133] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 29: exp(L_s) = 1.100 [1.040; 1.164] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 31: exp(L_s) = 1.129 [1.108; 1.150] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| phase | 0.25 | sefer/sys | 0.500 [0.496; 0.506] | 0.488 | 0.499 | 0.519 | 13 | 0.00 | 0.00 |
| phase | 0.25 | mi/sys | 0.489 [0.483; 0.496] | 0.478 | 0.488 | 0.515 | 25 | 0.00 | 0.00 |
| phase | 1.0 | sefer/sys | 0.479 [0.474; 0.484] | 0.468 | 0.476 | 0.505 | 25 | 0.00 | 0.00 |
| phase | 1.0 | mi/sys | 0.423 [0.420; 0.427] | 0.415 | 0.422 | 0.439 | 29 | 0.00 | 0.00 |
| growmix | 0.25 | sefer/sys | 0.349 [0.344; 0.359] | 0.338 | 0.348 | 0.389 | 31 | 0.00 | 0.00 |
| growmix | 0.25 | mi/sys | 0.279 [0.277; 0.281] | 0.273 | 0.279 | 0.287 | 5 | 0.00 | 0.00 |
| growmix | 1.0 | sefer/sys | 0.307 [0.302; 0.312] | 0.289 | 0.308 | 0.320 | 21 | 0.00 | 0.00 |
| growmix | 1.0 | mi/sys | 0.242 [0.237; 0.247] | 0.226 | 0.242 | 0.264 | 5 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-17a4f12173dc255702cfa170373b173d` ensemble `growmix` scale 0.25 sefer/mi: point 1.251323 CI [1.233038, 1.280924] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-88bf714231a19a31fed0b4ca567ec036` seed seed 1 `growmix` scale 0.25 sefer/mi: point 1.240404 CI [1.223124, 1.257929] (Student-t 95%, df=5)
- `p322-f0bfd9d3a7d4dc96350b8261b4884dd0` seed seed 3 `growmix` scale 0.25 sefer/mi: point 1.203432 CI [1.163547, 1.244684] (Student-t 95%, df=5)
- `p322-f06a169fbb3f05ac1dba3a9b657ded9a` seed seed 5 `growmix` scale 0.25 sefer/mi: point 1.216832 CI [1.170303, 1.26521] (Student-t 95%, df=5)
- `p322-eebebb6db3f61e4c0ae079da259472f2` seed seed 7 `growmix` scale 0.25 sefer/mi: point 1.246018 CI [1.208859, 1.284319] (Student-t 95%, df=5)
- `p322-0be86ddb1ec92e6a5eb86b1677a75654` seed seed 9 `growmix` scale 0.25 sefer/mi: point 1.242153 CI [1.206151, 1.27923] (Student-t 95%, df=5)
- `p322-ea1712c1a104fbf84a37ac0288479a92` seed seed 11 `growmix` scale 0.25 sefer/mi: point 1.251306 CI [1.211702, 1.292205] (Student-t 95%, df=5)
- `p322-fa8953377caf93114666bfb1c046aa79` seed seed 13 `growmix` scale 0.25 sefer/mi: point 1.280574 CI [1.260031, 1.301451] (Student-t 95%, df=5)
- `p322-ee24fe91a377c06bdeeb4fb5815c7ad4` seed seed 15 `growmix` scale 0.25 sefer/mi: point 1.244753 CI [1.218659, 1.271406] (Student-t 95%, df=5)
- `p322-5bb0a9c5b01ee76b2cf7e41dd405ab88` seed seed 17 `growmix` scale 0.25 sefer/mi: point 1.246179 CI [1.195307, 1.299217] (Student-t 95%, df=5)
- `p322-3467588bbf1ece853bf79ad447698c03` seed seed 19 `growmix` scale 0.25 sefer/mi: point 1.271905 CI [1.245707, 1.298654] (Student-t 95%, df=5)
- `p322-072ae77ba1eb8e1f82323cf75eda97ac` seed seed 21 `growmix` scale 0.25 sefer/mi: point 1.227896 CI [1.190508, 1.266457] (Student-t 95%, df=5)
- `p322-81a37113478087a638c454c5a82b2d43` seed seed 23 `growmix` scale 0.25 sefer/mi: point 1.26875 CI [1.227023, 1.311896] (Student-t 95%, df=5)
- `p322-8098f9cc1645d964236a716a24cbbee3` seed seed 25 `growmix` scale 0.25 sefer/mi: point 1.211761 CI [1.188786, 1.23518] (Student-t 95%, df=5)
- `p322-3228edd942f9cabcc7374a5e7bd510d1` seed seed 27 `growmix` scale 0.25 sefer/mi: point 1.240528 CI [1.217755, 1.263726] (Student-t 95%, df=5)
- `p322-0be3ea01f6cb36a002ddcb39416829ec` seed seed 29 `growmix` scale 0.25 sefer/mi: point 1.24697 CI [1.223544, 1.270844] (Student-t 95%, df=5)
- `p322-3347ce2cb0a11749640d9ba41efad89e` seed seed 31 `growmix` scale 0.25 sefer/mi: point 1.392174 CI [1.111307, 1.744027] (Student-t 95%, df=5)
- `p322-4726070fc637952e2deca3b41a39d96d` ensemble `growmix` scale 1.0 sefer/mi: point 1.269801 CI [1.246524, 1.288325] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-f0f4495f093c2e0be26f4372b07094c2` seed seed 1 `growmix` scale 1.0 sefer/mi: point 1.302781 CI [1.206602, 1.406627] (Student-t 95%, df=5)
- `p322-671f7e58296af1ab01e40b537beadca8` seed seed 3 `growmix` scale 1.0 sefer/mi: point 1.272531 CI [1.253119, 1.292242] (Student-t 95%, df=5)
- `p322-a295a44cc279fda255f34d6835a17255` seed seed 7 `growmix` scale 1.0 sefer/mi: point 1.280132 CI [1.263991, 1.296478] (Student-t 95%, df=5)
- `p322-cd0aff27ef014f26f28cd16a3fbf79c7` seed seed 9 `growmix` scale 1.0 sefer/mi: point 1.270924 CI [1.259939, 1.282004] (Student-t 95%, df=5)
- `p322-508100bbaa05edb1f59f10e9018d2ffa` seed seed 11 `growmix` scale 1.0 sefer/mi: point 1.28031 CI [1.261962, 1.298924] (Student-t 95%, df=5)
- `p322-c73dfd0bd3d25a258d3b909afbf85429` seed seed 13 `growmix` scale 1.0 sefer/mi: point 1.261677 CI [1.23438, 1.289578] (Student-t 95%, df=5)
- `p322-e110ede4006c43b8dee99c7a1d6755e6` seed seed 15 `growmix` scale 1.0 sefer/mi: point 1.25254 CI [1.242203, 1.262962] (Student-t 95%, df=5)
- `p322-1777ee606756933475719f3744b709fb` seed seed 17 `growmix` scale 1.0 sefer/mi: point 1.290413 CI [1.267104, 1.31415] (Student-t 95%, df=5)
- `p322-0384b637bc3adf5e01b1e024a5a1ff29` seed seed 19 `growmix` scale 1.0 sefer/mi: point 1.285397 CI [1.259891, 1.31142] (Student-t 95%, df=5)
- `p322-d41b9a692e26103c0b9ec3ffa26eb101` seed seed 21 `growmix` scale 1.0 sefer/mi: point 1.325625 CI [1.189375, 1.477482] (Student-t 95%, df=5)
- `p322-a9e1d7440b1291f50212486e09863790` seed seed 23 `growmix` scale 1.0 sefer/mi: point 1.275879 CI [1.255814, 1.296264] (Student-t 95%, df=5)
- `p322-6af95f068a3726063741f826e854432e` seed seed 25 `growmix` scale 1.0 sefer/mi: point 1.248833 CI [1.231764, 1.266138] (Student-t 95%, df=5)
- `p322-d07c8fce5e28ac64d7f7d1c968a103e3` seed seed 27 `growmix` scale 1.0 sefer/mi: point 1.258797 CI [1.237804, 1.280145] (Student-t 95%, df=5)
- `p322-cb9a68fde160c28367ba3af8474eaa18` seed seed 29 `growmix` scale 1.0 sefer/mi: point 1.263571 CI [1.24671, 1.28066] (Student-t 95%, df=5)
- `p322-71246f007280ade86a000e3e0e5c3ff1` seed seed 31 `growmix` scale 1.0 sefer/mi: point 1.283551 CI [1.267971, 1.299324] (Student-t 95%, df=5)
- `p322-2f211594ba7044df5acc6895b840d60f` seed seed 5 `phase` scale 0.25 sefer/mi: point 1.042959 CI [1.016457, 1.070151] (Student-t 95%, df=5)
- `p322-59a870e9614f065f2e2aea8eaad4f9f1` seed seed 27 `phase` scale 0.25 sefer/mi: point 1.032895 CI [1.008427, 1.057956] (Student-t 95%, df=5)
- `p322-8d8f1cc057355aa62e08ef906ad96629` ensemble `phase` scale 1.0 sefer/mi: point 1.13187 CI [1.120816, 1.14479] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-4d7d45213fa8d84900db224abe9c4085` seed seed 1 `phase` scale 1.0 sefer/mi: point 1.122493 CI [1.108871, 1.136283] (Student-t 95%, df=5)
- `p322-2f7bcbd394018321cf1eccdc42a48949` seed seed 3 `phase` scale 1.0 sefer/mi: point 1.128097 CI [1.09608, 1.161049] (Student-t 95%, df=5)
- `p322-21c367af0ce8a848d17ad2264580bda8` seed seed 5 `phase` scale 1.0 sefer/mi: point 1.131489 CI [1.104631, 1.159001] (Student-t 95%, df=5)
- `p322-2204df33655559b793928301efb5847a` seed seed 7 `phase` scale 1.0 sefer/mi: point 1.145899 CI [1.123035, 1.169229] (Student-t 95%, df=5)
- `p322-c26b1e330947354beb4c33b195af91b9` seed seed 9 `phase` scale 1.0 sefer/mi: point 1.126421 CI [1.107604, 1.145557] (Student-t 95%, df=5)
- `p322-4172cbb6fba04ddf697d94e30283c8b0` seed seed 11 `phase` scale 1.0 sefer/mi: point 1.146404 CI [1.100442, 1.194287] (Student-t 95%, df=5)
- `p322-9bb859ef0bce3d5c667f8a3f7915a045` seed seed 13 `phase` scale 1.0 sefer/mi: point 1.131832 CI [1.096493, 1.168311] (Student-t 95%, df=5)
- `p322-d70b8b6689c2d49c437f57f2c4973103` seed seed 15 `phase` scale 1.0 sefer/mi: point 1.121364 CI [1.101489, 1.141598] (Student-t 95%, df=5)
- `p322-b1b905618d78336243e2323570c650b4` seed seed 17 `phase` scale 1.0 sefer/mi: point 1.155979 CI [1.127638, 1.185033] (Student-t 95%, df=5)
- `p322-bbe1793c0399373c10fa50054ea8d285` seed seed 19 `phase` scale 1.0 sefer/mi: point 1.128449 CI [1.117752, 1.139248] (Student-t 95%, df=5)
- `p322-be8cd174387d56b65936274e0f925952` seed seed 21 `phase` scale 1.0 sefer/mi: point 1.1105 CI [1.073775, 1.148481] (Student-t 95%, df=5)
- `p322-abd1cfef665cb6110324ea012663a032` seed seed 23 `phase` scale 1.0 sefer/mi: point 1.118778 CI [1.089528, 1.148814] (Student-t 95%, df=5)
- `p322-70fd1c261ee26fca9cb7af70b58907f4` seed seed 25 `phase` scale 1.0 sefer/mi: point 1.195066 CI [1.097327, 1.301512] (Student-t 95%, df=5)
- `p322-8163cb9f818d61e46bb8227a94c12285` seed seed 27 `phase` scale 1.0 sefer/mi: point 1.121206 CI [1.109963, 1.132563] (Student-t 95%, df=5)
- `p322-3617566768977afa3b002f2e20c9d930` seed seed 29 `phase` scale 1.0 sefer/mi: point 1.100318 CI [1.039972, 1.164166] (Student-t 95%, df=5)
- `p322-b0f13a4085070783643a1af3a92e4fe2` seed seed 31 `phase` scale 1.0 sefer/mi: point 1.128649 CI [1.107554, 1.150145] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
