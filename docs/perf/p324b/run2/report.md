# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: AMD (cpu `AMD EPYC 9V74 80-Core Processor (4 logical cores)`), OS `Linux 7.0.0-1020-azure x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `4809f37a890fa6aa20a6911209e78e2d4b949b0930c1055cebf847808f32e7f5` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| wild | 0.25 | 0.869 [0.836; 0.901] | 0.741 | 0.885 | 0.969 | 3 | 0.00 | 0.00 | no |
| wild | 1.0 | 1.281 [1.266; 1.295] | 1.233 | 1.281 | 1.318 | 23 | 1.00 | 1.00 | LOSS |
| phase | 0.25 | 1.084 [1.072; 1.095] | 1.053 | 1.084 | 1.109 | 29 | 1.00 | 1.00 | LOSS |
| phase | 1.0 | 1.148 [1.141; 1.155] | 1.125 | 1.148 | 1.170 | 1 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `phase` scale 0.25 seed 1: exp(L_s) = 1.063 [1.027; 1.100] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 3: exp(L_s) = 1.076 [1.056; 1.097] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 5: exp(L_s) = 1.089 [1.060; 1.118] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 7: exp(L_s) = 1.069 [1.017; 1.123] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 11: exp(L_s) = 1.097 [1.077; 1.116] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 13: exp(L_s) = 1.109 [1.101; 1.117] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 15: exp(L_s) = 1.059 [1.021; 1.099] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 17: exp(L_s) = 1.093 [1.049; 1.139] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 19: exp(L_s) = 1.107 [1.089; 1.125] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 21: exp(L_s) = 1.072 [1.039; 1.106] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 23: exp(L_s) = 1.079 [1.059; 1.100] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 25: exp(L_s) = 1.099 [1.083; 1.115] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 27: exp(L_s) = 1.067 [1.017; 1.119] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 29: exp(L_s) = 1.109 [1.059; 1.161] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 31: exp(L_s) = 1.102 [1.094; 1.110] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 1: exp(L_s) = 1.170 [1.146; 1.194] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 3: exp(L_s) = 1.139 [1.123; 1.154] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 5: exp(L_s) = 1.150 [1.125; 1.175] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 7: exp(L_s) = 1.133 [1.118; 1.148] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 9: exp(L_s) = 1.135 [1.099; 1.171] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 11: exp(L_s) = 1.150 [1.111; 1.190] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 13: exp(L_s) = 1.147 [1.135; 1.159] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 15: exp(L_s) = 1.169 [1.145; 1.194] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 17: exp(L_s) = 1.159 [1.133; 1.186] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 19: exp(L_s) = 1.147 [1.106; 1.190] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 21: exp(L_s) = 1.153 [1.144; 1.162] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 23: exp(L_s) = 1.155 [1.125; 1.186] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 25: exp(L_s) = 1.143 [1.121; 1.165] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 27: exp(L_s) = 1.149 [1.130; 1.169] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 29: exp(L_s) = 1.125 [1.104; 1.147] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 31: exp(L_s) = 1.145 [1.094; 1.198] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 1: exp(L_s) = 1.293 [1.241; 1.347] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 3: exp(L_s) = 1.315 [1.293; 1.338] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 5: exp(L_s) = 1.233 [1.194; 1.274] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 7: exp(L_s) = 1.303 [1.246; 1.363] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 9: exp(L_s) = 1.294 [1.261; 1.327] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 11: exp(L_s) = 1.291 [1.227; 1.357] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 13: exp(L_s) = 1.267 [1.230; 1.306] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 15: exp(L_s) = 1.275 [1.244; 1.308] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 17: exp(L_s) = 1.309 [1.289; 1.329] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 19: exp(L_s) = 1.286 [1.261; 1.311] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 21: exp(L_s) = 1.271 [1.232; 1.312] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 23: exp(L_s) = 1.318 [1.279; 1.357] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 25: exp(L_s) = 1.277 [1.214; 1.344] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 27: exp(L_s) = 1.242 [1.170; 1.318] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 29: exp(L_s) = 1.257 [1.191; 1.326] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 31: exp(L_s) = 1.269 [1.244; 1.295] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| wild | 0.25 | sefer/sys | 0.737 [0.727; 0.749] | 0.713 | 0.735 | 0.799 | 3 | 0.00 | 0.00 |
| wild | 0.25 | mi/sys | 0.848 [0.821; 0.880] | 0.792 | 0.825 | 0.997 | 5 | 0.00 | 0.00 |
| wild | 1.0 | sefer/sys | 0.750 [0.742; 0.757] | 0.728 | 0.749 | 0.776 | 3 | 0.00 | 0.00 |
| wild | 1.0 | mi/sys | 0.585 [0.579; 0.591] | 0.563 | 0.585 | 0.600 | 29 | 0.00 | 0.00 |
| phase | 0.25 | sefer/sys | 0.524 [0.521; 0.528] | 0.514 | 0.525 | 0.537 | 9 | 0.00 | 0.00 |
| phase | 0.25 | mi/sys | 0.484 [0.478; 0.490] | 0.469 | 0.482 | 0.510 | 9 | 0.00 | 0.00 |
| phase | 1.0 | sefer/sys | 0.496 [0.493; 0.499] | 0.487 | 0.497 | 0.506 | 1 | 0.00 | 0.00 |
| phase | 1.0 | mi/sys | 0.432 [0.430; 0.435] | 0.428 | 0.432 | 0.439 | 31 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-2da8641ce81e734af446dcc385c416a3` ensemble `phase` scale 0.25 sefer/mi: point 1.08366 CI [1.07215, 1.094512] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-019c1c6cbf445b2c61ddd51a23060fa4` seed seed 1 `phase` scale 0.25 sefer/mi: point 1.063005 CI [1.027151, 1.100111] (Student-t 95%, df=5)
- `p322-0e9b6be70f00086d8c0af946da6c8cbd` seed seed 3 `phase` scale 0.25 sefer/mi: point 1.076021 CI [1.055897, 1.096528] (Student-t 95%, df=5)
- `p322-2f211594ba7044df5acc6895b840d60f` seed seed 5 `phase` scale 0.25 sefer/mi: point 1.088613 CI [1.060431, 1.117545] (Student-t 95%, df=5)
- `p322-939a998bab17b0b65971f3083b413678` seed seed 7 `phase` scale 0.25 sefer/mi: point 1.068757 CI [1.016892, 1.123268] (Student-t 95%, df=5)
- `p322-b0a5fd945ff7e2748f7e355a3fd71271` seed seed 11 `phase` scale 0.25 sefer/mi: point 1.096523 CI [1.077355, 1.116032] (Student-t 95%, df=5)
- `p322-30f948f6f2d9d43abb12aff09e446899` seed seed 13 `phase` scale 0.25 sefer/mi: point 1.108889 CI [1.100965, 1.11687] (Student-t 95%, df=5)
- `p322-6256cb9e8f1738ba09d0203b61a4c47d` seed seed 15 `phase` scale 0.25 sefer/mi: point 1.059486 CI [1.021044, 1.099375] (Student-t 95%, df=5)
- `p322-d5e509b34514a8616ce650bfa5555d8d` seed seed 17 `phase` scale 0.25 sefer/mi: point 1.092651 CI [1.048551, 1.138606] (Student-t 95%, df=5)
- `p322-9620480a6d892a4bb219a11ca2eb808d` seed seed 19 `phase` scale 0.25 sefer/mi: point 1.106882 CI [1.088904, 1.125157] (Student-t 95%, df=5)
- `p322-0261442547c74cc2d20fffafc66a9c97` seed seed 21 `phase` scale 0.25 sefer/mi: point 1.071805 CI [1.038541, 1.106134] (Student-t 95%, df=5)
- `p322-ec3f226a5a4d38b0225153f8635014d8` seed seed 23 `phase` scale 0.25 sefer/mi: point 1.079223 CI [1.058508, 1.100345] (Student-t 95%, df=5)
- `p322-5944dd28ce2d4c89f2835ee24d893d32` seed seed 25 `phase` scale 0.25 sefer/mi: point 1.098606 CI [1.082798, 1.114645] (Student-t 95%, df=5)
- `p322-59a870e9614f065f2e2aea8eaad4f9f1` seed seed 27 `phase` scale 0.25 sefer/mi: point 1.066834 CI [1.016926, 1.119192] (Student-t 95%, df=5)
- `p322-75d412ed246933a76c436cb51e22fe91` seed seed 29 `phase` scale 0.25 sefer/mi: point 1.108907 CI [1.058726, 1.161466] (Student-t 95%, df=5)
- `p322-367762bd0e7c8d60b7c5326546f28c37` seed seed 31 `phase` scale 0.25 sefer/mi: point 1.102202 CI [1.094119, 1.110345] (Student-t 95%, df=5)
- `p322-8d8f1cc057355aa62e08ef906ad96629` ensemble `phase` scale 1.0 sefer/mi: point 1.148007 CI [1.140601, 1.155406] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-4d7d45213fa8d84900db224abe9c4085` seed seed 1 `phase` scale 1.0 sefer/mi: point 1.170007 CI [1.146297, 1.194207] (Student-t 95%, df=5)
- `p322-2f7bcbd394018321cf1eccdc42a48949` seed seed 3 `phase` scale 1.0 sefer/mi: point 1.138614 CI [1.123414, 1.15402] (Student-t 95%, df=5)
- `p322-21c367af0ce8a848d17ad2264580bda8` seed seed 5 `phase` scale 1.0 sefer/mi: point 1.149603 CI [1.125224, 1.174511] (Student-t 95%, df=5)
- `p322-2204df33655559b793928301efb5847a` seed seed 7 `phase` scale 1.0 sefer/mi: point 1.132949 CI [1.117902, 1.148198] (Student-t 95%, df=5)
- `p322-c26b1e330947354beb4c33b195af91b9` seed seed 9 `phase` scale 1.0 sefer/mi: point 1.134813 CI [1.099388, 1.17138] (Student-t 95%, df=5)
- `p322-4172cbb6fba04ddf697d94e30283c8b0` seed seed 11 `phase` scale 1.0 sefer/mi: point 1.150115 CI [1.111376, 1.190204] (Student-t 95%, df=5)
- `p322-9bb859ef0bce3d5c667f8a3f7915a045` seed seed 13 `phase` scale 1.0 sefer/mi: point 1.14681 CI [1.134766, 1.158982] (Student-t 95%, df=5)
- `p322-d70b8b6689c2d49c437f57f2c4973103` seed seed 15 `phase` scale 1.0 sefer/mi: point 1.169361 CI [1.145164, 1.194069] (Student-t 95%, df=5)
- `p322-b1b905618d78336243e2323570c650b4` seed seed 17 `phase` scale 1.0 sefer/mi: point 1.159196 CI [1.133427, 1.18555] (Student-t 95%, df=5)
- `p322-bbe1793c0399373c10fa50054ea8d285` seed seed 19 `phase` scale 1.0 sefer/mi: point 1.147247 CI [1.1063, 1.189709] (Student-t 95%, df=5)
- `p322-be8cd174387d56b65936274e0f925952` seed seed 21 `phase` scale 1.0 sefer/mi: point 1.152947 CI [1.144441, 1.161517] (Student-t 95%, df=5)
- `p322-abd1cfef665cb6110324ea012663a032` seed seed 23 `phase` scale 1.0 sefer/mi: point 1.155353 CI [1.125154, 1.186362] (Student-t 95%, df=5)
- `p322-70fd1c261ee26fca9cb7af70b58907f4` seed seed 25 `phase` scale 1.0 sefer/mi: point 1.142748 CI [1.120997, 1.16492] (Student-t 95%, df=5)
- `p322-8163cb9f818d61e46bb8227a94c12285` seed seed 27 `phase` scale 1.0 sefer/mi: point 1.148986 CI [1.129724, 1.168576] (Student-t 95%, df=5)
- `p322-3617566768977afa3b002f2e20c9d930` seed seed 29 `phase` scale 1.0 sefer/mi: point 1.125497 CI [1.10414, 1.147268] (Student-t 95%, df=5)
- `p322-b0f13a4085070783643a1af3a92e4fe2` seed seed 31 `phase` scale 1.0 sefer/mi: point 1.144814 CI [1.093815, 1.198192] (Student-t 95%, df=5)
- `p322-ebc948ca500f995e3242c0849720cc6b` ensemble `wild` scale 1.0 sefer/mi: point 1.281051 CI [1.266433, 1.295048] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-a8f4fc622d1bb473bd80d76e226cd34c` seed seed 1 `wild` scale 1.0 sefer/mi: point 1.292773 CI [1.240964, 1.346745] (Student-t 95%, df=5)
- `p322-84de7a43d09ce9d879eb8487036cc372` seed seed 3 `wild` scale 1.0 sefer/mi: point 1.31538 CI [1.292837, 1.338317] (Student-t 95%, df=5)
- `p322-4b7435ab5f26a4b92c247f0031efc78c` seed seed 5 `wild` scale 1.0 sefer/mi: point 1.233366 CI [1.193766, 1.27428] (Student-t 95%, df=5)
- `p322-46686ba31399e092ec9ebfa34abed9c5` seed seed 7 `wild` scale 1.0 sefer/mi: point 1.303446 CI [1.246368, 1.363139] (Student-t 95%, df=5)
- `p322-e1ec9a6da08c5ef26292261cd7a4c75b` seed seed 9 `wild` scale 1.0 sefer/mi: point 1.293909 CI [1.261467, 1.327186] (Student-t 95%, df=5)
- `p322-7a89535a7fa23a4435c4a66a8aea591f` seed seed 11 `wild` scale 1.0 sefer/mi: point 1.290587 CI [1.227051, 1.357412] (Student-t 95%, df=5)
- `p322-0685c60ff85f54c434c929d3692bd4d0` seed seed 13 `wild` scale 1.0 sefer/mi: point 1.267055 CI [1.2296, 1.305652] (Student-t 95%, df=5)
- `p322-d2685f7bf38436339883bd3212426181` seed seed 15 `wild` scale 1.0 sefer/mi: point 1.275454 CI [1.243775, 1.307939] (Student-t 95%, df=5)
- `p322-c800d7d4cfe9e2a1cab92077128f8e17` seed seed 17 `wild` scale 1.0 sefer/mi: point 1.30892 CI [1.288767, 1.329388] (Student-t 95%, df=5)
- `p322-1f1bc42f1bf15e0f05e14a4ad5e4d220` seed seed 19 `wild` scale 1.0 sefer/mi: point 1.285566 CI [1.26081, 1.310809] (Student-t 95%, df=5)
- `p322-3041010c959c99931b400a9e214a5f38` seed seed 21 `wild` scale 1.0 sefer/mi: point 1.271271 CI [1.231869, 1.311933] (Student-t 95%, df=5)
- `p322-883ce4c9d7df28cea748539de5b63687` seed seed 23 `wild` scale 1.0 sefer/mi: point 1.31774 CI [1.279261, 1.357375] (Student-t 95%, df=5)
- `p322-63339ea3c85c267d8a3ba75e766a04d7` seed seed 25 `wild` scale 1.0 sefer/mi: point 1.277281 CI [1.213663, 1.344234] (Student-t 95%, df=5)
- `p322-132fdc7005daefbf984c237a02c23bc6` seed seed 27 `wild` scale 1.0 sefer/mi: point 1.241951 CI [1.170004, 1.318322] (Student-t 95%, df=5)
- `p322-5eaa3d9333d1796654aba5c56ece8331` seed seed 29 `wild` scale 1.0 sefer/mi: point 1.256911 CI [1.19121, 1.326236] (Student-t 95%, df=5)
- `p322-d28b738c3c2e8e8df8d93d98cc953184` seed seed 31 `wild` scale 1.0 sefer/mi: point 1.268762 CI [1.243528, 1.294509] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
