# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: AMD (cpu `AMD EPYC 7763 64-Core Processor (4 logical cores)`), OS `Linux 7.0.0-1020-azure x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `e31bc309b2095579fee243ddf548cae5b367423612eb06a0ab273c7385a4b96c` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| wild | 0.25 | 0.859 [0.835; 0.881] | 0.781 | 0.866 | 0.904 | 15 | 0.00 | 0.00 | no |
| wild | 1.0 | 1.237 [1.225; 1.249] | 1.192 | 1.236 | 1.284 | 3 | 1.00 | 1.00 | LOSS |
| phase | 0.25 | 1.109 [1.101; 1.117] | 1.091 | 1.109 | 1.125 | 5 | 1.00 | 1.00 | LOSS |
| phase | 1.0 | 1.131 [1.117; 1.141] | 1.076 | 1.136 | 1.153 | 17 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `phase` scale 0.25 seed 1: exp(L_s) = 1.109 [1.076; 1.143] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 3: exp(L_s) = 1.104 [1.064; 1.146] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 5: exp(L_s) = 1.125 [1.101; 1.149] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 7: exp(L_s) = 1.115 [1.091; 1.140] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 9: exp(L_s) = 1.120 [1.083; 1.157] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 11: exp(L_s) = 1.116 [1.076; 1.157] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 13: exp(L_s) = 1.102 [1.043; 1.164] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 15: exp(L_s) = 1.111 [1.087; 1.135] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 17: exp(L_s) = 1.113 [1.082; 1.146] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 19: exp(L_s) = 1.124 [1.103; 1.145] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 21: exp(L_s) = 1.102 [1.065; 1.141] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 23: exp(L_s) = 1.109 [1.082; 1.137] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 25: exp(L_s) = 1.095 [1.042; 1.151] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 27: exp(L_s) = 1.106 [1.091; 1.122] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 29: exp(L_s) = 1.103 [1.072; 1.135] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 31: exp(L_s) = 1.091 [1.051; 1.132] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 1: exp(L_s) = 1.144 [1.116; 1.173] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 3: exp(L_s) = 1.127 [1.105; 1.150] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 5: exp(L_s) = 1.142 [1.089; 1.198] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 7: exp(L_s) = 1.117 [1.075; 1.160] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 9: exp(L_s) = 1.142 [1.126; 1.158] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 11: exp(L_s) = 1.143 [1.126; 1.161] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 13: exp(L_s) = 1.129 [1.107; 1.152] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 15: exp(L_s) = 1.140 [1.126; 1.154] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 17: exp(L_s) = 1.153 [1.127; 1.181] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 21: exp(L_s) = 1.125 [1.113; 1.138] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 23: exp(L_s) = 1.131 [1.107; 1.154] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 25: exp(L_s) = 1.134 [1.105; 1.164] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 27: exp(L_s) = 1.120 [1.080; 1.162] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 29: exp(L_s) = 1.138 [1.115; 1.162] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 31: exp(L_s) = 1.138 [1.113; 1.163] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 1: exp(L_s) = 1.230 [1.210; 1.250] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 3: exp(L_s) = 1.284 [1.251; 1.317] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 5: exp(L_s) = 1.219 [1.203; 1.235] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 7: exp(L_s) = 1.239 [1.218; 1.260] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 9: exp(L_s) = 1.229 [1.195; 1.263] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 11: exp(L_s) = 1.258 [1.227; 1.290] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 13: exp(L_s) = 1.221 [1.201; 1.242] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 15: exp(L_s) = 1.219 [1.211; 1.226] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 17: exp(L_s) = 1.252 [1.228; 1.276] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 19: exp(L_s) = 1.237 [1.207; 1.269] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 21: exp(L_s) = 1.236 [1.150; 1.327] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 23: exp(L_s) = 1.262 [1.228; 1.298] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 25: exp(L_s) = 1.253 [1.200; 1.307] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 27: exp(L_s) = 1.192 [1.131; 1.256] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 29: exp(L_s) = 1.236 [1.213; 1.260] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 31: exp(L_s) = 1.234 [1.220; 1.247] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| wild | 0.25 | sefer/sys | 0.790 [0.780; 0.803] | 0.761 | 0.784 | 0.847 | 3 | 0.00 | 0.00 |
| wild | 0.25 | mi/sys | 0.921 [0.897; 0.947] | 0.855 | 0.919 | 1.018 | 23 | 0.06 | 0.00 |
| wild | 1.0 | sefer/sys | 0.794 [0.784; 0.802] | 0.759 | 0.795 | 0.827 | 3 | 0.00 | 0.00 |
| wild | 1.0 | mi/sys | 0.641 [0.635; 0.646] | 0.617 | 0.643 | 0.656 | 27 | 0.00 | 0.00 |
| phase | 0.25 | sefer/sys | 0.583 [0.580; 0.585] | 0.574 | 0.584 | 0.587 | 9 | 0.00 | 0.00 |
| phase | 0.25 | mi/sys | 0.525 [0.522; 0.529] | 0.516 | 0.526 | 0.531 | 25 | 0.00 | 0.00 |
| phase | 1.0 | sefer/sys | 0.533 [0.531; 0.535] | 0.526 | 0.533 | 0.541 | 17 | 0.00 | 0.00 |
| phase | 1.0 | mi/sys | 0.471 [0.468; 0.477] | 0.464 | 0.469 | 0.495 | 19 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-2da8641ce81e734af446dcc385c416a3` ensemble `phase` scale 0.25 sefer/mi: point 1.109087 CI [1.101096, 1.11664] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-019c1c6cbf445b2c61ddd51a23060fa4` seed seed 1 `phase` scale 0.25 sefer/mi: point 1.108962 CI [1.07624, 1.14268] (Student-t 95%, df=5)
- `p322-0e9b6be70f00086d8c0af946da6c8cbd` seed seed 3 `phase` scale 0.25 sefer/mi: point 1.104127 CI [1.06379, 1.145995] (Student-t 95%, df=5)
- `p322-2f211594ba7044df5acc6895b840d60f` seed seed 5 `phase` scale 0.25 sefer/mi: point 1.125132 CI [1.101337, 1.149441] (Student-t 95%, df=5)
- `p322-939a998bab17b0b65971f3083b413678` seed seed 7 `phase` scale 0.25 sefer/mi: point 1.11503 CI [1.090627, 1.139979] (Student-t 95%, df=5)
- `p322-bec83a7d0ef1b5f3a0529fe907cb8113` seed seed 9 `phase` scale 0.25 sefer/mi: point 1.119656 CI [1.083204, 1.157334] (Student-t 95%, df=5)
- `p322-b0a5fd945ff7e2748f7e355a3fd71271` seed seed 11 `phase` scale 0.25 sefer/mi: point 1.115767 CI [1.075865, 1.157148] (Student-t 95%, df=5)
- `p322-30f948f6f2d9d43abb12aff09e446899` seed seed 13 `phase` scale 0.25 sefer/mi: point 1.101952 CI [1.043343, 1.163853] (Student-t 95%, df=5)
- `p322-6256cb9e8f1738ba09d0203b61a4c47d` seed seed 15 `phase` scale 0.25 sefer/mi: point 1.110655 CI [1.087046, 1.134776] (Student-t 95%, df=5)
- `p322-d5e509b34514a8616ce650bfa5555d8d` seed seed 17 `phase` scale 0.25 sefer/mi: point 1.113152 CI [1.081632, 1.145591] (Student-t 95%, df=5)
- `p322-9620480a6d892a4bb219a11ca2eb808d` seed seed 19 `phase` scale 0.25 sefer/mi: point 1.123833 CI [1.102618, 1.145456] (Student-t 95%, df=5)
- `p322-0261442547c74cc2d20fffafc66a9c97` seed seed 21 `phase` scale 0.25 sefer/mi: point 1.102484 CI [1.064967, 1.141323] (Student-t 95%, df=5)
- `p322-ec3f226a5a4d38b0225153f8635014d8` seed seed 23 `phase` scale 0.25 sefer/mi: point 1.10931 CI [1.082259, 1.137038] (Student-t 95%, df=5)
- `p322-5944dd28ce2d4c89f2835ee24d893d32` seed seed 25 `phase` scale 0.25 sefer/mi: point 1.095365 CI [1.042229, 1.151209] (Student-t 95%, df=5)
- `p322-59a870e9614f065f2e2aea8eaad4f9f1` seed seed 27 `phase` scale 0.25 sefer/mi: point 1.106249 CI [1.09074, 1.121979] (Student-t 95%, df=5)
- `p322-75d412ed246933a76c436cb51e22fe91` seed seed 29 `phase` scale 0.25 sefer/mi: point 1.103357 CI [1.072235, 1.135383] (Student-t 95%, df=5)
- `p322-367762bd0e7c8d60b7c5326546f28c37` seed seed 31 `phase` scale 0.25 sefer/mi: point 1.09098 CI [1.051011, 1.132469] (Student-t 95%, df=5)
- `p322-8d8f1cc057355aa62e08ef906ad96629` ensemble `phase` scale 1.0 sefer/mi: point 1.131134 CI [1.116875, 1.140825] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-4d7d45213fa8d84900db224abe9c4085` seed seed 1 `phase` scale 1.0 sefer/mi: point 1.143859 CI [1.115746, 1.172681] (Student-t 95%, df=5)
- `p322-2f7bcbd394018321cf1eccdc42a48949` seed seed 3 `phase` scale 1.0 sefer/mi: point 1.127104 CI [1.10507, 1.149578] (Student-t 95%, df=5)
- `p322-21c367af0ce8a848d17ad2264580bda8` seed seed 5 `phase` scale 1.0 sefer/mi: point 1.14237 CI [1.089187, 1.198149] (Student-t 95%, df=5)
- `p322-2204df33655559b793928301efb5847a` seed seed 7 `phase` scale 1.0 sefer/mi: point 1.11651 CI [1.074572, 1.160085] (Student-t 95%, df=5)
- `p322-c26b1e330947354beb4c33b195af91b9` seed seed 9 `phase` scale 1.0 sefer/mi: point 1.141976 CI [1.126177, 1.157996] (Student-t 95%, df=5)
- `p322-4172cbb6fba04ddf697d94e30283c8b0` seed seed 11 `phase` scale 1.0 sefer/mi: point 1.143214 CI [1.126154, 1.160532] (Student-t 95%, df=5)
- `p322-9bb859ef0bce3d5c667f8a3f7915a045` seed seed 13 `phase` scale 1.0 sefer/mi: point 1.129423 CI [1.107309, 1.151979] (Student-t 95%, df=5)
- `p322-d70b8b6689c2d49c437f57f2c4973103` seed seed 15 `phase` scale 1.0 sefer/mi: point 1.139921 CI [1.125922, 1.154095] (Student-t 95%, df=5)
- `p322-b1b905618d78336243e2323570c650b4` seed seed 17 `phase` scale 1.0 sefer/mi: point 1.153472 CI [1.126612, 1.180972] (Student-t 95%, df=5)
- `p322-be8cd174387d56b65936274e0f925952` seed seed 21 `phase` scale 1.0 sefer/mi: point 1.125292 CI [1.113186, 1.13753] (Student-t 95%, df=5)
- `p322-abd1cfef665cb6110324ea012663a032` seed seed 23 `phase` scale 1.0 sefer/mi: point 1.130516 CI [1.107299, 1.15422] (Student-t 95%, df=5)
- `p322-70fd1c261ee26fca9cb7af70b58907f4` seed seed 25 `phase` scale 1.0 sefer/mi: point 1.13428 CI [1.104903, 1.164438] (Student-t 95%, df=5)
- `p322-8163cb9f818d61e46bb8227a94c12285` seed seed 27 `phase` scale 1.0 sefer/mi: point 1.119884 CI [1.079658, 1.161609] (Student-t 95%, df=5)
- `p322-3617566768977afa3b002f2e20c9d930` seed seed 29 `phase` scale 1.0 sefer/mi: point 1.13836 CI [1.115269, 1.161928] (Student-t 95%, df=5)
- `p322-b0f13a4085070783643a1af3a92e4fe2` seed seed 31 `phase` scale 1.0 sefer/mi: point 1.137869 CI [1.113487, 1.162784] (Student-t 95%, df=5)
- `p322-ebc948ca500f995e3242c0849720cc6b` ensemble `wild` scale 1.0 sefer/mi: point 1.23733 CI [1.225103, 1.249412] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-a8f4fc622d1bb473bd80d76e226cd34c` seed seed 1 `wild` scale 1.0 sefer/mi: point 1.229856 CI [1.209677, 1.250372] (Student-t 95%, df=5)
- `p322-84de7a43d09ce9d879eb8487036cc372` seed seed 3 `wild` scale 1.0 sefer/mi: point 1.28355 CI [1.250907, 1.317044] (Student-t 95%, df=5)
- `p322-4b7435ab5f26a4b92c247f0031efc78c` seed seed 5 `wild` scale 1.0 sefer/mi: point 1.218947 CI [1.203129, 1.234973] (Student-t 95%, df=5)
- `p322-46686ba31399e092ec9ebfa34abed9c5` seed seed 7 `wild` scale 1.0 sefer/mi: point 1.238882 CI [1.218109, 1.260009] (Student-t 95%, df=5)
- `p322-e1ec9a6da08c5ef26292261cd7a4c75b` seed seed 9 `wild` scale 1.0 sefer/mi: point 1.228526 CI [1.194603, 1.263412] (Student-t 95%, df=5)
- `p322-7a89535a7fa23a4435c4a66a8aea591f` seed seed 11 `wild` scale 1.0 sefer/mi: point 1.258403 CI [1.227375, 1.290215] (Student-t 95%, df=5)
- `p322-0685c60ff85f54c434c929d3692bd4d0` seed seed 13 `wild` scale 1.0 sefer/mi: point 1.221262 CI [1.200774, 1.242099] (Student-t 95%, df=5)
- `p322-d2685f7bf38436339883bd3212426181` seed seed 15 `wild` scale 1.0 sefer/mi: point 1.218884 CI [1.211487, 1.226326] (Student-t 95%, df=5)
- `p322-c800d7d4cfe9e2a1cab92077128f8e17` seed seed 17 `wild` scale 1.0 sefer/mi: point 1.251846 CI [1.228361, 1.275781] (Student-t 95%, df=5)
- `p322-1f1bc42f1bf15e0f05e14a4ad5e4d220` seed seed 19 `wild` scale 1.0 sefer/mi: point 1.237161 CI [1.206549, 1.268549] (Student-t 95%, df=5)
- `p322-3041010c959c99931b400a9e214a5f38` seed seed 21 `wild` scale 1.0 sefer/mi: point 1.235569 CI [1.150024, 1.327478] (Student-t 95%, df=5)
- `p322-883ce4c9d7df28cea748539de5b63687` seed seed 23 `wild` scale 1.0 sefer/mi: point 1.262418 CI [1.227941, 1.297864] (Student-t 95%, df=5)
- `p322-63339ea3c85c267d8a3ba75e766a04d7` seed seed 25 `wild` scale 1.0 sefer/mi: point 1.252547 CI [1.200265, 1.307106] (Student-t 95%, df=5)
- `p322-132fdc7005daefbf984c237a02c23bc6` seed seed 27 `wild` scale 1.0 sefer/mi: point 1.192251 CI [1.131489, 1.256276] (Student-t 95%, df=5)
- `p322-5eaa3d9333d1796654aba5c56ece8331` seed seed 29 `wild` scale 1.0 sefer/mi: point 1.236388 CI [1.212814, 1.26042] (Student-t 95%, df=5)
- `p322-d28b738c3c2e8e8df8d93d98cc953184` seed seed 31 `wild` scale 1.0 sefer/mi: point 1.233519 CI [1.220123, 1.247062] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
