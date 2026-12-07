# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: Intel (cpu `Intel(R) Xeon(R) 6975P-C (4 logical cores)`), OS `Linux 7.0.0-1018-aws x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `5c5d6fc41100dc4ecef81cac1cb7a9dfbb58a7ce787ae84989037540d8d56759` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| regrow | 0.25 | 1.106 [1.094; 1.118] | 1.079 | 1.111 | 1.136 | 31 | 1.00 | 1.00 | LOSS |
| regrow | 1.0 | 1.099 [1.092; 1.105] | 1.078 | 1.099 | 1.112 | 19 | 1.00 | 1.00 | LOSS |
| grow64 | 0.25 | 1.308 [1.296; 1.320] | 1.261 | 1.310 | 1.329 | 3 | 1.00 | 1.00 | LOSS |
| grow64 | 1.0 | 1.278 [1.263; 1.292] | 1.218 | 1.278 | 1.315 | 21 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `grow64` scale 0.25 seed 1: exp(L_s) = 1.324 [1.302; 1.347] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 3: exp(L_s) = 1.329 [1.228; 1.438] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 5: exp(L_s) = 1.304 [1.270; 1.339] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 7: exp(L_s) = 1.321 [1.280; 1.363] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 9: exp(L_s) = 1.308 [1.253; 1.366] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 11: exp(L_s) = 1.305 [1.270; 1.341] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 13: exp(L_s) = 1.261 [1.218; 1.305] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 15: exp(L_s) = 1.305 [1.275; 1.337] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 17: exp(L_s) = 1.324 [1.289; 1.361] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 19: exp(L_s) = 1.307 [1.255; 1.362] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 21: exp(L_s) = 1.312 [1.252; 1.375] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 23: exp(L_s) = 1.286 [1.246; 1.326] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 25: exp(L_s) = 1.294 [1.235; 1.356] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 27: exp(L_s) = 1.325 [1.270; 1.382] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 29: exp(L_s) = 1.317 [1.291; 1.343] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 31: exp(L_s) = 1.312 [1.277; 1.349] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 1: exp(L_s) = 1.280 [1.249; 1.310] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 3: exp(L_s) = 1.218 [1.099; 1.349] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 5: exp(L_s) = 1.304 [1.189; 1.430] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 7: exp(L_s) = 1.268 [1.232; 1.305] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 9: exp(L_s) = 1.271 [1.250; 1.293] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 11: exp(L_s) = 1.280 [1.246; 1.315] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 13: exp(L_s) = 1.286 [1.267; 1.305] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 15: exp(L_s) = 1.290 [1.262; 1.320] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 17: exp(L_s) = 1.277 [1.254; 1.301] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 19: exp(L_s) = 1.265 [1.249; 1.283] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 21: exp(L_s) = 1.315 [1.216; 1.423] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 23: exp(L_s) = 1.273 [1.238; 1.309] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 25: exp(L_s) = 1.273 [1.241; 1.305] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 27: exp(L_s) = 1.274 [1.260; 1.289] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 29: exp(L_s) = 1.292 [1.271; 1.313] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 31: exp(L_s) = 1.284 [1.257; 1.312] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 1: exp(L_s) = 1.118 [1.103; 1.133] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 3: exp(L_s) = 1.085 [1.003; 1.173] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 5: exp(L_s) = 1.079 [1.004; 1.160] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 7: exp(L_s) = 1.104 [1.058; 1.152] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 9: exp(L_s) = 1.128 [1.121; 1.136] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 11: exp(L_s) = 1.112 [1.095; 1.130] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 13: exp(L_s) = 1.116 [1.094; 1.139] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 15: exp(L_s) = 1.085 [1.033; 1.139] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 17: exp(L_s) = 1.121 [1.100; 1.143] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 19: exp(L_s) = 1.084 [1.027; 1.143] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 21: exp(L_s) = 1.092 [1.053; 1.133] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 23: exp(L_s) = 1.110 [1.091; 1.128] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 25: exp(L_s) = 1.123 [1.102; 1.143] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 27: exp(L_s) = 1.082 [1.028; 1.139] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 29: exp(L_s) = 1.126 [1.090; 1.164] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 31: exp(L_s) = 1.136 [1.081; 1.194] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 1: exp(L_s) = 1.099 [1.091; 1.108] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 3: exp(L_s) = 1.098 [1.083; 1.114] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 5: exp(L_s) = 1.109 [1.094; 1.124] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 7: exp(L_s) = 1.078 [1.050; 1.106] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 9: exp(L_s) = 1.098 [1.059; 1.138] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 11: exp(L_s) = 1.110 [1.093; 1.127] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 13: exp(L_s) = 1.101 [1.077; 1.125] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 15: exp(L_s) = 1.094 [1.073; 1.115] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 17: exp(L_s) = 1.104 [1.093; 1.115] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 19: exp(L_s) = 1.112 [1.080; 1.144] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 21: exp(L_s) = 1.102 [1.086; 1.118] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 23: exp(L_s) = 1.109 [1.073; 1.145] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 25: exp(L_s) = 1.089 [1.075; 1.103] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 27: exp(L_s) = 1.093 [1.074; 1.112] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 29: exp(L_s) = 1.091 [1.038; 1.147] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 31: exp(L_s) = 1.094 [1.076; 1.112] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| regrow | 0.25 | sefer/sys | 0.479 [0.475; 0.483] | 0.468 | 0.478 | 0.494 | 9 | 0.00 | 0.00 |
| regrow | 0.25 | mi/sys | 0.433 [0.429; 0.438] | 0.423 | 0.433 | 0.444 | 5 | 0.00 | 0.00 |
| regrow | 1.0 | sefer/sys | 0.459 [0.457; 0.461] | 0.454 | 0.459 | 0.465 | 9 | 0.00 | 0.00 |
| regrow | 1.0 | mi/sys | 0.418 [0.415; 0.420] | 0.412 | 0.417 | 0.425 | 25 | 0.00 | 0.00 |
| grow64 | 0.25 | sefer/sys | 0.635 [0.631; 0.639] | 0.629 | 0.633 | 0.648 | 3 | 0.00 | 0.00 |
| grow64 | 0.25 | mi/sys | 0.485 [0.481; 0.490] | 0.476 | 0.485 | 0.507 | 13 | 0.00 | 0.00 |
| grow64 | 1.0 | sefer/sys | 0.621 [0.618; 0.626] | 0.615 | 0.619 | 0.634 | 21 | 0.00 | 0.00 |
| grow64 | 1.0 | mi/sys | 0.486 [0.483; 0.491] | 0.478 | 0.486 | 0.507 | 3 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-bb6daa830519877e51c60ba9836f7536` ensemble `grow64` scale 0.25 sefer/mi: point 1.308245 CI [1.295821, 1.320226] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-2ee564bc4c0619ae6193645ac8c3773e` seed seed 1 `grow64` scale 0.25 sefer/mi: point 1.323964 CI [1.301705, 1.346602] (Student-t 95%, df=5)
- `p322-e640f7af524de84f959eae5a70501f6a` seed seed 3 `grow64` scale 0.25 sefer/mi: point 1.328699 CI [1.227845, 1.437839] (Student-t 95%, df=5)
- `p322-83d6780e7ee007f2df33e4135e7c80ee` seed seed 5 `grow64` scale 0.25 sefer/mi: point 1.303789 CI [1.26957, 1.33893] (Student-t 95%, df=5)
- `p322-d4072e64105577927a102a5df75f3f03` seed seed 7 `grow64` scale 0.25 sefer/mi: point 1.321254 CI [1.280419, 1.363392] (Student-t 95%, df=5)
- `p322-34de08967bbd1e2810b29f3c72528a3e` seed seed 9 `grow64` scale 0.25 sefer/mi: point 1.307984 CI [1.252652, 1.365761] (Student-t 95%, df=5)
- `p322-5387984973d7c4e4040817bc52c96a53` seed seed 11 `grow64` scale 0.25 sefer/mi: point 1.304925 CI [1.269587, 1.341247] (Student-t 95%, df=5)
- `p322-67ddf99a5283f8229a8f3a685e06b246` seed seed 13 `grow64` scale 0.25 sefer/mi: point 1.260651 CI [1.2176, 1.305223] (Student-t 95%, df=5)
- `p322-c6527343522d35259e64b219518501fd` seed seed 15 `grow64` scale 0.25 sefer/mi: point 1.305441 CI [1.274931, 1.336682] (Student-t 95%, df=5)
- `p322-a0f8084e581617ede51dbeafcf7915c8` seed seed 17 `grow64` scale 0.25 sefer/mi: point 1.324401 CI [1.289158, 1.360607] (Student-t 95%, df=5)
- `p322-61ee6b94fc34940c16069cdf2dba6e3d` seed seed 19 `grow64` scale 0.25 sefer/mi: point 1.307494 CI [1.254873, 1.362322] (Student-t 95%, df=5)
- `p322-48c4e66a42c04c812cf1dd2062f3ed90` seed seed 21 `grow64` scale 0.25 sefer/mi: point 1.312126 CI [1.25186, 1.375294] (Student-t 95%, df=5)
- `p322-2b91128936ffa430635f5a3d71827148` seed seed 23 `grow64` scale 0.25 sefer/mi: point 1.285571 CI [1.245982, 1.326417] (Student-t 95%, df=5)
- `p322-7ef17859aa82c270d4e044a353e03612` seed seed 25 `grow64` scale 0.25 sefer/mi: point 1.293769 CI [1.234526, 1.355855] (Student-t 95%, df=5)
- `p322-3543c5f1136ade1f41323695722c3898` seed seed 27 `grow64` scale 0.25 sefer/mi: point 1.324669 CI [1.270125, 1.381555] (Student-t 95%, df=5)
- `p322-2c0f60a0acece9329701bc76d994e21a` seed seed 29 `grow64` scale 0.25 sefer/mi: point 1.316557 CI [1.290574, 1.343063] (Student-t 95%, df=5)
- `p322-8dd2252f4d033815f496137a7fab0d08` seed seed 31 `grow64` scale 0.25 sefer/mi: point 1.312363 CI [1.276721, 1.348999] (Student-t 95%, df=5)
- `p322-490f3c0957d8ae136f5e377e0dcb493f` ensemble `grow64` scale 1.0 sefer/mi: point 1.278072 CI [1.263312, 1.291927] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-b14f6216a9e9b1fccdfa917d4bcb1efb` seed seed 1 `grow64` scale 1.0 sefer/mi: point 1.279561 CI [1.249445, 1.310403] (Student-t 95%, df=5)
- `p322-2989e0fe3ea479fb0f777f0c4d29358d` seed seed 3 `grow64` scale 1.0 sefer/mi: point 1.217723 CI [1.099362, 1.348826] (Student-t 95%, df=5)
- `p322-2ff2b1a3107c2c23c60951932208f9e2` seed seed 5 `grow64` scale 1.0 sefer/mi: point 1.303869 CI [1.189194, 1.429602] (Student-t 95%, df=5)
- `p322-babafb9b6c1027286dd0ebabe4e3c0f0` seed seed 7 `grow64` scale 1.0 sefer/mi: point 1.268328 CI [1.232266, 1.305445] (Student-t 95%, df=5)
- `p322-72e6ac1e36a144c2f5830b8003d24c04` seed seed 9 `grow64` scale 1.0 sefer/mi: point 1.27145 CI [1.250089, 1.293176] (Student-t 95%, df=5)
- `p322-4cd134c19abc83f4586e78b3a79dcca5` seed seed 11 `grow64` scale 1.0 sefer/mi: point 1.280228 CI [1.246263, 1.31512] (Student-t 95%, df=5)
- `p322-d5882e1f84a1f95f9613c128b6041aae` seed seed 13 `grow64` scale 1.0 sefer/mi: point 1.28567 CI [1.266757, 1.304866] (Student-t 95%, df=5)
- `p322-38f55d06d968cb27c2410deec67b8453` seed seed 15 `grow64` scale 1.0 sefer/mi: point 1.290398 CI [1.261655, 1.319796] (Student-t 95%, df=5)
- `p322-01db47c2c4faa5c392803691e631fb36` seed seed 17 `grow64` scale 1.0 sefer/mi: point 1.277245 CI [1.253545, 1.301393] (Student-t 95%, df=5)
- `p322-41e333a456b26213014779784e02defd` seed seed 19 `grow64` scale 1.0 sefer/mi: point 1.265484 CI [1.248516, 1.282681] (Student-t 95%, df=5)
- `p322-08096d0b5a0ab1fb44a13aad5fb1bdfa` seed seed 21 `grow64` scale 1.0 sefer/mi: point 1.315063 CI [1.215608, 1.422654] (Student-t 95%, df=5)
- `p322-0147891ccb1d1f2d09a051e3f3ceb21e` seed seed 23 `grow64` scale 1.0 sefer/mi: point 1.273066 CI [1.23845, 1.308648] (Student-t 95%, df=5)
- `p322-0c42da060957a1644209c7dafde58868` seed seed 25 `grow64` scale 1.0 sefer/mi: point 1.272892 CI [1.241286, 1.305302] (Student-t 95%, df=5)
- `p322-49129b861ef98a8ac6a113188a0a3c7f` seed seed 27 `grow64` scale 1.0 sefer/mi: point 1.274389 CI [1.259794, 1.289154] (Student-t 95%, df=5)
- `p322-56b5f4cd0fa59bdf08be487b857af5ac` seed seed 29 `grow64` scale 1.0 sefer/mi: point 1.292098 CI [1.271368, 1.313167] (Student-t 95%, df=5)
- `p322-7101a1173ff381d83b15d3743ff34a7c` seed seed 31 `grow64` scale 1.0 sefer/mi: point 1.284263 CI [1.257014, 1.312103] (Student-t 95%, df=5)
- `p322-f420fda4abcfec319b578a7cef007537` ensemble `regrow` scale 0.25 sefer/mi: point 1.106168 CI [1.093725, 1.117773] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-1987d99a8df27b35d4a3115459cb4f20` seed seed 1 `regrow` scale 0.25 sefer/mi: point 1.117858 CI [1.103108, 1.132806] (Student-t 95%, df=5)
- `p322-a33024c4b724155b2716ae0a76618b69` seed seed 3 `regrow` scale 0.25 sefer/mi: point 1.084684 CI [1.003369, 1.172589] (Student-t 95%, df=5)
- `p322-880fad68adb231cebd1376bb662e7f9c` seed seed 5 `regrow` scale 0.25 sefer/mi: point 1.079015 CI [1.004064, 1.159561] (Student-t 95%, df=5)
- `p322-773144365fa68313735f061cfaad962e` seed seed 7 `regrow` scale 0.25 sefer/mi: point 1.104217 CI [1.058133, 1.152308] (Student-t 95%, df=5)
- `p322-9b8b7318d7447bd19551da065c4bd425` seed seed 9 `regrow` scale 0.25 sefer/mi: point 1.128249 CI [1.12093, 1.135617] (Student-t 95%, df=5)
- `p322-ce2489ffc01995a21f880c2e8cabe4d0` seed seed 11 `regrow` scale 0.25 sefer/mi: point 1.11232 CI [1.094692, 1.130231] (Student-t 95%, df=5)
- `p322-4968338c95f6bf9966272f976a1dea64` seed seed 13 `regrow` scale 0.25 sefer/mi: point 1.11609 CI [1.093575, 1.139068] (Student-t 95%, df=5)
- `p322-b4be8c0100a51db6b6f04d8911d2e90b` seed seed 15 `regrow` scale 0.25 sefer/mi: point 1.084778 CI [1.032967, 1.139188] (Student-t 95%, df=5)
- `p322-ba50ea895594e49ec0dcb1a33b1caa4d` seed seed 17 `regrow` scale 0.25 sefer/mi: point 1.12127 CI [1.10019, 1.142753] (Student-t 95%, df=5)
- `p322-a0c2f10114f073362cb45545075c38f7` seed seed 19 `regrow` scale 0.25 sefer/mi: point 1.083642 CI [1.02747, 1.142884] (Student-t 95%, df=5)
- `p322-9aa1aa7350d9cb720add3d82d7d69628` seed seed 21 `regrow` scale 0.25 sefer/mi: point 1.092491 CI [1.053319, 1.13312] (Student-t 95%, df=5)
- `p322-f4ca3f33c785d1099ddf3ff320edb3c4` seed seed 23 `regrow` scale 0.25 sefer/mi: point 1.10966 CI [1.091289, 1.128341] (Student-t 95%, df=5)
- `p322-6c4b8d1ecdbc23df247ba4d8749b96db` seed seed 25 `regrow` scale 0.25 sefer/mi: point 1.12254 CI [1.102311, 1.143141] (Student-t 95%, df=5)
- `p322-1676e61f12beb7852f5104a7ab5ce2c3` seed seed 27 `regrow` scale 0.25 sefer/mi: point 1.081775 CI [1.027728, 1.138663] (Student-t 95%, df=5)
- `p322-5824ad55943a7f63c9afde8a42530f89` seed seed 29 `regrow` scale 0.25 sefer/mi: point 1.12647 CI [1.090192, 1.163955] (Student-t 95%, df=5)
- `p322-5e8360fdde5037b232c7fcb67981a283` seed seed 31 `regrow` scale 0.25 sefer/mi: point 1.136126 CI [1.081342, 1.193687] (Student-t 95%, df=5)
- `p322-89c58f0949fb40fd6ddee561171ff8de` ensemble `regrow` scale 1.0 sefer/mi: point 1.098659 CI [1.092366, 1.104781] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-b8fa868d022a60f5fd64dc655d1ee98f` seed seed 1 `regrow` scale 1.0 sefer/mi: point 1.099035 CI [1.090518, 1.107618] (Student-t 95%, df=5)
- `p322-9479c5d67db9c984e0f9b3b30ed5c440` seed seed 3 `regrow` scale 1.0 sefer/mi: point 1.098378 CI [1.083421, 1.113542] (Student-t 95%, df=5)
- `p322-43620e85156d537b09546d857fa5b662` seed seed 5 `regrow` scale 1.0 sefer/mi: point 1.108691 CI [1.094042, 1.123537] (Student-t 95%, df=5)
- `p322-2f2494b4abf55b6170166cdabc1f646f` seed seed 7 `regrow` scale 1.0 sefer/mi: point 1.077618 CI [1.04962, 1.106363] (Student-t 95%, df=5)
- `p322-6bf35a8bb4472ebcd03945d6098a08ab` seed seed 9 `regrow` scale 1.0 sefer/mi: point 1.097712 CI [1.058762, 1.138095] (Student-t 95%, df=5)
- `p322-16a8fd75302532d53790a4a8d02a5d4a` seed seed 11 `regrow` scale 1.0 sefer/mi: point 1.109719 CI [1.093038, 1.126654] (Student-t 95%, df=5)
- `p322-35fe26ea59b1924eba5a38a0deae5acd` seed seed 13 `regrow` scale 1.0 sefer/mi: point 1.100825 CI [1.076976, 1.125202] (Student-t 95%, df=5)
- `p322-37add580d9e64bf671b764cb4d5b0dc2` seed seed 15 `regrow` scale 1.0 sefer/mi: point 1.093647 CI [1.072795, 1.114903] (Student-t 95%, df=5)
- `p322-1d8fbe71a421cc8e4732b60455d9c51e` seed seed 17 `regrow` scale 1.0 sefer/mi: point 1.10389 CI [1.09253, 1.115368] (Student-t 95%, df=5)
- `p322-523bdaab71cbc38362328ef4a8b32ed8` seed seed 19 `regrow` scale 1.0 sefer/mi: point 1.111593 CI [1.080016, 1.144095] (Student-t 95%, df=5)
- `p322-b5f0880e2a6d958c0dde7b37a33d0eb8` seed seed 21 `regrow` scale 1.0 sefer/mi: point 1.101844 CI [1.085524, 1.11841] (Student-t 95%, df=5)
- `p322-3c3ce87852695a59980c3d48092bded8` seed seed 23 `regrow` scale 1.0 sefer/mi: point 1.108649 CI [1.07305, 1.145429] (Student-t 95%, df=5)
- `p322-677b90d5a13d3e853aa50e101b9f2efd` seed seed 25 `regrow` scale 1.0 sefer/mi: point 1.089314 CI [1.075366, 1.103444] (Student-t 95%, df=5)
- `p322-e2ef908a7d46fcc7582e0cf870b4408a` seed seed 27 `regrow` scale 1.0 sefer/mi: point 1.092892 CI [1.073996, 1.11212] (Student-t 95%, df=5)
- `p322-e62fa8f8349a465facc60d5ab9d1e4e8` seed seed 29 `regrow` scale 1.0 sefer/mi: point 1.091442 CI [1.038395, 1.147198] (Student-t 95%, df=5)
- `p322-85e500319e6c6d7fae1b76b818f5c52c` seed seed 31 `regrow` scale 1.0 sefer/mi: point 1.093844 CI [1.07633, 1.111643] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
