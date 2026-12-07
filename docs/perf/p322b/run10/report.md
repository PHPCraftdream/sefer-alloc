# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: Intel (cpu `INTEL(R) XEON(R) PLATINUM 8573C (4 logical cores)`), OS `Linux 7.0.0-1020-azure x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `fa0bee7eec47c38ce55f304e6958634c373590a255a493a2343de73823e43da0` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| phase | 0.25 | 1.011 [1.001; 1.023] | 0.987 | 1.011 | 1.054 | 13 | 0.75 | 0.12 | no |
| phase | 1.0 | 1.080 [1.073; 1.088] | 1.063 | 1.082 | 1.105 | 21 | 1.00 | 1.00 | LOSS |
| growmix | 0.25 | 1.080 [1.064; 1.094] | 1.023 | 1.089 | 1.106 | 9 | 1.00 | 0.94 | LOSS |
| growmix | 1.0 | 1.118 [1.106; 1.130] | 1.078 | 1.122 | 1.165 | 15 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `growmix` scale 0.25 seed 1: exp(L_s) = 1.094 [1.045; 1.145] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 3: exp(L_s) = 1.101 [1.088; 1.114] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 7: exp(L_s) = 1.079 [1.022; 1.140] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 9: exp(L_s) = 1.106 [1.095; 1.118] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 11: exp(L_s) = 1.064 [1.009; 1.122] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 15: exp(L_s) = 1.080 [1.031; 1.131] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 19: exp(L_s) = 1.099 [1.088; 1.111] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 21: exp(L_s) = 1.100 [1.059; 1.144] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 23: exp(L_s) = 1.105 [1.097; 1.113] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 25: exp(L_s) = 1.092 [1.073; 1.111] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 29: exp(L_s) = 1.102 [1.086; 1.118] (t CI df=5) — marked seed loss
- `growmix` scale 0.25 seed 31: exp(L_s) = 1.086 [1.045; 1.128] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 3: exp(L_s) = 1.115 [1.092; 1.139] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 5: exp(L_s) = 1.123 [1.099; 1.148] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 7: exp(L_s) = 1.124 [1.119; 1.130] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 9: exp(L_s) = 1.122 [1.112; 1.133] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 11: exp(L_s) = 1.115 [1.104; 1.126] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 13: exp(L_s) = 1.129 [1.122; 1.136] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 15: exp(L_s) = 1.165 [1.073; 1.265] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 17: exp(L_s) = 1.111 [1.098; 1.124] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 19: exp(L_s) = 1.124 [1.107; 1.141] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 21: exp(L_s) = 1.121 [1.093; 1.150] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 23: exp(L_s) = 1.099 [1.048; 1.152] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 25: exp(L_s) = 1.106 [1.086; 1.126] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 27: exp(L_s) = 1.125 [1.110; 1.140] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 29: exp(L_s) = 1.122 [1.099; 1.146] (t CI df=5) — marked seed loss
- `growmix` scale 1.0 seed 31: exp(L_s) = 1.115 [1.092; 1.139] (t CI df=5) — marked seed loss
- `phase` scale 0.25 seed 19: exp(L_s) = 1.050 [1.027; 1.073] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 1: exp(L_s) = 1.067 [1.016; 1.121] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 3: exp(L_s) = 1.081 [1.066; 1.096] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 5: exp(L_s) = 1.084 [1.065; 1.104] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 7: exp(L_s) = 1.063 [1.051; 1.075] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 9: exp(L_s) = 1.082 [1.055; 1.109] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 11: exp(L_s) = 1.097 [1.067; 1.129] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 13: exp(L_s) = 1.072 [1.035; 1.110] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 15: exp(L_s) = 1.071 [1.056; 1.086] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 17: exp(L_s) = 1.069 [1.047; 1.092] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 19: exp(L_s) = 1.088 [1.062; 1.114] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 21: exp(L_s) = 1.105 [1.049; 1.163] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 23: exp(L_s) = 1.081 [1.060; 1.103] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 25: exp(L_s) = 1.086 [1.057; 1.115] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 27: exp(L_s) = 1.083 [1.060; 1.107] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 29: exp(L_s) = 1.071 [1.018; 1.126] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 31: exp(L_s) = 1.083 [1.076; 1.091] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| phase | 0.25 | sefer/sys | 0.530 [0.527; 0.533] | 0.520 | 0.529 | 0.542 | 13 | 0.00 | 0.00 |
| phase | 0.25 | mi/sys | 0.524 [0.519; 0.529] | 0.510 | 0.525 | 0.537 | 17 | 0.00 | 0.00 |
| phase | 1.0 | sefer/sys | 0.476 [0.474; 0.479] | 0.469 | 0.475 | 0.489 | 21 | 0.00 | 0.00 |
| phase | 1.0 | mi/sys | 0.441 [0.439; 0.444] | 0.435 | 0.441 | 0.451 | 1 | 0.00 | 0.00 |
| growmix | 0.25 | sefer/sys | 0.476 [0.472; 0.480] | 0.466 | 0.475 | 0.488 | 15 | 0.00 | 0.00 |
| growmix | 0.25 | mi/sys | 0.441 [0.434; 0.449] | 0.425 | 0.441 | 0.477 | 5 | 0.00 | 0.00 |
| growmix | 1.0 | sefer/sys | 0.443 [0.439; 0.447] | 0.427 | 0.443 | 0.458 | 15 | 0.00 | 0.00 |
| growmix | 1.0 | mi/sys | 0.396 [0.392; 0.400] | 0.381 | 0.397 | 0.409 | 1 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-5f56984a3ad05d86486e25b785cdd854` ensemble `growmix` scale 0.25 sefer/mi: point 1.080105 CI [1.063891, 1.093718] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-21e9b41dc0a64a94627d172ccb9985a2` seed seed 1 `growmix` scale 0.25 sefer/mi: point 1.093919 CI [1.044781, 1.145369] (Student-t 95%, df=5)
- `p322-073f42c8396d836ce182a6e932e1a4b8` seed seed 3 `growmix` scale 0.25 sefer/mi: point 1.100858 CI [1.088272, 1.113588] (Student-t 95%, df=5)
- `p322-edd4e69956bbc0e0359826d7530d8544` seed seed 7 `growmix` scale 0.25 sefer/mi: point 1.079006 CI [1.021636, 1.139598] (Student-t 95%, df=5)
- `p322-193df9544a5ac05ca2f4b606a0fcb8df` seed seed 9 `growmix` scale 0.25 sefer/mi: point 1.106265 CI [1.094784, 1.117866] (Student-t 95%, df=5)
- `p322-f77b21fadbdb1341aea5f9ab73125787` seed seed 11 `growmix` scale 0.25 sefer/mi: point 1.063964 CI [1.009075, 1.121839] (Student-t 95%, df=5)
- `p322-9f0d314342717838c7a53a59b9bbac19` seed seed 15 `growmix` scale 0.25 sefer/mi: point 1.079867 CI [1.031255, 1.130771] (Student-t 95%, df=5)
- `p322-47270883786459986c2d6edf207213a3` seed seed 19 `growmix` scale 0.25 sefer/mi: point 1.099281 CI [1.087677, 1.11101] (Student-t 95%, df=5)
- `p322-e44b1ff39f4ac3b6469a4f924c39d6f3` seed seed 21 `growmix` scale 0.25 sefer/mi: point 1.100427 CI [1.05895, 1.143528] (Student-t 95%, df=5)
- `p322-6babdc191585fb155dbbc7cf38485a08` seed seed 23 `growmix` scale 0.25 sefer/mi: point 1.105292 CI [1.097477, 1.113163] (Student-t 95%, df=5)
- `p322-4da6c88f79440f208a6f1722fd452ce2` seed seed 25 `growmix` scale 0.25 sefer/mi: point 1.091925 CI [1.073107, 1.111072] (Student-t 95%, df=5)
- `p322-4815afd58a3161350d5e7c7ffa6261f3` seed seed 29 `growmix` scale 0.25 sefer/mi: point 1.101754 CI [1.086092, 1.117643] (Student-t 95%, df=5)
- `p322-a3dbd1f40dc868b3013d68daa4326476` seed seed 31 `growmix` scale 0.25 sefer/mi: point 1.085644 CI [1.044672, 1.128222] (Student-t 95%, df=5)
- `p322-ff00a6a7cf9af929fc4263deb80172da` ensemble `growmix` scale 1.0 sefer/mi: point 1.118288 CI [1.106404, 1.129576] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-3a7d9bad86a0e06a5c53904a6c0d8b7d` seed seed 3 `growmix` scale 1.0 sefer/mi: point 1.115337 CI [1.092174, 1.13899] (Student-t 95%, df=5)
- `p322-97cdfd3ed503ad441de4a061e87dd24f` seed seed 5 `growmix` scale 1.0 sefer/mi: point 1.123297 CI [1.0992, 1.147922] (Student-t 95%, df=5)
- `p322-df0b28b8b4d9e97a8b7595e8144e0be4` seed seed 7 `growmix` scale 1.0 sefer/mi: point 1.124119 CI [1.118731, 1.129534] (Student-t 95%, df=5)
- `p322-39ad92e43bc0edb75fe7ae3c267fb0ef` seed seed 9 `growmix` scale 1.0 sefer/mi: point 1.122281 CI [1.111885, 1.132775] (Student-t 95%, df=5)
- `p322-d5518ce954a20dbc4302307fc9be333f` seed seed 11 `growmix` scale 1.0 sefer/mi: point 1.114965 CI [1.103742, 1.126302] (Student-t 95%, df=5)
- `p322-5f12f9c0bcfe59ac19ee150a249eaa0a` seed seed 13 `growmix` scale 1.0 sefer/mi: point 1.128754 CI [1.121628, 1.135925] (Student-t 95%, df=5)
- `p322-0a3cc0bc846041e0f3c2b40f644db3e6` seed seed 15 `growmix` scale 1.0 sefer/mi: point 1.16495 CI [1.07266, 1.265181] (Student-t 95%, df=5)
- `p322-fc73d1730db03cba6d847e1bac6e396f` seed seed 17 `growmix` scale 1.0 sefer/mi: point 1.110944 CI [1.098147, 1.123889] (Student-t 95%, df=5)
- `p322-99b8b30f892d5c05526f14c5ab875eca` seed seed 19 `growmix` scale 1.0 sefer/mi: point 1.123696 CI [1.107115, 1.140525] (Student-t 95%, df=5)
- `p322-79286eafd2c9f306ba095affbbbe62f4` seed seed 21 `growmix` scale 1.0 sefer/mi: point 1.120933 CI [1.092858, 1.149729] (Student-t 95%, df=5)
- `p322-01df367dff9f9c15d65d83efdf9d209b` seed seed 23 `growmix` scale 1.0 sefer/mi: point 1.099052 CI [1.048407, 1.152144] (Student-t 95%, df=5)
- `p322-61ee249a2ea63f08c7cc008ed3f73fb5` seed seed 25 `growmix` scale 1.0 sefer/mi: point 1.105641 CI [1.086089, 1.125544] (Student-t 95%, df=5)
- `p322-8de3c714223160afc777454e9aaf1f7e` seed seed 27 `growmix` scale 1.0 sefer/mi: point 1.125037 CI [1.110418, 1.139848] (Student-t 95%, df=5)
- `p322-80170eeaf4ac1574be114705330c8736` seed seed 29 `growmix` scale 1.0 sefer/mi: point 1.122186 CI [1.098832, 1.146035] (Student-t 95%, df=5)
- `p322-c3f14a5ba19686cf85bce6ed3549bab0` seed seed 31 `growmix` scale 1.0 sefer/mi: point 1.115039 CI [1.092035, 1.138528] (Student-t 95%, df=5)
- `p322-a24accc5f130a4053392d8f8de2f1351` seed seed 19 `phase` scale 0.25 sefer/mi: point 1.049769 CI [1.026773, 1.073279] (Student-t 95%, df=5)
- `p322-3466193cf6ebb0e0c0a5171f2d0d8a99` ensemble `phase` scale 1.0 sefer/mi: point 1.08012 CI [1.072607, 1.087933] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-da6bf0a448adb9c0d0b9bb659986efca` seed seed 1 `phase` scale 1.0 sefer/mi: point 1.067354 CI [1.016087, 1.121208] (Student-t 95%, df=5)
- `p322-5b5fe89fbdf21eef1fa23a6282128a96` seed seed 3 `phase` scale 1.0 sefer/mi: point 1.08063 CI [1.065759, 1.09571] (Student-t 95%, df=5)
- `p322-a15284df64d92ddc1348c578bce27cc6` seed seed 5 `phase` scale 1.0 sefer/mi: point 1.084217 CI [1.065266, 1.103505] (Student-t 95%, df=5)
- `p322-99fb2e86333d3e58d81bac03dd91ace7` seed seed 7 `phase` scale 1.0 sefer/mi: point 1.06323 CI [1.05146, 1.075132] (Student-t 95%, df=5)
- `p322-d583e1231d09ceb37ceb9abb6cc09325` seed seed 9 `phase` scale 1.0 sefer/mi: point 1.08207 CI [1.055439, 1.109372] (Student-t 95%, df=5)
- `p322-dc0d2a57714ac526f8cc43079b47683d` seed seed 11 `phase` scale 1.0 sefer/mi: point 1.097232 CI [1.066521, 1.128827] (Student-t 95%, df=5)
- `p322-ba27583076abd93d736b9c41d70af5d7` seed seed 13 `phase` scale 1.0 sefer/mi: point 1.07198 CI [1.035431, 1.10982] (Student-t 95%, df=5)
- `p322-ad2389022cf131257e7df973aed72c87` seed seed 15 `phase` scale 1.0 sefer/mi: point 1.071165 CI [1.056194, 1.086347] (Student-t 95%, df=5)
- `p322-57866793498c588190e2e969662dc63a` seed seed 17 `phase` scale 1.0 sefer/mi: point 1.068886 CI [1.046606, 1.091641] (Student-t 95%, df=5)
- `p322-a225710361b82af4757b6a6d6d6144f0` seed seed 19 `phase` scale 1.0 sefer/mi: point 1.087801 CI [1.062099, 1.114126] (Student-t 95%, df=5)
- `p322-710274632c37cca75005b9dd3059a2ec` seed seed 21 `phase` scale 1.0 sefer/mi: point 1.104566 CI [1.049172, 1.162883] (Student-t 95%, df=5)
- `p322-c8d7f2e99488057925bc769fd0ec9ced` seed seed 23 `phase` scale 1.0 sefer/mi: point 1.081094 CI [1.059687, 1.102933] (Student-t 95%, df=5)
- `p322-95fb20395f5fefd633ab112e3b12677b` seed seed 25 `phase` scale 1.0 sefer/mi: point 1.085549 CI [1.057121, 1.11474] (Student-t 95%, df=5)
- `p322-54eb1ff0e88535fdd8a70c1f02825618` seed seed 27 `phase` scale 1.0 sefer/mi: point 1.083113 CI [1.059962, 1.106771] (Student-t 95%, df=5)
- `p322-329a1b760732c54a4982ec622e32b29c` seed seed 29 `phase` scale 1.0 sefer/mi: point 1.070636 CI [1.018375, 1.125579] (Student-t 95%, df=5)
- `p322-16b23edf3c2329b4cd15cfaca3084e06` seed seed 31 `phase` scale 1.0 sefer/mi: point 1.083247 CI [1.075894, 1.09065] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
