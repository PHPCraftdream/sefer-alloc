# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: AMD (cpu `AMD EPYC 7763 64-Core Processor (4 logical cores)`), OS `Linux 7.0.0-1020-azure x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `a57b1f81d247b385ea3a6df9d88b4c878dbc9639c27424346cf3a5b85dde7952` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| wild | 0.25 | 0.837 [0.815; 0.860] | 0.791 | 0.835 | 0.936 | 21 | 0.00 | 0.00 | no |
| wild | 1.0 | 1.248 [1.237; 1.261] | 1.219 | 1.248 | 1.283 | 5 | 1.00 | 1.00 | LOSS |
| phase | 0.25 | 1.106 [1.095; 1.117] | 1.074 | 1.109 | 1.128 | 29 | 1.00 | 1.00 | LOSS |
| phase | 1.0 | 1.145 [1.128; 1.159] | 1.086 | 1.140 | 1.178 | 27 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `phase` scale 0.25 seed 1: exp(L_s) = 1.115 [1.069; 1.164] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 3: exp(L_s) = 1.114 [1.086; 1.143] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 5: exp(L_s) = 1.127 [1.030; 1.234] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 7: exp(L_s) = 1.104 [1.073; 1.136] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 9: exp(L_s) = 1.086 [1.041; 1.133] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 11: exp(L_s) = 1.090 [1.031; 1.151] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 13: exp(L_s) = 1.101 [1.075; 1.127] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 15: exp(L_s) = 1.102 [1.076; 1.128] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 17: exp(L_s) = 1.115 [1.068; 1.163] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 19: exp(L_s) = 1.074 [1.031; 1.119] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 21: exp(L_s) = 1.106 [1.087; 1.126] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 23: exp(L_s) = 1.112 [1.076; 1.149] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 25: exp(L_s) = 1.085 [1.053; 1.118] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 27: exp(L_s) = 1.120 [1.100; 1.141] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 29: exp(L_s) = 1.128 [1.060; 1.199] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 31: exp(L_s) = 1.115 [1.101; 1.129] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 1: exp(L_s) = 1.150 [1.113; 1.189] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 3: exp(L_s) = 1.159 [1.087; 1.235] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 5: exp(L_s) = 1.165 [1.083; 1.253] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 7: exp(L_s) = 1.140 [1.123; 1.158] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 9: exp(L_s) = 1.136 [1.090; 1.185] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 11: exp(L_s) = 1.136 [1.117; 1.156] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 13: exp(L_s) = 1.139 [1.116; 1.162] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 15: exp(L_s) = 1.166 [1.052; 1.292] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 19: exp(L_s) = 1.123 [1.093; 1.155] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 21: exp(L_s) = 1.157 [1.122; 1.194] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 23: exp(L_s) = 1.138 [1.126; 1.150] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 25: exp(L_s) = 1.139 [1.118; 1.161] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 27: exp(L_s) = 1.178 [1.072; 1.294] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 29: exp(L_s) = 1.139 [1.105; 1.175] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 31: exp(L_s) = 1.164 [1.133; 1.195] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 1: exp(L_s) = 1.251 [1.235; 1.268] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 3: exp(L_s) = 1.280 [1.262; 1.299] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 5: exp(L_s) = 1.283 [1.204; 1.366] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 7: exp(L_s) = 1.250 [1.211; 1.290] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 9: exp(L_s) = 1.248 [1.226; 1.270] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 11: exp(L_s) = 1.245 [1.206; 1.286] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 13: exp(L_s) = 1.222 [1.187; 1.258] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 15: exp(L_s) = 1.229 [1.206; 1.254] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 17: exp(L_s) = 1.247 [1.227; 1.268] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 19: exp(L_s) = 1.219 [1.174; 1.265] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 21: exp(L_s) = 1.238 [1.219; 1.258] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 23: exp(L_s) = 1.282 [1.244; 1.322] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 25: exp(L_s) = 1.253 [1.209; 1.298] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 27: exp(L_s) = 1.230 [1.201; 1.258] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 29: exp(L_s) = 1.226 [1.209; 1.244] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 31: exp(L_s) = 1.267 [1.189; 1.350] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| wild | 0.25 | sefer/sys | 0.792 [0.783; 0.802] | 0.773 | 0.789 | 0.826 | 3 | 0.00 | 0.00 |
| wild | 0.25 | mi/sys | 0.946 [0.920; 0.974] | 0.868 | 0.951 | 1.044 | 3 | 0.12 | 0.06 |
| wild | 1.0 | sefer/sys | 0.804 [0.795; 0.812] | 0.777 | 0.803 | 0.827 | 23 | 0.00 | 0.00 |
| wild | 1.0 | mi/sys | 0.644 [0.638; 0.649] | 0.621 | 0.643 | 0.661 | 13 | 0.00 | 0.00 |
| phase | 0.25 | sefer/sys | 0.578 [0.573; 0.583] | 0.568 | 0.577 | 0.594 | 5 | 0.00 | 0.00 |
| phase | 0.25 | mi/sys | 0.522 [0.518; 0.527] | 0.511 | 0.525 | 0.531 | 19 | 0.00 | 0.00 |
| phase | 1.0 | sefer/sys | 0.532 [0.527; 0.539] | 0.521 | 0.534 | 0.549 | 15 | 0.00 | 0.00 |
| phase | 1.0 | mi/sys | 0.465 [0.462; 0.470] | 0.457 | 0.464 | 0.482 | 17 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-2da8641ce81e734af446dcc385c416a3` ensemble `phase` scale 0.25 sefer/mi: point 1.105749 CI [1.095118, 1.116958] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-019c1c6cbf445b2c61ddd51a23060fa4` seed seed 1 `phase` scale 0.25 sefer/mi: point 1.115368 CI [1.069118, 1.163619] (Student-t 95%, df=5)
- `p322-0e9b6be70f00086d8c0af946da6c8cbd` seed seed 3 `phase` scale 0.25 sefer/mi: point 1.114342 CI [1.086477, 1.142922] (Student-t 95%, df=5)
- `p322-2f211594ba7044df5acc6895b840d60f` seed seed 5 `phase` scale 0.25 sefer/mi: point 1.127434 CI [1.030264, 1.233768] (Student-t 95%, df=5)
- `p322-939a998bab17b0b65971f3083b413678` seed seed 7 `phase` scale 0.25 sefer/mi: point 1.103787 CI [1.072668, 1.135809] (Student-t 95%, df=5)
- `p322-bec83a7d0ef1b5f3a0529fe907cb8113` seed seed 9 `phase` scale 0.25 sefer/mi: point 1.086265 CI [1.041346, 1.133121] (Student-t 95%, df=5)
- `p322-b0a5fd945ff7e2748f7e355a3fd71271` seed seed 11 `phase` scale 0.25 sefer/mi: point 1.089579 CI [1.031198, 1.151266] (Student-t 95%, df=5)
- `p322-30f948f6f2d9d43abb12aff09e446899` seed seed 13 `phase` scale 0.25 sefer/mi: point 1.10062 CI [1.074664, 1.127202] (Student-t 95%, df=5)
- `p322-6256cb9e8f1738ba09d0203b61a4c47d` seed seed 15 `phase` scale 0.25 sefer/mi: point 1.101597 CI [1.075661, 1.128157] (Student-t 95%, df=5)
- `p322-d5e509b34514a8616ce650bfa5555d8d` seed seed 17 `phase` scale 0.25 sefer/mi: point 1.114676 CI [1.067927, 1.163471] (Student-t 95%, df=5)
- `p322-9620480a6d892a4bb219a11ca2eb808d` seed seed 19 `phase` scale 0.25 sefer/mi: point 1.073939 CI [1.03111, 1.118547] (Student-t 95%, df=5)
- `p322-0261442547c74cc2d20fffafc66a9c97` seed seed 21 `phase` scale 0.25 sefer/mi: point 1.106097 CI [1.086521, 1.126026] (Student-t 95%, df=5)
- `p322-ec3f226a5a4d38b0225153f8635014d8` seed seed 23 `phase` scale 0.25 sefer/mi: point 1.111859 CI [1.075777, 1.149151] (Student-t 95%, df=5)
- `p322-5944dd28ce2d4c89f2835ee24d893d32` seed seed 25 `phase` scale 0.25 sefer/mi: point 1.085333 CI [1.053418, 1.118215] (Student-t 95%, df=5)
- `p322-59a870e9614f065f2e2aea8eaad4f9f1` seed seed 27 `phase` scale 0.25 sefer/mi: point 1.12039 CI [1.100018, 1.141139] (Student-t 95%, df=5)
- `p322-75d412ed246933a76c436cb51e22fe91` seed seed 29 `phase` scale 0.25 sefer/mi: point 1.127627 CI [1.06037, 1.19915] (Student-t 95%, df=5)
- `p322-367762bd0e7c8d60b7c5326546f28c37` seed seed 31 `phase` scale 0.25 sefer/mi: point 1.114731 CI [1.100539, 1.129106] (Student-t 95%, df=5)
- `p322-8d8f1cc057355aa62e08ef906ad96629` ensemble `phase` scale 1.0 sefer/mi: point 1.144602 CI [1.128451, 1.159429] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-4d7d45213fa8d84900db224abe9c4085` seed seed 1 `phase` scale 1.0 sefer/mi: point 1.150249 CI [1.112579, 1.189194] (Student-t 95%, df=5)
- `p322-2f7bcbd394018321cf1eccdc42a48949` seed seed 3 `phase` scale 1.0 sefer/mi: point 1.158571 CI [1.086946, 1.234917] (Student-t 95%, df=5)
- `p322-21c367af0ce8a848d17ad2264580bda8` seed seed 5 `phase` scale 1.0 sefer/mi: point 1.164882 CI [1.083204, 1.252719] (Student-t 95%, df=5)
- `p322-2204df33655559b793928301efb5847a` seed seed 7 `phase` scale 1.0 sefer/mi: point 1.140464 CI [1.12322, 1.157973] (Student-t 95%, df=5)
- `p322-c26b1e330947354beb4c33b195af91b9` seed seed 9 `phase` scale 1.0 sefer/mi: point 1.136467 CI [1.090078, 1.184829] (Student-t 95%, df=5)
- `p322-4172cbb6fba04ddf697d94e30283c8b0` seed seed 11 `phase` scale 1.0 sefer/mi: point 1.13603 CI [1.116649, 1.155748] (Student-t 95%, df=5)
- `p322-9bb859ef0bce3d5c667f8a3f7915a045` seed seed 13 `phase` scale 1.0 sefer/mi: point 1.138777 CI [1.116001, 1.162016] (Student-t 95%, df=5)
- `p322-d70b8b6689c2d49c437f57f2c4973103` seed seed 15 `phase` scale 1.0 sefer/mi: point 1.165676 CI [1.051676, 1.292034] (Student-t 95%, df=5)
- `p322-bbe1793c0399373c10fa50054ea8d285` seed seed 19 `phase` scale 1.0 sefer/mi: point 1.123353 CI [1.092986, 1.154564] (Student-t 95%, df=5)
- `p322-be8cd174387d56b65936274e0f925952` seed seed 21 `phase` scale 1.0 sefer/mi: point 1.157491 CI [1.122347, 1.193736] (Student-t 95%, df=5)
- `p322-abd1cfef665cb6110324ea012663a032` seed seed 23 `phase` scale 1.0 sefer/mi: point 1.13803 CI [1.126116, 1.150071] (Student-t 95%, df=5)
- `p322-70fd1c261ee26fca9cb7af70b58907f4` seed seed 25 `phase` scale 1.0 sefer/mi: point 1.139194 CI [1.11818, 1.160603] (Student-t 95%, df=5)
- `p322-8163cb9f818d61e46bb8227a94c12285` seed seed 27 `phase` scale 1.0 sefer/mi: point 1.17792 CI [1.072433, 1.293784] (Student-t 95%, df=5)
- `p322-3617566768977afa3b002f2e20c9d930` seed seed 29 `phase` scale 1.0 sefer/mi: point 1.139381 CI [1.105284, 1.174531] (Student-t 95%, df=5)
- `p322-b0f13a4085070783643a1af3a92e4fe2` seed seed 31 `phase` scale 1.0 sefer/mi: point 1.163802 CI [1.133255, 1.195173] (Student-t 95%, df=5)
- `p322-ebc948ca500f995e3242c0849720cc6b` ensemble `wild` scale 1.0 sefer/mi: point 1.248059 CI [1.236569, 1.260669] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-a8f4fc622d1bb473bd80d76e226cd34c` seed seed 1 `wild` scale 1.0 sefer/mi: point 1.251066 CI [1.234824, 1.267522] (Student-t 95%, df=5)
- `p322-84de7a43d09ce9d879eb8487036cc372` seed seed 3 `wild` scale 1.0 sefer/mi: point 1.280454 CI [1.261742, 1.299443] (Student-t 95%, df=5)
- `p322-4b7435ab5f26a4b92c247f0031efc78c` seed seed 5 `wild` scale 1.0 sefer/mi: point 1.282579 CI [1.204165, 1.3661] (Student-t 95%, df=5)
- `p322-46686ba31399e092ec9ebfa34abed9c5` seed seed 7 `wild` scale 1.0 sefer/mi: point 1.250104 CI [1.211224, 1.290233] (Student-t 95%, df=5)
- `p322-e1ec9a6da08c5ef26292261cd7a4c75b` seed seed 9 `wild` scale 1.0 sefer/mi: point 1.247913 CI [1.226181, 1.27003] (Student-t 95%, df=5)
- `p322-7a89535a7fa23a4435c4a66a8aea591f` seed seed 11 `wild` scale 1.0 sefer/mi: point 1.24548 CI [1.206139, 1.286105] (Student-t 95%, df=5)
- `p322-0685c60ff85f54c434c929d3692bd4d0` seed seed 13 `wild` scale 1.0 sefer/mi: point 1.222297 CI [1.187245, 1.258384] (Student-t 95%, df=5)
- `p322-d2685f7bf38436339883bd3212426181` seed seed 15 `wild` scale 1.0 sefer/mi: point 1.229457 CI [1.205529, 1.253861] (Student-t 95%, df=5)
- `p322-c800d7d4cfe9e2a1cab92077128f8e17` seed seed 17 `wild` scale 1.0 sefer/mi: point 1.247174 CI [1.226717, 1.267973] (Student-t 95%, df=5)
- `p322-1f1bc42f1bf15e0f05e14a4ad5e4d220` seed seed 19 `wild` scale 1.0 sefer/mi: point 1.218922 CI [1.174353, 1.265184] (Student-t 95%, df=5)
- `p322-3041010c959c99931b400a9e214a5f38` seed seed 21 `wild` scale 1.0 sefer/mi: point 1.23831 CI [1.218955, 1.257973] (Student-t 95%, df=5)
- `p322-883ce4c9d7df28cea748539de5b63687` seed seed 23 `wild` scale 1.0 sefer/mi: point 1.282268 CI [1.243591, 1.322148] (Student-t 95%, df=5)
- `p322-63339ea3c85c267d8a3ba75e766a04d7` seed seed 25 `wild` scale 1.0 sefer/mi: point 1.252656 CI [1.209204, 1.297669] (Student-t 95%, df=5)
- `p322-132fdc7005daefbf984c237a02c23bc6` seed seed 27 `wild` scale 1.0 sefer/mi: point 1.229531 CI [1.201497, 1.258219] (Student-t 95%, df=5)
- `p322-5eaa3d9333d1796654aba5c56ece8331` seed seed 29 `wild` scale 1.0 sefer/mi: point 1.226134 CI [1.208785, 1.243733] (Student-t 95%, df=5)
- `p322-d28b738c3c2e8e8df8d93d98cc953184` seed seed 31 `wild` scale 1.0 sefer/mi: point 1.267228 CI [1.189276, 1.35029] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
