# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: AMD (cpu `AMD EPYC 9V74 80-Core Processor (4 logical cores)`), OS `Linux 7.0.0-1020-azure x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `034e075d1ff4610c7da5282041c383ad9339197dd8ce1740ca1587b3716afb66` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| wild | 0.25 | 0.932 [0.899; 0.963] | 0.829 | 0.953 | 0.998 | 3 | 0.00 | 0.00 | no |
| wild | 1.0 | 1.308 [1.291; 1.325] | 1.263 | 1.306 | 1.382 | 23 | 1.00 | 1.00 | LOSS |
| phase | 0.25 | 1.093 [1.082; 1.105] | 1.052 | 1.092 | 1.127 | 31 | 1.00 | 1.00 | LOSS |
| phase | 1.0 | 1.151 [1.145; 1.156] | 1.131 | 1.151 | 1.168 | 17 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `phase` scale 0.25 seed 1: exp(L_s) = 1.096 [1.061; 1.133] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 3: exp(L_s) = 1.096 [1.056; 1.138] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 5: exp(L_s) = 1.091 [1.058; 1.125] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 7: exp(L_s) = 1.089 [1.060; 1.119] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 9: exp(L_s) = 1.092 [1.056; 1.129] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 11: exp(L_s) = 1.090 [1.037; 1.145] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 13: exp(L_s) = 1.101 [1.062; 1.143] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 15: exp(L_s) = 1.090 [1.068; 1.113] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 17: exp(L_s) = 1.108 [1.099; 1.116] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 19: exp(L_s) = 1.092 [1.043; 1.142] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 21: exp(L_s) = 1.075 [1.033; 1.117] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 23: exp(L_s) = 1.093 [1.056; 1.132] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 27: exp(L_s) = 1.101 [1.082; 1.120] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 29: exp(L_s) = 1.092 [1.057; 1.128] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 31: exp(L_s) = 1.127 [1.006; 1.262] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 1: exp(L_s) = 1.143 [1.136; 1.151] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 3: exp(L_s) = 1.152 [1.140; 1.165] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 5: exp(L_s) = 1.145 [1.137; 1.153] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 7: exp(L_s) = 1.141 [1.127; 1.156] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 9: exp(L_s) = 1.141 [1.120; 1.162] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 11: exp(L_s) = 1.152 [1.131; 1.174] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 13: exp(L_s) = 1.153 [1.139; 1.166] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 15: exp(L_s) = 1.157 [1.132; 1.183] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 17: exp(L_s) = 1.168 [1.150; 1.187] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 19: exp(L_s) = 1.131 [1.097; 1.166] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 21: exp(L_s) = 1.149 [1.136; 1.163] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 23: exp(L_s) = 1.156 [1.135; 1.177] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 25: exp(L_s) = 1.146 [1.129; 1.162] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 27: exp(L_s) = 1.149 [1.127; 1.171] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 29: exp(L_s) = 1.159 [1.141; 1.177] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 31: exp(L_s) = 1.166 [1.131; 1.202] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 1: exp(L_s) = 1.327 [1.311; 1.343] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 3: exp(L_s) = 1.371 [1.353; 1.389] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 5: exp(L_s) = 1.279 [1.226; 1.334] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 7: exp(L_s) = 1.279 [1.252; 1.307] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 9: exp(L_s) = 1.298 [1.261; 1.337] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 11: exp(L_s) = 1.330 [1.291; 1.370] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 13: exp(L_s) = 1.284 [1.235; 1.334] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 15: exp(L_s) = 1.308 [1.286; 1.329] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 17: exp(L_s) = 1.316 [1.290; 1.343] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 19: exp(L_s) = 1.305 [1.258; 1.354] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 21: exp(L_s) = 1.312 [1.275; 1.350] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 23: exp(L_s) = 1.382 [1.314; 1.454] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 25: exp(L_s) = 1.263 [1.215; 1.314] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 27: exp(L_s) = 1.292 [1.261; 1.323] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 29: exp(L_s) = 1.274 [1.199; 1.355] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 31: exp(L_s) = 1.307 [1.274; 1.340] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| wild | 0.25 | sefer/sys | 0.716 [0.708; 0.725] | 0.694 | 0.710 | 0.765 | 3 | 0.00 | 0.00 |
| wild | 0.25 | mi/sys | 0.768 [0.744; 0.795] | 0.713 | 0.758 | 0.842 | 15 | 0.00 | 0.00 |
| wild | 1.0 | sefer/sys | 0.742 [0.733; 0.751] | 0.710 | 0.740 | 0.781 | 23 | 0.00 | 0.00 |
| wild | 1.0 | mi/sys | 0.568 [0.562; 0.574] | 0.555 | 0.564 | 0.586 | 13 | 0.00 | 0.00 |
| phase | 0.25 | sefer/sys | 0.527 [0.523; 0.533] | 0.519 | 0.526 | 0.549 | 31 | 0.00 | 0.00 |
| phase | 0.25 | mi/sys | 0.482 [0.479; 0.486] | 0.475 | 0.481 | 0.499 | 21 | 0.00 | 0.00 |
| phase | 1.0 | sefer/sys | 0.499 [0.497; 0.501] | 0.493 | 0.499 | 0.505 | 31 | 0.00 | 0.00 |
| phase | 1.0 | mi/sys | 0.434 [0.432; 0.436] | 0.430 | 0.432 | 0.446 | 19 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-2da8641ce81e734af446dcc385c416a3` ensemble `phase` scale 0.25 sefer/mi: point 1.092662 CI [1.081751, 1.104814] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-019c1c6cbf445b2c61ddd51a23060fa4` seed seed 1 `phase` scale 0.25 sefer/mi: point 1.096449 CI [1.061119, 1.132954] (Student-t 95%, df=5)
- `p322-0e9b6be70f00086d8c0af946da6c8cbd` seed seed 3 `phase` scale 0.25 sefer/mi: point 1.096407 CI [1.056414, 1.137913] (Student-t 95%, df=5)
- `p322-2f211594ba7044df5acc6895b840d60f` seed seed 5 `phase` scale 0.25 sefer/mi: point 1.091092 CI [1.058273, 1.124928] (Student-t 95%, df=5)
- `p322-939a998bab17b0b65971f3083b413678` seed seed 7 `phase` scale 0.25 sefer/mi: point 1.089083 CI [1.059878, 1.119092] (Student-t 95%, df=5)
- `p322-bec83a7d0ef1b5f3a0529fe907cb8113` seed seed 9 `phase` scale 0.25 sefer/mi: point 1.091623 CI [1.055892, 1.128563] (Student-t 95%, df=5)
- `p322-b0a5fd945ff7e2748f7e355a3fd71271` seed seed 11 `phase` scale 0.25 sefer/mi: point 1.08977 CI [1.036996, 1.14523] (Student-t 95%, df=5)
- `p322-30f948f6f2d9d43abb12aff09e446899` seed seed 13 `phase` scale 0.25 sefer/mi: point 1.101445 CI [1.061586, 1.142801] (Student-t 95%, df=5)
- `p322-6256cb9e8f1738ba09d0203b61a4c47d` seed seed 15 `phase` scale 0.25 sefer/mi: point 1.090007 CI [1.06752, 1.112968] (Student-t 95%, df=5)
- `p322-d5e509b34514a8616ce650bfa5555d8d` seed seed 17 `phase` scale 0.25 sefer/mi: point 1.107688 CI [1.09923, 1.11621] (Student-t 95%, df=5)
- `p322-9620480a6d892a4bb219a11ca2eb808d` seed seed 19 `phase` scale 0.25 sefer/mi: point 1.091687 CI [1.043471, 1.14213] (Student-t 95%, df=5)
- `p322-0261442547c74cc2d20fffafc66a9c97` seed seed 21 `phase` scale 0.25 sefer/mi: point 1.074561 CI [1.033476, 1.11728] (Student-t 95%, df=5)
- `p322-ec3f226a5a4d38b0225153f8635014d8` seed seed 23 `phase` scale 0.25 sefer/mi: point 1.093172 CI [1.055668, 1.132008] (Student-t 95%, df=5)
- `p322-59a870e9614f065f2e2aea8eaad4f9f1` seed seed 27 `phase` scale 0.25 sefer/mi: point 1.100557 CI [1.081896, 1.11954] (Student-t 95%, df=5)
- `p322-75d412ed246933a76c436cb51e22fe91` seed seed 29 `phase` scale 0.25 sefer/mi: point 1.09201 CI [1.057079, 1.128095] (Student-t 95%, df=5)
- `p322-367762bd0e7c8d60b7c5326546f28c37` seed seed 31 `phase` scale 0.25 sefer/mi: point 1.126688 CI [1.005641, 1.262305] (Student-t 95%, df=5)
- `p322-8d8f1cc057355aa62e08ef906ad96629` ensemble `phase` scale 1.0 sefer/mi: point 1.150559 CI [1.144788, 1.156483] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-4d7d45213fa8d84900db224abe9c4085` seed seed 1 `phase` scale 1.0 sefer/mi: point 1.143286 CI [1.13575, 1.150871] (Student-t 95%, df=5)
- `p322-2f7bcbd394018321cf1eccdc42a48949` seed seed 3 `phase` scale 1.0 sefer/mi: point 1.152221 CI [1.140045, 1.164527] (Student-t 95%, df=5)
- `p322-21c367af0ce8a848d17ad2264580bda8` seed seed 5 `phase` scale 1.0 sefer/mi: point 1.145381 CI [1.137361, 1.153458] (Student-t 95%, df=5)
- `p322-2204df33655559b793928301efb5847a` seed seed 7 `phase` scale 1.0 sefer/mi: point 1.141157 CI [1.126575, 1.155927] (Student-t 95%, df=5)
- `p322-c26b1e330947354beb4c33b195af91b9` seed seed 9 `phase` scale 1.0 sefer/mi: point 1.140858 CI [1.119929, 1.162178] (Student-t 95%, df=5)
- `p322-4172cbb6fba04ddf697d94e30283c8b0` seed seed 11 `phase` scale 1.0 sefer/mi: point 1.152323 CI [1.131405, 1.173628] (Student-t 95%, df=5)
- `p322-9bb859ef0bce3d5c667f8a3f7915a045` seed seed 13 `phase` scale 1.0 sefer/mi: point 1.152564 CI [1.139191, 1.166093] (Student-t 95%, df=5)
- `p322-d70b8b6689c2d49c437f57f2c4973103` seed seed 15 `phase` scale 1.0 sefer/mi: point 1.157396 CI [1.132078, 1.183281] (Student-t 95%, df=5)
- `p322-b1b905618d78336243e2323570c650b4` seed seed 17 `phase` scale 1.0 sefer/mi: point 1.168192 CI [1.14952, 1.187168] (Student-t 95%, df=5)
- `p322-bbe1793c0399373c10fa50054ea8d285` seed seed 19 `phase` scale 1.0 sefer/mi: point 1.13087 CI [1.097197, 1.165577] (Student-t 95%, df=5)
- `p322-be8cd174387d56b65936274e0f925952` seed seed 21 `phase` scale 1.0 sefer/mi: point 1.149287 CI [1.135571, 1.163168] (Student-t 95%, df=5)
- `p322-abd1cfef665cb6110324ea012663a032` seed seed 23 `phase` scale 1.0 sefer/mi: point 1.15608 CI [1.135131, 1.177416] (Student-t 95%, df=5)
- `p322-70fd1c261ee26fca9cb7af70b58907f4` seed seed 25 `phase` scale 1.0 sefer/mi: point 1.14565 CI [1.129124, 1.162418] (Student-t 95%, df=5)
- `p322-8163cb9f818d61e46bb8227a94c12285` seed seed 27 `phase` scale 1.0 sefer/mi: point 1.149276 CI [1.127491, 1.171481] (Student-t 95%, df=5)
- `p322-3617566768977afa3b002f2e20c9d930` seed seed 29 `phase` scale 1.0 sefer/mi: point 1.158764 CI [1.141041, 1.176763] (Student-t 95%, df=5)
- `p322-b0f13a4085070783643a1af3a92e4fe2` seed seed 31 `phase` scale 1.0 sefer/mi: point 1.166243 CI [1.131472, 1.202083] (Student-t 95%, df=5)
- `p322-ebc948ca500f995e3242c0849720cc6b` ensemble `wild` scale 1.0 sefer/mi: point 1.307622 CI [1.290882, 1.325447] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-a8f4fc622d1bb473bd80d76e226cd34c` seed seed 1 `wild` scale 1.0 sefer/mi: point 1.327176 CI [1.311238, 1.343307] (Student-t 95%, df=5)
- `p322-84de7a43d09ce9d879eb8487036cc372` seed seed 3 `wild` scale 1.0 sefer/mi: point 1.371064 CI [1.352919, 1.389452] (Student-t 95%, df=5)
- `p322-4b7435ab5f26a4b92c247f0031efc78c` seed seed 5 `wild` scale 1.0 sefer/mi: point 1.279016 CI [1.226499, 1.333782] (Student-t 95%, df=5)
- `p322-46686ba31399e092ec9ebfa34abed9c5` seed seed 7 `wild` scale 1.0 sefer/mi: point 1.279408 CI [1.25241, 1.306987] (Student-t 95%, df=5)
- `p322-e1ec9a6da08c5ef26292261cd7a4c75b` seed seed 9 `wild` scale 1.0 sefer/mi: point 1.298433 CI [1.260807, 1.337182] (Student-t 95%, df=5)
- `p322-7a89535a7fa23a4435c4a66a8aea591f` seed seed 11 `wild` scale 1.0 sefer/mi: point 1.330043 CI [1.291272, 1.369979] (Student-t 95%, df=5)
- `p322-0685c60ff85f54c434c929d3692bd4d0` seed seed 13 `wild` scale 1.0 sefer/mi: point 1.283838 CI [1.235456, 1.334115] (Student-t 95%, df=5)
- `p322-d2685f7bf38436339883bd3212426181` seed seed 15 `wild` scale 1.0 sefer/mi: point 1.307653 CI [1.286388, 1.32927] (Student-t 95%, df=5)
- `p322-c800d7d4cfe9e2a1cab92077128f8e17` seed seed 17 `wild` scale 1.0 sefer/mi: point 1.315865 CI [1.28958, 1.342687] (Student-t 95%, df=5)
- `p322-1f1bc42f1bf15e0f05e14a4ad5e4d220` seed seed 19 `wild` scale 1.0 sefer/mi: point 1.305032 CI [1.257664, 1.354183] (Student-t 95%, df=5)
- `p322-3041010c959c99931b400a9e214a5f38` seed seed 21 `wild` scale 1.0 sefer/mi: point 1.312011 CI [1.275052, 1.350041] (Student-t 95%, df=5)
- `p322-883ce4c9d7df28cea748539de5b63687` seed seed 23 `wild` scale 1.0 sefer/mi: point 1.382362 CI [1.314153, 1.454111] (Student-t 95%, df=5)
- `p322-63339ea3c85c267d8a3ba75e766a04d7` seed seed 25 `wild` scale 1.0 sefer/mi: point 1.263372 CI [1.214654, 1.314043] (Student-t 95%, df=5)
- `p322-132fdc7005daefbf984c237a02c23bc6` seed seed 27 `wild` scale 1.0 sefer/mi: point 1.291714 CI [1.260995, 1.323181] (Student-t 95%, df=5)
- `p322-5eaa3d9333d1796654aba5c56ece8331` seed seed 29 `wild` scale 1.0 sefer/mi: point 1.274429 CI [1.198739, 1.354898] (Student-t 95%, df=5)
- `p322-d28b738c3c2e8e8df8d93d98cc953184` seed seed 31 `wild` scale 1.0 sefer/mi: point 1.30662 CI [1.27374, 1.340348] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
