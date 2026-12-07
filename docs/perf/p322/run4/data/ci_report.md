# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: AMD (cpu `AMD EPYC 9V74 80-Core Processor (4 logical cores)`), OS `Linux 7.0.0-1020-azure x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `3d5a523351eeadeb69cf3821a8c3c756dc73a7c4ea4b900f1843804eb28e418e` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| phase | 0.25 | 1.091 [1.083; 1.100] | 1.073 | 1.089 | 1.115 | 29 | 1.00 | 1.00 | LOSS |
| phase | 1.0 | 1.178 [1.165; 1.194] | 1.146 | 1.179 | 1.227 | 29 | 1.00 | 1.00 | LOSS |
| growmix | 0.25 | 1.167 [1.155; 1.183] | 1.131 | 1.167 | 1.218 | 23 | 1.00 | 1.00 | LOSS |
| growmix | 1.0 | 1.178 [1.166; 1.191] | 1.139 | 1.176 | 1.242 | 31 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `growmix` scale 0.25 seed 1: exp(L_s) = 1.154 [1.103; 1.208] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 3: exp(L_s) = 1.151 [1.109; 1.195] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 5: exp(L_s) = 1.178 [1.163; 1.195] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 7: exp(L_s) = 1.131 [1.082; 1.183] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 9: exp(L_s) = 1.168 [1.126; 1.212] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 11: exp(L_s) = 1.178 [1.142; 1.216] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 13: exp(L_s) = 1.172 [1.115; 1.232] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 15: exp(L_s) = 1.156 [1.113; 1.201] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 17: exp(L_s) = 1.175 [1.141; 1.210] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 19: exp(L_s) = 1.160 [1.115; 1.207] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 21: exp(L_s) = 1.151 [1.117; 1.185] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 23: exp(L_s) = 1.218 [1.045; 1.420] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 25: exp(L_s) = 1.165 [1.131; 1.201] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 27: exp(L_s) = 1.174 [1.147; 1.201] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 29: exp(L_s) = 1.185 [1.119; 1.255] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 31: exp(L_s) = 1.161 [1.115; 1.210] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 1: exp(L_s) = 1.171 [1.143; 1.200] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 3: exp(L_s) = 1.180 [1.167; 1.194] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 5: exp(L_s) = 1.177 [1.145; 1.210] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 7: exp(L_s) = 1.176 [1.166; 1.185] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 9: exp(L_s) = 1.178 [1.163; 1.193] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 11: exp(L_s) = 1.169 [1.162; 1.176] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 13: exp(L_s) = 1.177 [1.155; 1.198] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 15: exp(L_s) = 1.146 [1.090; 1.204] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 17: exp(L_s) = 1.174 [1.156; 1.193] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 19: exp(L_s) = 1.177 [1.165; 1.189] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 21: exp(L_s) = 1.198 [1.125; 1.276] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 23: exp(L_s) = 1.175 [1.163; 1.188] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 25: exp(L_s) = 1.176 [1.159; 1.193] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 27: exp(L_s) = 1.139 [1.103; 1.175] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 29: exp(L_s) = 1.191 [1.149; 1.234] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 31: exp(L_s) = 1.242 [1.184; 1.303] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 1: exp(L_s) = 1.086 [1.051; 1.121] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 3: exp(L_s) = 1.089 [1.060; 1.120] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 5: exp(L_s) = 1.085 [1.051; 1.120] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 7: exp(L_s) = 1.080 [1.051; 1.111] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 9: exp(L_s) = 1.097 [1.079; 1.115] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 11: exp(L_s) = 1.087 [1.061; 1.115] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 13: exp(L_s) = 1.096 [1.085; 1.108] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 15: exp(L_s) = 1.114 [1.057; 1.175] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 17: exp(L_s) = 1.095 [1.070; 1.121] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 19: exp(L_s) = 1.088 [1.064; 1.112] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 21: exp(L_s) = 1.073 [1.054; 1.093] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 23: exp(L_s) = 1.095 [1.078; 1.112] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 25: exp(L_s) = 1.102 [1.056; 1.151] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 27: exp(L_s) = 1.085 [1.051; 1.120] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 29: exp(L_s) = 1.115 [1.104; 1.126] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 31: exp(L_s) = 1.075 [1.013; 1.141] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 1: exp(L_s) = 1.184 [1.138; 1.231] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 3: exp(L_s) = 1.146 [1.094; 1.200] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 5: exp(L_s) = 1.161 [1.131; 1.192] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 7: exp(L_s) = 1.170 [1.151; 1.190] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 9: exp(L_s) = 1.179 [1.152; 1.206] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 11: exp(L_s) = 1.191 [1.137; 1.248] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 13: exp(L_s) = 1.193 [1.147; 1.240] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 15: exp(L_s) = 1.182 [1.153; 1.213] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 17: exp(L_s) = 1.180 [1.142; 1.218] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 19: exp(L_s) = 1.202 [1.138; 1.270] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 21: exp(L_s) = 1.162 [1.128; 1.198] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 23: exp(L_s) = 1.148 [1.088; 1.212] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 25: exp(L_s) = 1.177 [1.164; 1.190] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 27: exp(L_s) = 1.160 [1.143; 1.178] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 29: exp(L_s) = 1.227 [1.053; 1.431] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 31: exp(L_s) = 1.181 [1.158; 1.204] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| phase | 0.25 | sefer/sys | 0.527 [0.524; 0.530] | 0.518 | 0.527 | 0.537 | 25 | 0.00 | 0.00 |
| phase | 0.25 | mi/sys | 0.483 [0.479; 0.486] | 0.474 | 0.483 | 0.491 | 31 | 0.00 | 0.00 |
| phase | 1.0 | sefer/sys | 0.499 [0.493; 0.507] | 0.485 | 0.498 | 0.534 | 29 | 0.00 | 0.00 |
| phase | 1.0 | mi/sys | 0.424 [0.419; 0.427] | 0.407 | 0.424 | 0.435 | 29 | 0.00 | 0.00 |
| growmix | 0.25 | sefer/sys | 0.286 [0.283; 0.290] | 0.276 | 0.285 | 0.301 | 23 | 0.00 | 0.00 |
| growmix | 0.25 | mi/sys | 0.245 [0.242; 0.248] | 0.239 | 0.245 | 0.252 | 31 | 0.00 | 0.00 |
| growmix | 1.0 | sefer/sys | 0.256 [0.254; 0.258] | 0.249 | 0.255 | 0.266 | 31 | 0.00 | 0.00 |
| growmix | 1.0 | mi/sys | 0.217 [0.215; 0.219] | 0.212 | 0.217 | 0.222 | 27 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-17a4f12173dc255702cfa170373b173d` ensemble `growmix` scale 0.25 sefer/mi: point 1.167321 CI [1.154944, 1.183285] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-88bf714231a19a31fed0b4ca567ec036` seed seed 1 `growmix` scale 0.25 sefer/mi: point 1.154473 CI [1.103361, 1.207953] (Student-t 95%, df=5)
- `p322-f0bfd9d3a7d4dc96350b8261b4884dd0` seed seed 3 `growmix` scale 0.25 sefer/mi: point 1.151351 CI [1.1093, 1.194995] (Student-t 95%, df=5)
- `p322-f06a169fbb3f05ac1dba3a9b657ded9a` seed seed 5 `growmix` scale 0.25 sefer/mi: point 1.178497 CI [1.16252, 1.194693] (Student-t 95%, df=5)
- `p322-eebebb6db3f61e4c0ae079da259472f2` seed seed 7 `growmix` scale 0.25 sefer/mi: point 1.131417 CI [1.08169, 1.183431] (Student-t 95%, df=5)
- `p322-0be86ddb1ec92e6a5eb86b1677a75654` seed seed 9 `growmix` scale 0.25 sefer/mi: point 1.168302 CI [1.126353, 1.211813] (Student-t 95%, df=5)
- `p322-ea1712c1a104fbf84a37ac0288479a92` seed seed 11 `growmix` scale 0.25 sefer/mi: point 1.178194 CI [1.141774, 1.215777] (Student-t 95%, df=5)
- `p322-fa8953377caf93114666bfb1c046aa79` seed seed 13 `growmix` scale 0.25 sefer/mi: point 1.171912 CI [1.115028, 1.231698] (Student-t 95%, df=5)
- `p322-ee24fe91a377c06bdeeb4fb5815c7ad4` seed seed 15 `growmix` scale 0.25 sefer/mi: point 1.155901 CI [1.11292, 1.200542] (Student-t 95%, df=5)
- `p322-5bb0a9c5b01ee76b2cf7e41dd405ab88` seed seed 17 `growmix` scale 0.25 sefer/mi: point 1.175088 CI [1.141096, 1.210094] (Student-t 95%, df=5)
- `p322-3467588bbf1ece853bf79ad447698c03` seed seed 19 `growmix` scale 0.25 sefer/mi: point 1.16009 CI [1.115148, 1.206843] (Student-t 95%, df=5)
- `p322-072ae77ba1eb8e1f82323cf75eda97ac` seed seed 21 `growmix` scale 0.25 sefer/mi: point 1.150601 CI [1.116996, 1.185218] (Student-t 95%, df=5)
- `p322-81a37113478087a638c454c5a82b2d43` seed seed 23 `growmix` scale 0.25 sefer/mi: point 1.218058 CI [1.044539, 1.420402] (Student-t 95%, df=5)
- `p322-8098f9cc1645d964236a716a24cbbee3` seed seed 25 `growmix` scale 0.25 sefer/mi: point 1.165354 CI [1.130637, 1.201138] (Student-t 95%, df=5)
- `p322-3228edd942f9cabcc7374a5e7bd510d1` seed seed 27 `growmix` scale 0.25 sefer/mi: point 1.173677 CI [1.146921, 1.201059] (Student-t 95%, df=5)
- `p322-0be3ea01f6cb36a002ddcb39416829ec` seed seed 29 `growmix` scale 0.25 sefer/mi: point 1.185227 CI [1.118957, 1.255422] (Student-t 95%, df=5)
- `p322-3347ce2cb0a11749640d9ba41efad89e` seed seed 31 `growmix` scale 0.25 sefer/mi: point 1.161327 CI [1.114927, 1.209657] (Student-t 95%, df=5)
- `p322-4726070fc637952e2deca3b41a39d96d` ensemble `growmix` scale 1.0 sefer/mi: point 1.177599 CI [1.166018, 1.190604] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-f0f4495f093c2e0be26f4372b07094c2` seed seed 1 `growmix` scale 1.0 sefer/mi: point 1.171153 CI [1.143131, 1.199861] (Student-t 95%, df=5)
- `p322-671f7e58296af1ab01e40b537beadca8` seed seed 3 `growmix` scale 1.0 sefer/mi: point 1.180402 CI [1.167096, 1.19386] (Student-t 95%, df=5)
- `p322-40e6c4cf0f59bd4d5ed026880b32fbba` seed seed 5 `growmix` scale 1.0 sefer/mi: point 1.176758 CI [1.144546, 1.209877] (Student-t 95%, df=5)
- `p322-a295a44cc279fda255f34d6835a17255` seed seed 7 `growmix` scale 1.0 sefer/mi: point 1.175714 CI [1.166182, 1.185324] (Student-t 95%, df=5)
- `p322-cd0aff27ef014f26f28cd16a3fbf79c7` seed seed 9 `growmix` scale 1.0 sefer/mi: point 1.177856 CI [1.162915, 1.192989] (Student-t 95%, df=5)
- `p322-508100bbaa05edb1f59f10e9018d2ffa` seed seed 11 `growmix` scale 1.0 sefer/mi: point 1.169219 CI [1.162389, 1.17609] (Student-t 95%, df=5)
- `p322-c73dfd0bd3d25a258d3b909afbf85429` seed seed 13 `growmix` scale 1.0 sefer/mi: point 1.17663 CI [1.155471, 1.198176] (Student-t 95%, df=5)
- `p322-e110ede4006c43b8dee99c7a1d6755e6` seed seed 15 `growmix` scale 1.0 sefer/mi: point 1.145509 CI [1.089698, 1.204179] (Student-t 95%, df=5)
- `p322-1777ee606756933475719f3744b709fb` seed seed 17 `growmix` scale 1.0 sefer/mi: point 1.174133 CI [1.15585, 1.192705] (Student-t 95%, df=5)
- `p322-0384b637bc3adf5e01b1e024a5a1ff29` seed seed 19 `growmix` scale 1.0 sefer/mi: point 1.176745 CI [1.165101, 1.188506] (Student-t 95%, df=5)
- `p322-d41b9a692e26103c0b9ec3ffa26eb101` seed seed 21 `growmix` scale 1.0 sefer/mi: point 1.198128 CI [1.125291, 1.275679] (Student-t 95%, df=5)
- `p322-a9e1d7440b1291f50212486e09863790` seed seed 23 `growmix` scale 1.0 sefer/mi: point 1.175207 CI [1.162578, 1.187972] (Student-t 95%, df=5)
- `p322-6af95f068a3726063741f826e854432e` seed seed 25 `growmix` scale 1.0 sefer/mi: point 1.175615 CI [1.158677, 1.192802] (Student-t 95%, df=5)
- `p322-d07c8fce5e28ac64d7f7d1c968a103e3` seed seed 27 `growmix` scale 1.0 sefer/mi: point 1.138711 CI [1.103353, 1.175203] (Student-t 95%, df=5)
- `p322-cb9a68fde160c28367ba3af8474eaa18` seed seed 29 `growmix` scale 1.0 sefer/mi: point 1.190887 CI [1.149392, 1.233881] (Student-t 95%, df=5)
- `p322-71246f007280ade86a000e3e0e5c3ff1` seed seed 31 `growmix` scale 1.0 sefer/mi: point 1.242037 CI [1.183572, 1.30339] (Student-t 95%, df=5)
- `p322-2da8641ce81e734af446dcc385c416a3` ensemble `phase` scale 0.25 sefer/mi: point 1.091465 CI [1.083444, 1.099928] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-019c1c6cbf445b2c61ddd51a23060fa4` seed seed 1 `phase` scale 0.25 sefer/mi: point 1.085678 CI [1.05149, 1.120979] (Student-t 95%, df=5)
- `p322-0e9b6be70f00086d8c0af946da6c8cbd` seed seed 3 `phase` scale 0.25 sefer/mi: point 1.089368 CI [1.059973, 1.119579] (Student-t 95%, df=5)
- `p322-2f211594ba7044df5acc6895b840d60f` seed seed 5 `phase` scale 0.25 sefer/mi: point 1.084965 CI [1.050634, 1.120419] (Student-t 95%, df=5)
- `p322-939a998bab17b0b65971f3083b413678` seed seed 7 `phase` scale 0.25 sefer/mi: point 1.080211 CI [1.050624, 1.110632] (Student-t 95%, df=5)
- `p322-bec83a7d0ef1b5f3a0529fe907cb8113` seed seed 9 `phase` scale 0.25 sefer/mi: point 1.096712 CI [1.078572, 1.115157] (Student-t 95%, df=5)
- `p322-b0a5fd945ff7e2748f7e355a3fd71271` seed seed 11 `phase` scale 0.25 sefer/mi: point 1.087499 CI [1.060619, 1.11506] (Student-t 95%, df=5)
- `p322-30f948f6f2d9d43abb12aff09e446899` seed seed 13 `phase` scale 0.25 sefer/mi: point 1.096292 CI [1.084715, 1.107992] (Student-t 95%, df=5)
- `p322-6256cb9e8f1738ba09d0203b61a4c47d` seed seed 15 `phase` scale 0.25 sefer/mi: point 1.114385 CI [1.056854, 1.175048] (Student-t 95%, df=5)
- `p322-d5e509b34514a8616ce650bfa5555d8d` seed seed 17 `phase` scale 0.25 sefer/mi: point 1.095149 CI [1.069517, 1.121395] (Student-t 95%, df=5)
- `p322-9620480a6d892a4bb219a11ca2eb808d` seed seed 19 `phase` scale 0.25 sefer/mi: point 1.087892 CI [1.06445, 1.11185] (Student-t 95%, df=5)
- `p322-0261442547c74cc2d20fffafc66a9c97` seed seed 21 `phase` scale 0.25 sefer/mi: point 1.073028 CI [1.05352, 1.092898] (Student-t 95%, df=5)
- `p322-ec3f226a5a4d38b0225153f8635014d8` seed seed 23 `phase` scale 0.25 sefer/mi: point 1.094943 CI [1.078302, 1.11184] (Student-t 95%, df=5)
- `p322-5944dd28ce2d4c89f2835ee24d893d32` seed seed 25 `phase` scale 0.25 sefer/mi: point 1.102464 CI [1.055598, 1.151411] (Student-t 95%, df=5)
- `p322-59a870e9614f065f2e2aea8eaad4f9f1` seed seed 27 `phase` scale 0.25 sefer/mi: point 1.085282 CI [1.051362, 1.120297] (Student-t 95%, df=5)
- `p322-75d412ed246933a76c436cb51e22fe91` seed seed 29 `phase` scale 0.25 sefer/mi: point 1.115194 CI [1.104104, 1.126396] (Student-t 95%, df=5)
- `p322-367762bd0e7c8d60b7c5326546f28c37` seed seed 31 `phase` scale 0.25 sefer/mi: point 1.07536 CI [1.013449, 1.141053] (Student-t 95%, df=5)
- `p322-8d8f1cc057355aa62e08ef906ad96629` ensemble `phase` scale 1.0 sefer/mi: point 1.177596 CI [1.16518, 1.19387] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-4d7d45213fa8d84900db224abe9c4085` seed seed 1 `phase` scale 1.0 sefer/mi: point 1.183631 CI [1.137765, 1.231346] (Student-t 95%, df=5)
- `p322-2f7bcbd394018321cf1eccdc42a48949` seed seed 3 `phase` scale 1.0 sefer/mi: point 1.145902 CI [1.094478, 1.199742] (Student-t 95%, df=5)
- `p322-21c367af0ce8a848d17ad2264580bda8` seed seed 5 `phase` scale 1.0 sefer/mi: point 1.161232 CI [1.131482, 1.191765] (Student-t 95%, df=5)
- `p322-2204df33655559b793928301efb5847a` seed seed 7 `phase` scale 1.0 sefer/mi: point 1.170105 CI [1.150659, 1.189879] (Student-t 95%, df=5)
- `p322-c26b1e330947354beb4c33b195af91b9` seed seed 9 `phase` scale 1.0 sefer/mi: point 1.178693 CI [1.152297, 1.205694] (Student-t 95%, df=5)
- `p322-4172cbb6fba04ddf697d94e30283c8b0` seed seed 11 `phase` scale 1.0 sefer/mi: point 1.191462 CI [1.137157, 1.24836] (Student-t 95%, df=5)
- `p322-9bb859ef0bce3d5c667f8a3f7915a045` seed seed 13 `phase` scale 1.0 sefer/mi: point 1.192673 CI [1.147434, 1.239696] (Student-t 95%, df=5)
- `p322-d70b8b6689c2d49c437f57f2c4973103` seed seed 15 `phase` scale 1.0 sefer/mi: point 1.182369 CI [1.152795, 1.212702] (Student-t 95%, df=5)
- `p322-b1b905618d78336243e2323570c650b4` seed seed 17 `phase` scale 1.0 sefer/mi: point 1.179813 CI [1.142407, 1.218445] (Student-t 95%, df=5)
- `p322-bbe1793c0399373c10fa50054ea8d285` seed seed 19 `phase` scale 1.0 sefer/mi: point 1.202433 CI [1.138394, 1.270075] (Student-t 95%, df=5)
- `p322-be8cd174387d56b65936274e0f925952` seed seed 21 `phase` scale 1.0 sefer/mi: point 1.162348 CI [1.12794, 1.197806] (Student-t 95%, df=5)
- `p322-abd1cfef665cb6110324ea012663a032` seed seed 23 `phase` scale 1.0 sefer/mi: point 1.148409 CI [1.08788, 1.212305] (Student-t 95%, df=5)
- `p322-70fd1c261ee26fca9cb7af70b58907f4` seed seed 25 `phase` scale 1.0 sefer/mi: point 1.17661 CI [1.163673, 1.189691] (Student-t 95%, df=5)
- `p322-8163cb9f818d61e46bb8227a94c12285` seed seed 27 `phase` scale 1.0 sefer/mi: point 1.160086 CI [1.142838, 1.177593] (Student-t 95%, df=5)
- `p322-3617566768977afa3b002f2e20c9d930` seed seed 29 `phase` scale 1.0 sefer/mi: point 1.22733 CI [1.052609, 1.431052] (Student-t 95%, df=5)
- `p322-b0f13a4085070783643a1af3a92e4fe2` seed seed 31 `phase` scale 1.0 sefer/mi: point 1.181098 CI [1.158402, 1.204239] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
