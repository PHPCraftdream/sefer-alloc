# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: AMD (cpu `AMD EPYC 9V74 80-Core Processor (4 logical cores)`), OS `Linux 7.0.0-1020-azure x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `5cfd5b10a6c15fb6d49fb043be05631a704fb5d6ebf256cedd5d7695d9c89844` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| phase | 0.25 | 1.082 [1.069; 1.094] | 1.037 | 1.085 | 1.110 | 15 | 1.00 | 1.00 | LOSS |
| phase | 1.0 | 1.169 [1.156; 1.183] | 1.138 | 1.170 | 1.203 | 31 | 1.00 | 1.00 | LOSS |
| growmix | 0.25 | 1.159 [1.145; 1.171] | 1.115 | 1.164 | 1.180 | 19 | 1.00 | 1.00 | LOSS |
| growmix | 1.0 | 1.174 [1.167; 1.184] | 1.149 | 1.172 | 1.205 | 11 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `growmix` scale 0.25 seed 1: exp(L_s) = 1.127 [1.033; 1.230] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 3: exp(L_s) = 1.177 [1.140; 1.215] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 5: exp(L_s) = 1.163 [1.128; 1.200] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 7: exp(L_s) = 1.115 [1.066; 1.166] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 9: exp(L_s) = 1.179 [1.164; 1.194] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 11: exp(L_s) = 1.180 [1.156; 1.206] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 13: exp(L_s) = 1.158 [1.083; 1.237] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 15: exp(L_s) = 1.171 [1.124; 1.221] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 17: exp(L_s) = 1.155 [1.090; 1.224] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 19: exp(L_s) = 1.180 [1.161; 1.201] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 21: exp(L_s) = 1.165 [1.150; 1.180] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 23: exp(L_s) = 1.131 [1.068; 1.199] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 25: exp(L_s) = 1.148 [1.113; 1.185] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 27: exp(L_s) = 1.153 [1.108; 1.199] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 29: exp(L_s) = 1.165 [1.141; 1.189] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 31: exp(L_s) = 1.173 [1.112; 1.238] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 1: exp(L_s) = 1.182 [1.163; 1.202] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 3: exp(L_s) = 1.186 [1.170; 1.203] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 5: exp(L_s) = 1.169 [1.145; 1.193] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 7: exp(L_s) = 1.169 [1.148; 1.190] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 9: exp(L_s) = 1.178 [1.151; 1.206] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 11: exp(L_s) = 1.205 [1.110; 1.308] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 13: exp(L_s) = 1.149 [1.133; 1.166] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 15: exp(L_s) = 1.166 [1.159; 1.174] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 17: exp(L_s) = 1.170 [1.150; 1.189] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 19: exp(L_s) = 1.167 [1.148; 1.186] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 21: exp(L_s) = 1.153 [1.137; 1.170] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 23: exp(L_s) = 1.192 [1.163; 1.222] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 25: exp(L_s) = 1.173 [1.163; 1.182] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 27: exp(L_s) = 1.172 [1.166; 1.178] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 29: exp(L_s) = 1.178 [1.167; 1.188] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 31: exp(L_s) = 1.182 [1.163; 1.202] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 1: exp(L_s) = 1.068 [1.018; 1.120] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 5: exp(L_s) = 1.071 [1.033; 1.110] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 7: exp(L_s) = 1.096 [1.079; 1.113] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 9: exp(L_s) = 1.064 [1.020; 1.110] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 11: exp(L_s) = 1.087 [1.045; 1.132] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 15: exp(L_s) = 1.110 [1.097; 1.123] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 17: exp(L_s) = 1.097 [1.068; 1.126] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 19: exp(L_s) = 1.084 [1.051; 1.117] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 21: exp(L_s) = 1.084 [1.047; 1.123] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 23: exp(L_s) = 1.085 [1.040; 1.133] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 25: exp(L_s) = 1.090 [1.055; 1.127] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 27: exp(L_s) = 1.108 [1.052; 1.167] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 29: exp(L_s) = 1.079 [1.020; 1.141] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 31: exp(L_s) = 1.098 [1.082; 1.113] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 1: exp(L_s) = 1.176 [1.153; 1.200] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 3: exp(L_s) = 1.151 [1.012; 1.310] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 5: exp(L_s) = 1.147 [1.115; 1.180] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 7: exp(L_s) = 1.184 [1.133; 1.236] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 9: exp(L_s) = 1.154 [1.120; 1.189] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 11: exp(L_s) = 1.138 [1.050; 1.234] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 13: exp(L_s) = 1.180 [1.155; 1.205] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 15: exp(L_s) = 1.174 [1.150; 1.198] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 17: exp(L_s) = 1.191 [1.176; 1.207] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 19: exp(L_s) = 1.177 [1.159; 1.196] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 21: exp(L_s) = 1.167 [1.142; 1.192] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 23: exp(L_s) = 1.165 [1.148; 1.182] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 25: exp(L_s) = 1.166 [1.147; 1.186] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 27: exp(L_s) = 1.180 [1.143; 1.217] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 29: exp(L_s) = 1.157 [1.128; 1.187] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 31: exp(L_s) = 1.203 [1.068; 1.355] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| phase | 0.25 | sefer/sys | 0.530 [0.527; 0.533] | 0.522 | 0.530 | 0.537 | 17 | 0.00 | 0.00 |
| phase | 0.25 | mi/sys | 0.490 [0.485; 0.495] | 0.478 | 0.489 | 0.509 | 13 | 0.00 | 0.00 |
| phase | 1.0 | sefer/sys | 0.504 [0.500; 0.510] | 0.497 | 0.502 | 0.523 | 31 | 0.00 | 0.00 |
| phase | 1.0 | mi/sys | 0.431 [0.427; 0.436] | 0.419 | 0.431 | 0.452 | 3 | 0.00 | 0.00 |
| growmix | 0.25 | sefer/sys | 0.287 [0.284; 0.290] | 0.279 | 0.288 | 0.292 | 31 | 0.00 | 0.00 |
| growmix | 0.25 | mi/sys | 0.248 [0.244; 0.251] | 0.237 | 0.248 | 0.258 | 1 | 0.00 | 0.00 |
| growmix | 1.0 | sefer/sys | 0.258 [0.257; 0.260] | 0.252 | 0.258 | 0.263 | 11 | 0.00 | 0.00 |
| growmix | 1.0 | mi/sys | 0.220 [0.219; 0.221] | 0.216 | 0.219 | 0.223 | 21 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-17a4f12173dc255702cfa170373b173d` ensemble `growmix` scale 0.25 sefer/mi: point 1.158714 CI [1.145128, 1.170806] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-88bf714231a19a31fed0b4ca567ec036` seed seed 1 `growmix` scale 0.25 sefer/mi: point 1.127448 CI [1.033284, 1.230193] (Student-t 95%, df=5)
- `p322-f0bfd9d3a7d4dc96350b8261b4884dd0` seed seed 3 `growmix` scale 0.25 sefer/mi: point 1.176919 CI [1.13992, 1.215119] (Student-t 95%, df=5)
- `p322-f06a169fbb3f05ac1dba3a9b657ded9a` seed seed 5 `growmix` scale 0.25 sefer/mi: point 1.163201 CI [1.127547, 1.199984] (Student-t 95%, df=5)
- `p322-eebebb6db3f61e4c0ae079da259472f2` seed seed 7 `growmix` scale 0.25 sefer/mi: point 1.114968 CI [1.066014, 1.16617] (Student-t 95%, df=5)
- `p322-0be86ddb1ec92e6a5eb86b1677a75654` seed seed 9 `growmix` scale 0.25 sefer/mi: point 1.178934 CI [1.163687, 1.19438] (Student-t 95%, df=5)
- `p322-ea1712c1a104fbf84a37ac0288479a92` seed seed 11 `growmix` scale 0.25 sefer/mi: point 1.18034 CI [1.15555, 1.205662] (Student-t 95%, df=5)
- `p322-fa8953377caf93114666bfb1c046aa79` seed seed 13 `growmix` scale 0.25 sefer/mi: point 1.157628 CI [1.083095, 1.237291] (Student-t 95%, df=5)
- `p322-ee24fe91a377c06bdeeb4fb5815c7ad4` seed seed 15 `growmix` scale 0.25 sefer/mi: point 1.171478 CI [1.123985, 1.220978] (Student-t 95%, df=5)
- `p322-5bb0a9c5b01ee76b2cf7e41dd405ab88` seed seed 17 `growmix` scale 0.25 sefer/mi: point 1.154815 CI [1.089918, 1.223576] (Student-t 95%, df=5)
- `p322-3467588bbf1ece853bf79ad447698c03` seed seed 19 `growmix` scale 0.25 sefer/mi: point 1.180393 CI [1.160577, 1.200548] (Student-t 95%, df=5)
- `p322-072ae77ba1eb8e1f82323cf75eda97ac` seed seed 21 `growmix` scale 0.25 sefer/mi: point 1.165214 CI [1.15039, 1.180229] (Student-t 95%, df=5)
- `p322-81a37113478087a638c454c5a82b2d43` seed seed 23 `growmix` scale 0.25 sefer/mi: point 1.131411 CI [1.067912, 1.198685] (Student-t 95%, df=5)
- `p322-8098f9cc1645d964236a716a24cbbee3` seed seed 25 `growmix` scale 0.25 sefer/mi: point 1.148443 CI [1.112758, 1.185273] (Student-t 95%, df=5)
- `p322-3228edd942f9cabcc7374a5e7bd510d1` seed seed 27 `growmix` scale 0.25 sefer/mi: point 1.152506 CI [1.107764, 1.199055] (Student-t 95%, df=5)
- `p322-0be3ea01f6cb36a002ddcb39416829ec` seed seed 29 `growmix` scale 0.25 sefer/mi: point 1.165002 CI [1.141174, 1.189328] (Student-t 95%, df=5)
- `p322-3347ce2cb0a11749640d9ba41efad89e` seed seed 31 `growmix` scale 0.25 sefer/mi: point 1.173312 CI [1.111994, 1.238011] (Student-t 95%, df=5)
- `p322-4726070fc637952e2deca3b41a39d96d` ensemble `growmix` scale 1.0 sefer/mi: point 1.174419 CI [1.167002, 1.183878] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-f0f4495f093c2e0be26f4372b07094c2` seed seed 1 `growmix` scale 1.0 sefer/mi: point 1.181941 CI [1.162697, 1.201504] (Student-t 95%, df=5)
- `p322-671f7e58296af1ab01e40b537beadca8` seed seed 3 `growmix` scale 1.0 sefer/mi: point 1.186312 CI [1.169841, 1.203015] (Student-t 95%, df=5)
- `p322-40e6c4cf0f59bd4d5ed026880b32fbba` seed seed 5 `growmix` scale 1.0 sefer/mi: point 1.168735 CI [1.144705, 1.193269] (Student-t 95%, df=5)
- `p322-a295a44cc279fda255f34d6835a17255` seed seed 7 `growmix` scale 1.0 sefer/mi: point 1.169053 CI [1.148498, 1.189975] (Student-t 95%, df=5)
- `p322-cd0aff27ef014f26f28cd16a3fbf79c7` seed seed 9 `growmix` scale 1.0 sefer/mi: point 1.178344 CI [1.151005, 1.206331] (Student-t 95%, df=5)
- `p322-508100bbaa05edb1f59f10e9018d2ffa` seed seed 11 `growmix` scale 1.0 sefer/mi: point 1.205085 CI [1.110015, 1.308298] (Student-t 95%, df=5)
- `p322-c73dfd0bd3d25a258d3b909afbf85429` seed seed 13 `growmix` scale 1.0 sefer/mi: point 1.149388 CI [1.132731, 1.16629] (Student-t 95%, df=5)
- `p322-e110ede4006c43b8dee99c7a1d6755e6` seed seed 15 `growmix` scale 1.0 sefer/mi: point 1.166377 CI [1.159283, 1.173515] (Student-t 95%, df=5)
- `p322-1777ee606756933475719f3744b709fb` seed seed 17 `growmix` scale 1.0 sefer/mi: point 1.169571 CI [1.150345, 1.189117] (Student-t 95%, df=5)
- `p322-0384b637bc3adf5e01b1e024a5a1ff29` seed seed 19 `growmix` scale 1.0 sefer/mi: point 1.166892 CI [1.14765, 1.186456] (Student-t 95%, df=5)
- `p322-d41b9a692e26103c0b9ec3ffa26eb101` seed seed 21 `growmix` scale 1.0 sefer/mi: point 1.153471 CI [1.137358, 1.169812] (Student-t 95%, df=5)
- `p322-a9e1d7440b1291f50212486e09863790` seed seed 23 `growmix` scale 1.0 sefer/mi: point 1.192011 CI [1.162917, 1.221832] (Student-t 95%, df=5)
- `p322-6af95f068a3726063741f826e854432e` seed seed 25 `growmix` scale 1.0 sefer/mi: point 1.172633 CI [1.163424, 1.181915] (Student-t 95%, df=5)
- `p322-d07c8fce5e28ac64d7f7d1c968a103e3` seed seed 27 `growmix` scale 1.0 sefer/mi: point 1.171917 CI [1.165622, 1.178246] (Student-t 95%, df=5)
- `p322-cb9a68fde160c28367ba3af8474eaa18` seed seed 29 `growmix` scale 1.0 sefer/mi: point 1.177739 CI [1.167481, 1.188086] (Student-t 95%, df=5)
- `p322-71246f007280ade86a000e3e0e5c3ff1` seed seed 31 `growmix` scale 1.0 sefer/mi: point 1.182431 CI [1.162988, 1.202199] (Student-t 95%, df=5)
- `p322-2da8641ce81e734af446dcc385c416a3` ensemble `phase` scale 0.25 sefer/mi: point 1.082211 CI [1.069352, 1.093628] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-019c1c6cbf445b2c61ddd51a23060fa4` seed seed 1 `phase` scale 0.25 sefer/mi: point 1.067838 CI [1.017987, 1.120131] (Student-t 95%, df=5)
- `p322-2f211594ba7044df5acc6895b840d60f` seed seed 5 `phase` scale 0.25 sefer/mi: point 1.070782 CI [1.032841, 1.110117] (Student-t 95%, df=5)
- `p322-939a998bab17b0b65971f3083b413678` seed seed 7 `phase` scale 0.25 sefer/mi: point 1.095872 CI [1.07893, 1.113081] (Student-t 95%, df=5)
- `p322-bec83a7d0ef1b5f3a0529fe907cb8113` seed seed 9 `phase` scale 0.25 sefer/mi: point 1.064052 CI [1.020363, 1.109612] (Student-t 95%, df=5)
- `p322-b0a5fd945ff7e2748f7e355a3fd71271` seed seed 11 `phase` scale 0.25 sefer/mi: point 1.087184 CI [1.044583, 1.131523] (Student-t 95%, df=5)
- `p322-6256cb9e8f1738ba09d0203b61a4c47d` seed seed 15 `phase` scale 0.25 sefer/mi: point 1.109858 CI [1.096918, 1.12295] (Student-t 95%, df=5)
- `p322-d5e509b34514a8616ce650bfa5555d8d` seed seed 17 `phase` scale 0.25 sefer/mi: point 1.096897 CI [1.068228, 1.126335] (Student-t 95%, df=5)
- `p322-9620480a6d892a4bb219a11ca2eb808d` seed seed 19 `phase` scale 0.25 sefer/mi: point 1.083522 CI [1.050613, 1.117461] (Student-t 95%, df=5)
- `p322-0261442547c74cc2d20fffafc66a9c97` seed seed 21 `phase` scale 0.25 sefer/mi: point 1.08433 CI [1.047179, 1.122799] (Student-t 95%, df=5)
- `p322-ec3f226a5a4d38b0225153f8635014d8` seed seed 23 `phase` scale 0.25 sefer/mi: point 1.085485 CI [1.03957, 1.133429] (Student-t 95%, df=5)
- `p322-5944dd28ce2d4c89f2835ee24d893d32` seed seed 25 `phase` scale 0.25 sefer/mi: point 1.090213 CI [1.054717, 1.126904] (Student-t 95%, df=5)
- `p322-59a870e9614f065f2e2aea8eaad4f9f1` seed seed 27 `phase` scale 0.25 sefer/mi: point 1.108287 CI [1.05248, 1.167054] (Student-t 95%, df=5)
- `p322-75d412ed246933a76c436cb51e22fe91` seed seed 29 `phase` scale 0.25 sefer/mi: point 1.078766 CI [1.019984, 1.140934] (Student-t 95%, df=5)
- `p322-367762bd0e7c8d60b7c5326546f28c37` seed seed 31 `phase` scale 0.25 sefer/mi: point 1.097605 CI [1.08205, 1.113383] (Student-t 95%, df=5)
- `p322-8d8f1cc057355aa62e08ef906ad96629` ensemble `phase` scale 1.0 sefer/mi: point 1.169268 CI [1.155744, 1.183231] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-4d7d45213fa8d84900db224abe9c4085` seed seed 1 `phase` scale 1.0 sefer/mi: point 1.176479 CI [1.153317, 1.200106] (Student-t 95%, df=5)
- `p322-2f7bcbd394018321cf1eccdc42a48949` seed seed 3 `phase` scale 1.0 sefer/mi: point 1.151099 CI [1.011733, 1.309664] (Student-t 95%, df=5)
- `p322-21c367af0ce8a848d17ad2264580bda8` seed seed 5 `phase` scale 1.0 sefer/mi: point 1.147098 CI [1.114935, 1.180189] (Student-t 95%, df=5)
- `p322-2204df33655559b793928301efb5847a` seed seed 7 `phase` scale 1.0 sefer/mi: point 1.183579 CI [1.133358, 1.236024] (Student-t 95%, df=5)
- `p322-c26b1e330947354beb4c33b195af91b9` seed seed 9 `phase` scale 1.0 sefer/mi: point 1.15389 CI [1.120086, 1.188714] (Student-t 95%, df=5)
- `p322-4172cbb6fba04ddf697d94e30283c8b0` seed seed 11 `phase` scale 1.0 sefer/mi: point 1.13848 CI [1.050303, 1.23406] (Student-t 95%, df=5)
- `p322-9bb859ef0bce3d5c667f8a3f7915a045` seed seed 13 `phase` scale 1.0 sefer/mi: point 1.17986 CI [1.155197, 1.205051] (Student-t 95%, df=5)
- `p322-d70b8b6689c2d49c437f57f2c4973103` seed seed 15 `phase` scale 1.0 sefer/mi: point 1.174 CI [1.150096, 1.1984] (Student-t 95%, df=5)
- `p322-b1b905618d78336243e2323570c650b4` seed seed 17 `phase` scale 1.0 sefer/mi: point 1.190954 CI [1.1755, 1.206612] (Student-t 95%, df=5)
- `p322-bbe1793c0399373c10fa50054ea8d285` seed seed 19 `phase` scale 1.0 sefer/mi: point 1.176974 CI [1.158652, 1.195587] (Student-t 95%, df=5)
- `p322-be8cd174387d56b65936274e0f925952` seed seed 21 `phase` scale 1.0 sefer/mi: point 1.166797 CI [1.14169, 1.192456] (Student-t 95%, df=5)
- `p322-abd1cfef665cb6110324ea012663a032` seed seed 23 `phase` scale 1.0 sefer/mi: point 1.165092 CI [1.147956, 1.182483] (Student-t 95%, df=5)
- `p322-70fd1c261ee26fca9cb7af70b58907f4` seed seed 25 `phase` scale 1.0 sefer/mi: point 1.166334 CI [1.147109, 1.18588] (Student-t 95%, df=5)
- `p322-8163cb9f818d61e46bb8227a94c12285` seed seed 27 `phase` scale 1.0 sefer/mi: point 1.179605 CI [1.14301, 1.217373] (Student-t 95%, df=5)
- `p322-3617566768977afa3b002f2e20c9d930` seed seed 29 `phase` scale 1.0 sefer/mi: point 1.156903 CI [1.127508, 1.187064] (Student-t 95%, df=5)
- `p322-b0f13a4085070783643a1af3a92e4fe2` seed seed 31 `phase` scale 1.0 sefer/mi: point 1.202999 CI [1.067717, 1.355421] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
