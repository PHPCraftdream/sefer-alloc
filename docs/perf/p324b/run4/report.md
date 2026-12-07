# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: Intel (cpu `Intel(R) Xeon(R) 6975P-C (4 logical cores)`), OS `Linux 7.0.0-1018-aws x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `675bdac3578107609060628c87aaf8ca188f91df36553218eff87cfc6f4fb324` (ONE hash for all 1728 launches).
Plan: N = 1728 = 3 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| growmix | 0.25 | 1.134 [1.126; 1.142] | 1.117 | 1.134 | 1.164 | 23 | 1.00 | 1.00 | LOSS |
| growmix | 1.0 | 1.138 [1.131; 1.145] | 1.116 | 1.137 | 1.165 | 25 | 1.00 | 1.00 | LOSS |
| grow64 | 0.25 | 1.310 [1.296; 1.322] | 1.255 | 1.313 | 1.329 | 17 | 1.00 | 1.00 | LOSS |
| grow64 | 1.0 | 1.283 [1.275; 1.290] | 1.247 | 1.283 | 1.299 | 5 | 1.00 | 1.00 | LOSS |
| regrow | 0.25 | 1.069 [1.057; 1.080] | 1.036 | 1.071 | 1.103 | 17 | 1.00 | 1.00 | LOSS |
| regrow | 1.0 | 1.073 [1.068; 1.079] | 1.053 | 1.073 | 1.089 | 5 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `grow64` scale 0.25 seed 1: exp(L_s) = 1.313 [1.287; 1.340] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 3: exp(L_s) = 1.313 [1.203; 1.434] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 5: exp(L_s) = 1.301 [1.263; 1.341] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 7: exp(L_s) = 1.255 [1.125; 1.401] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 9: exp(L_s) = 1.312 [1.288; 1.336] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 11: exp(L_s) = 1.327 [1.299; 1.354] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 13: exp(L_s) = 1.322 [1.315; 1.329] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 15: exp(L_s) = 1.310 [1.262; 1.361] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 17: exp(L_s) = 1.329 [1.283; 1.377] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 19: exp(L_s) = 1.307 [1.253; 1.364] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 21: exp(L_s) = 1.307 [1.259; 1.356] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 23: exp(L_s) = 1.317 [1.299; 1.336] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 25: exp(L_s) = 1.314 [1.270; 1.359] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 27: exp(L_s) = 1.290 [1.241; 1.341] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 29: exp(L_s) = 1.329 [1.310; 1.348] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 31: exp(L_s) = 1.315 [1.301; 1.330] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 1: exp(L_s) = 1.297 [1.246; 1.349] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 3: exp(L_s) = 1.293 [1.281; 1.306] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 5: exp(L_s) = 1.299 [1.274; 1.324] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 7: exp(L_s) = 1.278 [1.264; 1.291] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 9: exp(L_s) = 1.282 [1.257; 1.307] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 11: exp(L_s) = 1.283 [1.249; 1.317] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 13: exp(L_s) = 1.268 [1.242; 1.294] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 15: exp(L_s) = 1.290 [1.266; 1.313] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 17: exp(L_s) = 1.294 [1.283; 1.305] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 19: exp(L_s) = 1.280 [1.259; 1.301] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 21: exp(L_s) = 1.282 [1.267; 1.297] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 23: exp(L_s) = 1.283 [1.269; 1.297] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 25: exp(L_s) = 1.287 [1.271; 1.304] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 27: exp(L_s) = 1.289 [1.271; 1.308] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 29: exp(L_s) = 1.282 [1.261; 1.303] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 31: exp(L_s) = 1.247 [1.194; 1.302] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 1: exp(L_s) = 1.123 [1.104; 1.143] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 3: exp(L_s) = 1.123 [1.099; 1.148] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 5: exp(L_s) = 1.123 [1.105; 1.140] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 7: exp(L_s) = 1.132 [1.101; 1.165] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 9: exp(L_s) = 1.140 [1.120; 1.161] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 11: exp(L_s) = 1.125 [1.095; 1.155] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 13: exp(L_s) = 1.117 [1.070; 1.166] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 15: exp(L_s) = 1.138 [1.090; 1.188] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 17: exp(L_s) = 1.135 [1.087; 1.184] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 19: exp(L_s) = 1.119 [1.069; 1.172] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 21: exp(L_s) = 1.128 [1.103; 1.154] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 23: exp(L_s) = 1.164 [1.120; 1.210] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 25: exp(L_s) = 1.143 [1.120; 1.167] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 27: exp(L_s) = 1.137 [1.120; 1.154] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 29: exp(L_s) = 1.141 [1.110; 1.173] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 31: exp(L_s) = 1.155 [1.143; 1.167] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 1: exp(L_s) = 1.116 [1.080; 1.155] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 3: exp(L_s) = 1.141 [1.125; 1.157] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 5: exp(L_s) = 1.150 [1.127; 1.173] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 7: exp(L_s) = 1.140 [1.127; 1.152] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 9: exp(L_s) = 1.132 [1.114; 1.150] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 11: exp(L_s) = 1.138 [1.133; 1.143] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 13: exp(L_s) = 1.161 [1.125; 1.198] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 15: exp(L_s) = 1.136 [1.123; 1.149] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 17: exp(L_s) = 1.137 [1.124; 1.151] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 19: exp(L_s) = 1.127 [1.116; 1.138] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 21: exp(L_s) = 1.137 [1.099; 1.175] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 23: exp(L_s) = 1.118 [1.100; 1.136] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 25: exp(L_s) = 1.165 [1.104; 1.228] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 27: exp(L_s) = 1.134 [1.118; 1.150] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 29: exp(L_s) = 1.129 [1.117; 1.141] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 31: exp(L_s) = 1.143 [1.127; 1.159] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 3: exp(L_s) = 1.071 [1.057; 1.086] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 7: exp(L_s) = 1.076 [1.034; 1.119] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 9: exp(L_s) = 1.071 [1.027; 1.117] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 11: exp(L_s) = 1.064 [1.002; 1.130] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 13: exp(L_s) = 1.051 [1.017; 1.087] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 15: exp(L_s) = 1.085 [1.059; 1.112] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 17: exp(L_s) = 1.103 [1.066; 1.140] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 19: exp(L_s) = 1.077 [1.049; 1.105] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 21: exp(L_s) = 1.070 [1.033; 1.108] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 23: exp(L_s) = 1.088 [1.035; 1.143] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 25: exp(L_s) = 1.078 [1.008; 1.152] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 27: exp(L_s) = 1.079 [1.043; 1.116] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 31: exp(L_s) = 1.059 [1.040; 1.077] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 1: exp(L_s) = 1.084 [1.071; 1.096] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 3: exp(L_s) = 1.070 [1.041; 1.101] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 5: exp(L_s) = 1.089 [1.071; 1.108] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 7: exp(L_s) = 1.079 [1.064; 1.095] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 9: exp(L_s) = 1.065 [1.039; 1.092] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 11: exp(L_s) = 1.064 [1.061; 1.068] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 13: exp(L_s) = 1.073 [1.053; 1.093] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 15: exp(L_s) = 1.088 [1.061; 1.116] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 17: exp(L_s) = 1.066 [1.055; 1.077] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 19: exp(L_s) = 1.071 [1.055; 1.086] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 21: exp(L_s) = 1.077 [1.068; 1.086] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 23: exp(L_s) = 1.074 [1.037; 1.112] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 25: exp(L_s) = 1.078 [1.055; 1.101] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 27: exp(L_s) = 1.076 [1.062; 1.090] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 29: exp(L_s) = 1.053 [1.034; 1.072] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 31: exp(L_s) = 1.069 [1.056; 1.083] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| growmix | 0.25 | sefer/sys | 0.522 [0.519; 0.525] | 0.513 | 0.522 | 0.528 | 25 | 0.00 | 0.00 |
| growmix | 0.25 | mi/sys | 0.460 [0.457; 0.464] | 0.452 | 0.461 | 0.469 | 13 | 0.00 | 0.00 |
| growmix | 1.0 | sefer/sys | 0.472 [0.469; 0.476] | 0.466 | 0.473 | 0.481 | 13 | 0.00 | 0.00 |
| growmix | 1.0 | mi/sys | 0.415 [0.413; 0.418] | 0.408 | 0.414 | 0.425 | 1 | 0.00 | 0.00 |
| grow64 | 0.25 | sefer/sys | 0.646 [0.643; 0.650] | 0.637 | 0.646 | 0.665 | 3 | 0.00 | 0.00 |
| grow64 | 0.25 | mi/sys | 0.493 [0.489; 0.499] | 0.487 | 0.491 | 0.510 | 7 | 0.00 | 0.00 |
| grow64 | 1.0 | sefer/sys | 0.623 [0.620; 0.626] | 0.615 | 0.624 | 0.630 | 11 | 0.00 | 0.00 |
| grow64 | 1.0 | mi/sys | 0.486 [0.483; 0.490] | 0.478 | 0.486 | 0.503 | 31 | 0.00 | 0.00 |
| regrow | 0.25 | sefer/sys | 0.480 [0.474; 0.485] | 0.469 | 0.475 | 0.497 | 1 | 0.00 | 0.00 |
| regrow | 0.25 | mi/sys | 0.449 [0.443; 0.456] | 0.434 | 0.446 | 0.477 | 1 | 0.00 | 0.00 |
| regrow | 1.0 | sefer/sys | 0.458 [0.456; 0.460] | 0.452 | 0.458 | 0.463 | 11 | 0.00 | 0.00 |
| regrow | 1.0 | mi/sys | 0.427 [0.424; 0.429] | 0.420 | 0.427 | 0.435 | 11 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-bb6daa830519877e51c60ba9836f7536` ensemble `grow64` scale 0.25 sefer/mi: point 1.309994 CI [1.29575, 1.321644] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-2ee564bc4c0619ae6193645ac8c3773e` seed seed 1 `grow64` scale 0.25 sefer/mi: point 1.313138 CI [1.287211, 1.339586] (Student-t 95%, df=5)
- `p322-e640f7af524de84f959eae5a70501f6a` seed seed 3 `grow64` scale 0.25 sefer/mi: point 1.313478 CI [1.202913, 1.434205] (Student-t 95%, df=5)
- `p322-83d6780e7ee007f2df33e4135e7c80ee` seed seed 5 `grow64` scale 0.25 sefer/mi: point 1.301307 CI [1.262969, 1.340809] (Student-t 95%, df=5)
- `p322-d4072e64105577927a102a5df75f3f03` seed seed 7 `grow64` scale 0.25 sefer/mi: point 1.255257 CI [1.124887, 1.400736] (Student-t 95%, df=5)
- `p322-34de08967bbd1e2810b29f3c72528a3e` seed seed 9 `grow64` scale 0.25 sefer/mi: point 1.31168 CI [1.287902, 1.335898] (Student-t 95%, df=5)
- `p322-5387984973d7c4e4040817bc52c96a53` seed seed 11 `grow64` scale 0.25 sefer/mi: point 1.326576 CI [1.299457, 1.354261] (Student-t 95%, df=5)
- `p322-67ddf99a5283f8229a8f3a685e06b246` seed seed 13 `grow64` scale 0.25 sefer/mi: point 1.321918 CI [1.315154, 1.328716] (Student-t 95%, df=5)
- `p322-c6527343522d35259e64b219518501fd` seed seed 15 `grow64` scale 0.25 sefer/mi: point 1.310386 CI [1.261706, 1.360945] (Student-t 95%, df=5)
- `p322-a0f8084e581617ede51dbeafcf7915c8` seed seed 17 `grow64` scale 0.25 sefer/mi: point 1.328888 CI [1.282543, 1.376908] (Student-t 95%, df=5)
- `p322-61ee6b94fc34940c16069cdf2dba6e3d` seed seed 19 `grow64` scale 0.25 sefer/mi: point 1.307454 CI [1.253179, 1.364079] (Student-t 95%, df=5)
- `p322-48c4e66a42c04c812cf1dd2062f3ed90` seed seed 21 `grow64` scale 0.25 sefer/mi: point 1.306714 CI [1.259398, 1.355808] (Student-t 95%, df=5)
- `p322-2b91128936ffa430635f5a3d71827148` seed seed 23 `grow64` scale 0.25 sefer/mi: point 1.3173 CI [1.298593, 1.336275] (Student-t 95%, df=5)
- `p322-7ef17859aa82c270d4e044a353e03612` seed seed 25 `grow64` scale 0.25 sefer/mi: point 1.3141 CI [1.270251, 1.359463] (Student-t 95%, df=5)
- `p322-3543c5f1136ade1f41323695722c3898` seed seed 27 `grow64` scale 0.25 sefer/mi: point 1.289714 CI [1.240687, 1.340678] (Student-t 95%, df=5)
- `p322-2c0f60a0acece9329701bc76d994e21a` seed seed 29 `grow64` scale 0.25 sefer/mi: point 1.328584 CI [1.309552, 1.347894] (Student-t 95%, df=5)
- `p322-8dd2252f4d033815f496137a7fab0d08` seed seed 31 `grow64` scale 0.25 sefer/mi: point 1.315244 CI [1.301018, 1.329626] (Student-t 95%, df=5)
- `p322-490f3c0957d8ae136f5e377e0dcb493f` ensemble `grow64` scale 1.0 sefer/mi: point 1.283192 CI [1.274804, 1.2904] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-b14f6216a9e9b1fccdfa917d4bcb1efb` seed seed 1 `grow64` scale 1.0 sefer/mi: point 1.296507 CI [1.245626, 1.349467] (Student-t 95%, df=5)
- `p322-2989e0fe3ea479fb0f777f0c4d29358d` seed seed 3 `grow64` scale 1.0 sefer/mi: point 1.293451 CI [1.281475, 1.305539] (Student-t 95%, df=5)
- `p322-2ff2b1a3107c2c23c60951932208f9e2` seed seed 5 `grow64` scale 1.0 sefer/mi: point 1.298786 CI [1.273602, 1.324467] (Student-t 95%, df=5)
- `p322-babafb9b6c1027286dd0ebabe4e3c0f0` seed seed 7 `grow64` scale 1.0 sefer/mi: point 1.277671 CI [1.264004, 1.291484] (Student-t 95%, df=5)
- `p322-72e6ac1e36a144c2f5830b8003d24c04` seed seed 9 `grow64` scale 1.0 sefer/mi: point 1.28184 CI [1.257305, 1.306855] (Student-t 95%, df=5)
- `p322-4cd134c19abc83f4586e78b3a79dcca5` seed seed 11 `grow64` scale 1.0 sefer/mi: point 1.282585 CI [1.24916, 1.316903] (Student-t 95%, df=5)
- `p322-d5882e1f84a1f95f9613c128b6041aae` seed seed 13 `grow64` scale 1.0 sefer/mi: point 1.267914 CI [1.242336, 1.294018] (Student-t 95%, df=5)
- `p322-38f55d06d968cb27c2410deec67b8453` seed seed 15 `grow64` scale 1.0 sefer/mi: point 1.289579 CI [1.2664, 1.313181] (Student-t 95%, df=5)
- `p322-01db47c2c4faa5c392803691e631fb36` seed seed 17 `grow64` scale 1.0 sefer/mi: point 1.29416 CI [1.283175, 1.30524] (Student-t 95%, df=5)
- `p322-41e333a456b26213014779784e02defd` seed seed 19 `grow64` scale 1.0 sefer/mi: point 1.28015 CI [1.259196, 1.301454] (Student-t 95%, df=5)
- `p322-08096d0b5a0ab1fb44a13aad5fb1bdfa` seed seed 21 `grow64` scale 1.0 sefer/mi: point 1.281518 CI [1.266701, 1.296508] (Student-t 95%, df=5)
- `p322-0147891ccb1d1f2d09a051e3f3ceb21e` seed seed 23 `grow64` scale 1.0 sefer/mi: point 1.283127 CI [1.268933, 1.29748] (Student-t 95%, df=5)
- `p322-0c42da060957a1644209c7dafde58868` seed seed 25 `grow64` scale 1.0 sefer/mi: point 1.286972 CI [1.27054, 1.303618] (Student-t 95%, df=5)
- `p322-49129b861ef98a8ac6a113188a0a3c7f` seed seed 27 `grow64` scale 1.0 sefer/mi: point 1.289461 CI [1.27141, 1.307767] (Student-t 95%, df=5)
- `p322-56b5f4cd0fa59bdf08be487b857af5ac` seed seed 29 `grow64` scale 1.0 sefer/mi: point 1.281647 CI [1.260985, 1.302648] (Student-t 95%, df=5)
- `p322-7101a1173ff381d83b15d3743ff34a7c` seed seed 31 `grow64` scale 1.0 sefer/mi: point 1.24663 CI [1.19354, 1.302081] (Student-t 95%, df=5)
- `p322-5f56984a3ad05d86486e25b785cdd854` ensemble `growmix` scale 0.25 sefer/mi: point 1.13393 CI [1.125799, 1.142369] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-21e9b41dc0a64a94627d172ccb9985a2` seed seed 1 `growmix` scale 0.25 sefer/mi: point 1.123365 CI [1.103903, 1.14317] (Student-t 95%, df=5)
- `p322-073f42c8396d836ce182a6e932e1a4b8` seed seed 3 `growmix` scale 0.25 sefer/mi: point 1.12347 CI [1.099241, 1.148234] (Student-t 95%, df=5)
- `p322-ca5a5432a21509f95e5c47937eb75d67` seed seed 5 `growmix` scale 0.25 sefer/mi: point 1.122698 CI [1.10543, 1.140237] (Student-t 95%, df=5)
- `p322-edd4e69956bbc0e0359826d7530d8544` seed seed 7 `growmix` scale 0.25 sefer/mi: point 1.132431 CI [1.100552, 1.165233] (Student-t 95%, df=5)
- `p322-193df9544a5ac05ca2f4b606a0fcb8df` seed seed 9 `growmix` scale 0.25 sefer/mi: point 1.140315 CI [1.120427, 1.160557] (Student-t 95%, df=5)
- `p322-f77b21fadbdb1341aea5f9ab73125787` seed seed 11 `growmix` scale 0.25 sefer/mi: point 1.124837 CI [1.095409, 1.155056] (Student-t 95%, df=5)
- `p322-90fa9bad69e5dcf87cc33d5f6bb29c35` seed seed 13 `growmix` scale 0.25 sefer/mi: point 1.116899 CI [1.069966, 1.165892] (Student-t 95%, df=5)
- `p322-9f0d314342717838c7a53a59b9bbac19` seed seed 15 `growmix` scale 0.25 sefer/mi: point 1.138005 CI [1.089936, 1.188194] (Student-t 95%, df=5)
- `p322-fe9b7986960e9b3a8e237e77ff16f9c6` seed seed 17 `growmix` scale 0.25 sefer/mi: point 1.134774 CI [1.08729, 1.184331] (Student-t 95%, df=5)
- `p322-47270883786459986c2d6edf207213a3` seed seed 19 `growmix` scale 0.25 sefer/mi: point 1.119474 CI [1.069065, 1.172259] (Student-t 95%, df=5)
- `p322-e44b1ff39f4ac3b6469a4f924c39d6f3` seed seed 21 `growmix` scale 0.25 sefer/mi: point 1.12781 CI [1.102618, 1.153577] (Student-t 95%, df=5)
- `p322-6babdc191585fb155dbbc7cf38485a08` seed seed 23 `growmix` scale 0.25 sefer/mi: point 1.164092 CI [1.119682, 1.210263] (Student-t 95%, df=5)
- `p322-4da6c88f79440f208a6f1722fd452ce2` seed seed 25 `growmix` scale 0.25 sefer/mi: point 1.143086 CI [1.11992, 1.166732] (Student-t 95%, df=5)
- `p322-591296b446d87cb540f88ecafdb1a65f` seed seed 27 `growmix` scale 0.25 sefer/mi: point 1.13675 CI [1.119971, 1.15378] (Student-t 95%, df=5)
- `p322-4815afd58a3161350d5e7c7ffa6261f3` seed seed 29 `growmix` scale 0.25 sefer/mi: point 1.141182 CI [1.110079, 1.173157] (Student-t 95%, df=5)
- `p322-a3dbd1f40dc868b3013d68daa4326476` seed seed 31 `growmix` scale 0.25 sefer/mi: point 1.154794 CI [1.142947, 1.166763] (Student-t 95%, df=5)
- `p322-ff00a6a7cf9af929fc4263deb80172da` ensemble `growmix` scale 1.0 sefer/mi: point 1.137655 CI [1.130512, 1.145456] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-3dca1988ee10b17479d387ec19750923` seed seed 1 `growmix` scale 1.0 sefer/mi: point 1.116449 CI [1.079632, 1.15452] (Student-t 95%, df=5)
- `p322-3a7d9bad86a0e06a5c53904a6c0d8b7d` seed seed 3 `growmix` scale 1.0 sefer/mi: point 1.141059 CI [1.12524, 1.157099] (Student-t 95%, df=5)
- `p322-97cdfd3ed503ad441de4a061e87dd24f` seed seed 5 `growmix` scale 1.0 sefer/mi: point 1.149894 CI [1.127344, 1.172895] (Student-t 95%, df=5)
- `p322-df0b28b8b4d9e97a8b7595e8144e0be4` seed seed 7 `growmix` scale 1.0 sefer/mi: point 1.139733 CI [1.127444, 1.152155] (Student-t 95%, df=5)
- `p322-39ad92e43bc0edb75fe7ae3c267fb0ef` seed seed 9 `growmix` scale 1.0 sefer/mi: point 1.131847 CI [1.113627, 1.150365] (Student-t 95%, df=5)
- `p322-d5518ce954a20dbc4302307fc9be333f` seed seed 11 `growmix` scale 1.0 sefer/mi: point 1.138198 CI [1.133186, 1.143232] (Student-t 95%, df=5)
- `p322-5f12f9c0bcfe59ac19ee150a249eaa0a` seed seed 13 `growmix` scale 1.0 sefer/mi: point 1.160992 CI [1.125496, 1.197606] (Student-t 95%, df=5)
- `p322-0a3cc0bc846041e0f3c2b40f644db3e6` seed seed 15 `growmix` scale 1.0 sefer/mi: point 1.136256 CI [1.12345, 1.149208] (Student-t 95%, df=5)
- `p322-fc73d1730db03cba6d847e1bac6e396f` seed seed 17 `growmix` scale 1.0 sefer/mi: point 1.137179 CI [1.123876, 1.150641] (Student-t 95%, df=5)
- `p322-99b8b30f892d5c05526f14c5ab875eca` seed seed 19 `growmix` scale 1.0 sefer/mi: point 1.126909 CI [1.116051, 1.137873] (Student-t 95%, df=5)
- `p322-79286eafd2c9f306ba095affbbbe62f4` seed seed 21 `growmix` scale 1.0 sefer/mi: point 1.136774 CI [1.09939, 1.175428] (Student-t 95%, df=5)
- `p322-01df367dff9f9c15d65d83efdf9d209b` seed seed 23 `growmix` scale 1.0 sefer/mi: point 1.117898 CI [1.099862, 1.136229] (Student-t 95%, df=5)
- `p322-61ee249a2ea63f08c7cc008ed3f73fb5` seed seed 25 `growmix` scale 1.0 sefer/mi: point 1.164614 CI [1.10411, 1.228435] (Student-t 95%, df=5)
- `p322-8de3c714223160afc777454e9aaf1f7e` seed seed 27 `growmix` scale 1.0 sefer/mi: point 1.133865 CI [1.118252, 1.149696] (Student-t 95%, df=5)
- `p322-80170eeaf4ac1574be114705330c8736` seed seed 29 `growmix` scale 1.0 sefer/mi: point 1.129284 CI [1.117218, 1.14148] (Student-t 95%, df=5)
- `p322-c3f14a5ba19686cf85bce6ed3549bab0` seed seed 31 `growmix` scale 1.0 sefer/mi: point 1.142645 CI [1.126839, 1.158672] (Student-t 95%, df=5)
- `p322-f420fda4abcfec319b578a7cef007537` ensemble `regrow` scale 0.25 sefer/mi: point 1.069059 CI [1.056993, 1.080392] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-a33024c4b724155b2716ae0a76618b69` seed seed 3 `regrow` scale 0.25 sefer/mi: point 1.071215 CI [1.056656, 1.085975] (Student-t 95%, df=5)
- `p322-773144365fa68313735f061cfaad962e` seed seed 7 `regrow` scale 0.25 sefer/mi: point 1.076062 CI [1.034476, 1.11932] (Student-t 95%, df=5)
- `p322-9b8b7318d7447bd19551da065c4bd425` seed seed 9 `regrow` scale 0.25 sefer/mi: point 1.070836 CI [1.027026, 1.116515] (Student-t 95%, df=5)
- `p322-ce2489ffc01995a21f880c2e8cabe4d0` seed seed 11 `regrow` scale 0.25 sefer/mi: point 1.063912 CI [1.001966, 1.129689] (Student-t 95%, df=5)
- `p322-4968338c95f6bf9966272f976a1dea64` seed seed 13 `regrow` scale 0.25 sefer/mi: point 1.051438 CI [1.016833, 1.08722] (Student-t 95%, df=5)
- `p322-b4be8c0100a51db6b6f04d8911d2e90b` seed seed 15 `regrow` scale 0.25 sefer/mi: point 1.085191 CI [1.059239, 1.111779] (Student-t 95%, df=5)
- `p322-ba50ea895594e49ec0dcb1a33b1caa4d` seed seed 17 `regrow` scale 0.25 sefer/mi: point 1.102628 CI [1.066099, 1.140409] (Student-t 95%, df=5)
- `p322-a0c2f10114f073362cb45545075c38f7` seed seed 19 `regrow` scale 0.25 sefer/mi: point 1.076848 CI [1.049093, 1.105337] (Student-t 95%, df=5)
- `p322-9aa1aa7350d9cb720add3d82d7d69628` seed seed 21 `regrow` scale 0.25 sefer/mi: point 1.069858 CI [1.03285, 1.108191] (Student-t 95%, df=5)
- `p322-f4ca3f33c785d1099ddf3ff320edb3c4` seed seed 23 `regrow` scale 0.25 sefer/mi: point 1.08758 CI [1.035005, 1.142826] (Student-t 95%, df=5)
- `p322-6c4b8d1ecdbc23df247ba4d8749b96db` seed seed 25 `regrow` scale 0.25 sefer/mi: point 1.077514 CI [1.007969, 1.151856] (Student-t 95%, df=5)
- `p322-1676e61f12beb7852f5104a7ab5ce2c3` seed seed 27 `regrow` scale 0.25 sefer/mi: point 1.078646 CI [1.042967, 1.115544] (Student-t 95%, df=5)
- `p322-5e8360fdde5037b232c7fcb67981a283` seed seed 31 `regrow` scale 0.25 sefer/mi: point 1.058701 CI [1.040276, 1.077453] (Student-t 95%, df=5)
- `p322-89c58f0949fb40fd6ddee561171ff8de` ensemble `regrow` scale 1.0 sefer/mi: point 1.073458 CI [1.067758, 1.079113] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-b8fa868d022a60f5fd64dc655d1ee98f` seed seed 1 `regrow` scale 1.0 sefer/mi: point 1.08354 CI [1.071004, 1.096222] (Student-t 95%, df=5)
- `p322-9479c5d67db9c984e0f9b3b30ed5c440` seed seed 3 `regrow` scale 1.0 sefer/mi: point 1.070328 CI [1.040924, 1.100562] (Student-t 95%, df=5)
- `p322-43620e85156d537b09546d857fa5b662` seed seed 5 `regrow` scale 1.0 sefer/mi: point 1.089193 CI [1.071027, 1.107667] (Student-t 95%, df=5)
- `p322-2f2494b4abf55b6170166cdabc1f646f` seed seed 7 `regrow` scale 1.0 sefer/mi: point 1.079476 CI [1.063697, 1.09549] (Student-t 95%, df=5)
- `p322-6bf35a8bb4472ebcd03945d6098a08ab` seed seed 9 `regrow` scale 1.0 sefer/mi: point 1.064819 CI [1.038646, 1.091651] (Student-t 95%, df=5)
- `p322-16a8fd75302532d53790a4a8d02a5d4a` seed seed 11 `regrow` scale 1.0 sefer/mi: point 1.064394 CI [1.061052, 1.067745] (Student-t 95%, df=5)
- `p322-35fe26ea59b1924eba5a38a0deae5acd` seed seed 13 `regrow` scale 1.0 sefer/mi: point 1.072789 CI [1.053082, 1.092865] (Student-t 95%, df=5)
- `p322-37add580d9e64bf671b764cb4d5b0dc2` seed seed 15 `regrow` scale 1.0 sefer/mi: point 1.088466 CI [1.061141, 1.116494] (Student-t 95%, df=5)
- `p322-1d8fbe71a421cc8e4732b60455d9c51e` seed seed 17 `regrow` scale 1.0 sefer/mi: point 1.066121 CI [1.05536, 1.076992] (Student-t 95%, df=5)
- `p322-523bdaab71cbc38362328ef4a8b32ed8` seed seed 19 `regrow` scale 1.0 sefer/mi: point 1.070643 CI [1.055413, 1.086093] (Student-t 95%, df=5)
- `p322-b5f0880e2a6d958c0dde7b37a33d0eb8` seed seed 21 `regrow` scale 1.0 sefer/mi: point 1.076823 CI [1.067599, 1.086128] (Student-t 95%, df=5)
- `p322-3c3ce87852695a59980c3d48092bded8` seed seed 23 `regrow` scale 1.0 sefer/mi: point 1.07386 CI [1.037011, 1.112017] (Student-t 95%, df=5)
- `p322-677b90d5a13d3e853aa50e101b9f2efd` seed seed 25 `regrow` scale 1.0 sefer/mi: point 1.078046 CI [1.055417, 1.10116] (Student-t 95%, df=5)
- `p322-e2ef908a7d46fcc7582e0cf870b4408a` seed seed 27 `regrow` scale 1.0 sefer/mi: point 1.075823 CI [1.061703, 1.090131] (Student-t 95%, df=5)
- `p322-e62fa8f8349a465facc60d5ab9d1e4e8` seed seed 29 `regrow` scale 1.0 sefer/mi: point 1.052577 CI [1.033871, 1.071621] (Student-t 95%, df=5)
- `p322-85e500319e6c6d7fae1b76b818f5c52c` seed seed 31 `regrow` scale 1.0 sefer/mi: point 1.069053 CI [1.055628, 1.082649] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
